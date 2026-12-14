// Adapted from fabric-carpet (branch 1.21.11) src/main/java/carpet/patches/FakeClientConnection.java
// MIT License, Copyright (c) 2020 gnembon; full notice in THIRD_PARTY_NOTICES.md
package dev.videoplayground.pvpbots.bot;

import dev.videoplayground.pvpbots.mixin.ConnectionAccessor;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.embedded.EmbeddedChannel;
import net.minecraft.network.Connection;
import net.minecraft.network.PacketListener;
import net.minecraft.network.ProtocolInfo;
import net.minecraft.network.protocol.Packet;
import net.minecraft.network.protocol.PacketFlow;

/** A connection with no socket: outgoing packets are dropped. */
public class FakeConnection extends Connection {
    public FakeConnection() {
        super(PacketFlow.SERVERBOUND);
        // Vanilla flushes through the channel; an open one also makes isConnected() true (ender pearls check it).
        ((ConnectionAccessor) this).pvpbots$setChannel(new EmbeddedChannel());
    }

    @Override
    public void setReadOnly() {}

    @Override
    public void send(Packet<?> packet, ChannelFutureListener listener, boolean flush) {}

    @Override
    public void handleDisconnection() {}

    @Override
    public void setListenerForServerboundHandshake(PacketListener listener) {}

    @Override
    public <T extends PacketListener> void setupInboundProtocol(ProtocolInfo<T> protocolInfo, T listener) {}
}
