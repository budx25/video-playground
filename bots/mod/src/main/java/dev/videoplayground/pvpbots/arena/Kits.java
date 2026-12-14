package dev.videoplayground.pvpbots.arena;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** Kit files in resources/pvpbots/kits: one command per line, "@bot" stands for the bot's name. */
public final class Kits {
    private static final Map<String, List<String>> CACHE = new HashMap<>();

    private Kits() {}

    /** Throws IllegalArgumentException naming the kit when it does not exist. */
    public static List<String> commands(String kit) {
        return CACHE.computeIfAbsent(kit, Kits::load);
    }

    private static List<String> load(String kit) {
        InputStream in = kit.matches("[a-z0-9_]+") ? Kits.class.getResourceAsStream("/pvpbots/kits/" + kit + ".txt") : null;
        if (in == null) throw new IllegalArgumentException("unknown kit: " + kit);
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8))) {
            return reader.lines().filter(line -> !line.isBlank()).toList();
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }
}
