package dev.videoplayground.pvpbots.mixin;

import dev.videoplayground.pvpbots.bot.FakeBot;
import net.minecraft.server.level.ServerPlayer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/**
 * Jump exhaustion follows the server's sprint flag, as it does for a real player (handleMovePlayer calls jumpFromGround).
 * A FakeBot jumps inside doTick, while its sprint flag shows the client's (FakeBot.tick).
 */
@Mixin(ServerPlayer.class)
public abstract class ServerPlayerMixin {
    @Redirect(method = "jumpFromGround", at = @At(value = "INVOKE", target = "Lnet/minecraft/server/level/ServerPlayer;isSprinting()Z"))
    private boolean pvpbots$serverSprintExhaustion(ServerPlayer self) {
        return self instanceof FakeBot bot ? bot.serverSprinting : self.isSprinting();
    }
}
