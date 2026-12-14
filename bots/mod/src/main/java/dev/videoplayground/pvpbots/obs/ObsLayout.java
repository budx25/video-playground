package dev.videoplayground.pvpbots.obs;

import java.util.List;
import java.util.Map;

/** Field table of one bot's observation vector, sent to Python in the READY JSON. ObsBuilder writes in this order. */
public final class ObsLayout {
    public static final int K = 8, M = 8;

    static final List<Map.Entry<String, Integer>> FIELDS = List.of(
        Map.entry("self_pos", 3),             // blocks from arena centre
        Map.entry("self_vel", 3),             // blocks/tick
        Map.entry("self_yaw_sincos", 2),
        Map.entry("self_pitch", 1),           // degrees/90
        Map.entry("self_on_ground", 1),
        Map.entry("self_fall_distance", 1),   // blocks/32
        Map.entry("self_fall_flying", 1),
        Map.entry("self_riding", 1),
        Map.entry("self_health", 1),          // /20
        Map.entry("self_absorption", 1),      // /20
        Map.entry("self_armor", 1),           // /20
        Map.entry("self_food", 1),            // /20
        Map.entry("self_saturation", 1),      // /20
        Map.entry("self_attack_strength", 1), // getAttackStrengthScale(0)
        Map.entry("self_selected_slot", 9),   // one-hot
        Map.entry("self_cooldowns", 3),       // wind_charge, ender_pearl, shield; 0..1
        Map.entry("self_using_item", 1),
        Map.entry("self_effects", 6));        // speed, slowness, strength, weakness, resistance, fire_resistance

    public static final int DIM;
    public static final String JSON;

    static {
        StringBuilder fields = new StringBuilder();
        int offset = 0;
        for (Map.Entry<String, Integer> field : FIELDS) {
            if (offset > 0) fields.append(", ");
            fields.append('"').append(field.getKey()).append("\": [").append(offset).append(", ").append(field.getValue()).append(']');
            offset += field.getValue();
        }
        DIM = offset;
        JSON = "{\"fields\": {" + fields + "}, \"item_vocab\": [], \"entity_types\": [], \"block_classes\": [], \"K\": "
            + K + ", \"M\": " + M + "}";
    }

    private ObsLayout() {}
}
