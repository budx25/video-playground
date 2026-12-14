// Adapted from fabric-carpet (branch 1.21.11) src/main/java/carpet/mixins/Connection_packetCounterMixin.java (setChannel)
// MIT License, Copyright (c) 2020 gnembon; full notice in THIRD_PARTY_NOTICES.md
package dev.videoplayground.pvpbots.mixin;

import io.netty.channel.Channel;
import net.minecraft.network.Connection;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

@Mixin(Connection.class)
public interface ConnectionAccessor {
    @Accessor("channel")
    void pvpbots$setChannel(Channel channel);
}
