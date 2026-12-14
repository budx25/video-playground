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
        Map.entry("self_effects", 6),         // speed, slowness, strength, weakness, resistance, fire_resistance
        Map.entry("inv_items", 14 * ObsBuilder.ITEM),     // hotbar 0-8, offhand, head, chest, legs, feet
        Map.entry("others", K * ObsBuilder.OTHER),        // same arena only, nearest first, zero-padded
        Map.entry("entities", M * ObsBuilder.ENTITY),     // visible, within 32 blocks, nearest first
        Map.entry("voxels", 7 * 7 * 7),                   // BlockClasses; index ((dy+4)*7 + (dz+3))*7 + (dx+3)
        // ev_damage_dealt and ev_kills are exact, which no player is told: for the reward only, never the policy input
        // (READY's "reward_only"). With memory, per-hit damage would give away the opponent's exact health.
        Map.entry("ev_damage_dealt", 1),      // /20, since the last observation
        Map.entry("ev_damage_taken", 1),      // /20
        Map.entry("ev_died", 1),              // stays 1 until the arena resets
        Map.entry("ev_kills", 1));
    static final List<String> REWARD_ONLY = List.of("ev_damage_dealt", "ev_kills");
    public static final List<String> ENTITY_TYPES = List.of("none", "arrow", "wind_charge", "firework_rocket",
        "ender_pearl", "tnt", "tnt_minecart", "minecart", "other");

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
        JSON = "{\"fields\": {" + fields + "}, \"item_vocab\": " + names(ItemVocab.NAMES) + ", \"entity_types\": "
            + names(ENTITY_TYPES) + ", \"block_classes\": " + names(BlockClasses.NAMES) + ", \"K\": " + K + ", \"M\": " + M
            + ", \"reward_only\": " + names(REWARD_ONLY) + "}";
    }

    private ObsLayout() {}

    private static String names(List<String> names) {
        return "[\"" + String.join("\", \"", names) + "\"]";
    }
}
