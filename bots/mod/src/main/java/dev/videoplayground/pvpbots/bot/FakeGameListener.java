// Adapted from fabric-carpet (branch 1.21.11) src/main/java/carpet/patches/NetHandlerPlayServerFake.java
// MIT License, Copyright (c) 2020 gnembon; full notice in THIRD_PARTY_NOTICES.md
package dev.videoplayground.pvpbots.bot;

import java.util.Set;
import net.minecraft.network.Connection;
import net.minecraft.network.DisconnectionDetails;
import net.minecraft.network.protocol.Packet;
import net.minecraft.network.protocol.game.ClientboundPlayerPositionPacket;
import net.minecraft.network.protocol.game.ServerboundAcceptTeleportationPacket;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.network.CommonListenerCookie;
import net.minecraft.server.network.ServerGamePacketListenerImpl;
import net.minecraft.world.entity.PositionMoveRotation;
import net.minecraft.world.entity.Relative;

/** The game listener of a FakeBot; installed by PlayerListMixin. */
public class FakeGameListener extends ServerGamePacketListenerImpl {
    public FakeGameListener(MinecraftServer server, Connection connection, ServerPlayer player, CommonListenerCookie cookie) {
        super(server, connection, player, cookie);
    }

    /** Bots leave only through ArenaManager (FakeBot.despawn), never by kick or timeout. */
    @Override
    public void disconnect(DisconnectionDetails details) {}

    /** No client will send ServerboundPlayerLoadedPacket; without this the bot stays invulnerable. */
    @Override
    public boolean hasClientLoaded() {
        return true;
    }

    /**
     * Confirms every server teleport at once, as a client does on receiving it. While one is unconfirmed the listener
     * ignores the player's block use (awaitingPositionFromClient); placeNewPlayer starts with one.
     */
    @Override
    public void send(Packet<?> packet) {
        super.send(packet);
        if (packet instanceof ClientboundPlayerPositionPacket position) {
            handleAcceptTeleportPacket(new ServerboundAcceptTeleportationPacket(position.id()));
        }
    }

    @Override
    public void teleport(PositionMoveRotation target, Set<Relative> relatives) {
        super.teleport(target, relatives);
        if (player.level().getPlayerByUUID(player.getUUID()) != null) {
            resetPosition();
            player.level().getChunkSource().move(player);
        }
    }
}
