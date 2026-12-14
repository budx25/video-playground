package dev.videoplayground.pvpbots.bot;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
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

    public static void apply(FakeBot bot, BotAction a) {
        if (bot == null || !bot.isAlive()) return;
        ServerGamePacketListenerImpl net = bot.connection;
        look(bot, a);
        if (a.hotbar() >= 0 && a.hotbar() != bot.getInventory().getSelectedSlot()) {
            net.handleSetCarriedItem(new ServerboundSetCarriedItemPacket(a.hotbar()));
        }
        if (a.swapOffhand()) playerAction(net, ServerboundPlayerActionPacket.Action.SWAP_ITEM_WITH_OFFHAND);
        move(bot, net, a);
        if (a.startElytra()) net.handlePlayerCommand(new ServerboundPlayerCommandPacket(bot, ServerboundPlayerCommandPacket.Action.START_FALL_FLYING));
        if (a.attack()) attack(bot, net, a.sneak());
        if (a.use() == 1 && !bot.isUsingItem()) use(bot, net); // the client starts a use only when none is running
        else if (a.use() == 2) playerAction(net, ServerboundPlayerActionPacket.Action.RELEASE_USE_ITEM);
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

    /** LocalPlayer.aiStep's input rules. Positive strafe is right; vanilla's positive xxa is left. */
    private static void move(FakeBot bot, ServerGamePacketListenerImpl net, BotAction a) {
        int forward = Integer.signum(a.forward()), strafe = Integer.signum(a.strafe());
        Input input = new Input(forward > 0, forward < 0, strafe < 0, strafe > 0, a.jump(), a.sneak(), a.sprint());
        if (!input.equals(bot.getLastClientInput())) net.handlePlayerInput(new ServerboundPlayerInputPacket(input)); // sets shift
        boolean using = bot.isUsingItem();
        float scale = 1f;
        if (a.sneak()) scale *= (float) bot.getAttributeValue(Attributes.SNEAKING_SPEED); // 0.3 unless Swift Sneak
        if (using && !bot.isPassenger()) scale *= 0.2f;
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

    /** The client's crosshair pick (GameRenderer.pick) limited to entities within entity interaction range. */
    private static void attack(FakeBot bot, ServerGamePacketListenerImpl net, boolean sneak) {
        double range = bot.entityInteractionRange();
        Vec3 eye = bot.getEyePosition();
        Vec3 reach = bot.getViewVector(1f).scale(range);
        HitResult block = bot.pick(range, 1f, false);
        double maxSqr = block.getType() == HitResult.Type.MISS ? range * range : block.getLocation().distanceToSqr(eye);
        AABB sweep = bot.getBoundingBox().expandTowards(reach).inflate(1.0);
        EntityHitResult hit = ProjectileUtil.getEntityHitResult(bot, eye, eye.add(reach), sweep, EntitySelector.CAN_BE_PICKED, maxSqr);
        if (hit != null) net.handleInteract(ServerboundInteractPacket.createAttackPacket(hit.getEntity(), sneak));
        else bot.resetAttackStrengthTicker();
        net.handleAnimate(new ServerboundSwingPacket(InteractionHand.MAIN_HAND));
    }

    /** Minecraft.startUseItem: per hand, use on the block under the crosshair, then the item itself. */
    private static void use(FakeBot bot, ServerGamePacketListenerImpl net) {
        HitResult pick = bot.pick(bot.blockInteractionRange(), 1f, false);
        BlockHitResult block = pick.getType() == HitResult.Type.BLOCK ? (BlockHitResult) pick : null;
        for (InteractionHand hand : InteractionHand.values()) {
            if (block != null) {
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
