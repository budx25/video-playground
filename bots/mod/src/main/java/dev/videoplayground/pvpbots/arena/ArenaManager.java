package dev.videoplayground.pvpbots.arena;

import dev.videoplayground.pvpbots.bot.FakeBot;
import dev.videoplayground.pvpbots.bridge.Protocol;
import dev.videoplayground.pvpbots.lockstep.Lockstep;
import java.util.Arrays;
import java.util.List;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.level.gamerules.GameRules;
import net.minecraft.world.phys.Vec3;

/** Owns the arenas and their bots. Bot i lives in arena i / botsPerArena, slot i % botsPerArena. */
public final class ArenaManager {
    private static Protocol.Config config;
    private static FakeBot[] bots = new FakeBot[0]; // fixed per index; null while a slot is empty

    private ArenaManager() {}

    public static void configure(MinecraftServer server, Protocol.Config next) {
        for (String kit : next.kits()) Kits.commands(kit); // reject unknown kits before touching the world
        GameRules rules = server.overworld().getGameRules();
        rules.set(GameRules.SPAWN_MOBS, false, server);
        rules.set(GameRules.ADVANCE_TIME, false, server);
        rules.set(GameRules.ADVANCE_WEATHER, false, server);
        run(server, "time set day");
        run(server, "weather clear");
        config = next;
        bots = new FakeBot[next.nArenas() * next.botsPerArena()];
        for (int arena = 0; arena < next.nArenas(); arena++) Arena.forceChunks(server.overworld(), arena, true);
    }

    /**
     * Whether the configured arenas' entities have loaded. They load off-thread after their chunks; until then entity
     * searches (crosshair picks, observations, the arena cleanup) find nothing there.
     */
    public static boolean loaded(MinecraftServer server) {
        for (int arena = 0; arena < config.nArenas(); arena++) {
            if (!Arena.entitiesLoaded(server.overworld(), arena)) return false;
        }
        return true;
    }

    /** Builds every arena and spawns its bots; call once loaded() is true. */
    public static void start(MinecraftServer server) {
        for (int arena = 0; arena < config.nArenas(); arena++) reset(server, arena);
    }

    /** Despawns the arena's bots, rebuilds the platform, spawns fresh bots and applies their kits. */
    public static void reset(MinecraftServer server, int arena) {
        int n = config.botsPerArena();
        for (int slot = 0; slot < n; slot++) despawn(arena * n + slot);
        Arena.build(server, arena);
        for (int slot = 0; slot < n; slot++) {
            int i = arena * n + slot;
            String name = "b" + arena + "_" + slot;
            bots[i] = FakeBot.spawn(server, server.overworld(), name,
                Arena.spawnPos(arena, slot, n), Arena.spawnYaw(slot, n), n);
            for (String command : Kits.commands(config.kits()[slot])) run(server, command.replace("@bot", name));
        }
    }

    /** Despawns all bots and releases the arenas' forced chunks. */
    public static void clear(MinecraftServer server) {
        for (int i = 0; i < bots.length; i++) despawn(i);
        if (config != null) {
            for (int arena = 0; arena < config.nArenas(); arena++) Arena.forceChunks(server.overworld(), arena, false);
        }
        bots = new FakeBot[0];
        config = null;
    }

    /** Bots in bot-index order; an entry is null while its slot is empty. */
    public static List<FakeBot> bots() {
        return Arrays.asList(bots);
    }

    public static int arenaOf(int bot) {
        return bot / config.botsPerArena();
    }

    public static int botsPerArena() {
        return config.botsPerArena();
    }

    public static int teamOf(int bot) {
        return config.teams()[bot % config.botsPerArena()];
    }

    public static Vec3 center(int arena) {
        return Arena.center(arena);
    }

    private static void despawn(int i) {
        if (bots[i] == null) return;
        bots[i].despawn();
        bots[i] = null;
    }

    static void run(MinecraftServer server, String command) {
        Lockstep.CommandOutcome outcome = Lockstep.execute(server, command);
        if (!outcome.error().isEmpty()) throw new IllegalStateException(command + ": " + outcome.error());
    }
}
