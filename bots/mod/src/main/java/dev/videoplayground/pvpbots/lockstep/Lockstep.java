package dev.videoplayground.pvpbots.lockstep;

import dev.videoplayground.pvpbots.PvpBots;
import dev.videoplayground.pvpbots.arena.ArenaManager;
import dev.videoplayground.pvpbots.bot.ActionApplier;
import dev.videoplayground.pvpbots.bot.FakeBot;
import dev.videoplayground.pvpbots.bridge.Bridge;
import dev.videoplayground.pvpbots.bridge.Protocol;
import dev.videoplayground.pvpbots.obs.ObsBuilder;
import dev.videoplayground.pvpbots.obs.ObsLayout;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.List;
import java.util.concurrent.TimeUnit;
import net.minecraft.commands.CommandSource;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.dedicated.DedicatedServer;
import net.minecraft.server.permissions.LevelBasedPermissionSet;
import net.minecraft.world.phys.Vec2;
import net.minecraft.world.phys.Vec3;

/** Blocks the server thread at the start of each tick until Python sends STEP; replies with OBS at the end. */
public final class Lockstep {
    private static final boolean TRAIN = "train".equals(System.getenv("PVPBOTS_MODE"));

    private static Protocol.Config config;
    private static boolean dropping; // after a protocol error, ignore frames until the connection's DISCONNECTED
    private static boolean stepped;
    private static boolean awaitingArenas; // CONFIG done; READY waits until the arenas' entities have loaded
    private static long tickStartNanos;
    private static float msActions;

    private Lockstep() {}

    public static void beforeTick(MinecraftServer server) {
        if (!TRAIN) return;
        stepped = false;
        while (server.isRunning()) {
            if (awaitingArenas) {
                if (!ArenaManager.loaded(server)) return; // ticks with no bots until they have
                awaitingArenas = false;
                try {
                    ArenaManager.start(server);
                    Bridge.send(Protocol.READY, Protocol.encodeReady(ObsLayout.DIM, ObsLayout.JSON));
                } catch (RuntimeException e) {
                    protocolError(server, e);
                }
            }
            Protocol.Frame frame;
            try {
                frame = Bridge.QUEUE.poll(50, TimeUnit.MILLISECONDS);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                return;
            }
            if (frame == null) {
                // The vanilla console is only read later in DedicatedServer.tickServer, so pump it here for `stop`.
                if (server instanceof DedicatedServer dedicated) dedicated.handleConsoleInputs();
                continue;
            }
            long stepStartNanos = System.nanoTime();
            if (handle(server, frame)) {
                stepped = true;
                msActions = (System.nanoTime() - stepStartNanos) / 1e6f;
                tickStartNanos = System.nanoTime();
                return;
            }
        }
    }

    public static void afterTick(MinecraftServer server) {
        if (!TRAIN || !stepped) return;
        stepped = false; // tickServer can leave through several returns; answer each STEP once
        float msTick = (System.nanoTime() - tickStartNanos) / 1e6f;
        List<FakeBot> bots = ArenaManager.bots();
        long obsStartNanos = System.nanoTime();
        float[] obs = new float[bots.size() * ObsLayout.DIM];
        for (int i = 0; i < bots.size(); i++) ObsBuilder.build(bots.get(i), i, obs, i * ObsLayout.DIM);
        float msObs = (System.nanoTime() - obsStartNanos) / 1e6f;
        Bridge.send(Protocol.OBS, Protocol.encodeObs(server.getTickCount(), msActions, msTick, msObs, obs));
    }

    /** Returns true when the frame was a valid STEP. */
    private static boolean handle(MinecraftServer server, Protocol.Frame frame) {
        if (frame == Bridge.DISCONNECTED) {
            dropClientState(server);
            dropping = false;
            Bridge.disconnectHandled();
            return false;
        }
        if (dropping) return false;
        try {
            ByteBuffer payload = ByteBuffer.wrap(frame.payload()).order(ByteOrder.LITTLE_ENDIAN);
            switch (frame.type()) {
                case Protocol.CONFIG -> configure(server, Protocol.decodeConfig(payload));
                case Protocol.CMD -> runCommandAndReply(server, new String(frame.payload(), java.nio.charset.StandardCharsets.UTF_8));
                case Protocol.STEP -> {
                    return step(server, payload);
                }
                default -> throw new Protocol.ProtocolException("unexpected frame type " + frame.type());
            }
        } catch (IOException | RuntimeException e) {
            protocolError(server, e);
        }
        return false;
    }

    private static void protocolError(MinecraftServer server, Exception e) {
        PvpBots.LOGGER.warn("pvpbots protocol error, closing connection", e);
        dropping = true;
        dropClientState(server);
        Bridge.closeCurrent();
    }

    private static void dropClientState(MinecraftServer server) {
        config = null;
        awaitingArenas = false;
        ArenaManager.clear(server);
    }

    private static void configure(MinecraftServer server, Protocol.Config next) {
        if (config != null) ArenaManager.clear(server);
        config = next;
        ArenaManager.configure(server, next);
        server.tickRateManager().setTickRate(10000f);
        execute(server, "save-off");
        awaitingArenas = true;
    }

    private static boolean step(MinecraftServer server, ByteBuffer payload) throws IOException {
        if (config == null) throw new Protocol.ProtocolException("STEP before CONFIG");
        Protocol.Step step = Protocol.decodeStep(payload, config.botsPerArena());
        if (step.reset().length != config.nArenas()) throw new Protocol.ProtocolException("STEP n_arenas mismatch");
        if (payload.hasRemaining()) throw new Protocol.ProtocolException("STEP action count mismatch");
        for (int arena = 0; arena < step.reset().length; arena++) {
            if (step.reset()[arena]) ArenaManager.reset(server, arena);
        }
        List<FakeBot> bots = ArenaManager.bots();
        // The actions were chosen from the previous episode's observation; a fresh bot starts this tick without them.
        for (int i = 0; i < bots.size(); i++) {
            if (!step.reset()[ArenaManager.arenaOf(i)]) ActionApplier.apply(bots.get(i), step.actions()[i]);
        }
        return true;
    }

    private static void runCommandAndReply(MinecraftServer server, String command) {
        CommandOutcome outcome = execute(server, command);
        Bridge.send(Protocol.CMD_RESULT, Protocol.encodeCmdResult(outcome.result(), outcome.error()));
    }

    public record CommandOutcome(int result, String error) {}

    /** Runs a command as level 4. error is "" on success; result is the command's own integer result. */
    public static CommandOutcome execute(MinecraftServer server, String command) {
        StringBuilder failure = new StringBuilder();
        int[] result = {0};
        boolean[] failed = {false};
        CommandSource capture = new CommandSource() {
            @Override public void sendSystemMessage(Component message) {
                if (!failure.isEmpty()) failure.append('\n');
                failure.append(message.getString());
            }
            @Override public boolean acceptsSuccess() { return false; }
            @Override public boolean acceptsFailure() { return true; }
            @Override public boolean shouldInformAdmins() { return false; }
        };
        CommandSourceStack source = new CommandSourceStack(capture, Vec3.ZERO, Vec2.ZERO, server.overworld(),
            LevelBasedPermissionSet.OWNER, "pvpbots", Component.literal("pvpbots"), server, null)
            .withCallback((success, value) -> {
                if (success) result[0] = value; else failed[0] = true;
            });
        try {
            server.getCommands().performPrefixedCommand(source, command);
        } catch (RuntimeException e) {
            failure.append(e.toString());
        }
        if (failed[0] && failure.isEmpty()) failure.append("command failed");
        return new CommandOutcome(failure.isEmpty() ? result[0] : -1, failure.toString());
    }
}
