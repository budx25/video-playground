// Adapted from fabric-carpet (branch 1.21.11) src/main/java/carpet/mixins/PlayerList_fakePlayersMixin.java
// MIT License, Copyright (c) 2020 gnembon; full notice in THIRD_PARTY_NOTICES.md
package dev.videoplayground.pvpbots.mixin;

import dev.videoplayground.pvpbots.bot.FakeBot;
import dev.videoplayground.pvpbots.bot.FakeGameListener;
import net.minecraft.network.Connection;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.network.CommonListenerCookie;
import net.minecraft.server.network.ServerGamePacketListenerImpl;
import net.minecraft.server.players.PlayerList;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

@Mixin(PlayerList.class)
public abstract class PlayerListMixin {
    @Redirect(method = "placeNewPlayer", at = @At(value = "NEW", target = "(Lnet/minecraft/server/MinecraftServer;Lnet/minecraft/network/Connection;Lnet/minecraft/server/level/ServerPlayer;Lnet/minecraft/server/network/CommonListenerCookie;)Lnet/minecraft/server/network/ServerGamePacketListenerImpl;"))
    private ServerGamePacketListenerImpl pvpbots$fakeListener(MinecraftServer server, Connection connection,
                                                             ServerPlayer player, CommonListenerCookie cookie) {
        return player instanceof FakeBot
            ? new FakeGameListener(server, connection, player, cookie)
            : new ServerGamePacketListenerImpl(server, connection, player, cookie);
    }
}
