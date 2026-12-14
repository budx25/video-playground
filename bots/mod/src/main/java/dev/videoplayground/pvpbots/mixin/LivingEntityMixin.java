package dev.videoplayground.pvpbots.mixin;

import com.llamalad7.mixinextras.sugar.Share;
import com.llamalad7.mixinextras.sugar.ref.LocalFloatRef;
import dev.videoplayground.pvpbots.obs.Events;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.LivingEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** Damage events for the observation: health plus absorption lost in hurtServer, including the killing blow. */
@Mixin(LivingEntity.class)
public abstract class LivingEntityMixin {
    @Inject(method = "hurtServer", at = @At("HEAD"))
    private void pvpbots$healthBefore(ServerLevel level, DamageSource source, float amount,
                                      CallbackInfoReturnable<Boolean> cir, @Share("health") LocalFloatRef health) {
        LivingEntity self = (LivingEntity) (Object) this;
        health.set(self.getHealth() + self.getAbsorptionAmount());
    }

    @Inject(method = "hurtServer", at = @At("RETURN"))
    private void pvpbots$recordDamage(ServerLevel level, DamageSource source, float amount,
                                      CallbackInfoReturnable<Boolean> cir, @Share("health") LocalFloatRef health) {
        Events.onHurt((LivingEntity) (Object) this, source, health.get());
    }
}
