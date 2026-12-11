"""Timing plan for the 15 s duel: game ticks -> video frames, with slow motion, freezes and the shot list.

Pure Python (no bpy), shared by build_combat.py (Blender) and make_combat_post.py (HUD, effects, sound).
60 fps video, everything animated on ones.
"""
import fight

FPS, SECONDS = 60, 15
N = FPS * SECONDS
TICKS = 200                                          # simulated; the video ends at END_TICK
END_TICK = 185
DUEL = fight.run(TICKS)
EVENTS = DUEL.events
SNAP = DUEL.frames                                   # SNAP[t] = state after game tick t

# sim speed per segment, as (until tick, speed): 1.0 = real time. Mostly full speed, short slow-motion punches.
SEGMENTS = [(14, 0.6), (27, 1.1), (33, 0.3), (43, 1.1), (47, 0.3), (55, 1.1), (57, 0.4), (86, 1.1), (90, 0.4),
            (99, 1.1), (105, 0.35), (124, 1.1), (128, 0.3), (129, 1.0), (132, 0.4), (145, 1.1), (150, 0.2),
            (160, 0.35), (END_TICK, None)]          # None: fills to 15 s
FREEZE = {66: 8, 78: 6, 127: 8, 150: 16}             # hit-stop: video frames held on that tick
RAMP = 1.0                                           # speed changes ease over +-1 tick instead of snapping


def _speed(s, last_speed):
    speeds = [sp if sp is not None else last_speed for _, sp in SEGMENTS]
    k = next((i for i, (until, _) in enumerate(SEGMENTS) if s < until), len(SEGMENTS) - 1)
    v = speeds[k]
    for i, (until, _) in enumerate(SEGMENTS[:-1]):   # blend across each boundary
        if abs(s - until) < RAMP:
            u = (s - (until - RAMP)) / (2 * RAMP)
            u = u * u * (3 - 2 * u)
            v = speeds[i] + (speeds[i + 1] - speeds[i]) * u
    return v


def _times():
    def run(last_speed):
        out, s, held = [], 0.0, set()
        while len(out) < N:
            for tk, n in FREEZE.items():
                if tk not in held and s >= tk:
                    held.add(tk)
                    out.extend([float(tk)] * n)
            out.append(s)
            s += _speed(s, last_speed) * 20 / FPS
        return out[:N], s
    lo, hi = 0.05, 3.0                               # last segment's speed so tick END_TICK lands on the last frame
    for _ in range(40):
        mid = (lo + hi) / 2
        _, end = run(mid)
        lo, hi = (mid, hi) if end < END_TICK else (lo, mid)
    times, _ = run(hi)
    return [min(t, END_TICK) for t in times], hi


TIMES, END_SPEED = _times()                          # TIMES[f] = sim tick shown on video frame f (0-based)


def frame_of_tick(tick):
    """First video frame (0-based) that shows this tick or later."""
    return next((f for f, s in enumerate(TIMES) if s >= tick), N - 1)


def sec_of_tick(tick):
    return frame_of_tick(tick) / FPS


# shot list: (starts at tick, or at video second if a string "v<sec>"), camera name
SHOTS = [("v0", "wide"), ("v0.45", "ecu_red"), ("v0.75", "ecu_blue"), ("v1.0", "wide_low"),
         (14, "track_blue"), (22, "front_blue"), (27, "low_up_red"), (33, "pov_red"), (39, "overhead"),
         (43, "pearl_blue"), (47, "wide_slam"), (58, "jab_ots"), (66, "impact_jab"), (70, "ots_red"),
         (78, "tumble_blue"), (84, "orbit_launch"), (95, "pov_mid"), (100, "pearl_track"), (105, "wide_teleport"),
         (113, "charge_track"), (124, "charge_hit"), (128, "relaunch_low"), (135, "orbit_air"), (143, "pov_fall"),
         (150, "impact"), (152, "totem_orbit"), (163, "wide_end")]
WHIP_OUT = {"track_blue", "tumble_blue", "pearl_track", "orbit_air", "charge_track"}   # whip-pan into the next cut


def shot_frames():
    """[(first frame, last frame exclusive, name)]"""
    starts = [round(float(k[1:]) * FPS) if isinstance(k, str) else frame_of_tick(k) for k, _ in SHOTS]
    ends = starts[1:] + [N]
    out = [(a, b, name) for a, b, (_, name) in zip(starts, ends, SHOTS)]
    assert all(b > a for a, b, _ in out), out
    return out


def event_frames(kind, who=None):
    return [frame_of_tick(e[0]) for e in EVENTS if e[1] == kind and (who is None or e[2] == who)]


POV_SHOTS = {"pov_red", "pov_mid", "pov_fall"}
SPEED_LINE_SHOTS = {"track_blue", "front_blue", "low_up_red", "orbit_launch", "charge_track", "relaunch_low", "pov_fall"}
HIT_TICKS = sorted(FREEZE)                           # zoom punches and impact frames

if __name__ == "__main__":
    print(f"last segment speed {END_SPEED:.2f}; frames {len(TIMES)}; tick at end {TIMES[-1]:.1f}")
    for a, b, name in shot_frames():
        print(f"{name:13s} {a / FPS:5.2f}-{b / FPS:5.2f}s  ticks {TIMES[a]:6.1f}-{TIMES[b - 1]:6.1f}")
    assert 0.3 < END_SPEED < 1.6 and len(TIMES) == N
    assert all(b >= a for a, b in zip(TIMES, TIMES[1:])), "time must not run backwards"
    print("hits at", [(round(frame_of_tick(e[0]) / FPS, 2), e[2], e[5].get("item")) for e in EVENTS if e[1] == "hit"])
