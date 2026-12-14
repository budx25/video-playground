# PvP fighter bot: design

Project 1 of 3. Project 2 is the faction war (three armies, territory, attack and defend). Project 3 is battle footage (rendering recorded fights through this repo's Blender pipeline). Both depend on this one. Neither is designed here.

## Intent

Bots that fight in Minecraft Java 1.21.11 at a top level, the way skilled players do in big SMP PvP videos. That means using the modern tricks: wind charge + mace, elytra and chestplate swap into a mace dive, pearl + wind charge + mace, spear + mace, TNT minecart lit by a Flame crossbow, and more. The bots learn through reinforcement learning (RL). Later they become the soldiers in a three-faction war (Overworld, Nether, End), recorded and rendered as video.

This is a long-term project. The person owning it chose real RL over hand-scripted bots.

## Decisions already made (by the owner)

- **Version:** Minecraft Java **1.21.11**, pinned. Current combat rules (1.9+ attack cooldown).
- **Where they fight:** only on a server the owner runs. The bots never join other servers.
- **Factions:** Overworld, Nether and End, each with its **own kit**.
- **One shared brain:** a single policy network drives every bot in every faction. It reads its own inventory and uses what it has.
- **How it learns: approach B, scripted teachers.** For each combo a hand-coded "teacher" bot performs it. The brain first imitates the teachers, then improves through RL and self-play.
- **Scale:** this project covers fights from 1v1 up to about 5v5. Army-scale war is project 2.
- **Fair information:** a bot knows only what a player in its place could know (see "What the brain sees").
- **Time over money:** no deadline. Training runs on the owner's laptop only, with no cloud machines.
- **Faction leaders** each have a signature weapon set (see "Faction kits").

## Goals

1. A brain that wins 1v1 fights against every scripted teacher and against its own older versions.
2. The brain uses the listed combos on its own in free fights when they're the right move. Nothing scripted runs at fight time.
3. Small team fights (2v2 to 5v5) with mixed faction kits.
4. Every evaluation fight is saved as a replay (per-tick state of every entity), ready for project 3.
5. The owner can join the server and fight or watch the bots in the normal game client.

## Non-goals

- The war layer: armies, territory, objectives, thousands of bots (project 2).
- Rendering footage (project 3). This project only writes replays.
- Joining other servers, client bots (Mineflayer), or any version other than 1.21.11.
- Seeing pixels. The brain reads game state, not the screen.
- Beating the best human players in the world. The goal is strong and flashy, not world-class.

## Anti-goals (failures even if the bots win)

- **Winning with inputs no player could make.** The bots act only through the same inputs a vanilla client sends, processed by the server's normal packet handlers. That means vanilla reach, attack cooldown, item cooldowns, one action of each kind per tick, and capped turn speed. No server-side shortcuts.
- **Only good on one map.** Bots that only win in the arena they trained in.
- **Forgetting the basics.** A brain that learns the elytra dive and loses plain sword fighting. Old drills stay in the training mix.
- **Combos as a reflex.** Throwing a combo whenever it's available instead of when it works.

## Constraints

- **Hardware:** RTX 3060 Laptop GPU (6 GB), i5-12500H (16 threads), 24 GB RAM. This laptop only, no cloud machines (owner's decision). The game server, not the GPU, will be the bottleneck. Long runs mean the laptop runs for days, so training saves checkpoints and resumes after a stop.
- **Java:** 1.21.11 needs Java 21. The machine has Java 17 (Temurin). Install a JDK 21 alongside it.
- **Python:** 3.10 is installed. Training uses PyTorch with CUDA.
- **No game assets in the repo** (as the README already says). The mod compiles against Minecraft through the Fabric toolchain. Nothing from the game is committed.

## Approaches considered

| | Approach | Trade-off | Verdict |
|---|---|---|---|
| A | Real game, reward only: drills with step rewards, then self-play | Exact physics, but long combos (elytra swap, TNT cart) may take very long to discover | Folded into B |
| **B** | **Real game, scripted teachers first**: imitate hand-coded combo bots, then RL and self-play | Exact physics, combos appear in days; each new combo needs a teacher script (about an afternoon each) | **Chosen by the owner** |
| C | Rebuild combat in a fast Python simulator, train there, move to the real game | Fastest training, but rebuilding all that physics is bigger than the rest of the project, and tick-exact combos break on small physics differences | Dropped |

B keeps A's path open: a combo can also be learned from a reward drill alone, with no teacher.

The existing duel simulation (`demo/fight.py`, `demo/mc_physics.py`) is a hand-written approximation made for animation. It is not used for training (that would be approach C).

## How it works

Three parts: a **Fabric server mod** that runs the game as the training environment, a **Python trainer**, and **teachers** written against the same interface as the brain.

```
 Python trainer  <---- one batched message per tick ---->  Fabric server (1.21.11)
  - brain (PyTorch, GPU)    observations of every bot        - many arenas in one world
  - teachers (scripted)     actions for every bot            - fake players, vanilla rules
  - PPO + self-play league                                   - lockstep: 1 step = 1 tick
  - replay writer
```

### 1. The server mod (Java, Fabric, 1.21.11)

- **Fake players.** Each bot is a server-side player with no network client behind it, like Carpet's `/player` fakes. Carpet (MIT licensed, with a 1.21.11 build) is the reference for how to do this. Whether to depend on Carpet or write a small fake player of our own is left to the builder.
- **Inputs go through vanilla handlers.** Each tick, a bot's action becomes the same packets a real client would send (movement input, rotation, attack, use item, hotbar slot, offhand swap, start elytra flight, inventory click), handed to the server's normal handlers. All game rules apply unchanged. This is what enforces the first anti-goal.
- **Lockstep.** The server's own ticking is frozen. It advances exactly one tick each time the trainer sends actions, and replies with the next observations. The brain acts every tick, because mace and elytra combos depend on single-tick timing.
- **Many arenas per world.** Arenas sit far apart in one world (unloaded chunks between them), and all of them step together in one batched message. An arena resets by restoring its terrain from a saved template and re-equipping the bots with their kits.
- **Varied maps.** A set of arena templates with flat ground, hills, cliffs and drops, structures, water and lava, and rails, rotated randomly. This covers the second anti-goal and gives the mace height to work with.
- **Bridge.** A local socket to the trainer, a compact binary format, one message per tick for all arenas. The exact protocol is left to the builder.
- **Humans welcome, in live mode (designer's call).** Lockstep and a human client don't mix, so the mod has two modes. In **training mode** the server is frozen and steps one tick per trainer message, and no humans join. In **live mode** the server ticks normally at 20 per second, and a separate process runs a saved brain checkpoint, answering every tick within the 50 ms budget. The owner joins live mode with a normal 1.21.11 client to watch, spectate or fight, and bots treat a human as one more enemy. Training and live mode don't run at the same time on the laptop: stop the run (it resumes from its checkpoint), then play.

### 2. What the brain sees and does

**Observation** (all relative to the bot, no pixels). **Fair information (owner's decision):** the bot knows only what a player in its place could know.
- Other players and entities appear only when they're inside the bot's field of view (the game's default 70° vertical FOV at its current look direction) and line of sight isn't blocked by solid blocks. Each one the bot saw recently stays in memory as "last seen at this position, this many ticks ago", the way a player remembers.
- Sounds a player would hear carry a direction and a rough distance, not an exact position: explosions, wind charge bursts, footsteps, crossbow shots, firework launches, shields blocking. This is what lets a player react to something behind them.
- Of another player, it sees what the client shows: armor and held items, pose (sneaking, blocking, flying, riding), swing animations, the red hurt flash, totem pop particles, and potion effect particles. It does **not** see exact health, hunger or cooldowns. It sees only its own.
- Allies count the same way. No shared vision.

The full list, all subject to those rules:
- **Self:** position within the arena, velocity, yaw and pitch, on-ground, fall distance, elytra flying, riding, health, absorption, armor points, hunger, active effects, attack cooldown, item cooldowns (wind charge, ender pearl, shield disabled, and so on), selected slot.
- **Inventory:** hotbar, offhand, armor slots and the main inventory. Each item is an id, a count and its enchantment levels.
- **Others:** up to K visible or remembered players (ally or enemy, K about 8) with relative position and velocity, armor, held items, pose and the visible cues above. Up to M visible dynamic entities: projectiles, wind charges, pearls, primed TNT, TNT minecarts, end crystals, horses.
- **Sounds:** the last few heard sound events, each with a type, a direction and a rough distance.
- **Terrain:** a small voxel grid around the bot (block type classes: air, solid, rail, web, water, lava, obsidian, anchor, and so on).

The brain handles any number of others with an attention-style set encoder, so the same network works in 1v1 and 5v5. It keeps a recurrent memory (GRU or LSTM) for timing.

**Action** (one per tick, each part chosen independently):
- Move forward/back/none, strafe left/right/none, jump, sneak, sprint.
- Turn: yaw and pitch change from a set of bins, **capped** at a human-plausible turn speed. The exact cap is the builder's call, but it must stay a cap.
- Attack, use item (press, hold, release, for crossbow, shield, spear charge, eating), hotbar slot 1-9 or keep, swap offhand.
- Start elytra flight (the client's jump-while-falling action).
- Inventory: at most one inventory click per tick (move an item to the hotbar or offhand, for totem refills). It goes through the vanilla inventory handler.

Placing blocks and entities (rails, TNT minecart, obsidian, crystals, anchors, cobwebs, water) is just "use item" while looking at a block face. No special actions. Swapping chestplate and elytra uses the vanilla right-click-to-equip from the hotbar.

### 3. Teachers

Each teacher is a small Python state machine that reads the **same fair observation** and emits the **same actions** as the brain. Their games can then be copied directly. Teachers are also opponents in the self-play mix. Every teacher ships with a self-check: run in an arena, it lands its combo at least most of the time against a standing target.

### 4. Training stages

1. **Imitation.** The brain copies the teachers on their drills (behavior cloning).
2. **Drills with RL.** One drill per combo, with step rewards for each milestone, such as launch, height reached, then smash landed. PPO, with a pull toward the imitation policy that fades over time so skills aren't lost early.
3. **Self-play league.** Fights against current and older versions of the brain plus the teachers. Kits are drawn from the three factions, team sizes grow from 1v1 to 5v5, and maps are drawn at random. The reward is mostly the outcome (win or loss, team kills), with a little shaping (damage dealt and taken). About a fifth of the time is still spent on drills, to cover the third anti-goal.

Hyperparameters, network sizes and exact reward weights are left to the builder.

### 5. Combos to drill

Every combo has a reward drill. The ones marked **T** also get a teacher. The steps come from community guides and still need testing in 1.21.11. That's what each teacher's self-check is for.

| Group | Combo | |
|---|---|---|
| Basics | Falling crit, sprint-reset (w-tap) knockback, strafing, shield blocking, axe hit to disable a shield | T |
| Mace | Wind charge self-launch, then smash | T |
| Mace | Wind Burst chain (smash, launched up, smash again) | |
| Mace | Stun-slam: axe disables the shield, then mace on the next possible tick | T |
| Air | Elytra and firework approach, swap elytra for chestplate in the air, mace dive | T |
| Air | Ender pearl with a wind charge, then mace | T |
| Spear | Velocity charge, Lunge jab to close distance, spear into a mace swap | T |
| Spear | Charge on horseback | |
| Explosives | Place rails and a TNT minecart, set it off with a Flame (Piercing) crossbow | T |
| Explosives | End crystal placing and detonation | T |
| Explosives | Respawn anchor charge and detonation (outside the Nether only) | |
| Defense | Totem refill to offhand, golden apples, pearl escape, wind charge to knock an attacker away, cobweb or water against a mace | T (totem refill) |

### 6. Faction kits (the designer's proposal)

The owner chose different kits. The contents below are the designer's call and the owner can change them. Every faction has full armor, totems and golden apples.

- **Overworld (ground army):** sword, axe, shield, mace (Breach) with wind charges, spear (Lunge) and a horse, crossbow (Flame, Piercing, Quick Charge), rails and TNT minecarts, cobwebs, water bucket.
- **Nether (attackers):** netherite armor, axe and mace (Density) for stun-slam, fire resistance potions, respawn anchors and glowstone (which explode in the Overworld and End, where the Nether attacks), Flame crossbow, ender pearls.
- **End (air army):** elytra and chestplate, fireworks, mace (Wind Burst), end crystals and obsidian, lots of ender pearls, wind charges, spear.

**Leaders (owner's decision).** Each faction has a leader bot, run by the same shared brain, carrying a signature set. The weapons are the owner's. Which leader belongs to which faction is the designer's reading of the order they were given in, and the owner should confirm it:

| Faction | Leader's signature set |
|---|---|
| Overworld | Elytra + mace (elytra and chestplate swap, mace dive) |
| Nether | Wind charge + spear + mace |
| End | TNT minecart + crossbow with Flame and Piercing |

The leader's kit is the faction kit plus the signature set. The three signature combos each have a teacher (section 5), so all three are covered by milestones 2 to 4.

### 7. Replays

Every evaluation fight writes a replay: per tick, every player's position, velocity, look, pose flags (sneaking, flying, blocking, swinging), held items, armor, health, plus every dynamic entity and an event list (hit, crit, smash, totem pop, explosion, death). The format is JSON lines. Converting replays into the Blender pipeline's input (today `demo/fight.py`'s per-tick snapshots) is project 3.

### 8. Measuring progress

- An Elo rating across brain versions and teachers, updated from league games.
- Success rate per drill.
- How often each combo appears in free fights, and how often it lands. This guards against the fourth anti-goal: a combo used often but landing rarely is a red flag.
- Watching replays and fighting the bots in person.

**What "wins" means (designer's call).** Goal 1 is judged in **mirror matches**, where both sides have the same kit, once for each faction kit. The brain wins if it takes at least 60% of 200 fights against each teacher and against the version from one milestone earlier. Cross-faction fights are reported as a 3×3 win-rate table. A lopsided matchup there doesn't fail goal 1. Balancing the kits belongs to project 2. Goal 3 uses the same 60%-of-200 bar, in team fights against the previous version.

## Milestones

0. **Speed spike (go/no-go).** The mod with two fake players in lockstep, random actions, many arenas. Measure ticks per second for the whole system. Training time estimates come from this number. The owner has no deadline and no cloud budget, so this is a planning gate, not a deadline (designer's call). From the measured speed, estimate how long each later milestone takes on the laptop. If any milestone comes out longer than about a month of overnight runs, first speed up the server (fewer loaded chunks, smaller arenas, more arenas per world). If that isn't enough, split the milestone into smaller drill sets. No milestone is dropped.
1. **Basics 1v1.** Sword, axe, shield, crit, w-tap. The brain beats the basics teacher.
2. **Mace.** Wind charge launch and stun-slam.
3. **Air and spear.** Pearl + wind charge, elytra dive, spear combos.
4. **Explosives.** TNT minecart + Flame crossbow, crystals, anchors.
5. **Teams and factions.** 2v2 up to 5v5 with all three faction kits.

## Where it lives

A new top-level `bots/` folder:
- `bots/mod/`: the Fabric mod (Gradle, Java 21)
- `bots/train/`: the trainer, brain, league and replay writer (Python)
- `bots/teachers/`: one file per teacher, each with its self-check
- `bots/arenas/`: arena templates

Run outputs (checkpoints, replays, logs) go in a git-ignored `bots/runs/`.

## Left to the builder

The bridge protocol, network sizes and hyperparameters, reward weights, the exact turn-speed cap, whether to build on Carpet or write our own fake player, the arena template format, and the number of arenas per server (set by the milestone 0 measurement).
