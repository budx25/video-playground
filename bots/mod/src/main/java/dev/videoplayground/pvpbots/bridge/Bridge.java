package dev.videoplayground.pvpbots.bridge;

import dev.videoplayground.pvpbots.PvpBots;
import java.io.BufferedInputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.Semaphore;

/** One accept-and-read thread on 127.0.0.1. Frames go to {@link #QUEUE}; sends happen on the server thread. */
public final class Bridge {
    /** Marker the reader enqueues after its connection ends (EOF, IO error or protocol error). */
    public static final Protocol.Frame DISCONNECTED = new Protocol.Frame(0, new byte[0]);
    public static final BlockingQueue<Protocol.Frame> QUEUE = new LinkedBlockingQueue<>();

    private static final Semaphore DISCONNECT_HANDLED = new Semaphore(0);
    private static volatile Socket current;

    private Bridge() {}

    public static void start(int port) throws IOException {
        ServerSocket listener = new ServerSocket(port, 4, InetAddress.getLoopbackAddress());
        Thread t = new Thread(() -> acceptLoop(listener), "pvpbots-bridge");
        t.setDaemon(true);
        t.start();
        PvpBots.LOGGER.info("pvpbots bridge listening on 127.0.0.1:{}", port);
    }

    private static void acceptLoop(ServerSocket listener) {
        while (true) {
            try (Socket s = listener.accept()) {
                s.setTcpNoDelay(true);
                current = s;
                PvpBots.LOGGER.info("pvpbots client connected");
                DataInputStream in = new DataInputStream(new BufferedInputStream(s.getInputStream()));
                while (true) QUEUE.add(Protocol.readFrame(in));
            } catch (IOException e) {
                PvpBots.LOGGER.info("pvpbots client dropped: {}", e.toString());
            } finally {
                current = null;
                QUEUE.add(DISCONNECTED);
                // Do not accept the next client until the server thread has dropped the old one's state,
                // so late replies can never reach the new connection.
                DISCONNECT_HANDLED.acquireUninterruptibly();
            }
        }
    }

    /** Called by the server thread after it has processed {@link #DISCONNECTED}. */
    public static void disconnectHandled() {
        DISCONNECT_HANDLED.release();
    }

    /** Server thread only. A failed write closes the socket; the reader then reports the disconnect. */
    public static void send(int type, byte[] payload) {
        Socket s = current;
        if (s == null) return;
        try {
            OutputStream out = s.getOutputStream();
            out.write(Protocol.frame(type, payload));
            out.flush();
        } catch (IOException e) {
            closeCurrent();
        }
    }

    public static void closeCurrent() {
        Socket s = current;
        if (s == null) return;
        try {
            s.close();
        } catch (IOException ignored) {
            // already closing
        }
    }
}
