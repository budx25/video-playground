"""Records a scripted 1v1 in arena 0 with ServerReplay, at real game speed (20 ticks/s).

Shows milestone 0's environment, not learned skill: W-tap sprint hits, a shield block broken by an
axe, a golden apple, sneak-tap sprint resets, knockback and a kill. The replay opens in Replay Mod
or Flashback on a 1.21.11 client.

    python -m train.demo_record        (from bots/)
"""
import math
import os
import time
import zipfile
from pathlib import Path

import numpy as np

from . import protocol as P
from .env import BotEnv, zero_actions
from .server import RUN_DIR

NAME = "pvpbots_demo"
REPLAY_MODS = RUN_DIR / "replay-mods"
OUT_DIR = RUN_DIR / "recordings" / "chunks" / NAME
MAX_TICKS = 1200


def _aim(o, layout, target_xz):
    """dyaw, dpitch that turn a bot towards target_xz (blocks from arena centre), level gaze."""
    x, _, z = o[layout["self_pos"]]
    s, c = o[layout["self_yaw_sincos"]]
    want = math.degrees(math.atan2(-(target_xz[0] - x), target_xz[1] - z))
    dyaw = (want - math.degrees(math.atan2(s, c)) + 180) % 360 - 180
    return dyaw, -o[layout["self_pitch"]][0] * 90


class Fighter:
    """A little hand-written combo bot: W-tap sprint hits, optional shield, axe and golden apple."""

    def __init__(self, shield_until=0, axe_breaker=False, gapple_below=0.0, reset="wtap"):
        self.shield_until, self.axe_breaker, self.gapple_below, self.reset = shield_until, axe_breaker, gapple_below, reset
        self.tap = 0          # ticks left with forward released (W-tap) or sneak held (sneak-tap)
        self.eating = 0
        self.ate = False
        self.blocked_hits = 0

    def act(self, t, o, layout, enemy_xz, enemy_blocking):
        a = zero_actions(1)[0]
        a["dyaw"], a["dpitch"] = _aim(o, layout, enemy_xz)
        x, _, z = o[layout["self_pos"]]
        dist = math.hypot(enemy_xz[0] - x, enemy_xz[1] - z)
        if self.eating:                                    # hold use on the golden apple, back off
            self.eating -= 1
            a["forward"], a["use"] = -1, (1 if self.eating else 2)
            if not self.eating:
                a["hotbar"] = 0
            return a
        if not self.ate and o[layout["self_health"]][0] < self.gapple_below:
            self.ate, self.eating = True, 34
            a["hotbar"], a["use"], a["forward"] = 8, 1, -1
            return a
        if t < self.shield_until:                          # strafe behind the shield
            a["use"], a["strafe"] = 1, (1 if (t // 30) % 2 else -1)
            return a
        if t == self.shield_until and self.shield_until:
            a["use"] = 2
        a["forward"], a["flags"] = 1, P.SPRINT
        if self.tap:
            self.tap -= 1
            if self.reset == "wtap":
                a["forward"], a["flags"] = 0, 0
            else:
                a["flags"] = P.SNEAK
        hotbar = 1 if (self.axe_breaker and enemy_blocking and self.blocked_hits >= 2) else 0
        a["hotbar"] = hotbar
        if dist < 2.9 and o[layout["self_attack_strength"]][0] > 0.95:
            a["flags"] |= P.ATTACK
            if enemy_blocking:
                self.blocked_hits += 1
            self.tap = 1
        return a


def main():
    jars = sorted(REPLAY_MODS.glob("*.jar"))
    if len(jars) < 2:
        raise SystemExit(f"put ServerReplay and fabric-language-kotlin jars in {REPLAY_MODS}")
    os.environ["PVPBOTS_ADD_MODS"] = ";".join(str(j) for j in jars)
    before = set(OUT_DIR.glob("*.mcpr")) if OUT_DIR.exists() else set()

    fighters = [Fighter(axe_breaker=True, reset="wtap"),
                Fighter(shield_until=140, gapple_below=0.45, reset="sneak")]
    with BotEnv(1, [(0, "overworld_army"), (1, "nether_army")]) as env:
        L = env.layout
        other = L["others"].start
        print("replay start ->", env.command(f"replay start chunks around 0 0 radius 3 in minecraft:overworld named {NAME}"))
        obs = env.step(zero_actions(2)).obs
        dead_at = None
        for t in range(MAX_TICKS):
            start = time.monotonic()
            acts = zero_actions(2)
            for i, f in enumerate(fighters):
                j = 1 - i
                enemy_xz = obs[j, L["self_pos"]][[0, 2]]
                enemy_blocking = obs[i, other + 1] > 0 and obs[i, other + 14] > 0   # visible and blocking
                acts[i] = f.act(t, obs[i], L, enemy_xz, enemy_blocking)
            obs = env.step(acts).obs
            died = obs[:, L["ev_died"]].ravel()
            if dead_at is None and died.any():
                dead_at = t
            if dead_at is not None and t - dead_at > 60:
                break
            time.sleep(max(0.0, 0.05 - (time.monotonic() - start)))
        print(f"fight over at tick {t}; health:", obs[:, L["self_health"]].ravel() * 20)
        print("replay stop ->", env.command(f"replay stop chunks named {NAME}"))
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:                 # keep ticking while ServerReplay writes the file
            env.step(zero_actions(2))
            new = set(OUT_DIR.glob("*.mcpr")) - before if OUT_DIR.exists() else set()
            if new:
                path = max(new, key=lambda p: p.stat().st_mtime)
                time.sleep(2)
                break
            time.sleep(0.05)
        else:
            raise SystemExit(f"no .mcpr appeared in {OUT_DIR}")
    with zipfile.ZipFile(path) as z:                       # self-check: a readable Replay Mod archive
        names = z.namelist()
        assert "metaData.json" in names and "recording.tmcpr" in names, names
        print(z.read("metaData.json").decode()[:300])
    print("replay:", path)


if __name__ == "__main__":
    main()
