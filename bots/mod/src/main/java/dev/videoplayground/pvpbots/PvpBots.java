package dev.videoplayground.pvpbots;

import dev.videoplayground.pvpbots.bridge.Bridge;
import java.io.IOException;
import java.io.UncheckedIOException;
import net.fabricmc.api.DedicatedServerModInitializer;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class PvpBots implements DedicatedServerModInitializer {
	public static final Logger LOGGER = LoggerFactory.getLogger("pvpbots");

	@Override
	public void onInitializeServer() {
		String mode = System.getenv("PVPBOTS_MODE");
		LOGGER.info("pvpbots loaded (mode={})", mode == null || mode.isEmpty() ? "off" : mode);
		if (!"train".equals(mode)) return;
		String port = System.getenv("PVPBOTS_PORT");
		try {
			Bridge.start(port == null || port.isEmpty() ? 25599 : Integer.parseInt(port));
		} catch (IOException e) {
			throw new UncheckedIOException("pvpbots bridge failed to start", e);
		}
	}
}
