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

1. **Post-hit walk speed.** The bot's own movement (sprint speed modifier, sprint-jump, air control, swimming) now runs on `FakeBot.clientSprinting`; knockback, exhaustion and what others see keep the server flag. The attacker's 0.6 slowdown follows the client's local `Player.attack`.
2. **Reward-only fields.** The trainer must feed the policy `env.policy_obs(obs)` (width `env.policy_dim`), which drops READY's `reward_only` fields; reward code uses the full obs.
3. **Reset I/O.** Bots no longer save player data, stats or advancements, and their joins are not logged.

## Deferred items (known, not yet fixed)

- Each kill still logs a death message (one line per episode at most).
- Arena 0's cleanup area covers the world origin. Shift arenas off the origin before live mode shares this world.
- Sneak slowdown follows the sneak key, not the real crouch state (matters only under low ceilings or crawling).
- While a bot's local sprint differs from the server's (forward held after a sprint hit), a real client's local flag is also reset whenever the server resends the shared-flags byte for another flag (sneak, fire, swimming); ActionApplier resets it only when the server's sprint bit changes.
- On the exact tick of a hit, a bot can't use one rare sprint-restart input a client can.
- No arm swing after a successful item use; spear attack range ignored (no kit has a spear yet).
- Invisibility ignored (no potions in phase 1). Glass blocks sight, though a player sees through it.
- Markers, dropped items and XP orbs use up entity slots in the observation.
- A remembered enemy's velocity is relative to the bot's current velocity, not its velocity when last seen.
- Rare: twice, hits didn't land in the first session after a fresh server launch. Next time, log the crosshair hit type and the victim's `invulnerableTime` and `isChangingDimension()`.
- Bridge: reader thread dies on a Java Error; writes have no timeout; one handler error ends the whole session; the protocol allocates before size checks.
- Tests: missing pitch/sneak/offhand action tests; benchmark smoke test skips reset and death; each benchmark configuration ran once with no variance.
- Small per-tick allocations in visibility checks and the observation array.

## Setting up on a new device

1. Install JDK 21 (Temurin). The launcher looks in `PVPBOTS_JAVA_HOME`, then `%USERPROFILE%\.jdks\jdk-21*`, then `C:\Program Files\Eclipse Adoptium\jdk-21*`.
2. `pip install -r bots/requirements.txt` (numpy, pytest).
3. Build: in `bots/mod`, run `gradlew build` with JDK 21.
4. Run the server once, then accept the EULA yourself in `bots/mod/run/eula.txt`.
5. Tests from `bots/`: `python -m pytest` (unit) and `python -m pytest -m server` (needs the server).
