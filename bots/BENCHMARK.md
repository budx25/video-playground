# Milestone 0 speed benchmark

Measured with `python -m train.bench` (raw numbers: `bots/runs/bench.json`, not committed).

**Machine:** RTX 3060 Laptop GPU, i5-12500H (16 threads), 24 GB RAM, Windows 11. Server JVM heap 12 GB. The GPU is not used by the server.

**Method:** per configuration 200 warm-up steps, then 3000 measured steps, random actions (forward/strafe in {-1,0,1}, each flag 10%, use press/release 5% each, hotbar change 5%, turn U(-20,20) deg). An arena resets when any of its bots dies or after 600 ticks. Times are mean ms per step. `python` is the step wall time minus the server's three timings, so it includes the socket round trip and Python work. No configuration failed. Memory was not measured separately (no config hit the 12 GB heap).

| arenas x bots | ticks/s | bot-steps/s | actions ms | tick ms | obs ms | python ms |
|---|---|---|---|---|---|---|
| 1 x 2 | 1139 | 2278 | 0.13 | 0.41 | 0.03 | 0.30 |
| 4 x 2 | 725 | 5802 | 0.29 | 0.69 | 0.10 | 0.30 |
| 16 x 2 | 229 | 7317 | 0.95 | 2.57 | 0.35 | 0.50 |
| 32 x 2 | 103 | 6620 | 1.81 | 6.35 | 0.71 | 0.80 |
| 64 x 2 | 45 | 5758 | 3.53 | 16.09 | 1.50 | 1.11 |
| 8 x 10 (5v5) | 113 | 9047 | 2.02 | 5.20 | 1.00 | 0.62 |

## Result

- **Best configuration: 8 arenas x 10 bots (5v5), 9047 bot-steps/s.** Best 1v1 layout: 16 arenas x 2, 7317 bot-steps/s.
- **100 million bot-steps:** about 3.1 hours at 9047/s; about 3.8 hours at the best 1v1 layout (7317/s).
- 1v1 throughput peaks around 16 arenas and drops after that (the server does the same work per bot but ticks get slower than linearly). More arenas than 16 does not help.

## What dominates

The server tick (`ms_tick`) is the biggest part, roughly 60-70% of each step at 16+ arenas (vanilla entity and world ticking, dominated by the bots' own simulation). Applying actions is next (~13-16%), then Python plus socket (~10-20%, bigger at small sizes), then observation building (~4-5%).

Costs I expect inside those numbers but did not isolate (no profiling was done): every arena reset removes bots through `PlayerList.remove`, which saves player data and logs join/leave lines (the server log had over 2000 such lines), and the visibility checks allocate on each call.

## Milestone 0 rule

The training volume a milestone needs is **an assumption, not a measurement**: roughly 100M to 1B bot-steps per combo drill for PPO started from imitation. At 9047 bot-steps/s that is 3 to 31 hours per drill. A month of overnight runs is about 300 hours (roughly 10 hours a night), which is about 9.8 billion bot-steps at this speed. So under this assumption no milestone is past the month limit and no server speed-up is required to proceed. If a later milestone needs 10 billion or more bot-steps, try these first, in order:

1. Stop saving and logging on arena reset (avoid `PlayerList.remove` save and log work, or reuse bots instead of respawning them).
2. Remove per-call allocations in the visibility checks and observation building.
3. Cut the vanilla tick cost: smaller view and simulation distance, no mob spawning, fewer ticking entities and chunks per arena.
4. Run two server processes side by side (the CPU has 16 threads, the server tick is single-threaded).
