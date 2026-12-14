package dev.videoplayground.pvpbots.obs;

import dev.videoplayground.pvpbots.arena.ArenaManager;
import dev.videoplayground.pvpbots.bot.FakeBot;
import it.unimi.dsi.fastutil.objects.Object2IntMap;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.function.Predicate;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Holder;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.effect.MobEffect;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemCooldowns;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.enchantment.Enchantment;
import net.minecraft.world.item.enchantment.Enchantments;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.entity.EntityTypeTest;
import net.minecraft.world.phys.Vec3;

/** Writes one bot's observation in ObsLayout order. Runs on the server thread only (shared scratch buffers). */
public final class ObsBuilder {
    static final int ITEM = 10, OTHER = 18, ENTITY = 8; // values per inventory slot, other player, entity
    private static final List<ResourceKey<Enchantment>> ENCHANTMENTS = List.of(Enchantments.SHARPNESS,
        Enchantments.PROTECTION, Enchantments.BREACH, Enchantments.DENSITY, Enchantments.WIND_BURST,
        Enchantments.FLAME, Enchantments.PIERCING, Enchantments.QUICK_CHARGE);
    private static final EquipmentSlot[] ARMOR = {EquipmentSlot.HEAD, EquipmentSlot.CHEST, EquipmentSlot.LEGS, EquipmentSlot.FEET};
    private static final double ENTITY_RANGE = 32;
    private static final EntityTypeTest<Entity, Entity> ANY_ENTITY = EntityTypeTest.forClass(Entity.class);
    private static final Predicate<Entity> NOT_PLAYER = e -> !(e instanceof Player);
    private static final List<Entity> nearby = new ArrayList<>();
    private static Vec3 sortOrigin = Vec3.ZERO;
    private static final Comparator<Entity> NEAREST = Comparator.comparingDouble(e -> e.distanceToSqr(sortOrigin));
    private static final int MAX_SLOTS = 256; // CONFIG allows at most 255 bots per arena
    private static final int[] order = new int[MAX_SLOTS];
    private static final double[] distance = new double[MAX_SLOTS];
    private static final boolean[] visible = new boolean[MAX_SLOTS];
    private static final BlockPos.MutableBlockPos cell = new BlockPos.MutableBlockPos();
    private static final List<ItemStack> COOLDOWN_ITEMS = List.of(
        new ItemStack(Items.WIND_CHARGE), new ItemStack(Items.ENDER_PEARL), new ItemStack(Items.SHIELD));
    private static final List<Holder<MobEffect>> EFFECTS = List.of(MobEffects.SPEED, MobEffects.SLOWNESS,
        MobEffects.STRENGTH, MobEffects.WEAKNESS, MobEffects.RESISTANCE, MobEffects.FIRE_RESISTANCE);

    private ObsBuilder() {}

    /** A null bot (slot empty mid-reset) writes zeros. */
    public static void build(FakeBot bot, int botIndex, float[] out, int offset) {
        if (bot == null) {
            Arrays.fill(out, offset, offset + ObsLayout.DIM, 0f);
            return;
        }
        int i = offset;
        Vec3 center = ArenaManager.center(ArenaManager.arenaOf(botIndex));
        out[i++] = (float) (bot.getX() - center.x);
        out[i++] = (float) (bot.getY() - center.y);
        out[i++] = (float) (bot.getZ() - center.z);
        Vec3 vel = bot.getDeltaMovement();
        out[i++] = (float) vel.x;
        out[i++] = (float) vel.y;
        out[i++] = (float) vel.z;
        double yaw = Math.toRadians(bot.getYRot());
        out[i++] = (float) Math.sin(yaw);
        out[i++] = (float) Math.cos(yaw);
        out[i++] = bot.getXRot() / 90f;
        out[i++] = flag(bot.onGround());
        out[i++] = (float) (bot.fallDistance / 32);
        out[i++] = flag(bot.isFallFlying());
        out[i++] = flag(bot.isPassenger());
        out[i++] = bot.getHealth() / 20f;
        out[i++] = bot.getAbsorptionAmount() / 20f;
        out[i++] = bot.getArmorValue() / 20f;
        out[i++] = bot.getFoodData().getFoodLevel() / 20f;
        out[i++] = bot.getFoodData().getSaturationLevel() / 20f;
        out[i++] = bot.getAttackStrengthScale(0);
        int selected = bot.getInventory().getSelectedSlot();
        for (int slot = 0; slot < 9; slot++) out[i++] = flag(slot == selected);
        ItemCooldowns cooldowns = bot.getCooldowns();
        for (ItemStack item : COOLDOWN_ITEMS) out[i++] = cooldowns.getCooldownPercent(item, 0);
        out[i++] = flag(bot.isUsingItem());
        for (Holder<MobEffect> effect : EFFECTS) out[i++] = flag(bot.hasEffect(effect));
        i = writeInventory(bot, out, i);
        i = writeOthers(bot, botIndex, out, i);
        i = writeEntities(bot, out, i);
        i = writeVoxels(bot, out, i);
        i = bot.events.write(bot, out, i);
        if (i - offset != ObsLayout.DIM) throw new IllegalStateException("ObsBuilder wrote " + (i - offset) + " of " + ObsLayout.DIM);
    }

    private static int writeInventory(FakeBot bot, float[] out, int i) {
        for (int slot = 0; slot < 9; slot++) i = writeItem(bot.getInventory().getItem(slot), out, i);
        i = writeItem(bot.getOffhandItem(), out, i);
        for (EquipmentSlot slot : ARMOR) i = writeItem(bot.getItemBySlot(slot), out, i);
        return i;
    }

    private static int writeItem(ItemStack stack, float[] out, int i) {
        out[i] = ItemVocab.id(stack);
        out[i + 1] = stack.getCount() / 64f;
        Arrays.fill(out, i + 2, i + ITEM, 0f);
        if (stack.isEnchanted()) {
            for (Object2IntMap.Entry<Holder<Enchantment>> entry : stack.getEnchantments().entrySet()) {
                for (int k = 0; k < ENCHANTMENTS.size(); k++) {
                    if (entry.getKey().is(ENCHANTMENTS.get(k))) out[i + 2 + k] = entry.getIntValue();
                }
            }
        }
        return i + ITEM;
    }

    /** Other players of the same arena that are visible now or remembered; hurt and swinging only while visible. */
    private static int writeOthers(FakeBot bot, int botIndex, float[] out, int i) {
        int n = ArenaManager.botsPerArena(), base = botIndex - botIndex % n, self = botIndex % n;
        long tick = bot.level().getServer().getTickCount();
        List<FakeBot> bots = ArenaManager.bots();
        Memory memory = bot.memory;
        int count = 0;
        for (int slot = 0; slot < n; slot++) {
            if (slot == self) continue;
            FakeBot other = bots.get(base + slot);
            visible[slot] = other != null && other.isAlive() && Visibility.canSee(bot, other);
            if (visible[slot]) memory.see(slot, tick, other);
            if (!memory.recall(slot, tick)) continue;
            double d = bot.distanceToSqr(memory.pos[slot * 3], memory.pos[slot * 3 + 1], memory.pos[slot * 3 + 2]);
            int j = count++;
            for (; j > 0 && distance[j - 1] > d; j--) { // insertion sort, nearest first
                distance[j] = distance[j - 1];
                order[j] = order[j - 1];
            }
            distance[j] = d;
            order[j] = slot;
        }
        Vec3 vel = bot.getDeltaMovement();
        int team = ArenaManager.teamOf(botIndex);
        for (int k = 0; k < ObsLayout.K; k++) {
            if (k >= count) {
                Arrays.fill(out, i, i + OTHER, 0f);
                i += OTHER;
                continue;
            }
            int slot = order[k], p = slot * 3, l = slot * Memory.LOOK;
            boolean now = visible[slot];
            FakeBot other = bots.get(base + slot);
            out[i++] = 1f;
            out[i++] = flag(now);
            out[i++] = flag(ArenaManager.teamOf(base + slot) == team);
            out[i++] = (float) (memory.pos[p] - bot.getX());
            out[i++] = (float) (memory.pos[p + 1] - bot.getY());
            out[i++] = (float) (memory.pos[p + 2] - bot.getZ());
            out[i++] = (float) (memory.look[l] - vel.x);
            out[i++] = (float) (memory.look[l + 1] - vel.y);
            out[i++] = (float) (memory.look[l + 2] - vel.z);
            out[i++] = (tick - memory.seenTick[slot]) / (float) Memory.FORGET_TICKS;
            for (int v = 3; v < Memory.LOOK; v++) out[i++] = memory.look[l + v]; // armor, items, pose
            out[i++] = flag(now && other.swinging);
            out[i++] = flag(now && other.hurtTime > 0);
        }
        return i;
    }

    /** Visible non-player entities within 32 blocks, nearest first. */
    private static int writeEntities(FakeBot bot, float[] out, int i) {
        nearby.clear();
        bot.level().getEntities(ANY_ENTITY, bot.getBoundingBox().inflate(ENTITY_RANGE), NOT_PLAYER, nearby);
        sortOrigin = bot.position();
        nearby.sort(NEAREST);
        Vec3 vel = bot.getDeltaMovement();
        int written = 0;
        for (Entity e : nearby) {
            if (written == ObsLayout.M || e.distanceToSqr(bot) > ENTITY_RANGE * ENTITY_RANGE) break;
            if (!Visibility.canSee(bot, e)) continue;
            Vec3 v = e.getDeltaMovement();
            out[i++] = 1f;
            out[i++] = entityType(e);
            out[i++] = (float) (e.getX() - bot.getX());
            out[i++] = (float) (e.getY() - bot.getY());
            out[i++] = (float) (e.getZ() - bot.getZ());
            out[i++] = (float) (v.x - vel.x);
            out[i++] = (float) (v.y - vel.y);
            out[i++] = (float) (v.z - vel.z);
            written++;
        }
        nearby.clear(); // don't keep entities alive until the next observation
        int pad = (ObsLayout.M - written) * ENTITY;
        Arrays.fill(out, i, i + pad, 0f);
        return i + pad;
    }

    private static int entityType(Entity e) {
        Identifier key = BuiltInRegistries.ENTITY_TYPE.getKey(e.getType());
        int id = "minecraft".equals(key.getNamespace()) ? ObsLayout.ENTITY_TYPES.indexOf(key.getPath()) : -1;
        return id > 0 ? id : ObsLayout.ENTITY_TYPES.size() - 1;
    }

    private static int writeVoxels(FakeBot bot, float[] out, int i) {
        BlockPos feet = bot.blockPosition();
        Level level = bot.level();
        for (int dy = -4; dy <= 2; dy++) {
            for (int dz = -3; dz <= 3; dz++) {
                for (int dx = -3; dx <= 3; dx++) {
                    out[i++] = BlockClasses.at(level, cell.set(feet.getX() + dx, feet.getY() + dy, feet.getZ() + dz));
                }
            }
        }
        return i;
    }

    private static float flag(boolean value) {
        return value ? 1f : 0f;
    }
}
