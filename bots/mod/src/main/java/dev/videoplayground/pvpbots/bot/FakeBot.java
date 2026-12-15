// Adapted from fabric-carpet (branch 1.21.11) src/main/java/carpet/patches/EntityPlayerMPFake.java
// MIT License, Copyright (c) 2020 gnembon; full notice in THIRD_PARTY_NOTICES.md
package dev.videoplayground.pvpbots.bot;

import com.mojang.authlib.GameProfile;
import dev.videoplayground.pvpbots.obs.Events;
import dev.videoplayground.pvpbots.obs.Memory;
import net.minecraft.core.UUIDUtil;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ClientInformation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.network.CommonListenerCookie;
import net.minecraft.util.Mth;
import net.minecraft.world.level.GameType;
import net.minecraft.world.phys.Vec3;

/** A server-side player with no client. Its physics run in tick(), the way Carpet's fake player does. */
public class FakeBot extends ServerPlayer {
    /** Minecraft.missTime: ticks left before an attack click counts again after a miss. */
    public int missTime;
    /** LocalPlayer's own isSprinting(), which the server's sprint flag only overwrites when the server changes it. */
    public boolean clientSprinting;
    /** LocalPlayer.wasSprinting: the state last sent with START/STOP_SPRINTING. */
    public boolean sentSprinting;
    /** The shared-flags byte as sent this tick: ChunkMap.tick sends changed entity data, to the player too, before entities tick. */
    public byte sentFlags;
    /** The shared-flags byte the client last copied (it applies the whole byte, sprint bit included). */
    public byte syncedFlags;
    /**
     * Last tick's sneak key: LocalPlayer.aiStep sets crouching (isMovingSlowly) from isShiftKeyDown before ClientInput.tick
     * reads this tick's keys, and handleKeybinds sends the attack packet's shift flag before aiStep.
     */
    public boolean prevSneak;
    /** The server's sprint flag while doTick shows clientSprinting (see tick); read by ServerPlayerMixin. */
    public boolean serverSprinting;
    public final Events events = new Events();
    /** Of the other players in this bot's arena, keyed by slot. */
    public final Memory memory;

    private FakeBot(MinecraftServer server, ServerLevel level, GameProfile profile, int arenaSlots) {
        super(server, level, profile, ClientInformation.createDefault());
        memory = new Memory(arenaSlots);
    }

    public static FakeBot spawn(MinecraftServer server, ServerLevel level, String name, Vec3 pos, float yaw, int arenaSlots) {
        GameProfile profile = new GameProfile(UUIDUtil.createOfflinePlayerUUID(name), name);
        FakeBot bot = new FakeBot(server, level, profile, arenaSlots);
        bot.snapTo(pos.x, pos.y, pos.z, yaw, 0f); // placeNewPlayer adds the player where it already stands
        server.getPlayerList().placeNewPlayer(new FakeConnection(), bot,
            new CommonListenerCookie(profile, 0, bot.clientInformation(), false));
        bot.setGameMode(GameType.SURVIVAL);
        // A standing player's resting fall speed; from zero, the first tick moves nothing and leaves the bot "airborne".
        bot.setDeltaMovement(0, -0.0784, 0);
        return bot;
    }

    public void despawn() {
        level().getServer().getPlayerList().remove(this);
    }

    @Override
    public void tick() {
        // A real client's listener would do this; FakeConnection is never ticked by the network layer.
        if (level().getServer().getTickCount() % 10 == 0) {
            connection.resetPosition();
            level().getChunkSource().move(this);
        }
        sentFlags = entityData.get(DATA_SHARED_FLAGS_ID);
        super.tick();
        // A client moves by its own sprint flag (speed modifier, sprint-jump, air control, swimming), while knockback,
        // exhaustion and what other players see follow the server's. So the bot's own physics run on clientSprinting.
        serverSprinting = isSprinting();
        boolean local = clientSprinting != serverSprinting; // no toggle otherwise: it would resync the attribute each tick
        double x0 = getX(), y0 = getY(), z0 = getZ();
        if (local) setSprinting(clientSprinting);
        doTick();
        if (local) setSprinting(serverSprinting);
        // handleMovePlayer's movement stats and exhaustion, on the server's sprint flag.
        checkMovementStatistics(getX() - x0, getY() - y0, getZ() - z0);
        if (missTime > 0) missTime--;
    }

    /** Player's protected check, for ActionApplier's port of LocalPlayer.isSprintingPossible. */
    @Override
    public boolean hasEnoughFoodToDoExhaustiveManoeuvres() {
        return super.hasEnoughFoodToDoExhaustiveManoeuvres();
    }

    /** LocalPlayer.isHorizontalCollisionMinor (Entity's is always false): under 8 degrees off the input, sprint goes on. */
    @Override
    protected boolean isHorizontalCollisionMinor(Vec3 movement) {
        float yaw = getYRot() * ((float) Math.PI / 180f);
        double sin = Mth.sin(yaw), cos = Mth.cos(yaw);
        double x = xxa * cos - zza * sin, z = zza * cos + xxa * sin;
        double inputSqr = Mth.square(x) + Mth.square(z), movementSqr = Mth.square(movement.x) + Mth.square(movement.z);
        if (inputSqr < 1.0E-5f || movementSqr < 1.0E-5f) return false;
        return Math.acos((x * movement.x + z * movement.z) / Math.sqrt(inputSqr * movementSqr)) < 0.13962634f;
    }

    @Override
    public String getIpAddress() {
        return "127.0.0.1";
    }
}
