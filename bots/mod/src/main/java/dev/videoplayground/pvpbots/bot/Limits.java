package dev.videoplayground.pvpbots.bot;

/** Caps on what one bot action can do in one tick. */
public final class Limits {
    /** Largest yaw or pitch change per tick, in degrees. */
    public static final float MAX_TURN_DEG = 45f;

    private Limits() {}
}
