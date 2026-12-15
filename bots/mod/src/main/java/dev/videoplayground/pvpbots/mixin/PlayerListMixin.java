// Adapted from fabric-carpet (branch 1.21.11) src/main/java/carpet/mixins/PlayerList_fakePlayersMixin.java
// MIT License, Copyright (c) 2020 gnembon; full notice in THIRD_PARTY_NOTICES.md
package dev.videoplayground.pvpbots.mixin;

import com.llamalad7.mixinextras.injector.v2.WrapWithCondition;
import dev.videoplayground.pvpbots.bot.FakeBot;
import dev.videoplayground.pvpbots.bot.FakeGameListener;
import net.minecraft.network.Connection;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.network.CommonListenerCookie;
import net.minecraft.server.network.ServerGamePacketListenerImpl;
import net.minecraft.server.players.PlayerList;
import org.slf4j.Logger;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(PlayerList.class)
public abstract class PlayerListMixin {
    @Redirect(method = "placeNewPlayer", at = @At(value = "NEW", target = "(Lnet/minecraft/server/MinecraftServer;Lnet/minecraft/network/Connection;Lnet/minecraft/server/level/ServerPlayer;Lnet/minecraft/server/network/CommonListenerCookie;)Lnet/minecraft/server/network/ServerGamePacketListenerImpl;"))
    private ServerGamePacketListenerImpl pvpbots$fakeListener(MinecraftServer server, Connection connection,
                                                             ServerPlayer player, CommonListenerCookie cookie) {
        return player instanceof FakeBot
            ? new FakeGameListener(server, connection, player, cookie)
            : new ServerGamePacketListenerImpl(server, connection, player, cookie);
    }

    // Not from Carpet, whose fake players persist: a bot gets a fresh kit at every spawn, so its data, stats and
    // advancements are never saved, and its joins stay out of chat and the log (one per bot per arena reset).
    @Inject(method = "save", at = @At("HEAD"), cancellable = true)
    private void pvpbots$noBotSave(ServerPlayer player, CallbackInfo ci) {
        if (player instanceof FakeBot) ci.cancel();
    }

    @WrapWithCondition(method = "placeNewPlayer",
        at = @At(value = "INVOKE", target = "Lorg/slf4j/Logger;info(Ljava/lang/String;[Ljava/lang/Object;)V"))
    private boolean pvpbots$noBotLoginLog(Logger logger, String message, Object[] args,
                                          Connection connection, ServerPlayer player, CommonListenerCookie cookie) {
        return !(player instanceof FakeBot);
    }

    @WrapWithCondition(method = "placeNewPlayer",
        at = @At(value = "INVOKE", target = "Lnet/minecraft/server/players/PlayerList;broadcastSystemMessage(Lnet/minecraft/network/chat/Component;Z)V"))
    private boolean pvpbots$noBotJoinMessage(PlayerList list, Component message, boolean overlay,
                                             Connection connection, ServerPlayer player, CommonListenerCookie cookie) {
        return !(player instanceof FakeBot);
    }
}
