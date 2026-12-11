"""Finish the duel: HUD on Red's POV shots, speed lines, impact frames on the hit-stops, sound, encode.

Everything is timed from combat_plan.py, the same plan build_combat.py animated, so cuts and sounds line up.
Usage (after rendering Demo_Combat): python demo/make_combat_post.py  -> demo/combat.mp4
"""
import math
import random
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import combat_plan as plan
import fight
import make_hud
import make_sfx

DEMO = Path(__file__).resolve().parent
OUT = DEMO / "render/Demo_Combat_post"
OUT.mkdir(parents=True, exist_ok=True)
FPS, N = plan.FPS, plan.N
SHOTS = plan.shot_frames()
rng = random.Random(3)


# --- HUD: Red's hotbar (mace selected, wind charges in the off hand) and real hearts per POV shot -------------
def red_hud(hp):
    icons = [make_hud.item(n) for n in ("mace", "wind_charge", "golden_apple", "cooked_beef", "water_bucket",
                                        "ender_pearl")]
    icons.append(make_hud.iso_block(make_hud.B("oak_planks"), make_hud.B("oak_planks"), make_hud.B("oak_planks")))
    return make_hud.draw(icons, selected=0, hp=hp, offhand=make_hud.item("wind_charge"))


huds = []
for a, b, name in SHOTS:
    if name in plan.POV_SHOTS:
        hp = plan.SNAP[int(plan.TIMES[a])]["red"]["hp"]
        path = OUT / f"hud_{name}.png"
        red_hud(hp).save(path)
        huds.append((a, b, path, hp))


# --- speed lines: radial streaks with a clear centre, three variants swapped every 4 frames (15 a second) ---------------------------
def speed_lines(seed):
    r = random.Random(seed)
    im = Image.new("RGBA", (1280, 720))
    d = ImageDraw.Draw(im)
    cx, cy = 640, 360
    for _ in range(140):
        a = r.uniform(0, 2 * math.pi)
        r0 = r.uniform(330, 520)
        r1 = r0 + r.uniform(250, 600)
        w = r.choice((1, 2, 2, 3, 5))
        d.line([(cx + math.cos(a) * r0 * 1.25, cy + math.sin(a) * r0 * 0.8),
                (cx + math.cos(a) * r1 * 1.25, cy + math.sin(a) * r1 * 0.8)], fill=(255, 255, 255, r.randint(90, 190)), width=w)
    return im


lines = []
for k in range(3):
    path = OUT / f"speed_{k}.png"
    speed_lines(k).save(path)
    lines.append(path)
speed_ranges = [(a, b) for a, b, name in SHOTS if name in plan.SPEED_LINE_SHOTS]

# --- impact frames on the hit-stops: inverted, then stark black and white ------------------------------------
# 60 fps: each impact frame is held 3 frames (~1/20 s) so it reads; the smash alternates twice
H = 3
f_jab, f_wind, f_charge, f_smash = (plan.frame_of_tick(t) for t in (66, 78, 127, 150))
hold = lambda f0: list(range(f0, f0 + H))
negate = hold(f_jab) + hold(f_wind) + hold(f_charge) + hold(f_smash) + hold(f_smash + 2 * H)
stark = hold(f_jab + H) + hold(f_charge + H) + hold(f_smash + H) + hold(f_smash + 3 * H)
flash = [f + k for f in (plan.frame_of_tick(e[0]) for e in plan.EVENTS if e[1] == "teleport") for k in range(H)]


# --- sound: the game's own sounds, placed on the video frame of each event ------------------------------------
def sec(tick):
    return plan.frame_of_tick(tick) / FPS


track = np.zeros(int(plan.SECONDS * make_sfx.RATE), np.float32)
pos = lambda who, t: (plan.SNAP[t][who]["x"], plan.SNAP[t][who]["z"])
move, nxt = {"red": 0.0, "blue": 0.0}, {"red": 1, "blue": 1}
for t in range(1, len(plan.SNAP)):
    for who in ("red", "blue"):
        (x, z), (px, pz) = pos(who, t), pos(who, t - 1)
        move[who] += math.hypot(x - px, z - pz) * 0.6           # Entity.move step distance
        if move[who] > nxt[who] and z <= fight.GROUND + 1e-6:
            nxt[who] = int(move[who]) + 1
            make_sfx.play(track, "block.gravel.step", sec(t), 0.3)   # the trail: gravel / coarse dirt / podzol

SOUNDS = {"spear_charge": [("item.spear.use", 1.0)],
          "throw_wind_charge": [("entity.wind_charge.throw", 0.8)],
          "wind_burst": [("entity.wind_charge.wind_burst", 1.0)],
          "throw_ender_pearl": [("entity.ender_pearl.throw", 0.8)],
          "teleport": [("entity.player.teleport", 1.0)]}
for t, kind, who, x, z, info in plan.EVENTS:
    for ev, vol in SOUNDS.get(kind, []):
        make_sfx.play(track, ev, sec(t), vol)
    if kind == "hit" and info["item"].startswith("diamond_spear"):
        make_sfx.play(track, "item.spear.attack", sec(t))
        make_sfx.play(track, "entity.player.attack.knockback", sec(t))   # it was a sprint hit
    if kind == "hit" and info["item"] == "mace":
        make_sfx.play(track, "entity.player.attack.crit" if info["crit"] else "entity.player.attack.strong", sec(t))
    if kind == "smash":
        make_sfx.play(track, "item.mace.smash_air" if info["target_airborne"]
                      else "item.mace.smash_ground_heavy" if info["heavy"] else "item.mace.smash_ground", sec(t))
    if kind == "hurt":
        make_sfx.play(track, "entity.player.hurt", sec(t), 1.0, (rng.random() - rng.random()) * 0.2 + 1.0)
    if kind == "land" and info["fall"] > 3:
        make_sfx.play(track, "block.gravel.step", sec(t), 0.8)   # shortcut: no damage, so no fall sound; a heavy step
    if kind == "totem":
        # edit choice: the totem rings out after the smash's hit-stop, not on the same frame
        make_sfx.play(track, "item.totem.use", (plan.frame_of_tick(t) + plan.FREEZE[150]) / FPS)
peak = float(np.abs(track).max())
assert peak > 0
track *= 0.89 / peak
wav = OUT / "combat_sfx.wav"
with wave.open(str(wav), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(make_sfx.RATE)
    w.writeframes((track * 32767).astype("<i2").tobytes())

# --- ffmpeg graph ------------------------------------------------------------------------------------------------
eqs = lambda fs: "+".join(f"eq(n,{f})" for f in fs) or "0"
inputs = ["-framerate", str(FPS), "-i", str(DEMO / "render/Demo_Combat/%04d.png")]
for p in [h[2] for h in huds] + lines:
    inputs += ["-loop", "1", "-framerate", str(FPS), "-t", str(plan.SECONDS), "-i", str(p)]
inputs += ["-i", str(wav)]
contrast = "clip((val-128)*2.6+148\\,0\\,255)"     # this ffmpeg build has no eq filter: lutrgb instead
brighten = "clip(val+115\\,0\\,255)"
g = [f"[0:v]negate=enable='{eqs(negate)}',hue=s=0:enable='{eqs(stark)}',"
     f"lutrgb=r={contrast}:g={contrast}:b={contrast}:enable='{eqs(stark)}',"
     f"lutrgb=r={brighten}:g={brighten}:b={brighten}:enable='{eqs(flash)}'[v0]"]
last, idx = "v0", 1
for k in range(3):
    on = "+".join(f"between(n,{a},{b - 1})" for a, b in speed_ranges)
    g.append(f"[{last}][{1 + len(huds) + k}:v]overlay=enable='({on})*eq(mod(floor(n/4),3),{k})'[s{k}]")
    last = f"s{k}"
for i, (a, b, _, _) in enumerate(huds):
    g.append(f"[{last}][{1 + i}:v]overlay=enable='between(n,{a},{b - 1})'[h{i}]")
    last = f"h{i}"
g.append(f"[{last}]format=yuv420p[vout]")
audio_idx = 1 + len(huds) + 3
cmd = [make_sfx.FFMPEG, "-v", "error", "-y", *inputs, "-filter_complex", ";".join(g),
       "-map", "[vout]", "-map", f"{audio_idx}:a", "-c:v", "h264_mf", "-b:v", "16M", "-c:a", "aac", "-b:a", "192k",
       "-frames:v", str(N), str(DEMO / "combat.mp4")]
subprocess.run(cmd, check=True)
print("combat.mp4 written;", f"HUD shots {[(round(a / FPS, 2), round(b / FPS, 2), hp) for a, b, _, hp in huds]};",
      f"impact frames {sorted(negate + stark)}; teleport flash {flash}")
