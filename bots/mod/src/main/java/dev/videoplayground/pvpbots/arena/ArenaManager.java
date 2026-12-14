package dev.videoplayground.pvpbots.arena;

import dev.videoplayground.pvpbots.bridge.Protocol;
import java.util.List;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;

/** Stub until Task 4 builds arenas and fake players. */
public final class ArenaManager {
    private ArenaManager() {}

    public static void configure(MinecraftServer server, Protocol.Config config) {}

    public static void reset(MinecraftServer server, int arena) {}

    public static void clear() {}

    public static List<ServerPlayer> bots() {
        return List.of();
    }
}
