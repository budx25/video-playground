package dev.videoplayground.pvpbots.obs;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.world.item.ItemStack;

/** Item ids for the observation: 0 is empty, the last is any item no kit uses. Every army and leader kit item (spec section 6). */
public final class ItemVocab {
    public static final List<String> NAMES = List.of("empty",
        "diamond_sword", "diamond_axe", "diamond_helmet", "diamond_chestplate", "diamond_leggings", "diamond_boots",
        "netherite_sword", "netherite_axe", "netherite_helmet", "netherite_chestplate", "netherite_leggings", "netherite_boots",
        "shield", "cooked_beef", "golden_apple", "mace", "wind_charge", "elytra", "firework_rocket", "crossbow", "arrow",
        "rail", "tnt_minecart",
        "other");
    private static final Map<String, Integer> INDEX = new HashMap<>();
    static {
        for (int i = 1; i < NAMES.size() - 1; i++) INDEX.put(NAMES.get(i), i);
    }

    private ItemVocab() {}

    public static int id(ItemStack stack) {
        if (stack.isEmpty()) return 0;
        Identifier key = BuiltInRegistries.ITEM.getKey(stack.getItem());
        Integer id = "minecraft".equals(key.getNamespace()) ? INDEX.get(key.getPath()) : null;
        return id != null ? id : NAMES.size() - 1;
    }
}
