package dev.videoplayground.pvpbots.obs;

import java.util.Arrays;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.phys.Vec3;

/**
 * One bot's memory of the other players in its arena, keyed by their arena slot: where each was last seen, its
 * velocity and look then, and the tick. A new bot (arena reset, CONFIG) starts with an empty memory.
 */
public final class Memory {
    public static final int FORGET_TICKS = 200;
    static final int LOOK = 9; // vel 3, armor/20, main-hand id, offhand id, sneaking, blocking, fall_flying

    final double[] pos;
    final float[] look;
    final long[] seenTick;

    public Memory(int slots) {
        pos = new double[slots * 3];
        look = new float[slots * LOOK];
        seenTick = new long[slots];
        Arrays.fill(seenTick, -1);
    }

    void see(int slot, long tick, LivingEntity target) {
        seenTick[slot] = tick;
        pos[slot * 3] = target.getX();
        pos[slot * 3 + 1] = target.getY();
        pos[slot * 3 + 2] = target.getZ();
        Vec3 vel = target.getDeltaMovement();
        int i = slot * LOOK;
        look[i++] = (float) vel.x;
        look[i++] = (float) vel.y;
        look[i++] = (float) vel.z;
        look[i++] = target.getArmorValue() / 20f;
        look[i++] = ItemVocab.id(target.getMainHandItem());
        look[i++] = ItemVocab.id(target.getOffhandItem());
        look[i++] = target.isCrouching() ? 1f : 0f;
        look[i++] = target.isBlocking() ? 1f : 0f;
        look[i] = target.isFallFlying() ? 1f : 0f;
    }

    /** Whether the slot is remembered at this tick; forgets it once it's older than FORGET_TICKS. */
    boolean recall(int slot, long tick) {
        if (seenTick[slot] >= 0 && tick - seenTick[slot] > FORGET_TICKS) seenTick[slot] = -1;
        return seenTick[slot] >= 0;
    }
}
