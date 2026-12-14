package dev.videoplayground.pvpbots.bridge;

import dev.videoplayground.pvpbots.bot.BotAction;
import java.io.DataInput;
import java.io.IOException;
import java.nio.BufferUnderflowException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;

/** Wire format shared with bots/train/protocol.py. Little-endian; frame = magic u32, type u8, length u32, payload. */
public final class Protocol {
    public static final int MAGIC = 0x31544F42; // bytes "BOT1"
    public static final int CONFIG = 1, READY = 2, CMD = 3, CMD_RESULT = 4, STEP = 5, OBS = 6;
    public static final int MAX_PAYLOAD = 64 << 20;
    public static final int ACTION_BYTES = 14;

    public static class ProtocolException extends IOException {
        public ProtocolException(String message) { super(message); }
    }

    public record Frame(int type, byte[] payload) {}
    public record Step(boolean[] reset, BotAction[] actions) {}
    /** teams and kits hold one entry per slot of an arena; every arena uses the same slots. */
    public record Config(int nArenas, int botsPerArena, int seed, int[] teams, String[] kits) {}

    private Protocol() {}

    public static Frame readFrame(DataInput in) throws IOException {
        byte[] header = new byte[9];
        in.readFully(header);
        ByteBuffer h = ByteBuffer.wrap(header).order(ByteOrder.LITTLE_ENDIAN);
        if (h.getInt() != MAGIC) throw new ProtocolException("bad magic");
        int type = h.get() & 0xFF;
        if (type < CONFIG || type > OBS) throw new ProtocolException("unknown frame type " + type);
        long length = h.getInt() & 0xFFFFFFFFL;
        if (length > MAX_PAYLOAD) throw new ProtocolException("payload too large: " + length);
        byte[] payload = new byte[(int) length];
        in.readFully(payload);
        return new Frame(type, payload);
    }

    /** Wraps a payload in the 9-byte frame header. */
    public static byte[] frame(int type, byte[] payload) {
        return le(9 + payload.length).putInt(MAGIC).put((byte) type).putInt(payload.length).put(payload).array();
    }

    public static Step decodeStep(ByteBuffer p, int botsPerArena) throws ProtocolException {
        try {
            int nArenas = p.getShort() & 0xFFFF;
            boolean[] reset = new boolean[nArenas];
            for (int i = 0; i < nArenas; i++) reset[i] = p.get() != 0;
            BotAction[] actions = new BotAction[nArenas * botsPerArena];
            for (int i = 0; i < actions.length; i++) {
                byte forward = p.get(), strafe = p.get();
                int flags = p.get() & 0xFF, use = p.get() & 0xFF;
                byte hotbar = p.get();
                p.get(); // pad
                actions[i] = new BotAction(forward, strafe, flags, use, hotbar, p.getFloat(), p.getFloat());
            }
            return new Step(reset, actions);
        } catch (BufferUnderflowException e) {
            throw new ProtocolException("truncated STEP payload");
        }
    }

    public static Config decodeConfig(ByteBuffer p) throws ProtocolException {
        try {
            int nArenas = p.getShort() & 0xFFFF;
            int botsPerArena = p.get() & 0xFF;
            int seed = p.getInt();
            int[] teams = new int[botsPerArena];
            String[] kits = new String[botsPerArena];
            for (int i = 0; i < botsPerArena; i++) {
                teams[i] = p.get() & 0xFF;
                byte[] kit = new byte[p.get() & 0xFF];
                p.get(kit);
                kits[i] = new String(kit, StandardCharsets.UTF_8);
            }
            if (p.hasRemaining()) throw new ProtocolException("CONFIG has trailing bytes");
            return new Config(nArenas, botsPerArena, seed, teams, kits);
        } catch (BufferUnderflowException e) {
            throw new ProtocolException("truncated CONFIG payload");
        }
    }

    public static byte[] encodeReady(int obsDim, String json) {
        return intAndString(obsDim, json);
    }

    public static byte[] encodeCmdResult(int result, String error) {
        return intAndString(result, error);
    }

    public static byte[] encodeObs(long tick, float msActions, float msTick, float msObs, float[] obsFlat) {
        ByteBuffer b = le(20 + 4 * obsFlat.length);
        b.putLong(tick).putFloat(msActions).putFloat(msTick).putFloat(msObs);
        b.asFloatBuffer().put(obsFlat);
        return b.array();
    }

    private static byte[] intAndString(int value, String s) {
        byte[] utf8 = s.getBytes(StandardCharsets.UTF_8);
        return le(8 + utf8.length).putInt(value).putInt(utf8.length).put(utf8).array();
    }

    private static ByteBuffer le(int size) {
        return ByteBuffer.allocate(size).order(ByteOrder.LITTLE_ENDIAN);
    }
}
