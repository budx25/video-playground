"""15 s anime-paced PvP duel (fight.py, timed by combat_plan.py) in the forest clearing.

60 fps, everything on ones with motion blur; hit-stop freezes the world while cameras keep moving.
Run inside Blender after build_forest.py:
    exec(open(r"D:/personal/video-playground/demo/build_combat.py").read())
Renders to demo/render/Demo_Combat/; make_combat_post.py adds the HUD, speed lines, impact frames and sound.
"""
import bpy, math, random, sys, importlib
from mathutils import Vector, Matrix, noise

DEMO = "D:/personal/video-playground/demo"
for p in (DEMO, "D:/personal/video-playground/pipeline"):
    if p not in sys.path:
        sys.path.insert(0, p)
import mc_physics as mc
import fight
import combat_plan as plan
import mc_assets
for mod in (mc, fight, plan, mc_assets):
    importlib.reload(mod)
import mc_models as M
importlib.reload(M)
M.set_biome(0.7, 0.8, dark_forest=True)                # same grass tint as build_forest.py

AX, AY, AZ = 100.0, 0.0, 3.5          # sim origin: clearing centre on the trail, top of the ground (build_forest ARENA)
PX = mc_assets.PX
FPS, N, TIMES, SNAP = plan.FPS, plan.N, plan.TIMES, plan.SNAP
SENSOR = 24.0
rng = random.Random(5)


def bake(idb, path, frames, rows, interp=1):
    """Write keys straight into an F-curve. rows: one value (or tuple) per frame. interp: 0 constant, 1 linear."""
    ad = idb.animation_data or idb.animation_data_create()
    if ad.action is None:
        ad.action = bpy.data.actions.new(f"Cmb_{idb.name}")
    n = len(rows[0]) if isinstance(rows[0], (tuple, list, Vector)) else 1
    for i in range(n):
        fc = ad.action.fcurve_ensure_for_datablock(idb, path, index=i)
        fc.keyframe_points.clear()
        fc.keyframe_points.add(len(frames))
        fc.keyframe_points.foreach_set("co", [c for f, r in zip(frames, rows) for c in (f, r[i] if n > 1 else r)])
        fc.keyframe_points.foreach_set("interpolation", [interp] * len(frames))
        fc.update()


# --- scene ----------------------------------------------------------------------------------------------
old = bpy.data.scenes.get("Demo_Combat")
if old:
    bpy.data.scenes.remove(old)
for ob in [o for o in bpy.data.objects if o.name.startswith("Cmb_")]:
    bpy.data.objects.remove(ob)
for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.actions, bpy.data.cameras):
    for d in [d for d in coll if d.name.startswith("Cmb_") and d.users == 0]:
        coll.remove(d)
src = bpy.data.scenes["Demo_Cameras"]
sc = bpy.data.scenes.new("Demo_Combat")
sc.world = src.world
sc.render.engine = src.render.engine
sc.render.fps = FPS
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.frame_start, sc.frame_end = 1, N
sc.view_settings.view_transform = src.view_settings.view_transform
sc.eevee.taa_render_samples = 16
sc.render.use_motion_blur = True               # 60 fps + half-frame shutter: smooth whips and smears
sc.render.motion_blur_shutter = 0.5
try:
    sc.render.motion_blur_position = "START"   # blur only toward the next frame: a stepped key never smears
except (AttributeError, TypeError):
    pass
sc.render.filepath = f"{DEMO}/render/Demo_Combat/"
sc.collection.children.link(bpy.data.collections["Demo_Course"])
sc.collection.objects.link(bpy.data.objects["VoxelSun"])
CO = sc.collection
FR = [f + 1 for f in range(N)]                         # Blender frames
POSE_T = TIMES                                         # characters on ones


# --- fighters --------------------------------------------------------------------------------------------
def fighter(name):
    parts = mc_assets.skin_character(f"Cmb_{name}", mc_assets.ensure_skin(name), CO)
    mat = parts["body"].data.materials[0].copy()       # own copy: the hurt tint is keyed on this fight only
    mat.name = f"Cmb_skin_{name}"
    for k, ob in parts.items():
        if ob.type == "MESH":
            ob.data.materials[0] = mat
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    link = bsdf.inputs["Base Color"].links[0]
    mix = nt.nodes.new("ShaderNodeMix")
    mix.name, mix.data_type, mix.blend_type = "Hurt", "RGBA", "MULTIPLY"
    mix.inputs[7].default_value = (1.0, 0.25, 0.25, 1.0)  # the game's red hurt overlay
    nt.links.new(link.from_socket, mix.inputs[6])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    return parts, mat


def lerp(a, b, w):
    return a + (b - a) * w


def yaw_track(who):
    out, y = [], 0.0 if SNAP[0][who]["facing"] > 0 else math.pi
    for snap in SNAP:
        y += ((0.0 if snap[who]["facing"] > 0 else math.pi) - y) * 0.5
        out.append(y)
    return out


YAW = {w: yaw_track(w) for w in ("red", "blue")}


def spline(vals, i, w):
    """Catmull-Rom through tick samples; a jump of more than 2 blocks (a pearl teleport) is a hard step."""
    p0, p1, p2, p3 = (vals[max(0, min(len(vals) - 1, k))] for k in (i - 1, i, i + 1, i + 2))
    if abs(p2 - p1) > 2:
        return p1 if w < 0.5 else p2
    p0 = p1 if abs(p1 - p0) > 2 else p0
    p3 = p2 if abs(p3 - p2) > 2 else p3
    return 0.5 * (2 * p1 + (p2 - p0) * w + (2 * p0 - 5 * p1 + 4 * p2 - p3) * w * w + (3 * p1 - p0 - 3 * p2 + p3) * w ** 3)


TRACK = {w: {k: [snap[w][k] for snap in SNAP] for k in ("x", "z", "pitch")} for w in ("red", "blue")}


def state_at(who, s):
    i = min(int(s), len(SNAP) - 2)
    w = s - i
    a, b = SNAP[i][who], SNAP[i + 1][who]
    d = dict(a if w < 0.5 else b)
    for k in ("x", "z", "pitch"):
        d[k] = spline(TRACK[who][k], i, w)
    d["z"] = max(d["z"], 0.0)                          # the spline must not dip feet into the ground
    d["legs"] = tuple(lerp(p, q, w) for p, q in zip(a["legs"], b["legs"]))
    d["arms"] = tuple(lerp(p, q, w) for p, q in zip(a["arms"], b["arms"]))
    d["yaw"] = lerp(YAW[who][i], YAW[who][i + 1], w)
    return d


def world(st):
    return Vector((AX + st["x"], AY, AZ + st["z"]))


CROUCH = 0.5
NECK = Vector((0, 0, 24 - 3.2)) * PX                    # HumanoidModel crouch: body pivots at the neck, lowered


def pose_fighter(parts, mat, who):
    rows = {k: [] for k in ("root_l", "root_r", "body_l", "body_r", "head_l", "head_r", "armR_l", "armR_r",
                            "armL_l", "armL_r", "legR_l", "legR_r", "legL_l", "legL_r", "hurt")}
    for f in range(N):
        st = state_at(who, POSE_T[f])
        c = st["crouch"]
        p = world(st) + Vector((0, 0, -0.125 if c else 0))
        rows["root_l"].append(tuple(p))
        rows["root_r"].append((0, 0, st["yaw"]))
        rl, ll = st["legs"]
        ra, la = st["arms"]
        if c:
            hip = NECK + Vector((-12 * math.sin(CROUCH), 0, -12 * math.cos(CROUCH))) * PX
            rows["body_l"].append(tuple(hip)); rows["body_r"].append((0, CROUCH, 0))
            rows["head_l"].append(tuple(Vector((0, 0, 24 - 4.2)) * PX))
            rows["armR_l"].append(tuple(Vector((0, -5, 22 - 5.2)) * PX))
            rows["armL_l"].append(tuple(Vector((0, 5, 22 - 5.2)) * PX))
            rows["legR_l"].append(tuple(Vector((-4, -1.9, 11.8)) * PX))
            rows["legL_l"].append(tuple(Vector((-4, 1.9, 11.8)) * PX))
            ra, la = ra + 0.4, la + 0.4
        else:
            rows["body_l"].append(tuple(Vector((0, 0, 12)) * PX)); rows["body_r"].append((0, 0, 0))
            rows["head_l"].append(tuple(Vector((0, 0, 24)) * PX))
            rows["armR_l"].append(tuple(Vector((0, -5, 22)) * PX))
            rows["armL_l"].append(tuple(Vector((0, 5, 22)) * PX))
            rows["legR_l"].append(tuple(Vector((0, -1.9, 12)) * PX))
            rows["legL_l"].append(tuple(Vector((0, 1.9, 12)) * PX))
        rows["head_r"].append((0, -math.radians(st["pitch"]), 0))
        rows["armR_r"].append((0, ra, 0)); rows["armL_r"].append((0, la, 0))
        rows["legR_r"].append((0, rl, 0)); rows["legL_r"].append((0, ll, 0))
        rows["hurt"].append(0.65 if st["hurt"] > 0 else 0.0)
    for part in ("root", "body", "head", "armR", "armL", "legR", "legL"):
        bake(parts[part], "location", FR, rows[f"{part}_l"], 0)
        bake(parts[part], "rotation_euler", FR, rows[f"{part}_r"], 0)
    bake(mat.node_tree, 'nodes["Hurt"].inputs[0].default_value', FR, rows["hurt"], 0)


RED, RED_MAT = fighter("red")
BLUE, BLUE_MAT = fighter("blue")
pose_fighter(RED, RED_MAT, "red")
pose_fighter(BLUE, BLUE_MAT, "blue")

# --- held items ------------------------------------------------------------------------------------------
C = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))   # item mesh axes -> game model axes
SY = Matrix.Diagonal((1, -1, 1, 1))


def display_matrix(d):
    r = d.get("rotation", (0, 0, 0))
    # shortcut: Y sign flipped by eye, as in build_cameras.py
    rot = Matrix.Rotation(math.radians(r[0]), 4, "X") @ Matrix.Rotation(math.radians(-r[1]), 4, "Y") \
        @ Matrix.Rotation(math.radians(r[2]), 4, "Z")
    return Matrix.Translation(Vector(d.get("translation", (0, 0, 0))) / 16) @ rot \
        @ Matrix.Diagonal((*d.get("scale", (1, 1, 1)), 1))


# the sword's hand placement was set by eye in build_cameras.py; other items keep their display offsets from it
_grip = 7 / 16 * 0.8
T_SWORD = (Matrix.Translation((_grip + PX, -PX, -10 * PX)) @ Matrix.Rotation(math.radians(45), 4, "Y")
           @ Matrix.Diagonal((0.8, 0.8, 0.8, 1)))
HAND = T_SWORD @ (display_matrix(M.resolve_model("item/diamond_sword")["display"]["thirdperson_righthand"]) @ C).inverted()


def held(item, parts, side, name):
    ob, disp = M.build_item(item, f"Cmb_{name}", CO)
    ob.parent = parts["armR" if side == "R" else "armL"]
    m = HAND @ display_matrix(disp.get("thirdperson_righthand", {})) @ C
    ob.matrix_basis = m if side == "R" else SY @ m @ SY
    ob.visible_shadow = True
    return ob, disp


ITEMS = {
    "red_mace": held("mace", RED, "R", "red_mace"),
    "red_wind": held("wind_charge", RED, "L", "red_wind"),
    "blue_spear": held("diamond_spear", BLUE, "R", "blue_spear"),
    "blue_pearl": held("ender_pearl", BLUE, "R", "blue_pearl"),
    "blue_totem": held("totem_of_undying", BLUE, "L", "blue_totem"),
}


def item_visible(key, f):
    st = state_at("blue", POSE_T[f])
    return {"blue_spear": st["main"] == "diamond_spear", "blue_pearl": st["main"] == "ender_pearl",
            "blue_totem": st["off"] == "totem_of_undying"}.get(key, True)


# --- shots and cameras --------------------------------------------------------------------------------------
SHOTS = plan.shot_frames()
SHOT_OF = [next(s for s in SHOTS if s[0] <= f < s[1]) for f in range(N)]


def smooth(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def head(st, up=1.6):
    return world(st) + Vector((0, 0, up))


def lens(fov_deg):
    return SENSOR / 2 / math.tan(math.radians(fov_deg) / 2)


def pearl_at(s):
    for k, x, z in SNAP[min(round(s), len(SNAP) - 1)]["proj"]:
        if k == "ender_pearl":
            return Vector((AX + x, AY, AZ + z))
    return None


def aim(name, u, r, b, r0, b0, s):
    """Raw camera for a shot: (position, look target, lens mm, roll deg). r0/b0: states at the shot's first frame."""
    R, B = world(r), world(b)
    mid = (R + B) / 2
    d_rb = 1 if B.x > R.x else -1
    if name == "wide":
        return Vector((mid.x - 1.5, -9.5 + 1.0 * u, AZ + 1.3)), Vector((mid.x, 0, AZ + 1.4)), 24, 0
    if name == "ecu_red":
        e = head(r, 1.55)
        return e + Vector((2.6 - 0.6 * u, -0.5, 0.05)), e, 85, 0
    if name == "ecu_blue":
        e = head(b, 1.55)
        return e + Vector((-(2.6 - 0.6 * u), -0.5, 0.05)), e, 85, 0
    if name == "wide_low":
        return R + Vector((-1.8, -1.2, 0.5 + 0.2 * u)), B + Vector((0, 0, 1.2)), 28, 0
    if name in ("track_blue", "charge_track"):
        side = -1 if name == "track_blue" else 1
        lead = -1.4 if b["facing"] < 0 else 1.4
        return Vector((B.x - lead * 0.85, side * 4.4, AZ + 1.1)), Vector((B.x + lead, 0, AZ + 1.2)), 30, 0
    if name == "front_blue":
        return B + Vector((-3.4 + 1.4 * u, -0.9, 0.55)), B + Vector((0, 0, 1.0)), 24, 0
    if name in ("low_up_red", "relaunch_low"):
        base = world(r0) + Vector((2.2, -2.3, 0.25))
        return base, R + Vector((0, 0, 0.9)), 18, 0
    if name == "overhead":
        return Vector((mid.x, -1.5, AZ + 14)), Vector((mid.x, 0, AZ)), 28, 0
    if name == "pearl_blue":
        away = 1 if B.x > R.x else -1
        return B + Vector((away * 1.6, -1.6, 0.35)), (head(b) + R + Vector((0, 0, 1))) / 2, 22, 0
    if name in ("wide_slam", "wide_teleport"):
        return Vector((mid.x + 0.5, -10.5, AZ + 2.3)), Vector((mid.x, 0, AZ + 1.5)), 26, 0
    if name == "jab_ots":
        return B + Vector((d_rb * 2.3, -1.1, 1.85)), R + Vector((0, 0, 1.2)), 32, 0
    if name == "impact_jab":
        return R + Vector((0.4 * d_rb, -2.5, 1.3)), R + Vector((0, 0, 1.0)), 35, 10
    if name == "ots_red":
        return R + Vector((-d_rb * 3.2, 1.7, 1.9)), B + Vector((0, 0, 1.1)), 32, 0
    if name == "tumble_blue":
        return Vector((B.x + 0.6, -3.8, B.z + 1.0)), B + Vector((0, 0, 0.9)), 30, 12
    if name == "orbit_launch":
        a = math.radians(-100 + 140 * smooth(u))
        c = R + Vector((0, 0, 1.0))
        return Vector((c.x + 6.5 * math.cos(a), 6.5 * math.sin(a), AZ + 1.2 + 0.55 * r["z"])), c, 24, 0
    if name == "orbit_air":
        a = math.radians(-40 + 100 * smooth(u))
        c = R + Vector((0, 0, 1.0))
        return Vector((c.x + 5.5 * math.cos(a), 5.5 * math.sin(a), c.z + 0.5)), c, 26, 0
    if name == "pearl_track":
        p = pearl_at(s) or B + Vector((0, 0, 1.0))
        away = 1 if B.x > R.x else -1
        return Vector((p.x - away * 1.5, -5.5, AZ + 1.6)), p, 30, 0
    if name == "charge_hit":
        return R + Vector((-d_rb * 1.6, -1.8, 0.4)), B + Vector((0, 0, 1.1)), 22, 0
    if name == "impact":
        return B + Vector((-d_rb * 2.4, -2.4, 0.35)), head(b, 1.9), 20, -15
    if name == "totem_orbit":
        a = math.radians(-70 + 50 * smooth(u))
        c = B + Vector((0, 0, 1.0))
        return Vector((c.x + 4.2 * math.cos(a), 4.2 * math.sin(a), AZ + 1.3)), c, 35, 0
    if name == "wide_end":
        return Vector((mid.x - 1, -7.5 - 1.5 * u, AZ + 1.5)), Vector((mid.x, 0, AZ + 1.0)), 30, 0
    if name in plan.POV_SHOTS:                                        # Red's eyes, looking at Blue
        e = world(r) + Vector((0, 0, fight.EYE))
        t = head(b, 1.0)
        return e, t, lens(70.0), 0                                    # game default vertical FOV
    raise KeyError(name)


def gauss(vals, sigma):
    """Zero-lag smoothing of a list of Vectors (both directions), clamped at the ends of the shot."""
    if sigma <= 0 or len(vals) < 3:
        return vals
    k = int(sigma * 3)
    w = [math.exp(-(i * i) / (2 * sigma * sigma)) for i in range(-k, k + 1)]
    out = []
    for i in range(len(vals)):
        acc, tot = Vector((0, 0, 0)), 0.0
        for j, wj in zip(range(i - k, i + k + 1), w):
            acc += vals[min(max(j, 0), len(vals) - 1)] * wj
            tot += wj
        out.append(acc / tot)
    return out


def look(pos, target, roll=0.0):
    q = (target - pos).to_track_quat("-Z", "Y")
    return Matrix.Translation(pos) @ q.to_matrix().to_4x4() @ Matrix.Rotation(math.radians(roll), 4, "Z")


SHAKES = [(plan.frame_of_tick(t), a) for t, a in ((28, 0.3), (56, 0.6), (66, 0.5), (78, 0.4), (87, 0.3),
                                                   (112, 0.4), (127, 0.6), (130, 0.5), (150, 1.0))]
PUNCH = [plan.frame_of_tick(t) for t in plan.HIT_TICKS]


def shake(f):
    a = sum(amp * math.exp(-(f - f0) / (0.15 * FPS)) for f0, amp in SHAKES if f >= f0)
    t = f / FPS
    n = lambda k: noise.noise(Vector((t * 14, k * 3.1, 0.5)))
    return Matrix.Translation(Vector((n(1), n(2), n(3))) * 0.06 * a) @ Matrix.Rotation(math.radians(1.2 * a * n(4)), 4, "Z")


cams, cam_mat = {}, [None] * N
for a, b_, name in SHOTS:
    cam = bpy.data.objects.new(f"Cmb_cam_{name}", bpy.data.cameras.new(f"Cmb_cam_{name}"))
    CO.objects.link(cam)
    cam.data.sensor_fit, cam.data.sensor_height = "VERTICAL", SENSOR
    cam.data.clip_start, cam.data.clip_end = 0.05, 600
    cams[name] = cam
    r0, b0 = state_at("red", TIMES[a]), state_at("blue", TIMES[a])
    raw = [aim(name, (f - a) / max(1, b_ - a - 1), state_at("red", TIMES[f]), state_at("blue", TIMES[f]), r0, b0, TIMES[f])
           for f in range(a, b_)]
    sigma = 1.5 if name in plan.POV_SHOTS else 3.0
    pos, tgt = gauss([r[0] for r in raw], sigma), gauss([r[1] for r in raw], sigma)
    locs, rots, lenses, prev = [], [], [], None
    for i, f in enumerate(range(a, b_)):
        ln = raw[i][2] * (1 + sum(0.3 * math.exp(-(f - pf) / 8) for pf in PUNCH if a <= pf <= f))   # zoom punch on hits
        m = look(pos[i], tgt[i], raw[i][3])
        left = b_ - 1 - f
        if name in plan.WHIP_OUT and left < 7:                       # whip-pan out: accelerating yaw into the cut
            m = m @ Matrix.Rotation(math.radians(-50 * ((7 - left) / 7) ** 3), 4, "Y")
        m = m @ shake(f)
        e = m.to_euler("XYZ", prev) if prev else m.to_euler("XYZ")
        prev = e
        locs.append(tuple(m.to_translation())); rots.append(tuple(e)); lenses.append(ln)
        cam_mat[f] = m
    fr = [f + 1 for f in range(a, b_)]
    bake(cam, "location", fr, locs)
    bake(cam, "rotation_euler", fr, rots)
    cam.data.lens = lenses[0]
    bake(cam.data, "lens", fr, lenses)
    sc.timeline_markers.new(name, frame=a + 1).camera = cam
sc.camera = cams[SHOTS[0][2]]
cam_pos = [m.to_translation() for m in cam_mat]

# first-person items for Red's POV: mace in the right hand, wind charge in the left (ItemInHandRenderer offsets)
fp = []
for item, side in (("mace", 1), ("wind_charge", -1)):
    ob, disp = M.build_item(item, f"Cmb_fp_{item}", CO)
    m = Matrix.Translation((0.56, -0.52, -0.72)) @ display_matrix(disp["firstperson_righthand"]) @ C
    local = m if side > 0 else Matrix.Diagonal((-1, 1, 1, 1)) @ m @ Matrix.Diagonal((-1, 1, 1, 1))  # off hand: mirrored
    ob.visible_shadow = False
    fp.append(ob)
    rows, prev = [], None
    for f in range(N):
        if SHOT_OF[f][2] in plan.POV_SHOTS:
            w = cam_mat[f] @ local
        else:
            w = Matrix.Translation((AX, AY, AZ - 50)) @ local          # parked out of sight
        e = w.to_euler("XYZ", prev) if prev else w.to_euler("XYZ")
        prev = e
        rows.append((tuple(w.to_translation()), tuple(e)))
    bake(ob, "location", FR, [r[0] for r in rows])
    bake(ob, "rotation_euler", FR, [r[1] for r in rows])
    ob.scale = local.to_scale()

# --- visibility: Red's body and held items are hidden in Red's POV; the first-person items only show there ------
in_pov = [SHOT_OF[f][2] in plan.POV_SHOTS for f in range(N)]
for ob in [o for k, o in RED.items() if k != "root"] + [ITEMS["red_mace"][0], ITEMS["red_wind"][0]]:
    bake(ob, "hide_render", FR, [1.0 if p else 0.0 for p in in_pov], 0)
for ob in fp:
    bake(ob, "hide_render", FR, [0.0 if p else 1.0 for p in in_pov], 0)
for key in ("blue_spear", "blue_pearl", "blue_totem"):
    bake(ITEMS[key][0], "hide_render", FR, [0.0 if item_visible(key, f) else 1.0 for f in range(N)], 0)

# --- camera proxy for billboards: follows whichever camera is live ----------------------------------------------
proxy = bpy.data.objects.new("Cmb_camproxy", None)
CO.objects.link(proxy)
bake(proxy, "location", FR, [tuple(p) for p in cam_pos])

# --- sprites: projectiles and particles ---------------------------------------------------------------------------
TEX = f"{mc_assets.MC_DIR}/textures"
_mats, _meshes = {}, {}


def sprite_mat(path, tint=(1, 1, 1), unlit=True, blend=False):
    key = (path, tuple(round(c, 2) for c in tint), unlit, blend)
    if key in _mats:
        return _mats[key]
    mat = bpy.data.materials.new(f"Cmb_sprite_{len(_mats)}")
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(f"{TEX}/{path}.png", check_existing=True)
    tex.interpolation = "Closest"
    tint_n = nt.nodes.new("ShaderNodeMix")
    tint_n.data_type, tint_n.blend_type = "RGBA", "MULTIPLY"
    tint_n.inputs[0].default_value = 1.0
    tint_n.inputs[7].default_value = (*tint, 1)
    nt.links.new(tex.outputs["Color"], tint_n.inputs[6])
    shade = nt.nodes.new("ShaderNodeEmission" if unlit else "ShaderNodeBsdfDiffuse")
    nt.links.new(tint_n.outputs[2], shade.inputs["Color"])
    clear = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tex.outputs["Alpha"], mix.inputs[0])
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(shade.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    try:
        mat.surface_render_method = "BLENDED" if blend else "DITHERED"
    except (AttributeError, TypeError):
        pass
    _mats[key] = mat
    return mat


def plane(mat, crop=None):
    """1x1 quad facing +Z; crop = (u0, v0, u1, v1) for block-dust bits."""
    key = (mat.name, crop)
    if key in _meshes:
        return _meshes[key]
    me = bpy.data.meshes.new(f"Cmb_quad_{len(_meshes)}")
    me.from_pydata([(-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    u0, v0, u1, v1 = crop or (0, 0, 1, 1)
    for loop, (u, v) in zip(uv.data, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
        loop.uv = (u, v)
    me.materials.append(mat)
    _meshes[key] = me
    return me


def billboard(name, mesh):
    ob = bpy.data.objects.new(name, mesh)
    CO.objects.link(ob)
    con = ob.constraints.new("TRACK_TO")
    con.target, con.track_axis, con.up_axis = proxy, "TRACK_Z", "UP_Y"
    ob.visible_shadow = False
    return ob


def keep_alive(ob, frames_pos, size):
    """frames_pos: {video frame: world position}; scale 0 outside so the sprite vanishes."""
    fs = sorted(frames_pos)
    keys = [fs[0] - 1] + fs + [fs[-1] + 1]
    keys = [k for k in keys if 0 <= k < N]
    bake(ob, "location", [k + 1 for k in keys], [tuple(frames_pos.get(k, frames_pos[min(fs, key=lambda q: abs(q - k))]))
                                                  for k in keys])
    sizes = [(size, size, size) if k in frames_pos else (0, 0, 0) for k in keys]
    bake(ob, "scale", [k + 1 for k in keys], sizes, 0)


# projectiles: thrown items render as camera-facing item sprites
for kind, size in (("wind_charge", 0.45), ("ender_pearl", 0.45)):
    ob = billboard(f"Cmb_proj_{kind}", plane(sprite_mat(f"item/{kind}", unlit=False)))
    pos = {}
    for f in range(N):
        i = min(int(POSE_T[f]), len(SNAP) - 2)
        w = POSE_T[f] - i
        a = [(x, z) for k, x, z in SNAP[i]["proj"] if k == kind]
        b = [(x, z) for k, x, z in SNAP[i + 1]["proj"] if k == kind]
        if a:                                    # shortcut: pairs the first projectile of a kind; fine with one in flight
            x, z = a[0] if not b else (a[0][0] + (b[0][0] - a[0][0]) * w, a[0][1] + (b[0][1] - a[0][1]) * w)
            pos[f] = Vector((AX + x, AY, AZ + z))
    if pos:
        keep_alive(ob, pos, size)


class P:
    """A particle simulated per game tick: position, velocity, drag, gravity, lifetime, sprite frames."""
    def __init__(self, t0, pos, vel, life, size, mats, drag=0.98, grav=0.0, crop=None):
        self.t0, self.life, self.size, self.mats, self.crop = t0, life, size, mats, crop
        self.path = [Vector(pos)]
        v = Vector(vel)
        for _ in range(int(life) + 2):
            self.path.append(self.path[-1] + v)
            v = v * drag
            v.z -= grav

    def at(self, age):
        i = min(int(age), len(self.path) - 2)
        return self.path[i].lerp(self.path[i + 1], age - i)


particles = []
U = lambda: Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
EV = plan.EVENTS


def at_tick(who, t):
    return world(SNAP[min(t, len(SNAP) - 1)][who])


for t, kind, who, x, z, info in EV:
    if kind == "hit" and info.get("crit"):                      # crit emitter: 16 a tick for 3 ticks
        c = at_tick("blue" if who == "red" else "red", t) + Vector((0, 0, 1.0))
        m = [sprite_mat("particle/critical_hit", (0.9, 0.85, 0.75))]
        for k in range(48):
            particles.append(P(t + k // 16, c + U() * 0.3, U() * rng.uniform(0.25, 0.45) + Vector((0, 0, 0.12)),
                               rng.uniform(6, 12), rng.uniform(0.12, 0.2), m, drag=0.7, grav=0.02))
    if kind == "wind_burst":
        c = Vector((AX + x, AY, AZ + z + 0.5))
        big = [sprite_mat(f"particle/gust_{i}", blend=True) for i in range(12)]
        particles.append(P(t, c, (0, 0, 0), 12, 1.8, big, drag=1.0))
        small = [sprite_mat(f"particle/small_gust_{i}", blend=True) for i in range(7)]
        for k in range(3):
            particles.append(P(t + k, c + U() * 0.8, (0, 0, 0.02), 7, 0.9, small, drag=1.0))
    if kind == "teleport":
        c = Vector((AX + x, AY, AZ + z))
        mats = [sprite_mat(f"particle/generic_{i}", (0.8, 0.3, 0.9)) for i in range(8)]
        for k in range(32):
            p0 = c + Vector((rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), rng.uniform(0, 2)))
            particles.append(P(t, p0, U() * 0.04 + Vector((0, 0, 0.02)), rng.uniform(20, 40), rng.uniform(0.08, 0.13),
                               [rng.choice(mats)], drag=0.96))
    if kind == "land" and info["fall"] > 3:                      # LivingEntity.checkFallDamage block particles
        c = Vector((AX + x, AY, AZ + z + 0.05))
        n = int(150 * min(0.2 + math.ceil(info["fall"] - 3) / 15, 2.5))
        dm = sprite_mat("block/coarse_dirt", unlit=False)
        for k in range(n):
            u0, v0 = rng.randrange(0, 12) / 16, rng.randrange(0, 12) / 16
            particles.append(P(t, c, U() * 0.15 + Vector((0, 0, 0.12)), 4 / (rng.random() * 0.9 + 0.1),
                               rng.uniform(0.06, 0.12), [dm], drag=0.98, grav=0.04, crop=(u0, v0, u0 + 0.25, v0 + 0.25)))
    if kind == "smash":                                           # mace smash: a ring of ground bits round the target
        c = at_tick("blue", t) + Vector((0, 0, 0.05))
        dm = sprite_mat("block/grass_block_top", tuple(M.tint_for("grass_block")[:3]), unlit=False)
        for k in range(90):
            a = rng.uniform(0, 2 * math.pi)
            d = Vector((math.cos(a), math.sin(a), 0))
            u0, v0 = rng.randrange(0, 12) / 16, rng.randrange(0, 12) / 16
            particles.append(P(t, c + d * rng.uniform(0.3, 1.2), d * rng.uniform(0.1, 0.3) + Vector((0, 0, rng.uniform(0.2, 0.45))),
                               rng.uniform(10, 25), rng.uniform(0.06, 0.11), [dm], drag=0.98, grav=0.04,
                               crop=(u0, v0, u0 + 0.25, v0 + 0.25)))
    if kind == "totem":                                           # tracking emitter, 30 ticks of glitter
        for k in range(160):
            tk = t + k // 8
            c = at_tick("blue", tk) + Vector((0, 0, 0.9))
            d = U()
            r = rng.random()
            col = (0.6 + r * 0.2, 0.6 + r * 0.3, r * 0.2) if rng.random() < 0.25 else (0.1 + r * 0.2, 0.4 + r * 0.3, r * 0.2)
            col = tuple(round(v * 4) / 4 for v in col)            # a few colour buckets, not 160 materials
            m = sprite_mat(f"particle/glitter_{rng.randrange(8)}", col)
            particles.append(P(tk, c + Vector((d.x * 0.15, d.y * 0.15, d.z * 0.45)), Vector((d.x, d.y, d.z + 0.2)) * 0.55,
                               60 + rng.random() * 12, 0.15, [m], drag=0.6, grav=0.05))

for i, p in enumerate(particles):
    n = len(p.mats)
    for j, mat in enumerate(p.mats):                              # animated sprites: one quad per frame
        pos = {}
        for f in range(N):
            age = POSE_T[f] - p.t0
            if 0 <= age < p.life and int(age / p.life * n) == j:
                pos[f] = p.at(age)
        if pos:
            ob = billboard(f"Cmb_pt_{i}_{j}", plane(mat, p.crop))
            keep_alive(ob, pos, p.size)

# motion blur: a key followed by a jump (cut, teleport, parked item) holds until the jump instead of sweeping across it
for act in [a for a in bpy.data.actions if a.name.startswith("Cmb_")]:
    for fc in [c for lay in act.layers for st in lay.strips for bag in st.channelbags for c in bag.fcurves
               if c.data_path in ("location", "rotation_euler")]:
        lim = 1.5 if fc.data_path == "location" else 1.2
        kp = fc.keyframe_points
        for i in range(len(kp) - 1):
            if abs(kp[i + 1].co[1] - kp[i].co[1]) > lim:
                kp[i].interpolation = "CONSTANT"

print(f"Demo_Combat: {N} frames at {FPS} fps, {len(SHOTS)} shots, {len(particles)} particles, "
      f"{sum(1 for o in CO.objects if o.name.startswith('Cmb_pt_'))} particle sprites")
bpy.context.window.scene = sc
