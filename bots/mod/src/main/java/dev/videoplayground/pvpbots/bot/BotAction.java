package dev.videoplayground.pvpbots.bot;

/** One bot's decoded action for one tick. {@code flags} bits: 0 jump, 1 sneak, 2 sprint, 3 attack, 4 start_elytra, 5 swap_offhand. */
public record BotAction(byte forward, byte strafe, int flags, int use, byte hotbar, float dyaw, float dpitch) {
    public static final BotAction NONE = new BotAction((byte) 0, (byte) 0, 0, 0, (byte) -1, 0f, 0f);

    public boolean jump() { return (flags & 1) != 0; }
    public boolean sneak() { return (flags & 2) != 0; }
    public boolean sprint() { return (flags & 4) != 0; }
    public boolean attack() { return (flags & 8) != 0; }
    public boolean startElytra() { return (flags & 16) != 0; }
    public boolean swapOffhand() { return (flags & 32) != 0; }
}
