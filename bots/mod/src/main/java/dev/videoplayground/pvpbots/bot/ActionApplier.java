package dev.videoplayground.pvpbots.bot;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.component.DataComponents;
import net.minecraft.network.protocol.game.ServerboundInteractPacket;
import net.minecraft.network.protocol.game.ServerboundPlayerActionPacket;
import net.minecraft.network.protocol.game.ServerboundPlayerCommandPacket;
import net.minecraft.network.protocol.game.ServerboundPlayerInputPacket;
import net.minecraft.network.protocol.game.ServerboundSetCarriedItemPacket;
import net.minecraft.network.protocol.game.ServerboundSwingPacket;
import net.minecraft.network.protocol.game.ServerboundUseItemOnPacket;
import net.minecraft.network.protocol.game.ServerboundUseItemPacket;
import net.minecraft.server.network.ServerGamePacketListenerImpl;
import net.minecraft.util.Mth;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.EntitySelector;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.entity.player.Input;
import net.minecraft.world.entity.projectile.ProjectileUtil;
import net.minecraft.world.item.component.UseEffects;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.EntityHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;

/**
 * Applies one bot's action for one tick the way a vanilla client would: look and movement input set the fields the
 * client sets, everything else goes through the server's own packet handlers.
 */
// shortcut: server-side movement input approximates LocalPlayer (no auto-jump, no toggle sprint); revisit if a combo's movement differs from a real client
public final class ActionApplier {
    /** Result of the last ServerPlayerGameMode.useItem/useItemOn, set by ServerPlayerGameModeMixin (server thread only). */
    public static InteractionResult lastUseResult = InteractionResult.PASS;

    private ActionApplier() {}

    /** Order follows the client's tick: Minecraft.handleKeybinds (attack, use), then LocalPlayer.aiStep (input, sprint, elytra). */
    public static void apply(FakeBot bot, BotAction a) {
        if (bot == null || !bot.isAlive()) return;
        ServerGamePacketListenerImpl net = bot.connection;
        // Read before hotbar and swap: on the server they stop a use, but the client still sees one this tick.
        boolean wasUsing = bot.isUsingItem();
        look(bot, a);
        if (a.hotbar() >= 0 && a.hotbar() != bot.getInventory().getSelectedSlot()) {
            net.handleSetCarriedItem(new ServerboundSetCarriedItemPacket(a.hotbar()));
        }
        if (a.swapOffhand()) playerAction(net, ServerboundPlayerActionPacket.Action.SWAP_ITEM_WITH_OFFHAND);
        // handleKeybinds drops attack and use clicks while an item is in use; startAttack also waits out missTime.
        boolean attack = a.attack() && !wasUsing && bot.missTime <= 0
            && !bot.cannotAttackWithItem(bot.getMainHandItem(), 0);
        boolean use = a.use() == 1 && !wasUsing;
        HitResult crosshair = attack || use ? crosshair(bot) : null;
        if (attack) attack(bot, net, crosshair, a.sneak());
        if (use) use(bot, net, crosshair);
        else if (a.use() == 2) playerAction(net, ServerboundPlayerActionPacket.Action.RELEASE_USE_ITEM);
        if (!a.attack()) bot.missTime = 0; // continueAttack(false): the cooldown lasts only while the button is held
        move(bot, net, a);
        if (a.startElytra() && !bot.isFallFlying() && !bot.onGround() && !bot.isPassenger() && !bot.onClimbable()) {
            net.handlePlayerCommand(new ServerboundPlayerCommandPacket(bot, ServerboundPlayerCommandPacket.Action.START_FALL_FLYING));
        }
    }

    private static void look(FakeBot bot, BotAction a) {
        float yaw = Mth.wrapDegrees(bot.getYRot() + turn(a.dyaw()));
        bot.setYRot(yaw);
        bot.setXRot(Mth.clamp(bot.getXRot() + turn(a.dpitch()), -90f, 90f));
        bot.setYHeadRot(yaw);
    }

    private static float turn(float degrees) {
        return Float.isFinite(degrees) ? Mth.clamp(degrees, -Limits.MAX_TURN_DEG, Limits.MAX_TURN_DEG) : 0f;
    }

    /** LocalPlayer.aiStep/modifyInput rules. Positive strafe is right; vanilla's positive xxa is left. */
    private static void move(FakeBot bot, ServerGamePacketListenerImpl net, BotAction a) {
        int forward = Integer.signum(a.forward()), strafe = Integer.signum(a.strafe());
        Input input = new Input(forward > 0, forward < 0, strafe < 0, strafe > 0, a.jump(), a.sneak(), a.sprint());
        if (!input.equals(bot.getLastClientInput())) net.handlePlayerInput(new ServerboundPlayerInputPacket(input)); // sets shift
        boolean using = bot.isUsingItem();
        // The client's modifyInput applies 0.98 once; here LivingEntity.applyInput does, and moveRelative caps a
        // diagonal at length 1 as modifyInputSpeedForSquareMovement does.
        float scale = 1f;
        if (using && !bot.isPassenger()) scale *= bot.getUseItem().getOrDefault(DataComponents.USE_EFFECTS, UseEffects.DEFAULT).speedMultiplier();
        if (a.sneak()) scale *= (float) bot.getAttributeValue(Attributes.SNEAKING_SPEED); // 0.3 unless Swift Sneak
        bot.zza = forward * scale;
        bot.xxa = -strafe * scale;
        bot.setJumping(a.jump());
        boolean startSprint = a.sprint() && forward > 0 && bot.getFoodData().getFoodLevel() > 6 && !using && !a.sneak();
        if (startSprint && !bot.isSprinting()) sprint(bot, net, ServerboundPlayerCommandPacket.Action.START_SPRINTING);
        else if (bot.isSprinting() && (forward <= 0 || bot.horizontalCollision)) sprint(bot, net, ServerboundPlayerCommandPacket.Action.STOP_SPRINTING);
    }

    private static void sprint(FakeBot bot, ServerGamePacketListenerImpl net, ServerboundPlayerCommandPacket.Action action) {
        net.handlePlayerCommand(new ServerboundPlayerCommandPacket(bot, action));
    }

    /**
     * LocalPlayer.pick: one crosshair for both buttons. An entity nearer than the block under the crosshair wins; each
     * counts only within its own interaction range. Null when nothing is in range.
     */
    // shortcut: ignores the ATTACK_RANGE item component (spears); revisit if a kit gets an item that has it
    private static HitResult crosshair(FakeBot bot) {
        double blockRange = bot.blockInteractionRange(), entityRange = bot.entityInteractionRange();
        double max = Math.max(blockRange, entityRange);
        Vec3 eye = bot.getEyePosition();
        HitResult block = bot.pick(max, 1f, false);
        double blockSqr = block.getLocation().distanceToSqr(eye);
        if (block.getType() != HitResult.Type.MISS) max = Math.sqrt(blockSqr);
        Vec3 reach = bot.getViewVector(1f).scale(max);
        AABB sweep = bot.getBoundingBox().expandTowards(reach).inflate(1.0);
        EntityHitResult entity = ProjectileUtil.getEntityHitResult(bot, eye, eye.add(reach), sweep, EntitySelector.CAN_BE_PICKED, max * max);
        if (entity != null && entity.getLocation().distanceToSqr(eye) < blockSqr) return within(entity, eye, entityRange);
        return within(block, eye, blockRange);
    }

    private static HitResult within(HitResult hit, Vec3 eye, double range) {
        return hit.getType() != HitResult.Type.MISS && hit.getLocation().closerThan(eye, range) ? hit : null;
    }

    /** Minecraft.startAttack. */
    // shortcut: a block under the crosshair is not mined (no START_DESTROY_BLOCK); revisit if bots need to break blocks
    private static void attack(FakeBot bot, ServerGamePacketListenerImpl net, HitResult crosshair, boolean sneak) {
        if (crosshair instanceof EntityHitResult hit) {
            net.handleInteract(ServerboundInteractPacket.createAttackPacket(hit.getEntity(), sneak));
        } else if (crosshair == null) {
            bot.missTime = 10;
            bot.resetAttackStrengthTicker();
        }
        net.handleAnimate(new ServerboundSwingPacket(InteractionHand.MAIN_HAND));
    }

    /** Minecraft.startUseItem: per hand, use on the block under the crosshair, then the item itself. */
    private static void use(FakeBot bot, ServerGamePacketListenerImpl net, HitResult crosshair) {
        for (InteractionHand hand : InteractionHand.values()) {
            if (crosshair instanceof BlockHitResult block) {
                lastUseResult = InteractionResult.PASS;
                net.handleUseItemOn(new ServerboundUseItemOnPacket(hand, block, 0));
                if (lastUseResult.consumesAction() || lastUseResult instanceof InteractionResult.Fail) return;
            }
            if (bot.getItemInHand(hand).isEmpty()) continue;
            lastUseResult = InteractionResult.PASS;
            net.handleUseItem(new ServerboundUseItemPacket(hand, 0, bot.getYRot(), bot.getXRot()));
            if (lastUseResult.consumesAction()) return;
        }
    }

    private static void playerAction(ServerGamePacketListenerImpl net, ServerboundPlayerActionPacket.Action action) {
        net.handlePlayerAction(new ServerboundPlayerActionPacket(action, BlockPos.ZERO, Direction.DOWN));
    }
}
