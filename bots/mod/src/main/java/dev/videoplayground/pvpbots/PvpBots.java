package dev.videoplayground.pvpbots;

import net.fabricmc.api.DedicatedServerModInitializer;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class PvpBots implements DedicatedServerModInitializer {
	public static final Logger LOGGER = LoggerFactory.getLogger("pvpbots");

	@Override
	public void onInitializeServer() {
		String mode = System.getenv("PVPBOTS_MODE");
		LOGGER.info("pvpbots loaded (mode={})", mode == null || mode.isEmpty() ? "off" : mode);
	}
}
