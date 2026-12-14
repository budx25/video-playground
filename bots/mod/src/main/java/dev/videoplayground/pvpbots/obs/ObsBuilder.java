package dev.videoplayground.pvpbots.obs;

import dev.videoplayground.pvpbots.arena.ArenaManager;
import dev.videoplayground.pvpbots.bot.FakeBot;
import java.util.Arrays;
import java.util.List;
import net.minecraft.core.Holder;
import net.minecraft.world.effect.MobEffect;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.item.ItemCooldowns;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.phys.Vec3;

/** Writes one bot's observation in ObsLayout order. */
public final class ObsBuilder {
    private static final List<ItemStack> COOLDOWN_ITEMS = List.of(
        new ItemStack(Items.WIND_CHARGE), new ItemStack(Items.ENDER_PEARL), new ItemStack(Items.SHIELD));
    private static final List<Holder<MobEffect>> EFFECTS = List.of(MobEffects.SPEED, MobEffects.SLOWNESS,
        MobEffects.STRENGTH, MobEffects.WEAKNESS, MobEffects.RESISTANCE, MobEffects.FIRE_RESISTANCE);

    private ObsBuilder() {}

    /** A null bot (slot empty mid-reset) writes zeros. */
    public static void build(FakeBot bot, int botIndex, float[] out, int offset) {
        if (bot == null) {
            Arrays.fill(out, offset, offset + ObsLayout.DIM, 0f);
            return;
        }
        int i = offset;
        Vec3 center = ArenaManager.center(ArenaManager.arenaOf(botIndex));
        out[i++] = (float) (bot.getX() - center.x);
        out[i++] = (float) (bot.getY() - center.y);
        out[i++] = (float) (bot.getZ() - center.z);
        Vec3 vel = bot.getDeltaMovement();
        out[i++] = (float) vel.x;
        out[i++] = (float) vel.y;
        out[i++] = (float) vel.z;
        double yaw = Math.toRadians(bot.getYRot());
        out[i++] = (float) Math.sin(yaw);
        out[i++] = (float) Math.cos(yaw);
        out[i++] = bot.getXRot() / 90f;
        out[i++] = flag(bot.onGround());
        out[i++] = (float) (bot.fallDistance / 32);
        out[i++] = flag(bot.isFallFlying());
        out[i++] = flag(bot.isPassenger());
        out[i++] = bot.getHealth() / 20f;
        out[i++] = bot.getAbsorptionAmount() / 20f;
        out[i++] = bot.getArmorValue() / 20f;
        out[i++] = bot.getFoodData().getFoodLevel() / 20f;
        out[i++] = bot.getFoodData().getSaturationLevel() / 20f;
        out[i++] = bot.getAttackStrengthScale(0);
        int selected = bot.getInventory().getSelectedSlot();
        for (int slot = 0; slot < 9; slot++) out[i++] = flag(slot == selected);
        ItemCooldowns cooldowns = bot.getCooldowns();
        for (ItemStack item : COOLDOWN_ITEMS) out[i++] = cooldowns.getCooldownPercent(item, 0);
        out[i++] = flag(bot.isUsingItem());
        for (Holder<MobEffect> effect : EFFECTS) out[i++] = flag(bot.hasEffect(effect));
        if (i - offset != ObsLayout.DIM) throw new IllegalStateException("ObsBuilder wrote " + (i - offset) + " of " + ObsLayout.DIM);
    }

    private static float flag(boolean value) {
        return value ? 1f : 0f;
    }
}
