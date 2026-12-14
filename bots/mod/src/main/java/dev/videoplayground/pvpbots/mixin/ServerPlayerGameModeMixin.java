package dev.videoplayground.pvpbots.mixin;

import dev.videoplayground.pvpbots.bot.ActionApplier;
import net.minecraft.server.level.ServerPlayerGameMode;
import net.minecraft.world.InteractionResult;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** The use handlers return void; ActionApplier needs the result to decide, as the client does, whether to try the next hand. */
@Mixin(ServerPlayerGameMode.class)
public abstract class ServerPlayerGameModeMixin {
    @Inject(method = {"useItem", "useItemOn"}, at = @At("RETURN"))
    private void pvpbots$recordUseResult(CallbackInfoReturnable<InteractionResult> cir) {
        ActionApplier.lastUseResult = cir.getReturnValue();
    }
}
