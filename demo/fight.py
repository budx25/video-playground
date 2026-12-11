"""A PvP duel under Minecraft Java rules, one step per game tick (20 per second).

Red:  mace in the main hand, wind charges in the off hand (throwing off-hand keeps the mace cooldown).
Blue: diamond spear in the main hand, ender pearls on the hotbar, totem of undying in the off hand.
Both unarmoured, 20 HP. Lane along x on flat ground (z up), arena centre at x = 0.

Numbers (minecraft.wiki, Java): mace 6 dmg / 0.6 attack speed, smash at fall > 1.5 with +4/+2/+1 per block;
spear jab 4 dmg / 0.95 attack speed / reach 2-4.5, charge = 1.075 x closing speed (b/s), damage from 4.6 b/s,
active after 0.5 s; wind charge 1.5 b/t, burst radius 1.2, knockback x1.22, cooldown 10 ticks, fall damage only
below the burst height; ender pearl 1.5 b/t, gravity 0.03, drag 0.99, 5 dmg on teleport, cooldown 20 ticks.
Attack strength, crits (falling, not sprinting, strength > 0.9) and knockback follow Player.attack.
Run directly for the self-check and the event log.
"""
import math
import mc_physics as mc

GROUND = 0.0
EYE = 1.62
HEIGHT = 1.8
ATTACK_SPEED = {"mace": 0.6, "diamond_spear": 0.95, "ender_pearl": 4.0}
DAMAGE = {"mace": 6.0, "diamond_spear": 4.0, "ender_pearl": 1.0}
REACH = {"mace": (0.0, 3.0), "diamond_spear": (2.0, 4.5)}
SPEAR_CHARGE = (1.075, 10, 4.6, 5.1)             # multiplier, active after ticks, damage from b/s, knockback from b/s
WIND = dict(speed=1.5, radius=1.2, kb=1.22, cooldown=10)
PEARL = dict(speed=1.5, gravity=0.03, drag=0.99, damage=5.0, cooldown=20)


def flat(_c):
    return GROUND


class Fighter(mc.Body):
    def __init__(self, name, x, facing, main, off):
        super().__init__(x, GROUND)
        self.name, self.facing, self.main, self.off = name, facing, main, off
        self.hp, self.hurt, self.invuln = 20.0, 0, 0
        self.fall = 0.0                    # fall distance; for the mace it counts from the apex
        self.burst_y = None                # wind-burst height: fall damage only counts below it
        self.since_attack = 100            # attack strength ticker (reset by attacks and main-hand swaps)
        self.cooldown = {}                 # item -> tick it is usable again
        self.charge_from = None            # spear charge start tick
        self.pitch = 0.0                   # head pitch, + looks up
        self.crouch = False
        self.sprinting = False
        self.off_swing = -1                # off-hand swing, 0..5

    def strength(self):
        period = 20 / ATTACK_SPEED[self.main]
        return min(1.0, (self.since_attack + 0.5) / period)

    def swap(self, item):
        if item != self.main:
            self.main, self.since_attack = item, 0


def box_distance(eye_x, eye_z, f):
    """Distance from a point to a fighter's hitbox (0.6 wide, 1.8 tall) in the lane plane."""
    dx = max(abs(eye_x - f.x) - mc.HALF_WIDTH, 0.0)
    dz = max(f.z - eye_z, 0.0, eye_z - (f.z + HEIGHT))
    return math.hypot(dx, dz)


def ray_hits(f, tgt, reach):
    """The look ray (facing, head pitch) from the eye passes through the target's hitbox within reach."""
    a = math.radians(f.pitch)
    for k in range(1, 46):
        d = reach * k / 45
        x, z = f.x + f.facing * math.cos(a) * d, f.z + EYE + math.sin(a) * d
        if abs(x - tgt.x) <= mc.HALF_WIDTH and tgt.z <= z <= tgt.z + HEIGHT:
            return True
    return False


def mace_bonus(fall):
    if fall <= 1.5:
        return 0.0
    return 4 * min(fall, 3) + 2 * min(max(fall - 3, 0), 5) + max(fall - 8, 0)


class Duel:
    def __init__(self):
        self.red = Fighter("red", -4.0, 1, "mace", "wind_charge")
        self.blue = Fighter("blue", 6.0, -1, "diamond_spear", "totem_of_undying")
        self.t = 0
        self.events = []                   # (tick, kind, who, x, z, info)
        self.projectiles = []              # dicts: kind, owner, x, z, vx, vz, alive
        self.frames = []                   # per tick: fighters' render state + projectiles

    # --- actions -----------------------------------------------------------------
    def log(self, kind, f, **info):
        self.events.append((self.t, kind, f.name if f else None, round(f.x, 2) if f else None,
                            round(f.z, 2) if f else None, info))

    def other(self, f):
        return self.blue if f is self.red else self.red

    def throw(self, f, kind, pitch_deg, direction):
        spec = WIND if kind == "wind_charge" else PEARL
        if self.t < f.cooldown.get(kind, 0):
            return False
        f.cooldown[kind] = self.t + spec["cooldown"]
        a = math.radians(pitch_deg)
        vx, vz = direction * spec["speed"] * math.cos(a), spec["speed"] * math.sin(a)
        vx += f.vx                                   # shooter's movement is added (vertical only when airborne)
        vz += 0.0 if f.on_ground else f.vz
        self.projectiles.append(dict(kind=kind, owner=f, x=f.x, z=f.z + EYE - 0.1, vx=vx, vz=vz, alive=True, age=0))
        if kind == "wind_charge":
            f.off_swing = 0
        else:
            f.swing_tick = 0
        self.log("throw_" + kind, f, pitch=pitch_deg)
        return True

    def damage(self, target, amount, source, kb_dir=0, kb=0.0):
        if target.invuln > 10:
            return False
        if amount >= target.hp and target.off == "totem_of_undying":
            target.hp, target.off = 1.0, None
            self.log("totem", target)
        else:
            target.hp -= amount
        target.hurt, target.invuln = 10, 20
        if kb:
            mc.knockback(target, kb_dir, kb)
        self.log("hurt", target, amount=round(amount, 2), source=source, hp=round(target.hp, 2))
        return True

    def attack(self, f):
        """Player.attack against the other fighter, if it is in reach. Returns True on a hit."""
        tgt = self.other(f)
        lo, hi = REACH[f.main]
        d = box_distance(f.x, f.z + EYE, tgt)
        f.swing_tick = 0
        s = f.strength()
        f.since_attack = 0
        if not (lo <= d <= hi):
            self.log("whiff", f, item=f.main)
            return False
        crit = s > 0.9 and f.fall > 0 and not f.on_ground and not f.sprinting
        dmg = DAMAGE[f.main] * (0.2 + s * s * 0.8) * (1.5 if crit else 1.0)
        smash = f.main == "mace" and f.fall > 1.5
        if smash:
            dmg += mace_bonus(f.fall)
        kb = 0.4 + (0.5 if f.sprinting and s > 0.9 else 0.0)
        direction = 1 if tgt.x > f.x else -1
        self.log("hit", f, item=f.main, damage=round(dmg, 2), crit=crit, smash=smash, fall=round(f.fall, 2),
                 strength=round(s, 2))
        self.damage(tgt, dmg, f.name, direction, kb)
        if f.sprinting and s > 0.9:
            f.sprinting = False                      # a sprint hit ends the sprint
            f.vx *= 0.6
        if smash:
            self.log("smash", f, heavy=f.fall > 5, target_airborne=not tgt.on_ground)
            f.vz, f.fall, f.burst_y = 0.01, 0.0, None   # MaceItem: attacker hangs, fall distance reset
        return True

    def spear_charge_hit(self, f):
        mult, delay, dmg_from, kb_from = SPEAR_CHARGE
        if f.charge_from is None or self.t - f.charge_from < delay:
            return False
        tgt = self.other(f)
        if not ray_hits(f, tgt, REACH["diamond_spear"][1]):
            return False
        closing = (f.vx - tgt.vx) * f.facing * mc.TPS
        if closing < dmg_from:
            return False
        self.log("hit", f, item="diamond_spear_charge", damage=round(mult * closing, 2), closing=round(closing, 2))
        self.damage(tgt, mult * closing, f.name, f.facing, 0.4 if closing >= kb_from else 0.0)
        f.charge_from = None
        return True

    def burst(self, p):
        r = WIND["radius"]
        self.events.append((self.t, "wind_burst", p["owner"].name, round(p["x"], 2), round(p["z"], 2), {}))
        for f in (self.red, self.blue):
            dist = math.hypot(f.x - p["x"], f.z - p["z"]) / (2 * r)
            if dist > 1:
                continue
            dx, dz = f.x - p["x"], f.z + EYE - p["z"]
            n = math.hypot(dx, dz) or 1.0
            k = (1 - dist) * WIND["kb"]
            f.vx += dx / n * k
            f.vz += dz / n * k
            f.on_ground = False
            f.burst_y = p["z"]
            self.log("launched", f, kick=round(k, 3))

    def step_projectiles(self):
        for p in self.projectiles:
            if not p["alive"]:
                continue
            p["age"] += 1
            sub = 4
            for _ in range(sub):                     # sub-steps so a fast projectile can't skip a hitbox
                p["x"] += p["vx"] / sub
                p["z"] += p["vz"] / sub
                hit = None
                for f in (self.red, self.blue):
                    if f is p["owner"] and p["age"] < 3:
                        continue
                    if abs(p["x"] - f.x) <= mc.HALF_WIDTH + 0.125 and f.z <= p["z"] <= f.z + HEIGHT:
                        hit = f
                if hit or p["z"] <= GROUND:
                    p["z"] = max(p["z"], GROUND)
                    p["alive"] = False
                    if p["kind"] == "wind_charge":
                        if hit:
                            self.damage(hit, 1.0, "wind_charge")
                        self.burst(p)
                    else:
                        o = p["owner"]
                        o.x, o.z, o.vx, o.vz = p["x"], max(p["z"], GROUND), 0.0, 0.0
                        o.fall, o.on_ground = 0.0, o.z <= GROUND
                        self.log("teleport", o)
                        o.invuln = 0
                        self.damage(o, PEARL["damage"], "ender_pearl")
                    break
            if abs(p["x"]) > 60 or p["age"] > 200:
                p["alive"] = False                   # flew out of the arena
            if p["kind"] == "ender_pearl" and p["alive"]:
                p["vz"] = (p["vz"] - PEARL["gravity"]) * PEARL["drag"]
                p["vx"] *= PEARL["drag"]

    # --- choreography: each fighter reacts to the other, like a player would --------
    def red_brain(self):
        r, b, t = self.red, self.blue, self.t
        st = getattr(self, "red_state", "wait")
        fwd, jump = 0, False
        to_b = 1 if b.x > r.x else -1
        if st == "wait":
            charging = b.charge_from is not None and t - b.charge_from >= SPEAR_CHARGE[1] - 4
            if charging and abs(b.x - r.x) < 7.0 and self.throw(r, "wind_charge", -90, r.facing):
                jump, st = True, "air1"              # jump and wind charge at the feet on the same tick
        elif st == "air1":
            if r.vz < 0:
                fwd = to_b                           # steer onto blue while falling
                r.pitch = -60
                if box_distance(r.x, r.z + EYE, b) <= 3.0 and r.fall > 1.5 and b.hp > 0:
                    self.attack(r)
            if r.on_ground and t > 40:
                st, self.red_landed = "ground", t
                r.pitch = 0
        elif st == "ground":
            r.facing = to_b
            if getattr(self, "red_jabbed", None) and t >= self.red_jabbed + 5 and r.on_ground:
                aim = math.degrees(math.atan2(b.z + 1.0 - (r.z + EYE - 0.1), abs(b.x - r.x)))
                if self.throw(r, "wind_charge", aim, to_b):
                    st = "regroup"
        elif st == "regroup":
            r.facing = to_b
            if t >= r.cooldown["wind_charge"] - 5:
                st = "rush"
        elif st == "rush":
            fwd, r.sprinting = to_b, True
            if abs(b.x - r.x) < 7.0 and r.on_ground and self.throw(r, "wind_charge", -90, r.facing):
                jump, st = True, "air2"
        elif st == "air2":
            r.sprinting = False                      # w-tap in the air: a falling, non-sprint hit is a crit
            fwd = to_b if abs(b.x - r.x) > 0.6 else 0
            r.pitch = -70 if r.vz < 0 else -20
            if r.vz < 0 and box_distance(r.x, r.z + EYE, b) <= 3.0 and r.fall > 1.5 and r.z - b.z < 1.9:
                self.attack(r)                       # swing late: every extra block fallen adds smash damage
                st = "after"
            elif r.on_ground and t > 90:
                st, r.pitch = "ground2", 0           # blue pearled out again: nothing under the mace
        elif st == "ground2":
            r.facing = to_b
            if getattr(self, "red_charged", None):
                st = "counter"
        elif st == "counter":
            r.facing = to_b                          # knocked up by the spear: re-launch off the ground burst
            if self.throw(r, "wind_charge", -90, r.facing):
                jump, st = r.on_ground, "air3"
        elif st == "air3":
            r.sprinting = False
            fwd = to_b if abs(b.x - r.x) > 0.6 else 0
            r.pitch = -70 if r.vz < 0 else -20
            if r.vz < 0 and box_distance(r.x, r.z + EYE, b) <= 3.0 and r.fall > 1.5 and r.z - b.z < 1.9:
                self.attack(r)
                st = "after"
        elif st == "after":
            r.facing, r.pitch = to_b, 0
        self.red_state = st
        return fwd, r.sprinting and fwd != 0, jump

    def blue_brain(self):
        r, b, t = self.red, self.blue, self.t
        st = getattr(self, "blue_state", "wait")
        fwd, jump = 0, False
        to_r = 1 if r.x > b.x else -1
        if st == "wait":
            if t >= 14:
                b.charge_from, st = t, "charge"
                self.log("spear_charge", b)
        elif st == "charge":
            fwd, b.sprinting = -1, True
            jump = b.on_ground and t > 16
            self.spear_charge_hit(b)
            if r.z > b.z + 2.5:                       # target went up: stop the charge and look for the drop
                b.charge_from, b.sprinting, st = None, False, "brake"
        elif st == "brake":
            if b.on_ground:
                st = "watch"
        elif st == "watch":
            b.facing = to_r
            b.pitch = math.degrees(math.atan2(r.z + 1.6 - b.z - EYE, abs(r.x - b.x) + 0.1))
            if r.vz < 0 and r.z - b.z < 7.5:
                b.swap("ender_pearl")
                st = "pearl"
        elif st == "pearl":
            if self.throw(b, "ender_pearl", -35, -to_r):
                b.pitch, st = -35, "fly"
        elif st == "fly":
            if any(e[1] == "teleport" for e in self.events):
                b.swap("diamond_spear")
                st, self.blue_back = "stalk", t
        elif st == "stalk":
            b.facing, b.pitch = to_r, 0
            gap = abs(r.x - b.x)
            if t >= self.blue_back + 12 and gap > 3.0:
                fwd, b.sprinting = to_r, True
            if b.strength() > 0.9 and 2.0 <= box_distance(b.x, b.z + EYE, r) <= 4.0 and r.on_ground:
                self.attack(b)
                self.red_jabbed, st = t, "reset"
        elif st == "reset":
            b.facing = to_r
            if b.hurt == 10:
                st = "tumble"
        elif st == "tumble":
            b.facing = to_r
            if b.on_ground and abs(b.vx) < 0.08:
                st = "watch2"
        elif st == "watch2":
            b.facing = to_r
            b.pitch = math.degrees(math.atan2(r.z + 1.6 - b.z - EYE, abs(r.x - b.x) + 0.1))
            if not r.on_ground and r.vz < 0 and r.z - b.z < 6.5 and abs(r.x - b.x) < 4:
                b.swap("ender_pearl")
                st = "pearl2"
        elif st == "pearl2":
            if self.throw(b, "ender_pearl", -10, -to_r):     # flat throw: lands ~7 blocks out of the mace's drift
                b.pitch, st = -10, "fly2"
        elif st == "fly2":
            if sum(e[1] == "teleport" for e in self.events) == 2:
                b.swap("diamond_spear")
                st = "bait"
        elif st == "bait":                           # wait out the mace: charge once red is back on the ground
            b.facing = to_r
            b.pitch = math.degrees(math.atan2(r.z + 1.6 - b.z - EYE, abs(r.x - b.x) + 0.1))
            if r.on_ground:
                b.charge_from, st = t, "charge2"
                self.log("spear_charge", b)
        elif st == "charge2":
            b.facing = to_r
            b.pitch = math.degrees(math.atan2(r.z + 0.9 - b.z - EYE, abs(r.x - b.x) + 0.1))   # aims at red
            fwd, b.sprinting = to_r, True
            jump = b.on_ground
            if self.spear_charge_hit(b):
                self.red_charged, b.sprinting, st = t, False, "brace"
            elif r.z > b.z + 2.5:
                b.charge_from, b.sprinting, st = None, False, "brace"
        elif st == "brace":
            b.facing = to_r
            b.pitch = math.degrees(math.atan2(r.z + 1.6 - b.z - EYE, abs(r.x - b.x) + 0.1))
            if any(e[1] == "totem" for e in self.events):
                st, self.blue_popped = "down", t
        elif st == "down":
            b.pitch = 0
            if b.on_ground and t >= self.blue_popped + 14:
                b.crouch = True
        self.blue_state = st
        return fwd, b.sprinting and fwd != 0, jump

    # --- the tick ------------------------------------------------------------------
    def tick(self):
        inputs = (self.red_brain(), self.blue_brain())
        for f, (fwd, sprint, jump) in zip((self.red, self.blue), inputs):
            facing = f.facing
            if jump and f.on_ground:
                self.log("jump", f)
            z0, was_ground = f.z, f.on_ground
            mc.tick(f, flat, fwd, sprint, jump and f.on_ground)
            if not fwd:
                f.facing = facing
            if not f.on_ground and f.z < z0:
                f.fall += z0 - f.z
            if f.on_ground and not was_ground:
                hurt_fall = f.fall if f.burst_y is None else min(f.fall, max(f.burst_y - f.z, 0.0))
                self.log("land", f, fall=round(f.fall, 2), counted=round(hurt_fall, 2))
                if hurt_fall > 3:
                    self.damage(f, math.ceil(hurt_fall - 3), "fall")
                f.fall, f.burst_y = 0.0, None
            f.since_attack += 1
            f.hurt = max(0, f.hurt - 1)
            f.invuln = max(0, f.invuln - 1)
            if f.off_swing >= 0:
                f.off_swing = f.off_swing + 1 if f.off_swing < 5 else -1
        self.step_projectiles()
        self.frames.append(self.snapshot())
        self.t += 1

    def snapshot(self):
        def state(f):
            rleg, lleg, rarm, larm = mc.limb_angles(f)
            if f.off_swing >= 0:
                p = (f.off_swing + 1) / 6
                larm = -math.sin(math.sqrt(p) * math.pi) * 1.6
            if f.charge_from is not None:
                rarm = -0.25                         # spear couched: arm barely raised keeps the tip level
            return dict(x=f.x, z=f.z, facing=f.facing, legs=(rleg, lleg), arms=(rarm, larm), pitch=f.pitch,
                        hurt=f.hurt, crouch=f.crouch, main=f.main, off=f.off, hp=f.hp, sprint=f.sprinting)
        return dict(red=state(self.red), blue=state(self.blue),
                    proj=[(p["kind"], p["x"], p["z"]) for p in self.projectiles if p["alive"]])


def run(ticks=200):
    d = Duel()
    for _ in range(ticks):
        d.tick()
    return d


def _self_check(d):
    kinds = [e[1] for e in d.events]
    hits = [e for e in d.events if e[1] == "hit"]
    charges = [e for e in hits if e[5].get("item") == "diamond_spear_charge"]
    assert len(charges) == 1 and charges[0][0] > 100, "first charge dodged (red goes up), second connects"
    assert kinds.count("teleport") == 2
    tp = next(e[0] for e in d.events if e[1] == "teleport")
    red_land = next(e[0] for e in d.events if e[1] == "land" and e[2] == "red")
    assert tp < red_land, "blue must pearl out before red lands"
    assert kinds.count("throw_wind_charge") == 4, kinds.count("throw_wind_charge")
    assert any(e[5].get("item") == "diamond_spear" for e in hits), "blue's jab should land"
    smash = next(e for e in hits if e[5].get("smash"))
    assert smash[5]["crit"], smash
    assert "totem" in kinds and d.blue.hp == 1.0 and d.blue.off is None, (d.blue.hp, d.blue.off)
    assert any(e[1] == "hurt" and e[5]["source"] == "wind_charge" for e in d.events), "red's wind charge should hit blue"
    assert d.red.hp > 0 and d.blue.crouch
    falls = [e for e in d.events if e[1] == "hurt" and e[5]["source"] == "fall"]
    assert not falls, f"wind-charge landings should take no fall damage: {falls}"


if __name__ == "__main__":
    duel = run()
    for e in duel.events:
        print(e)
    _self_check(duel)
    print(f"self-check ok: red {duel.red.hp:.1f} HP, blue {duel.blue.hp:.1f} HP (totem popped)")
