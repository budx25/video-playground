# Sound effects track for the 30 s demo, timed from the same physics run the animation uses.
#   steps: Entity.move - moveDist += dist * 0.6; a step sound each time it passes the next whole number
#          while on the ground, volume 0.15 (SoundType volume * 0.15). The trail is gravel / coarse dirt /
#          podzol, all of which use the gravel sound type.
#   hit:   sprint attack -> entity.player.attack.knockback, Red takes it -> entity.player.hurt.
#   Listener is Red; other sources fade linearly to silence at 16 blocks (OpenAL linear, volume <= 1).
# Usage: python demo/make_sfx.py  -> demo/sfx.wav
import glob
import json
import os
import math
import random
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

DEMO = Path(__file__).resolve().parent
sys.path.insert(0, str(DEMO))
import mc_physics as mc

MC = Path(sorted(glob.glob(str(DEMO.parent / "assets/minecraft-assets-*/assets/minecraft")))[-1])
FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or str(Path.home() / ".raea/bin/ffmpeg.exe")
RATE, SECONDS = 48000, 30
EVENTS = json.loads((MC / "sounds.json").read_text())
rng = random.Random(7)
_cache = {}


def clip(name):
    if name not in _cache:
        raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(MC / "sounds" / f"{name}.ogg"),
                              "-f", "f32le", "-ac", "1", "-ar", str(RATE), "-"], capture_output=True, check=True).stdout
        _cache[name] = np.frombuffer(raw, np.float32)
    return _cache[name]


def play(track, event, t_sec, volume=1.0, pitch=1.0):
    entry = rng.choice(EVENTS[event]["sounds"])
    if isinstance(entry, str):
        entry = {"name": entry}
    s = clip(entry["name"])
    p = pitch * entry.get("pitch", 1.0)
    if p != 1.0:                                       # OpenAL pitch = playback speed
        s = np.interp(np.arange(0, len(s) - 1, p), np.arange(len(s)), s).astype(np.float32)
    i = int(t_sec * RATE)
    n = min(len(s), len(track) - i)
    if n > 0:
        track[i:i + n] += s[:n] * volume * entry.get("volume", 1.0)


def grounded(x, z):
    cols = range(math.floor(x - mc.HALF_WIDTH + 0.5), math.floor(x + mc.HALF_WIDTH + 0.5) + 1)
    return abs(z - max(mc.course_top(c) for c in cols)) < 1e-6


def heard(src_x, src_z, lis_x, lis_z):
    return max(0.0, 1.0 - math.hypot(src_x - lis_x, src_z - lis_z) / 16)


def main():
    frames, events = mc.run_demo(SECONDS * mc.TPS)
    track = np.zeros(SECONDS * RATE, np.float32)
    steps = [0, 0]
    move = [0.0, 0.0]
    next_step = [1, 1]
    prev = frames[0]
    for t, cur in enumerate(frames[1:], 1):
        rx, rz = cur[0][:2]
        for who in (0, 1):
            x, z = cur[who][:2]
            px, pz = prev[who][:2]
            move[who] += math.hypot(x - px, z - pz) * 0.6
            if move[who] > next_step[who] and grounded(x, z):
                next_step[who] = int(move[who]) + 1
                steps[who] += 1
                play(track, "block.gravel.step", t / mc.TPS, 0.15 * heard(x, z, rx, rz))
        prev = cur

    for t, kind, x in events:
        if kind == "hit":
            bx, bz = frames[t][1][:2]
            rx, rz = frames[t][0][:2]
            play(track, "entity.player.attack.knockback", t / mc.TPS, heard(bx, bz, rx, rz))
            play(track, "entity.player.hurt", t / mc.TPS, 1.0, (rng.random() - rng.random()) * 0.2 + 1.0)
        elif kind == "red lands":
            # shortcut: landing uses a louder step; vanilla plays a fall sound only for falls that hurt
            play(track, "block.gravel.step", t / mc.TPS, 0.5)

    peak = float(np.abs(track).max())
    assert steps[0] > 20 and steps[1] > 20, steps
    assert any(k == "hit" for _, k, _ in events), "no hit event"
    assert peak > 0, "silent track"
    track *= 0.89 / peak                                   # normalise to -1 dBFS
    with wave.open(str(DEMO / "sfx.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((track * 32767).astype("<i2").tobytes())
    print(f"sfx.wav written: {steps[0]} red steps, {steps[1]} blue steps, events {[(round(t / mc.TPS, 2), k) for t, k, _ in events]}")


if __name__ == "__main__":
    main()
