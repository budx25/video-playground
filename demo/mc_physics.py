"""Minecraft Java player movement, one step per game tick (20 per second).

Units: blocks and blocks/tick. The world is a 1D lane along +x: `top(col)` gives the
surface height of the column whose block is centred on integer `col`.
Run this file directly for the self-check and the demo scenario's event log.
"""
import math

TPS = 20
GRAVITY = 0.08
DRAG_Y = 0.98
JUMP_V = 0.42
GROUND_FRICTION = 0.6 * 0.91      # normal block slipperiness * 0.91
AIR_DRAG = 0.91
WALK_SPEED = 0.1                  # movement-speed attribute; ground accel equals it on normal blocks
SPRINT_MULT = 1.3
AIR_ACCEL = 0.02
INPUT = 0.98                      # forward input is scaled by 0.98
SPRINT_JUMP_BOOST = 0.2
HALF_WIDTH = 0.3                  # player hitbox is 0.6 wide
EPS = 1e-4


class Body:
    def __init__(self, x, z):
        self.x, self.z = x, z
        self.vx = self.vz = 0.0
        self.on_ground = True
        self.facing = 1
        self.limb_swing = 0.0      # LivingEntity limb animation state
        self.limb_amount = 0.0
        self.swing_tick = -1       # attack arm swing, counts 0..5

    def columns(self, x=None):
        x = self.x if x is None else x
        return range(math.floor(x - HALF_WIDTH + 0.5), math.floor(x + HALF_WIDTH + 0.5) + 1)


def knockback(b, direction, strength):
    """LivingEntity.knockback: halve velocity, push away, pop up if grounded."""
    b.vx = b.vx / 2 + direction * strength
    if b.on_ground:
        b.vz = min(0.4, b.vz / 2 + 0.4)


def tick(b, top, forward=0, sprint=False, jump=False):
    if forward:
        b.facing = 1 if forward > 0 else -1
    sprint = sprint and forward != 0           # forward is a world direction (+1 / -1) on this lane
    grounded = b.on_ground
    if jump and grounded:
        b.vz = JUMP_V
        if sprint:
            b.vx += SPRINT_JUMP_BOOST * b.facing
    mult = SPRINT_MULT if sprint else 1.0
    accel = (WALK_SPEED if grounded else AIR_ACCEL) * mult * INPUT
    b.vx += accel * forward
    prev_x = b.x

    # vertical move, then horizontal (Minecraft resolves Y first)
    b.z += b.vz
    floor = max(top(c) for c in b.columns())
    if b.z <= floor:
        b.z, b.vz, b.on_ground = floor, 0.0, True
    else:
        b.on_ground = False

    nx = b.x + b.vx
    for c in b.columns(nx):
        if top(c) > b.z + EPS:           # a full block can't be stepped up (step height 0.6)
            edge = c - 0.5 - HALF_WIDTH - EPS if b.vx > 0 else c + 0.5 + HALF_WIDTH + EPS
            nx = min(nx, edge) if b.vx > 0 else max(nx, edge)
            b.vx = 0.0
    b.x = nx
    if b.on_ground and b.z > max(top(c) for c in b.columns()) + EPS:
        b.on_ground = False               # walked off an edge

    b.vz = (b.vz - GRAVITY) * DRAG_Y
    b.vx *= GROUND_FRICTION if grounded else AIR_DRAG

    # limb animation (LivingEntity.updateLimbs)
    speed = min(abs(b.x - prev_x) * 4.0, 1.0)
    b.limb_amount += (speed - b.limb_amount) * 0.4
    b.limb_swing += b.limb_amount
    if b.swing_tick >= 0:
        b.swing_tick = b.swing_tick + 1 if b.swing_tick < 5 else -1


def limb_angles(b):
    """Model pose in radians: (right_leg, left_leg, right_arm, left_arm), as in HumanoidModel."""
    s, a = b.limb_swing * 0.6662, b.limb_amount
    leg = math.cos(s) * 1.4 * a
    arm = math.cos(s + math.pi) * 2.0 * a * 0.5
    ra = arm
    if b.swing_tick >= 0:                 # attack swing over 6 ticks
        p = (b.swing_tick + 1) / 6
        ra = -math.sin(math.sqrt(p) * math.pi) * 1.6
    return leg, -leg, ra, -arm


# --- demo course and scenario -------------------------------------------------
COURSE = {}
for c in range(-12, 63):
    COURSE[c] = (4 if c <= 14 else 5 if c <= 22 else 1 if c <= 24 else 5 if c <= 33
                 else 2 if c <= 45 else 3 if c <= 47 else 4)


def course_top(c):
    return COURSE.get(c, 4) - 0.5        # blocks centred on integer z, stacked from 0


def wants_jump(b, top):
    """Auto-jump: a wall ahead, or a pit ahead with same-height ground beyond it."""
    if not b.on_ground:
        return False
    ahead = math.floor(b.x + 0.5) + b.facing
    near_edge = abs((ahead - 0.5 * b.facing) - b.x) < 0.9
    if not near_edge:
        return False
    if top(ahead) > b.z + EPS:
        return True
    if top(ahead) < b.z - 1.5:
        return any(abs(top(ahead + i * b.facing) - b.z) < EPS for i in range(1, 4))
    return False


def run_demo(ticks=600):
    red, blue = Body(2.0, course_top(2)), Body(-8.0, course_top(-8))
    frames, events = [], []
    hit_tick = land_tick = None
    for t in range(ticks):
        # red
        if t < 60:
            r_in = (0, False)
        elif t < 120:
            r_in = (1, False)
        elif hit_tick is None:
            r_in = (1, True) if red.x < 31.6 else (0, False)
        elif land_tick is None or t < land_tick + 20:
            r_in = (0, False)
        else:
            r_in = (1, True) if red.x < 56 else (0, False)
        # blue
        if t < 230:
            b_in = (0, False)
        elif hit_tick is None:
            b_in = (1, True)
            if red.x - blue.x < 2.4 and abs(red.z - blue.z) < 1:
                hit_tick = t
                blue.swing_tick = 0
                knockback(red, 1, 0.4)
                knockback(red, 1, 0.5)     # sprint-attack bonus
                blue.vx *= 0.6
                events.append((t, "hit", round(red.x, 2)))
        elif t < hit_tick + 40:
            b_in = (0, False)
        else:
            b_in = (1, False) if blue.x < 50 else (0, False)

        was_air = not red.on_ground
        for b, (fwd, spr) in ((red, r_in), (blue, b_in)):
            j = fwd != 0 and wants_jump(b, course_top)
            if j:
                events.append((t, "jump red" if b is red else "jump blue", round(b.x, 2)))
            tick(b, course_top, fwd, spr, j)
        if t >= 540:
            red.facing = -1                # turns round to face blue
        if hit_tick is not None and land_tick is None and was_air and red.on_ground:
            land_tick = t
            events.append((t, "red lands", round(red.x, 2)))
        frames.append(tuple((b.x, b.z, b.facing, *limb_angles(b)) for b in (red, blue)))
    return frames, events


def _self_check():
    flat = lambda c: 0.0
    b = Body(0, 0)
    peak = 0.0
    tick(b, flat, jump=True)
    for _ in range(20):
        peak = max(peak, b.z)
        tick(b, flat)
    assert abs(peak - 1.2522) < 0.001, peak
    for speed_in, want in ((False, 4.317), (True, 5.612)):
        b = Body(0, 0)
        for _ in range(60):
            tick(b, flat, forward=1, sprint=speed_in)
        x0 = b.x
        tick(b, flat, forward=1, sprint=speed_in)
        assert abs((b.x - x0) * TPS - want) < 0.01, (b.x - x0) * TPS


if __name__ == "__main__":
    _self_check()
    print("self-check ok: jump 1.2522 blocks, walk 4.317 m/s, sprint 5.612 m/s")
    frames, events = run_demo()
    for e in events:
        print(e)
    print("red end x", round(frames[-1][0][0], 2), "blue end x", round(frames[-1][1][0], 2))
