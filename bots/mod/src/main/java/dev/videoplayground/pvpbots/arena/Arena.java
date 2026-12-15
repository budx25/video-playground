package dev.videoplayground.pvpbots.arena;

import dev.videoplayground.pvpbots.lockstep.Lockstep;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

/** Geometry of arena i: a 32x32 stone platform at y 99 centred on (i * 256 + 0.5, 100, 0.5), air up to y 131. */
public final class Arena {
    static final int SPACING = 256, HALF = 16, FLOOR_Y = 99, TOP_Y = 131;
    static final double SPAWN_RADIUS = 8;

    private Arena() {}

    public static Vec3 center(int index) {
        return new Vec3(index * SPACING + 0.5, FLOOR_Y + 1, 0.5);
    }

    /** Slot s of n stands on a circle around the centre at angle 2*pi*s/n. */
    static Vec3 spawnPos(int index, int slot, int n) {
        double angle = 2 * Math.PI * slot / n;
        return center(index).add(SPAWN_RADIUS * Math.cos(angle), 0, SPAWN_RADIUS * Math.sin(angle));
    }

    /** Yaw that faces the centre from spawnPos (Minecraft looks along (-sin yaw, cos yaw)). */
    static float spawnYaw(int slot, int n) {
        double angle = 2 * Math.PI * slot / n;
        return (float) Math.toDegrees(Math.atan2(Math.cos(angle), -Math.sin(angle)));
    }

    static void forceChunks(ServerLevel level, int index, boolean forced) {
        int x0 = index * SPACING - HALF, x1 = index * SPACING + HALF - 1;
        for (int cx = x0 >> 4; cx <= x1 >> 4; cx++) {
            for (int cz = -HALF >> 4; cz <= (HALF - 1) >> 4; cz++) level.setChunkForced(cx, cz, forced);
        }
    }

    /** Whether every chunk of the arena has its entities loaded and ticking; entity searches skip chunks that don't. */
    static boolean entitiesLoaded(ServerLevel level, int index) {
        int x0 = index * SPACING - HALF, x1 = index * SPACING + HALF - 1;
        for (int cx = x0 >> 4; cx <= x1 >> 4; cx++) {
            for (int cz = -HALF >> 4; cz <= (HALF - 1) >> 4; cz++) {
                if (!level.areEntitiesActuallyLoadedAndTicking(new ChunkPos(cx, cz))) return false;
            }
        }
        return true;
    }

    static void build(MinecraftServer server, int index) {
        ServerLevel level = server.overworld();
        int x0 = index * SPACING - HALF, x1 = index * SPACING + HALF - 1, z0 = -HALF, z1 = HALF - 1;
        forceChunks(level, index, true); // loads them now
        // Drops and projectiles from the last episode must not carry into the next one.
        AABB cell = new AABB(index * SPACING - SPACING / 2.0, level.getMinY(), -SPACING / 2.0,
            index * SPACING + SPACING / 2.0, level.getMaxY(), SPACING / 2.0);
        for (Entity e : level.getEntities((Entity) null, cell, entity -> !(entity instanceof Player))) e.discard();
        // Results ignored: fill "fails" when no block changed, the normal case for an untouched arena.
        Lockstep.execute(server, "fill %d %d %d %d %d %d minecraft:stone".formatted(x0, FLOOR_Y, z0, x1, FLOOR_Y, z1));
        Lockstep.execute(server, "fill %d %d %d %d %d %d minecraft:air".formatted(x0, FLOOR_Y + 1, z0, x1, TOP_Y, z1));
    }
}
