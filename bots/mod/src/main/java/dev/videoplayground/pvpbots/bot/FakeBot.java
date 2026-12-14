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
    /** The server's sprint flag as last synced to the client (entity data is sent to the player itself on change). */
    public boolean syncedSprinting;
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
        super.tick();
        doTick();
        if (missTime > 0) missTime--;
    }

    /** Player's protected check, for ActionApplier's port of LocalPlayer.isSprintingPossible. */
    @Override
    public boolean hasEnoughFoodToDoExhaustiveManoeuvres() {
        return super.hasEnoughFoodToDoExhaustiveManoeuvres();
    }

    @Override
    public String getIpAddress() {
        return "127.0.0.1";
    }
}
