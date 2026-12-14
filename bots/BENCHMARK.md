# Milestone 0 speed benchmark

Measured with `python -m train.bench` (raw numbers: `bots/runs/bench.json`, not committed).

**Machine:** RTX 3060 Laptop GPU, i5-12500H (16 threads), 24 GB RAM, Windows 11. Server JVM heap 12 GB. GPU use was not measured; the benchmark loop itself does no GPU work.

**Method:** per configuration 200 warm-up steps, then 3000 measured steps, random actions (forward/strafe in {-1,0,1}, each flag 10%, use press/release 5% each, hotbar change 5%, turn U(-20,20) deg). An arena resets when any of its bots dies or after 600 ticks. Times are mean ms per step. `python` is the step wall time minus the server's three timings: Python work (random actions, encoding, decoding) plus the socket round trip. All configurations ran in sequence on one server, and the arenas' forced chunks were not released between them, so each later configuration also carried the loaded chunks of the earlier ones; this biases against the later configurations (8 x 10 ran last). No configuration failed or ran out of memory. Memory use was not measured; the 20 GB limit in the plan is covered by the 12 GB heap cap (an out-of-memory crash would have been recorded as a failed configuration).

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
- **These are upper bounds for the environment alone.** The benchmark loop uses random actions: no policy inference, no PPO or learning step, no GPU work. Real training will be slower by whatever the trainer costs. The `python` column is only Python work (random actions, encoding, decoding) plus the socket round trip. Re-check every hours estimate and the month-limit conclusion below once the trainer exists (milestone 1).
- 1v1 throughput peaks around 16 arenas and drops after that (cause not investigated). More arenas than 16 does not help.

## What dominates

Shares of the step time (tick / actions / obs / python), from the table:

| config | tick | actions | obs | python |
|---|---|---|---|---|
| 16 x 2 | 59% | 22% | 8% | 11.5% |
| 64 x 2 | 72% | 16% | 7% | 5% |
| 8 x 10 | 59% | 23% | 11% | 7% |

The server tick (`ms_tick`) is the largest part everywhere from 16 arenas up. At the best configuration (8 x 10) actions plus obs are about 34% (about 30% at 16 x 2), which is the part of the mod's own code that can be sped up directly. What is inside the tick was not profiled; it is suspected to be vanilla entity and world ticking of the bots, but that is a guess. Python plus socket is a small share at 16+ arenas (5-12%) and larger at 1 and 4 arenas.

Costs I expect inside those numbers but did not isolate (no profiling was done): every arena reset removes bots through `PlayerList.remove`, which saves player data and logs join/leave lines (the server log has a very large number of such lines), and the visibility checks allocate on each call.

## Milestone 0 rule

The training volume a milestone needs is **an assumption, not a measurement**: roughly 100M to 1B bot-steps per combo drill for PPO started from imitation. At 9047 bot-steps/s that is 3 to 31 hours per drill. A month of overnight runs is about 300 hours (roughly 10 hours a night), which is about 9.8 billion bot-steps at this speed. So under this assumption no milestone is past the month limit and no server speed-up is required to proceed. If a later milestone needs 10 billion or more bot-steps, try these first, in order:

1. Stop saving and logging on arena reset (avoid `PlayerList.remove` save and log work, or reuse bots instead of respawning them).
2. Remove per-call allocations in the visibility checks and observation building.
3. Cut the vanilla tick cost: smaller view and simulation distance, no mob spawning, fewer ticking entities and chunks per arena.
4. Run two server processes side by side (the CPU has 16 threads; this assumes the server tick runs on one main thread, which was not checked).
