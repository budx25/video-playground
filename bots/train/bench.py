"""Speed benchmark: python -m train.bench  ->  runs/bench.json and a printed table."""
import json
import time
import traceback
from pathlib import Path

import numpy as np

from train import server
from train.env import BotEnv, zero_actions

CONFIGS = [(1, 2), (4, 2), (16, 2), (32, 2), (64, 2), (8, 10)]  # (arenas, bots per arena); last is 5v5
WARMUP, STEPS, EPISODE_TICKS = 200, 3000, 600
OUT = Path(__file__).resolve().parents[1] / "runs" / "bench.json"


def random_actions(rng, n):
    a = zero_actions(n)
    a["forward"] = rng.integers(-1, 2, n)
    a["strafe"] = rng.integers(-1, 2, n)
    for bit in (1, 2, 4, 8, 16, 32):  # jump, sneak, sprint, attack, elytra, swap offhand
        a["flags"] |= (rng.random(n) < 0.1).astype("u1") * bit
    r = rng.random(n)
    a["use"] = np.where(r < 0.05, 1, np.where(r < 0.10, 2, 0))
    a["hotbar"] = np.where(rng.random(n) < 0.05, rng.integers(0, 9, n), -1)
    a["dyaw"] = rng.uniform(-20, 20, n)
    a["dpitch"] = rng.uniform(-20, 20, n)
    return a


def run_config(env_factory, n_arenas, bots, warmup=WARMUP, steps=STEPS, seed=0):
    """env_factory(n_arenas, slots) -> BotEnv context manager. bots = bots per arena, split into two teams."""
    rng = np.random.default_rng(seed)
    slots = [(i % 2, "overworld_army") for i in range(bots)]
    with env_factory(n_arenas, slots) as env:
        died = env.layout["ev_died"]
        age = np.zeros(n_arenas, dtype=int)
        reset = np.ones(n_arenas, dtype=bool)
        timings, py_ms = [], 0.0
        t_start = None
        for i in range(warmup + steps):
            if i == warmup:
                t_start = time.perf_counter()
            t0 = time.perf_counter()
            actions = random_actions(rng, n_arenas * bots)
            result = env.step(actions, reset)
            age = np.where(reset, 0, age) + 1
            dead = result.obs[:, died].reshape(n_arenas, bots).max(axis=1) > 0
            reset = dead | (age >= EPISODE_TICKS)
            if i >= warmup:
                timings.append(result.timings)
                py_ms += (time.perf_counter() - t0) * 1e3 - sum(result.timings)
        wall = time.perf_counter() - t_start
    m = np.mean(timings, axis=0)
    return {
        "ticks_per_s": steps / wall, "bot_steps_per_s": steps * n_arenas * bots / wall,
        "ms_actions": float(m[0]), "ms_tick": float(m[1]), "ms_obs": float(m[2]),
        "ms_python": max(py_ms / steps, 1e-6),  # step wall time minus the server's own three timings (includes socket)
    }


def main():
    results = []
    proc = server.launch()
    try:
        for n_arenas, bots in CONFIGS:
            entry = {"arenas": n_arenas, "bots_per_arena": bots}
            try:
                entry.update(run_config(lambda n, s: BotEnv(n, s, launch=False), n_arenas, bots))
            except BaseException as e:  # a crash or timeout is a result, not the end of the run
                if isinstance(e, KeyboardInterrupt):
                    raise
                entry["failed"] = f"{type(e).__name__}: {e}"
                traceback.print_exc()
                server.stop(proc)
                proc = server.launch()
            results.append(entry)
            print(entry, flush=True)
            OUT.parent.mkdir(exist_ok=True)
            OUT.write_text(json.dumps(results, indent=2))
    finally:
        server.stop(proc)
    print(f"{'arenas':>6} {'bots':>5} {'tick/s':>8} {'bot-steps/s':>12} {'act':>6} {'tick':>7} {'obs':>6} {'py':>6}")
    for r in results:
        if "failed" in r:
            print(f"{r['arenas']:>6} {r['bots_per_arena']:>5} FAILED {r['failed']}")
        else:
            print(f"{r['arenas']:>6} {r['bots_per_arena']:>5} {r['ticks_per_s']:8.1f} {r['bot_steps_per_s']:12.0f} "
                  f"{r['ms_actions']:6.2f} {r['ms_tick']:7.2f} {r['ms_obs']:6.2f} {r['ms_python']:6.2f}")


if __name__ == "__main__":
    main()
