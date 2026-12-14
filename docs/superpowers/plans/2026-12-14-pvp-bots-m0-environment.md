# PvP Bots Milestone 0: Training Environment and Speed Measurement. Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Fabric server mod for Minecraft 1.21.11 that runs many arenas of fake-player bots in lockstep with a Python process: one tick per message, vanilla actions in, fair observations out. Plus a benchmark that measures how fast the whole loop runs on the owner's laptop.

**Architecture:** In training mode, the mod blocks at the start of every server tick until Python sends a STEP message. It applies each bot's action through the server's own packet handlers, lets the tick run, then builds each bot's observation and sends it back. Python wraps that in a small `BotEnv` class. Milestone 0 has no learning, teachers or replays. Those come in later plans.

**Tech Stack:** Java 21, Fabric Loom, Fabric Loader and Fabric API for 1.21.11 (official Mojang mappings), JUnit 5. Python 3.10, numpy, pytest.

**Spec:** `docs/superpowers/specs/2026-12-14-pvp-fighter-bot-design.md` (milestone 0, sections 1 and 2, anti-goals). Read it before starting.

## Global Constraints

- Minecraft Java **1.21.11** only. Java **21** for the mod (the machine also has Java 17, which must not be used for the mod).
- Fabric Loader ≥ 0.18.3, Fabric API ≥ 0.140.0+1.21.11. Take the exact current versions for 1.21.11 from https://fabricmc.net/develop.
- Bot actions reach the game only through the server's vanilla packet handlers (`ServerGamePacketListenerImpl.handle*`), except movement input, which sets the same fields the client's input would (see Task 5). Vanilla reach, cooldowns and damage are never bypassed.
- Turn speed cap: **45° per tick** for both yaw and pitch, enforced in the mod (`Limits.MAX_TURN_DEG = 45f`). This is the designer's call, but the cap must exist.
- Fair information: field of view **70° vertical, 102.4° horizontal** (16:9), line of sight blocked by solid blocks, memory of last-seen position kept for **200 ticks**. No exact health, hunger or cooldowns of other players appear in the observation.
- K = **8** other players and M = **8** dynamic entities per observation.
- The bridge listens on **127.0.0.1 only**, default port **25599** (env `PVPBOTS_PORT`). Mode comes from env `PVPBOTS_MODE` (`train`, otherwise the mod does nothing).
- Protocol is little-endian, laid out exactly as in Task 2.
- Python dependencies: `numpy`, `pytest` only.
- No Minecraft assets or jars committed. `bots/mod/run/`, `bots/mod/build/`, `bots/mod/.gradle/` and `bots/runs/` are git-ignored.
- Copied Carpet code (MIT) keeps a header comment naming its source file and license.

## Review Focus

1. **Python dies or disconnects mid-run.** The server must not hang or crash. It drops the bots and waits for a new connection, and a fresh `BotEnv(launch=False)` can CONFIG again. Test in Task 3 (`test_reconnect_after_abrupt_close`).
2. **Garbage or oversized bytes on the socket.** The mod logs, closes that connection and keeps waiting. It never crashes the server. Payloads over 64 MiB or a wrong magic are rejected. Test in Task 3 (`test_garbage_then_reconnect`).
3. **Actions sent for a dead bot.** They are ignored, the observation keeps `ev_died = 1` until the arena resets, and no exception is thrown. Test in Task 6 (`test_dead_bot_ignores_actions`).
4. **A bot far outside its arena** (fell off, teleported away). Every observation value stays finite. Test in Task 6 (`test_obs_finite_far_away`).
5. **Arenas leaking into each other.** A bot never sees players from another arena. Test in Task 6 (`test_arenas_isolated`).

---

### Task 1: Scaffold the mod and the Python package

**Files:**
- Create: `bots/mod/` (from the `1.21.11` branch of https://github.com/FabricMC/fabric-example-mod: gradle wrapper, `build.gradle`, `settings.gradle`, `gradle.properties`)
- Create: `bots/mod/src/main/java/dev/videoplayground/pvpbots/PvpBots.java`
- Create: `bots/mod/src/main/resources/fabric.mod.json`, `bots/mod/src/main/resources/pvpbots.mixins.json`
- Create: `bots/requirements.txt`, `bots/pytest.ini`, `bots/train/__init__.py`, `bots/tests/__init__.py`
- Modify: `.gitignore`

**Interfaces:**
- Produces: mod id `pvpbots`, Java package `dev.videoplayground.pvpbots`, a server-only entrypoint `PvpBots implements DedicatedServerModInitializer`. Python package `train` importable from `bots/` (`pytest.ini` sets `pythonpath = .` and registers marker `server`).

- [ ] **Step 1: Install JDK 21.** Run: `winget install EclipseAdoptium.Temurin.21.JDK`. Expected: `C:\Program Files\Eclipse Adoptium\jdk-21*\bin\java.exe -version` prints `21`. Don't change the system `JAVA_HOME`. In each PowerShell session that runs Gradle, set it for that session only: `$env:JAVA_HOME = (Resolve-Path "C:\Program Files\Eclipse Adoptium\jdk-21*").Path`.
- [ ] **Step 2: Copy the example mod** into `bots/mod/` and rename it: mod id `pvpbots`, `maven_group=dev.videoplayground`, `archives_base_name=pvpbots`. Remove the client entrypoint and the example mixin. Use `loom.officialMojangMappings()`. Set Minecraft, loader and Fabric API versions per Global Constraints. Add `testImplementation` for JUnit 5 and `test { useJUnitPlatform() }`. In `loom { runs { server { runDir "run" } } }` keep the default server run.
- [ ] **Step 3: Write `PvpBots.onInitializeServer()`** to log `pvpbots loaded (mode=<PVPBOTS_MODE or off>)`.
- [ ] **Step 4: Add the ignores** to `.gitignore`: `bots/mod/run/`, `bots/mod/build/`, `bots/mod/.gradle/`, `bots/runs/`, `__pycache__/`. Write `bots/requirements.txt` (`numpy`, `pytest`) and `bots/pytest.ini` (`[pytest]`, `pythonpath = .`, `testpaths = tests`, `markers = server: needs a running Minecraft server (slow)`).
- [ ] **Step 5: Build.** Run in `bots/mod`: `.\gradlew.bat build`. Expected: `BUILD SUCCESSFUL`.
- [ ] **Step 6: First server boot (owner step).** Run `.\gradlew.bat runServer --args=nogui` once. It stops because the EULA isn't accepted. **Stop here and ask the owner** to read https://aka.ms/MinecraftEULA and set `eula=true` in `bots/mod/run/eula.txt` themselves. Never set it for them. Then run it again. Expected: the log shows `pvpbots loaded (mode=off)` and `Done (`. Stop with `stop`.
- [ ] **Step 7: Check pytest runs.** Run from `bots/`: `python -m pip install -r requirements.txt` then `python -m pytest`. Expected: `no tests ran`, exit code 5.
- [ ] **Step 8: Commit.** `git add .gitignore bots/` then `git commit -m "pvpbots: scaffold Fabric mod and Python package"`

---

### Task 2: The wire protocol, both sides

**Files:**
- Create: `bots/mod/src/main/java/dev/videoplayground/pvpbots/bridge/Protocol.java`
- Create: `bots/mod/src/main/java/dev/videoplayground/pvpbots/bot/BotAction.java`
- Create: `bots/train/protocol.py`
- Test: `bots/mod/src/test/java/dev/videoplayground/pvpbots/bridge/ProtocolTest.java`, `bots/tests/test_protocol.py`

**The layout (this is the spec for both sides):** each frame is a header, `magic u32 = 0x31544F42` (bytes `B O T 1`), `type u8`, `length u32`, followed by `length` payload bytes. All values are little-endian.

| Type | Direction | Payload |
|---|---|---|
| 1 CONFIG | Py→J | `u16 n_arenas, u8 bots_per_arena, u32 seed`, then per slot: `u8 team, u8 kit_len, kit_len bytes utf8 kit name` |
| 2 READY | J→Py | `u32 obs_dim, u32 json_len, json_len bytes utf8 layout JSON` |
| 3 CMD | Py→J | utf8 command, no leading slash |
| 4 CMD_RESULT | J→Py | `i32 result, u32 msg_len, msg_len bytes utf8 error message (empty on success)` |
| 5 STEP | Py→J | `u16 n_arenas`, `n_arenas × u8 reset flag`, then `n_bots × ACTION` |
| 6 OBS | J→Py | `u64 server_tick, f32 ms_actions, f32 ms_tick, f32 ms_obs`, then `n_bots × obs_dim × f32` |

ACTION is 14 bytes: `i8 forward (-1,0,1), i8 strafe (-1 left, 0, 1 right), u8 flags (bit0 jump, bit1 sneak, bit2 sprint, bit3 attack, bit4 start_elytra, bit5 swap_offhand), u8 use (0 none, 1 press, 2 release), i8 hotbar (-1 keep, 0..8), u8 pad = 0, f32 dyaw_deg, f32 dpitch_deg`. Bots are ordered arena-major: bot index = `arena * bots_per_arena + slot`. Payloads over 64 MiB are invalid.

**Interfaces:**
- Produces (Java): `record BotAction(byte forward, byte strafe, int flags, int use, byte hotbar, float dyaw, float dpitch)` with `boolean jump()`, `sneak()`, `sprint()`, `attack()`, `startElytra()`, `swapOffhand()` and `static final BotAction NONE`. `Protocol`: constants `MAGIC, CONFIG..OBS, MAX_PAYLOAD = 64 << 20`; `static Frame readFrame(DataInput in) throws IOException` (throws `ProtocolException` on bad magic, unknown type or oversized length); `static Step decodeStep(ByteBuffer payload, int botsPerArena)`; `static Config decodeConfig(ByteBuffer)`; `static byte[] encodeReady(int obsDim, String json)`, `encodeCmdResult(int result, String error)`, `encodeObs(long tick, float msA, float msT, float msO, float[] obsFlat)`. `record Step(boolean[] reset, BotAction[] actions)`, `record Config(int nArenas, int botsPerArena, int seed, int[] teams, String[] kits)`.
- Produces (Python, `train/protocol.py`): `ACTION_DTYPE` (numpy structured, itemsize 14, fields `forward i1, strafe i1, flags u1, use u1, hotbar i1, pad u1, dyaw <f4, dpitch <f4`); flag constants `JUMP=1, SNEAK=2, SPRINT=4, ATTACK=8, START_ELYTRA=16, SWAP_OFFHAND=32`; `encode_config(n_arenas, slots: list[tuple[int, str]], seed) -> bytes`; `encode_cmd(cmd: str) -> bytes`; `encode_step(reset: np.ndarray[bool], actions: np.ndarray[ACTION_DTYPE]) -> bytes`; `read_frame(sock) -> tuple[int, bytes]`; `decode_ready(payload) -> tuple[int, dict]`; `decode_cmd_result(payload) -> tuple[int, str]`; `decode_obs(payload, n_bots, obs_dim) -> tuple[int, tuple[float, float, float], np.ndarray]`.

- [ ] **Step 1: Write the failing tests.** Both sides check against the same golden bytes.

```python
# bots/tests/test_protocol.py
import numpy as np
from train import protocol as p

GOLDEN_STEP = bytes.fromhex("424f54310511000000" "0100" "01" "01ff09010300" "00002041" "0000a0c0")

def test_encode_step_golden():
    a = np.zeros(1, p.ACTION_DTYPE)
    a[0] = (1, -1, p.JUMP | p.ATTACK, 1, 3, 0, 10.0, -5.0)
    assert p.encode_step(np.array([True]), a) == GOLDEN_STEP

def test_action_dtype_is_14_bytes():
    assert p.ACTION_DTYPE.itemsize == 14

def test_obs_roundtrip():
    body = (np.uint64(77).tobytes() + np.array([1.5, 2.5, 3.5], "<f4").tobytes()
            + np.arange(6, dtype="<f4").tobytes())
    tick, ms, obs = p.decode_obs(body, n_bots=2, obs_dim=3)
    assert tick == 77 and ms == (1.5, 2.5, 3.5)
    assert obs.shape == (2, 3) and obs[1, 2] == 5.0
```

```java
// ProtocolTest.java
@Test void decodesGoldenStep() throws Exception {
    byte[] golden = HexFormat.of().parseHex("424f54310511000000010001" + "01ff0901030000002041" + "0000a0c0");
    Protocol.Frame f = Protocol.readFrame(new DataInputStream(new ByteArrayInputStream(golden)));
    assertEquals(Protocol.STEP, f.type());
    Protocol.Step s = Protocol.decodeStep(ByteBuffer.wrap(f.payload()).order(ByteOrder.LITTLE_ENDIAN), 1);
    assertTrue(s.reset()[0]);
    BotAction a = s.actions()[0];
    assertEquals(1, a.forward()); assertEquals(-1, a.strafe());
    assertTrue(a.jump()); assertTrue(a.attack()); assertFalse(a.sneak());
    assertEquals(1, a.use()); assertEquals(3, a.hotbar());
    assertEquals(10.0f, a.dyaw()); assertEquals(-5.0f, a.dpitch());
}
@Test void rejectsBadMagic() { /* "00000000" + type + len → ProtocolException */ }
@Test void rejectsOversizedPayload() { /* valid magic, length = MAX_PAYLOAD + 1 → ProtocolException */ }
```

- [ ] **Step 2: Run them and confirm they fail.** `python -m pytest tests/test_protocol.py` (import error) and `.\gradlew.bat test` (compile error).
- [ ] **Step 3: Implement** `Protocol.java`, `BotAction.java` and `protocol.py` to the table above. Python uses `struct` with `<` and numpy `tobytes()`.
- [ ] **Step 4: Run them and confirm they pass.** Both commands. Expected: all pass.
- [ ] **Step 5: Commit.** `git commit -m "pvpbots: binary protocol with golden tests on both sides"`

---

### Task 3: Bridge, lockstep, commands, launcher and `BotEnv`

**Files:**
- Create: `bots/mod/src/main/java/dev/videoplayground/pvpbots/bridge/Bridge.java`
- Create: `bots/mod/src/main/java/dev/videoplayground/pvpbots/lockstep/Lockstep.java`
- Create: `bots/mod/src/main/java/dev/videoplayground/pvpbots/mixin/MinecraftServerMixin.java`
- Modify: `PvpBots.java`, `pvpbots.mixins.json`
- Create: `bots/train/server.py`, `bots/train/env.py`
- Test: `bots/tests/conftest.py`, `bots/tests/test_env_server.py`

**Interfaces:**
- Consumes: Task 2 protocol on both sides.
- Produces (Java): `Bridge.start(int port)` runs one accept-and-read thread, `ServerSocket` bound to `127.0.0.1`. It decodes frames into a `BlockingQueue<Protocol.Frame>` and `Bridge.send(byte[])`s on the server thread. On EOF, IOException or `ProtocolException` it logs, closes the socket, enqueues a `DISCONNECTED` marker and accepts again. `Lockstep.beforeTick(MinecraftServer)` takes frames off the queue until it gets a STEP: CONFIG → `ArenaManager.configure(...)` (Task 4, a no-op stub here) then READY; CMD → runs the command at permission level 4 through `server.getCommands().performPrefixedCommand(source, cmd)` with a source that captures failure text, then CMD_RESULT; DISCONNECTED → `ArenaManager.clear()` and keep waiting. `Lockstep.afterTick(MinecraftServer)` sends OBS. Both do nothing unless `PVPBOTS_MODE=train`. On CONFIG, Lockstep sets `server.tickRateManager().setTickRate(10000f)` and runs `save-off`.
- Produces (Python): `train.server.launch(port=25599, timeout_s=900) -> subprocess.Popen` finds JDK 21 (env `PVPBOTS_JAVA_HOME`, else the first `C:/Program Files/Eclipse Adoptium/jdk-21*`, else fails with a clear message). It refuses to start if `bots/mod/run/eula.txt` lacks `eula=true`, with a message telling the owner to accept it. It ensures `server.properties` has `level-type=minecraft\:flat`, `max-tick-time=-1`, `view-distance=3`, `simulation-distance=3`, `spawn-protection=0`, `sync-chunk-writes=false`, then runs `gradlew.bat runServer --args=nogui` in `bots/mod` with env `JAVA_HOME`, `PVPBOTS_MODE=train`, `PVPBOTS_PORT`, and waits until the port accepts. `train.env.BotEnv(n_arenas: int, slots: list[tuple[int, str]], seed=0, port=25599, launch=True)` connects, sends CONFIG, reads READY. It has `sock` (the socket), `obs_dim: int`, `layout: dict[str, slice]` (from the JSON `fields` entry), `meta: dict` (the rest of the JSON), `n_bots: int`. Methods: `command(cmd: str) -> int` (raises `train.env.CommandError` on a non-empty error), `step(actions, reset=None) -> StepResult`, `close()` (closes the socket and stops the server it launched). `StepResult(tick: int, obs: np.ndarray, timings: tuple[float, float, float])`. `zero_actions(n_bots) -> np.ndarray[ACTION_DTYPE]` has hotbar = -1 everywhere.

- [ ] **Step 1: Write the failing integration tests.**

```python
# bots/tests/conftest.py: one server per test session
@pytest.fixture(scope="session")
def server():
    proc = launch(); yield proc; proc.terminate()

# bots/tests/test_env_server.py
pytestmark = pytest.mark.server

def test_one_tick_per_step(server):
    env = BotEnv(1, [], launch=False)
    t0 = env.step(zero_actions(0)).tick
    for _ in range(10): t = env.step(zero_actions(0)).tick
    assert t == t0 + 10
    env.close()

def test_command_result(server):
    env = BotEnv(1, [], launch=False)
    assert env.command("time set day") >= 0
    with pytest.raises(CommandError): env.command("this_is_not_a_command")
    env.close()

def test_reconnect_after_abrupt_close(server):
    env = BotEnv(1, [], launch=False); env.step(zero_actions(0))
    env.sock.close()                      # simulate a crashed trainer
    env2 = BotEnv(1, [], launch=False); assert env2.step(zero_actions(0)).tick > 0
    env2.close()

def test_garbage_then_reconnect(server):
    s = socket.create_connection(("127.0.0.1", 25599)); s.sendall(b"\x00" * 64); s.close()
    env = BotEnv(1, [], launch=False); assert env.step(zero_actions(0)).tick > 0
    env.close()
```

`BotEnv.close()` with `launch=False` must leave the server running.

- [ ] **Step 2: Run them and confirm they fail.** `python -m pytest -m server tests/test_env_server.py`. Expected: import errors.
- [ ] **Step 3: Implement the Java side.** The mixin injects `@At("HEAD")` and `@At("TAIL")` of `MinecraftServer.tickServer(BooleanSupplier)` and calls `Lockstep.beforeTick` and `afterTick`. Waiting for a connection or a frame blocks the server thread. That's intended in training mode, and `max-tick-time=-1` stops the watchdog from killing it.
- [ ] **Step 4: Implement `server.py` and `env.py`.** With bots configured to 0 per arena, READY may report `obs_dim = 0`.
- [ ] **Step 5: Run them and confirm they pass.** Same command. Expected: 4 passed. The first run may take minutes while Gradle downloads Minecraft.
- [ ] **Step 6: Commit.** `git commit -m "pvpbots: lockstep bridge, commands, launcher and BotEnv"`

---

### Task 4: Arenas, fake players and kits

**Files:**
- Create: `bots/mod/src/main/java/dev/videoplayground/pvpbots/bot/FakeBot.java`, `FakeConnection.java`, `FakeGameListener.java` (modeled on Carpet's `carpet/patches/EntityPlayerMPFake.java`, `FakeClientConnection.java`, `NetHandlerPlayServerFake.java` for 1.21.11)
- Create: `bots/mod/src/main/java/dev/videoplayground/pvpbots/arena/ArenaManager.java`, `Arena.java`, `Kits.java`
- Create: `bots/mod/src/main/resources/pvpbots/kits/overworld_army.txt`, `nether_army.txt`, `end_army.txt`
- Create: `bots/mod/src/main/java/dev/videoplayground/pvpbots/obs/ObsLayout.java`, `ObsBuilder.java` (self fields only in this task)
- Test: `bots/tests/test_arena.py`

**Interfaces:**
- Consumes: `Lockstep` from Task 3. It calls `ArenaManager.configure(server, Config)`, `ArenaManager.reset(int arena)` for each reset flag before applying actions, and `ArenaManager.clear()`.
- Produces: `FakeBot.spawn(MinecraftServer, ServerLevel, String name, Vec3 pos, float yaw) -> FakeBot` and `FakeBot.despawn()`. Its `tick()` runs the player's own physics each tick, the way Carpet's fake player does (`super.tick(); doTick();` plus Carpet's every-10-ticks `resetPosition` and chunk move). `ArenaManager.bots() -> List<FakeBot>` in bot-index order (null-safe slots), `ArenaManager.arenaOf(int bot)`, `ArenaManager.center(int arena) -> Vec3`. `ObsLayout` builds the field table and the READY JSON (`{"fields": {name: [offset, length]}, "item_vocab": [...], "entity_types": [...], "block_classes": [...], "K": 8, "M": 8}`). `ObsBuilder.build(FakeBot, int botIndex, float[] out, int offset)`.

**Values pinned here:**
- Arena `i` centre is `(i * 256 + 0.5, 100, 0.5)`. The platform is 32×32 stone at y = 99 with air from y = 100 to 131 above it. Build and reset both use `fill` commands.
- Bot name is `b<arena>_<slot>`. Slot `s` of `n` spawns on a circle of radius 8 around the centre at angle `2πs/n`, facing the centre. A reset despawns every bot in the arena, rebuilds the platform, spawns fresh bots and applies the kits.
- On CONFIG, also set the world's game rules for mob spawning, daylight cycle and weather cycle to off, using their 1.21.11 constants in `GameRules`.
- A kit file holds one command per line, with `@bot` replaced by the bot's name. The army kits (spec section 6): full armor (diamond for overworld, netherite for nether and end), sword, axe and shield in the offhand, 16 cooked beef, 3 golden apples. Hotbar order: sword 0, axe 1, beef 7, golden apple 8.
- Self observation fields, in this order, units in brackets: `self_pos` 3 (blocks from arena centre), `self_vel` 3 (blocks/tick), `self_yaw_sincos` 2, `self_pitch` 1 (degrees/90), `self_on_ground` 1, `self_fall_distance` 1 (blocks/32), `self_fall_flying` 1, `self_riding` 1, `self_health` 1 (/20), `self_absorption` 1 (/20), `self_armor` 1 (/20), `self_food` 1 (/20), `self_saturation` 1 (/20), `self_attack_strength` 1 (`getAttackStrengthScale(0)`), `self_selected_slot` 9 (one-hot), `self_cooldowns` 3 (wind_charge, ender_pearl, shield; cooldown percent 0..1), `self_using_item` 1, `self_effects` 6 (speed, slowness, strength, weakness, resistance, fire_resistance; 1 if active).

- [ ] **Step 1: Write the failing tests.**

```python
pytestmark = pytest.mark.server

def test_bots_spawn_on_circle(server):
    env = BotEnv(2, [(0, "overworld_army"), (1, "overworld_army")], launch=False)
    obs = env.step(zero_actions(4)).obs
    pos = obs[:, env.layout["self_pos"]]
    assert np.allclose(np.linalg.norm(pos[:, [0, 2]], axis=1), 8, atol=0.6)   # relative to own arena
    assert np.allclose(pos[:, 1], 0, atol=0.1)
    env.close()

def test_kit_applied(server):
    env = BotEnv(1, [(0, "nether_army"), (1, "end_army")], launch=False)
    env.step(zero_actions(2))
    assert env.command("clear b0_0 minecraft:netherite_sword 0") == 1
    assert env.command("clear b0_1 minecraft:netherite_chestplate 0") == 1
    env.close()

def test_reset_restores_health_and_position(server):
    env = BotEnv(1, [(0, "overworld_army"), (1, "overworld_army")], launch=False)
    env.command("damage b0_0 10"); env.command("execute as b0_0 at @s run tp @s ~ ~ ~5")
    obs = env.step(zero_actions(2), reset=np.array([True])).obs
    assert obs[0, env.layout["self_health"]][0] == 1.0
    assert abs(np.linalg.norm(obs[0, env.layout["self_pos"]][[0, 2]]) - 8) < 0.6
    env.close()
```

- [ ] **Step 2: Run them and confirm they fail.** `python -m pytest -m server tests/test_arena.py`
- [ ] **Step 3: Implement the fake player** from Carpet's three classes, with the MIT header. Despawn goes through `server.getPlayerList().remove(player)`.
- [ ] **Step 4: Implement** `ArenaManager`, `Arena`, `Kits`, the kit files, `ObsLayout` and `ObsBuilder` for the self fields. A dead bot (health 0) stays in place until its arena resets.
- [ ] **Step 5: Run them and confirm they pass.** Expected: 3 passed, plus the Task 3 tests still passing.
- [ ] **Step 6: Commit.** `git commit -m "pvpbots: arenas, fake players, army kits, self observation"`

---

### Task 5: Actions through vanilla handlers

**Files:**
- Create: `bots/mod/src/main/java/dev/videoplayground/pvpbots/bot/ActionApplier.java`, `Limits.java`
- Modify: `Lockstep.java` (applies actions after resets, before the tick)
- Test: `bots/tests/test_actions.py`

**Interfaces:**
- Consumes: `BotAction` (Task 2), `FakeBot` and `ArenaManager.bots()` (Task 4).
- Produces: `ActionApplier.apply(FakeBot bot, BotAction a)`. Skips dead bots. `Limits.MAX_TURN_DEG = 45f`.

**What each part does, in this order every tick** (mirrors what the vanilla client sends and does, with 1.21.11 packet constructors):
1. **Look:** clamp `dyaw` and `dpitch` to ±45 each. Set yaw, then pitch clamped to [-90, 90]. Also set the head yaw.
2. **Hotbar:** if `hotbar >= 0` and it differs, `handleSetCarriedItem(new ServerboundSetCarriedItemPacket(hotbar))`.
3. **Offhand swap:** `handlePlayerAction(SWAP_ITEM_WITH_OFFHAND, BlockPos.ZERO, Direction.DOWN)`.
4. **Movement input** (the client's `LocalPlayer.aiStep` rules, applied server-side): `zza = forward`, `xxa = -strafe` (in vanilla, positive `xxa` is left), each multiplied by 0.3 when sneaking and by 0.2 while using an item. `setShiftKeyDown(sneak)`, `setJumping(jump)`. Sprint turns on only if `sprint && forward > 0 && food > 6 && !usingItem && !sneak`, and turns off when `forward <= 0` or on a horizontal collision.
5. **Elytra:** if `startElytra`, `handlePlayerCommand(START_FALL_FLYING)`. Vanilla decides whether it starts.
6. **Attack:** if `attack`, pick the entity under the crosshair within the player's entity interaction range (the client's pick: `ProjectileUtil.getEntityHitResult` along the look vector, stopped by blocks). If found, `handleInteract(ServerboundInteractPacket.createAttackPacket(target, sneak))`, otherwise `resetAttackStrengthTicker()`. Then `handleAnimate(new ServerboundSwingPacket(MAIN_HAND))`.
7. **Use:** on `use == 1`, raycast blocks within block interaction range. On a hit, `handleUseItemOn` with that `BlockHitResult`. If that doesn't consume the action, or there was no hit, `handleUseItem(MAIN_HAND, ...)`, then the same for OFF_HAND if main hand passed, as the client does. On `use == 2`, `handlePlayerAction(RELEASE_USE_ITEM, ...)`.

Known limit, as a comment in `ActionApplier`: `// shortcut: server-side movement input approximates LocalPlayer (no auto-jump, no toggle sprint); revisit if a combo's movement differs from a real client`.

- [ ] **Step 1: Write the failing tests.**

```python
pytestmark = pytest.mark.server

def two_bots(): return BotEnv(1, [(0, "overworld_army"), (1, "overworld_army")], launch=False)

def test_walk_forward_moves_toward_centre():
    env = two_bots(); env.step(zero_actions(2))
    a = zero_actions(2); a["forward"][0] = 1
    for _ in range(20): obs = env.step(a).obs
    assert np.linalg.norm(obs[0, env.layout["self_pos"]][[0, 2]]) < 8 - 3   # walked >3 blocks toward centre
    env.close()

def test_turn_is_capped():
    env = two_bots(); o0 = env.step(zero_actions(2)).obs
    a = zero_actions(2); a["dyaw"][0] = 170
    o1 = env.step(a).obs
    s0, s1 = o0[0, env.layout["self_yaw_sincos"]], o1[0, env.layout["self_yaw_sincos"]]
    turned = np.degrees(np.arccos(np.clip(np.dot(s0, s1), -1, 1)))
    assert abs(turned - 45) < 0.5
    env.close()

def test_attack_in_range_damages_target():
    env = two_bots(); env.step(zero_actions(2))
    env.command("tp b0_0 0.5 100 -1.0 0 0"); env.command("tp b0_1 0.5 100 1.5 180 0")  # 2.5 apart, facing
    for _ in range(20): env.step(zero_actions(2))        # attack strength refills
    a = zero_actions(2); a["flags"][0] = ATTACK
    obs = env.step(a).obs; obs = env.step(zero_actions(2)).obs
    assert obs[1, env.layout["self_health"]][0] < 1.0
    env.close()

def test_attack_out_of_reach_does_nothing():   # same, but 6 blocks apart → health stays 1.0

def test_hotbar_switch():
    env = two_bots(); a = zero_actions(2); a["hotbar"][0] = 1
    obs = env.step(a).obs
    assert obs[0, env.layout["self_selected_slot"]].argmax() == 1
    env.close()

def test_shield_raise_and_lower():               # use=1 with shield in offhand → self_using_item == 1; use=2 → 0

def test_elytra_starts_only_when_falling():
    env = two_bots(); env.step(zero_actions(2))
    env.command("item replace entity b0_0 armor.chest with minecraft:elytra")
    a = zero_actions(2); a["flags"][0] = START_ELYTRA
    assert env.step(a).obs[0, env.layout["self_fall_flying"]][0] == 0    # on the ground: no
    env.command("execute as b0_0 at @s run tp @s ~ ~20 ~"); env.step(zero_actions(2)); env.step(zero_actions(2))
    assert env.step(a).obs[0, env.layout["self_fall_flying"]][0] == 1
    env.close()
```

Each test uses the session `server` fixture.

- [ ] **Step 2: Run them and confirm they fail.** `python -m pytest -m server tests/test_actions.py`
- [ ] **Step 3: Implement** `ActionApplier` and `Limits`, and wire them into `Lockstep.beforeTick`.
- [ ] **Step 4: Run them and confirm they pass.** Expected: 7 passed, earlier tests still pass.
- [ ] **Step 5: Commit.** `git commit -m "pvpbots: bot actions through vanilla packet handlers, 45 deg turn cap"`

---

### Task 6: Fair observation

**Files:**
- Create: `bots/mod/src/main/java/dev/videoplayground/pvpbots/obs/Visibility.java`, `Memory.java`, `ItemVocab.java`, `BlockClasses.java`, `Events.java`
- Modify: `ObsLayout.java`, `ObsBuilder.java`
- Test: `bots/mod/src/test/java/dev/videoplayground/pvpbots/obs/VisibilityTest.java`, `bots/tests/test_observation.py`

**Interfaces:**
- Consumes: Task 4 layout and builder, Task 5 actions.
- Produces: `Visibility.inFov(float yawDeg, float pitchDeg, double dx, double dy, double dz) -> boolean`. This is pure math with half-angles 35° vertical and 51.2° horizontal, measured in the bot's view frame. `Visibility.canSee(ServerPlayer viewer, Entity target) -> boolean` is `inFov` toward the target's eye or feet plus `level.clip(ClipContext(eye, point, COLLIDER, NONE, viewer))` not hitting a block before the point. `Memory` keeps per-bot last-seen position, velocity and appearance with a tick stamp, forgotten after 200 ticks and cleared on arena reset. `Events` holds per-bot accumulators for damage dealt, damage taken, death and kills since the last observation. They're filled from mixins or Fabric events on `LivingEntity.hurtServer` or the 1.21.11 equivalent and on death, and cleared after each OBS.

**Fields added after the self fields, in this order:**
- `inv_items` 140: 14 slots (hotbar 0-8, offhand, head, chest, legs, feet) × [vocab id, count/64, then levels of sharpness, protection, breach, density, wind_burst, flame, piercing, quick_charge].
- `others` 8 × 18: [present, visible_now, ally, rel_pos 3, rel_vel 3, seen_ago/200, armor points/20, main-hand vocab id, offhand vocab id, sneaking, blocking, fall_flying, swinging, hurt (hurtTime > 0)]. Includes only players in the same arena, visible now or remembered, nearest first, padded with zeros. Remembered entries keep their last-seen values. Hurt and swinging are 0 unless the player is visible now.
- `entities` 8 × 8: [present, type id, rel_pos 3, rel_vel 3]. Visible entities only, within 32 blocks, nearest first. Entity types: none, arrow, wind_charge, firework_rocket, ender_pearl, tnt, tnt_minecart, minecart, other.
- `voxels` 343: block class of each cell around the bot's block position, `dx, dz ∈ [-3, 3]`, `dy ∈ [-4, 2]`, index `((dy+4)*7 + (dz+3))*7 + (dx+3)`. Classes: 0 air, 1 solid, 2 rail, 3 cobweb, 4 water, 5 lava, 6 other.
- `ev_damage_dealt` 1, `ev_damage_taken` 1 (both /20), `ev_died` 1, `ev_kills` 1.

`ItemVocab` order: index 0 is empty and the last is `other`. In between, every item the three army kits and three leader kits use (spec section 6): the swords, axes and armor pieces in diamond and netherite, shield, cooked_beef, golden_apple, mace, wind_charge, elytra, firework_rocket, crossbow, arrow, rail, tnt_minecart. READY's `item_vocab` lists the names in index order. Sounds come in milestone 1's plan.

- [ ] **Step 1: Write the failing Java unit test.**

```java
@Test void ahead_is_in_fov()            { assertTrue (Visibility.inFov(0, 0, 0, 0, 5)); }      // yaw 0 looks +z
@Test void behind_is_not()              { assertFalse(Visibility.inFov(0, 0, 0, 0, -5)); }
@Test void horizontal_edge()            { assertTrue (Visibility.inFov(0, 0, Math.tan(Math.toRadians(50)) * 5, 0, 5));
                                          assertFalse(Visibility.inFov(0, 0, Math.tan(Math.toRadians(53)) * 5, 0, 5)); }
@Test void vertical_edge()              { assertTrue (Visibility.inFov(0, 0, 0, Math.tan(Math.toRadians(34)) * 5, 5));
                                          assertFalse(Visibility.inFov(0, 0, 0, Math.tan(Math.toRadians(36)) * 5, 5)); }
@Test void pitch_follows_look()         { assertTrue (Visibility.inFov(0, -60, 0, 5, 1)); }   // looking up sees above
```

The sign convention for x follows Minecraft (yaw 0 = +z, yaw 90 = -x). The horizontal-edge test must use whichever side matches.

- [ ] **Step 2: Write the failing integration tests.**

```python
pytestmark = pytest.mark.server

def others(env, obs, bot): return obs[bot, env.layout["others"]].reshape(8, 18)

def test_no_exact_health_of_others():
    env = BotEnv(1, [(0, "overworld_army"), (1, "overworld_army")], launch=False)
    assert [k for k in env.layout if "health" in k] == ["self_health"]
    env.close()

def test_facing_away_unseen_then_seen():
    env = BotEnv(1, [(0, "overworld_army"), (1, "overworld_army")], launch=False)
    env.command("tp b0_0 0.5 100 -3 180 0"); env.command("tp b0_1 0.5 100 3 180 0")   # b0_0 faces away
    obs = env.step(zero_actions(2)).obs
    assert others(env, obs, 0)[0, 0] == 0
    env.command("tp b0_0 0.5 100 -3 0 0"); obs = env.step(zero_actions(2)).obs
    assert others(env, obs, 0)[0, :2].tolist() == [1, 1]
    env.close()

def test_wall_blocks_sight_and_memory_ages():
    # after being seen: fill stone wall between, step 10 → present 1, visible_now 0, seen_ago == 10/200
    # step 200 more → present 0

def test_events_damage_and_death():
    # attack as in Task 5 → next obs: attacker ev_damage_dealt > 0, target ev_damage_taken > 0
    # command "kill b0_1" → ev_died == 1 for bot 1, and ev_kills == 0 for bot 0 (not a bot kill)

def test_dead_bot_ignores_actions():
    # kill b0_1, then step 20 with random actions for every bot → no error, ev_died stays 1 until reset

def test_obs_finite_far_away():
    # tp b0_0 to 5000 300 5000, step 50 → np.isfinite(obs).all()

def test_arenas_isolated():
    env = BotEnv(2, [(0, "overworld_army"), (1, "overworld_army")], launch=False)
    for i in range(30): obs = env.step(zero_actions(4)).obs
    assert (others(env, obs, 0)[:, 0].sum() <= 1) and (others(env, obs, 2)[:, 0].sum() <= 1)
    env.close()

def test_voxels_see_platform_and_drop():
    # at spawn: cells dy=-1 are solid (1). tp b0_0 to the platform edge (x = centre + 15.5) → some dy=-1 cells are air (0)
```

Fill in the commented tests in the style of the first two. Their assertions are exactly what the comments state.

- [ ] **Step 3: Run them and confirm they fail.** `.\gradlew.bat test` and `python -m pytest -m server tests/test_observation.py`
- [ ] **Step 4: Implement** `Visibility`, `Memory`, `ItemVocab`, `BlockClasses`, `Events`, and the extended `ObsLayout` and `ObsBuilder`.
- [ ] **Step 5: Run everything and confirm it passes.** `.\gradlew.bat test` and `python -m pytest -m server`. Expected: all pass.
- [ ] **Step 6: Commit.** `git commit -m "pvpbots: fair observation (FOV, line of sight, memory), inventory, voxels, events"`

---

### Task 7: Speed benchmark and estimate

**Files:**
- Create: `bots/train/bench.py`
- Create (output, committed): `bots/BENCHMARK.md`

**Interfaces:**
- Consumes: `BotEnv`, `zero_actions`, `train.server.launch`.
- Produces: `python -m train.bench` writes `bots/runs/bench.json` and prints a table.

**What it runs:** for each configuration in `[(1, 2), (4, 2), (16, 2), (32, 2), (64, 2), (8, 10)]` (arenas, bots per arena; the last one is 5v5), take 200 warm-up steps, then 3000 measured steps. Actions are random: forward and strafe uniform in {-1, 0, 1}, each flag with probability 0.1, use press or release with probability 0.05 each, hotbar change with probability 0.05, `dyaw, dpitch ~ U(-20, 20)`. An arena resets when any of its bots has `ev_died` or after 600 ticks. Record ticks/s, bot-steps/s, and the mean of the three server timings plus Python's own time per step. A configuration over 20 GB of server memory, or one that crashes, is recorded as failed rather than stopping the run. The launcher's JVM heap is `-Xmx12G`, set through Loom's run `vmArgs`.

- [ ] **Step 1: Write a smoke test** in `bots/tests/test_bench.py` (marker `server`): `run_config(env_factory, n_arenas=1, bots=2, warmup=5, steps=20)` returns a dict with keys `ticks_per_s, bot_steps_per_s, ms_actions, ms_tick, ms_obs, ms_python`, all positive and finite.
- [ ] **Step 2: Run it and confirm it fails.** Then implement `bench.py` with `run_config(...)` and a `main()` that writes the JSON.
- [ ] **Step 3: Run it and confirm it passes.** Then run the full benchmark: `python -m train.bench`. Expected: the table prints and `bots/runs/bench.json` exists.
- [ ] **Step 4: Write `bots/BENCHMARK.md`.** Include the table, the machine (RTX 3060 Laptop, i5-12500H, 24 GB), and the best configuration. Estimate the hours per 100 million bot-steps at the best configuration. Apply the spec's milestone 0 rule: if the estimate puts any later milestone past about a month of overnight runs, say which server speed-ups to try first. Note which timing dominates (actions, tick, observation or Python).
- [ ] **Step 5: Commit.** `git add bots/train/bench.py bots/tests/test_bench.py bots/BENCHMARK.md` then `git commit -m "pvpbots: milestone 0 speed benchmark and estimate"`

**Stop after this task.** The owner reviews `BENCHMARK.md` before the milestone 1 plan is written.
