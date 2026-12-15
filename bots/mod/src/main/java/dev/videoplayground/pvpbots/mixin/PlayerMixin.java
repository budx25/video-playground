// Adapted from fabric-carpet (branch 1.21.11) src/main/java/carpet/mixins/Player_fakePlayersMixin.java
// MIT License, Copyright (c) 2020 gnembon; full notice in THIRD_PARTY_NOTICES.md
package dev.videoplayground.pvpbots.mixin;

import dev.videoplayground.pvpbots.bot.FakeBot;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.phys.Vec3;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/**
 * causeExtraKnockback sends a hit ServerPlayer its knockback as a motion packet and puts its server velocity back,
 * since a client moves itself. A FakeBot has no client, so it keeps the knockback on the server.
 */
@Mixin(Player.class)
public abstract class PlayerMixin {
    @Redirect(method = "causeExtraKnockback",
        at = @At(value = "FIELD", target = "Lnet/minecraft/world/entity/Entity;hurtMarked:Z", ordinal = 0))
    private boolean pvpbots$keepBotKnockback(Entity target) {
        return target.hurtMarked && !(target instanceof FakeBot);
    }

    /** A FakeBot moves as its client does: ActionApplier.attack applies the attacker's 0.6 slowdown by the client's rules. */
    @Redirect(method = "causeExtraKnockback",
        at = @At(value = "INVOKE", target = "Lnet/minecraft/world/entity/player/Player;setDeltaMovement(Lnet/minecraft/world/phys/Vec3;)V"))
    private void pvpbots$clientSideSlowdown(Player self, Vec3 movement) {
        if (!(self instanceof FakeBot)) self.setDeltaMovement(movement);
    }
}
