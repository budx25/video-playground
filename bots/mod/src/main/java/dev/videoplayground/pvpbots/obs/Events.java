package dev.videoplayground.pvpbots.obs;

import dev.videoplayground.pvpbots.bot.FakeBot;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;

/** One bot's damage and kills since its last observation. Filled from LivingEntityMixin on hurtServer. */
public final class Events {
    float damageDealt, damageTaken;
    int kills;

    /** healthBefore: the victim's health plus absorption when hurtServer started. */
    public static void onHurt(LivingEntity victim, DamageSource source, float healthBefore) {
        float lost = healthBefore - victim.getHealth() - victim.getAbsorptionAmount();
        if (lost <= 0) return;
        if (victim instanceof FakeBot bot) bot.events.damageTaken += lost;
        if (source.getEntity() instanceof FakeBot attacker && attacker != victim) {
            attacker.events.damageDealt += lost;
            if (victim instanceof Player && victim.isDeadOrDying()) attacker.events.kills++;
        }
    }

    /** Writes ev_damage_dealt, ev_damage_taken, ev_died, ev_kills and starts the next accumulation. */
    int write(LivingEntity bot, float[] out, int i) {
        out[i++] = damageDealt / 20f;
        out[i++] = damageTaken / 20f;
        out[i++] = bot.isDeadOrDying() ? 1f : 0f; // a dead bot stays dead until its arena resets
        out[i++] = kills;
        damageDealt = damageTaken = 0;
        kills = 0;
        return i;
    }
}
