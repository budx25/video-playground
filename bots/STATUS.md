# PvP bots: project status

Last updated 2026-12-14. Read this first when picking the project up on a new device or in a new session.

## What this is

RL-trained Minecraft 1.21.11 PvP bots (Fabric server mod + Python trainer) for a three-faction war (Overworld, Nether, End) in the style of the Unstable SMP videos.

- Design (phase 1, approved): [docs/superpowers/specs/2026-12-14-pvp-fighter-bot-design.md](../docs/superpowers/specs/2026-12-14-pvp-fighter-bot-design.md)
- Milestone 0 plan: [docs/superpowers/plans/2026-12-14-pvp-bots-m0-environment.md](../docs/superpowers/plans/2026-12-14-pvp-bots-m0-environment.md)
- Speed results: [BENCHMARK.md](BENCHMARK.md)

## Owner's rules

- Work phase by phase. Do not plan phase 2 (escape, restock, potions, other PvP) or the later war and footage projects until phase 1 is done successfully. Start each new phase with brainstorming.
- Bots only know what a player could know, and can only make inputs a real 1.21.11 client could make.
- Laptop only, no cloud, no deadline. Bots only ever run on the owner's own server.
- The owner accepts the Minecraft EULA themselves (`bots/mod/run/eula.txt`); never edit it for them.

## Where it stands

| Milestone | State |
|---|---|
| 0: training environment + speed benchmark | Done, merged to main 2026-12-14 |
| 1 onwards (imitation, dummy drills, RL, self-play) | Not planned yet. Owner reviews BENCHMARK.md first. |

## Fixed before milestone 1 (branch pvp-bots-pre-m1)

1. **Post-hit walk speed.** The bot's own movement (sprint speed modifier, sprint-jump, air control, swimming) now runs on `FakeBot.clientSprinting`; knockback, jump exhaustion and what others see keep the server flag. Movement exhaustion comes from `checkMovementStatistics` after each tick, on the server flag, as `handleMovePlayer` does. The attacker's 0.6 slowdown follows the client's local `Player.attack`. A resent shared-flags byte (sneak, fire, sprint) resets the client's local sprint, as on a real client.
2. **Reward-only fields.** The trainer must feed the policy `env.policy_obs(obs)` (width `env.policy_dim`), which drops READY's `reward_only` fields; reward code uses the full obs.
3. **Reset I/O.** Bots no longer save player data, stats or advancements, and their joins are not logged.
4. **First hits after a fresh launch.** Arena chunks' entities load off-thread; until then entity searches (crosshair picks, observations, the arena cleanup) skip those chunks, so early hits found no one. READY now waits until every arena chunk has its entities loaded and ticking, then builds the arenas and spawns the bots.

## Deferred items (known, not yet fixed)

- Each kill still logs a death message (one line per episode at most).
- Arena 0's cleanup area covers the world origin. Shift arenas off the origin before live mode shares this world.
- Sneak slowdown and the sprint-start check follow last tick's sneak key, as the client's `crouching` does, but skip its pose checks: crawling and low ceilings (`isVisuallyCrawling`, can't fit standing or crouching) are not modelled.
- If the server resends the movement-speed attribute while only the client sprints, a real client loses the sprint speed modifier; the bot keeps it. Matters only with speed-changing effects (none in phase-1 kits).
- After a shared-flags resync, a real client keeps the sprint speed modifier until its next setSprinting; the bot drops it at once. Matters only for sneak (0.3x), fire or swimming flag changes.
- Swimming and pose are computed on the client's sprint flag, so in water the server hitbox can be the smaller swimming one. No water in the arenas.
- ActionApplier's client-side knockback check ignores riptide (no tridents in the kits).
- Stats and advancement files written for bots before the save fix are still read on spawn (harmless I/O). Delete the bot files under `bots/mod/run/world/{playerdata,stats,advancements}` once by hand.
- `test_arena`'s log check relies on a 2 s sleep for gradle's output and could flake.
- On the exact tick of a hit, a bot can't use one rare sprint-restart input a client can.
- No arm swing after a successful item use; spear attack range ignored (no kit has a spear yet).
- Invisibility ignored (no potions in phase 1). Glass blocks sight, though a player sees through it.
- Markers, dropped items and XP orbs use up entity slots in the observation.
- A remembered enemy's velocity is relative to the bot's current velocity, not its velocity when last seen.
- Bridge: reader thread dies on a Java Error; writes have no timeout; one handler error ends the whole session; the protocol allocates before size checks.
- Arena loading wait after CONFIG has no tick limit: a chunk whose entities never load (e.g. a corrupt entity region file) leaves the server waiting until restart. Fix: count wait ticks and raise a protocol error past ~1200.
- Tests: missing pitch/sneak/offhand action tests; benchmark smoke test skips reset and death; each benchmark configuration ran once with no variance.
- Small per-tick allocations in visibility checks and the observation array.

## Setting up on a new device

1. Install JDK 21 (Temurin). The launcher looks in `PVPBOTS_JAVA_HOME`, then `%USERPROFILE%\.jdks\jdk-21*`, then `C:\Program Files\Eclipse Adoptium\jdk-21*`.
2. `pip install -r bots/requirements.txt` (numpy, pytest).
3. Build: in `bots/mod`, run `gradlew build` with JDK 21.
4. Run the server once, then accept the EULA yourself in `bots/mod/run/eula.txt`.
5. Tests from `bots/`: `python -m pytest` (unit) and `python -m pytest -m server` (needs the server).

## Recording a demo

`python -m train.demo_record` (from `bots/`) runs a scripted 1v1 in arena 0 at real game speed and records it with ServerReplay (server-side, MIT). The script writes a `.mcpr` file under `bots/mod/run/recordings/chunks/pvpbots_demo/`, which opens in Replay Mod or Flashback on a 1.21.11 client. It needs `ServerReplay-3.3.1+1.21.11.jar` and `fabric-language-kotlin-1.14.4+kotlin.2.5.0.jar` (from Modrinth) in `bots/mod/run/replay-mods/`. They load only for this run, through `PVPBOTS_ADD_MODS`. The fighters are hand-scripted; this shows the environment, not learned skill.
