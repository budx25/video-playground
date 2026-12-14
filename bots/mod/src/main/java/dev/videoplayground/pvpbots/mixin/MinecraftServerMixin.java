package dev.videoplayground.pvpbots.mixin;

import dev.videoplayground.pvpbots.lockstep.Lockstep;
import java.util.function.BooleanSupplier;
import net.minecraft.server.MinecraftServer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(MinecraftServer.class)
public abstract class MinecraftServerMixin {
    @Inject(method = "tickServer", at = @At("HEAD"))
    private void pvpbots$beforeTick(BooleanSupplier hasTimeLeft, CallbackInfo ci) {
        Lockstep.beforeTick((MinecraftServer) (Object) this);
    }

    @Inject(method = "tickServer", at = @At("RETURN"))
    private void pvpbots$afterTick(BooleanSupplier hasTimeLeft, CallbackInfo ci) {
        Lockstep.afterTick((MinecraftServer) (Object) this);
    }
}
