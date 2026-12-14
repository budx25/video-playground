package dev.videoplayground.pvpbots.bridge;

import static org.junit.jupiter.api.Assertions.*;

import dev.videoplayground.pvpbots.bot.BotAction;
import java.io.ByteArrayInputStream;
import java.io.DataInputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.HexFormat;
import org.junit.jupiter.api.Test;

class ProtocolTest {
    private static Protocol.Frame read(byte[] bytes) throws Exception {
        return Protocol.readFrame(new DataInputStream(new ByteArrayInputStream(bytes)));
    }

    private static ByteBuffer le(byte[] b) {
        return ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN);
    }

    @Test void decodesGoldenStep() throws Exception {
        byte[] golden = HexFormat.of().parseHex("424f54310511000000010001" + "01ff0901030000002041" + "0000a0c0");
        Protocol.Frame f = read(golden);
        assertEquals(Protocol.STEP, f.type());
        Protocol.Step s = Protocol.decodeStep(le(f.payload()), 1);
        assertTrue(s.reset()[0]);
        BotAction a = s.actions()[0];
        assertEquals(1, a.forward()); assertEquals(-1, a.strafe());
        assertTrue(a.jump()); assertTrue(a.attack()); assertFalse(a.sneak());
        assertEquals(1, a.use()); assertEquals(3, a.hotbar());
        assertEquals(10.0f, a.dyaw()); assertEquals(-5.0f, a.dpitch());
    }

    @Test void framesGoldenStep() {
        byte[] payload = HexFormat.of().parseHex("0100" + "01" + "01ff0901030000002041" + "0000a0c0");
        byte[] golden = HexFormat.of().parseHex("424f54310511000000010001" + "01ff0901030000002041" + "0000a0c0");
        assertArrayEquals(golden, Protocol.frame(Protocol.STEP, payload));
    }

    @Test void rejectsBadMagic() {
        byte[] bad = HexFormat.of().parseHex("00000000" + "03" + "00000000");
        assertThrows(Protocol.ProtocolException.class, () -> read(bad));
    }

    @Test void rejectsOversizedPayload() {
        ByteBuffer b = ByteBuffer.allocate(9).order(ByteOrder.LITTLE_ENDIAN);
        b.putInt(Protocol.MAGIC).put((byte) Protocol.CMD).putInt(Protocol.MAX_PAYLOAD + 1);
        assertThrows(Protocol.ProtocolException.class, () -> read(b.array()));
    }

    @Test void rejectsUnknownType() {
        byte[] bad = HexFormat.of().parseHex("424f5431" + "63" + "00000000");
        assertThrows(Protocol.ProtocolException.class, () -> read(bad));
    }

    @Test void decodesConfig() throws Exception {
        byte[] payload = HexFormat.of().parseHex("0200" + "02" + "07000000" + "00" + "01" + "61" + "01" + "02" + "6262");
        Protocol.Config c = Protocol.decodeConfig(le(payload));
        assertEquals(2, c.nArenas()); assertEquals(2, c.botsPerArena()); assertEquals(7, c.seed());
        assertArrayEquals(new int[] {0, 1}, c.teams());
        assertArrayEquals(new String[] {"a", "bb"}, c.kits());
    }

    @Test void rejectsTrailingConfigBytes() {
        // bots_per_arena 1 but two slot records: the second one is trailing garbage
        byte[] payload = HexFormat.of().parseHex("0200" + "01" + "07000000" + "00" + "01" + "61" + "01" + "02" + "6262");
        assertThrows(Protocol.ProtocolException.class, () -> Protocol.decodeConfig(le(payload)));
    }

    @Test void encodesFramesWithoutHeader() {
        ByteBuffer ready = le(Protocol.encodeReady(5, "{}"));
        assertEquals(5, ready.getInt()); assertEquals(2, ready.getInt());
        ByteBuffer res = le(Protocol.encodeCmdResult(-1, "bad"));
        assertEquals(-1, res.getInt()); assertEquals(3, res.getInt());
        ByteBuffer obs = le(Protocol.encodeObs(77L, 1.5f, 2.5f, 3.5f, new float[] {4f, 5f}));
        assertEquals(77L, obs.getLong());
        assertEquals(1.5f, obs.getFloat()); assertEquals(2.5f, obs.getFloat()); assertEquals(3.5f, obs.getFloat());
        assertEquals(4f, obs.getFloat()); assertEquals(5f, obs.getFloat());
    }
}
