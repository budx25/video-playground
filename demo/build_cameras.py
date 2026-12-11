"""Four camera modes over the scripted demo, cut together like an SMP video (see docs/camera-style-guide.md).

POV (Red's eyes, game view bob and sprint FOV), F5 behind, F5 in front, and free cinematic cameras.
Timeline markers switch cameras. Needs build_demo.py run first: it reuses Demo_Scripted's animated objects.
Run inside Blender: exec(open(r"D:/personal/video-playground/demo/build_cameras.py").read())
"""
import bpy, math, sys, importlib
from mathutils import Vector, Matrix, Euler
DEMO = "D:/personal/video-playground/demo"
for p in (DEMO, "D:/personal/video-playground/pipeline"):
    if p not in sys.path:
        sys.path.insert(0, p)
import mc_physics as mc
import mc_assets
importlib.reload(mc)
importlib.reload(mc_assets)                   # before mc_models, which reads it at import
import mc_models
importlib.reload(mc_models)
HELD = "diamond_sword"                        # Red's main-hand item

FPS, SECONDS = 30, 30
EYE = 1.62                 # player eye height
F5_DIST = 4.0              # third-person camera distance
FOV = 70.0                 # vertical FOV, game default
SENSOR = 24.0
# (start second, camera): POV carries the story, F5 and cinematic shots for reveals and big beats
CUTS = [(0.0, "CINE_orbit"), (3.0, "POV"), (9.5, "F5_front"), (12.5, "CINE_track"),
        (17.0, "F5_front"), (19.3, "POV"), (25.5, "F5_back"), (27.0, "POV")]


def frame_of_sec(sec):
    return round(1 + sec * FPS)


def frame_of_tick(t):
    return 1 + t * FPS / mc.TPS


# --- scene: Demo_Scripted's objects, plus a copy of Red we can hide during POV ---------------
src = bpy.data.scenes["Demo_Scripted"]
old = bpy.data.scenes.get("Demo_Cameras")
if old:
    for ob in list(old.collection.objects):
        if ob.name.startswith(("Cam_", "RedC_")):
            bpy.data.objects.remove(ob)
    bpy.data.scenes.remove(old)
sc = bpy.data.scenes.new("Demo_Cameras")
sc.world = src.world
sc.render.engine = src.render.engine
sc.render.fps = FPS
sc.render.resolution_x, sc.render.resolution_y = src.render.resolution_x, src.render.resolution_y
sc.frame_start, sc.frame_end = 1, FPS * SECONDS
sc.view_settings.view_transform = src.view_settings.view_transform
sc.eevee.taa_render_samples = src.eevee.taa_render_samples
sc.render.filepath = f"{DEMO}/render/Demo_Cameras/"
sc.collection.children.link(bpy.data.collections["Demo_Course"])

red = {}
for ob in src.collection.objects:
    if ob.name.startswith("Red_S_"):
        c = ob.copy()                                 # keeps animation; own action so hide keys stay here
        c.name = ob.name.replace("Red_S_", "RedC_")
        if c.animation_data and c.animation_data.action:
            c.animation_data.action = c.animation_data.action.copy()
        sc.collection.objects.link(c)
        red[ob.name[len("Red_S_"):]] = c
    elif ob.type != "CAMERA":
        sc.collection.objects.link(ob)
for part, c in red.items():
    if part != "root":
        c.parent = red["root"]

# --- per-tick view state from the same simulation ---------------------------------------
frames, _ = mc.run_demo(SECONDS * mc.TPS)


def grounded(x, z):
    cols = range(math.floor(x - mc.HALF_WIDTH + 0.5), math.floor(x + mc.HALF_WIDTH + 0.5) + 1)
    return abs(z - max(mc.course_top(c) for c in cols)) < 1e-6


states = []                # per tick: x, z, yaw, walk distance, bob, fov modifier
yaw = walk = bob = 0.0
fovm, prev_x = 1.0, frames[0][0][0]
for red_s, _blue in frames:
    x, z, facing = red_s[:3]
    dx = abs(x - prev_x); prev_x = x
    walk += dx * 0.6                                         # Entity.walkDist
    bob += ((min(0.1, dx) if grounded(x, z) else 0.0) - bob) * 0.4   # Player.bob
    # shortcut: sprint guessed from speed (walk 0.216, sprint 0.281 blocks/tick); add a sprint flag to run_demo if FOV pops wrongly
    fovm += ((1.15 if dx > 0.25 else 1.0) - fovm) * 0.5      # GameRenderer.tickFov
    yaw += ((0.0 if facing > 0 else math.pi) - yaw) * 0.35   # mouse turn instead of the sim's instant flip
    states.append((x, z, yaw, walk, bob, fovm))


def view_rot(view_yaw, pitch=0.0):
    """Camera rotation looking along (cos yaw, sin yaw), pitch up positive."""
    return Euler((math.pi / 2 + pitch, 0, view_yaw - math.pi / 2)).to_matrix().to_4x4()


def look_at(pos, target):
    return Matrix.Translation(pos) @ (target - pos).to_track_quat("-Z", "Y").to_matrix().to_4x4()


def pov_matrix(st):
    x, z, yaw, walk, bob, _ = st
    h = -walk * math.pi                                      # GameRenderer.bobView
    m = Matrix.Translation((x, 0, z + EYE)) @ view_rot(yaw)
    m = m @ Matrix.Translation((math.sin(h) * bob * 0.5, -abs(math.cos(h) * bob), 0))
    m = m @ Matrix.Rotation(math.radians(math.sin(h) * bob * 3), 4, "Z")
    return m @ Matrix.Rotation(-math.radians(abs(math.cos(h - 0.2) * bob) * 5), 4, "X")


def f5_matrix(st, front):
    x, z, yaw = st[:3]
    eye = Vector((x, 0, z + EYE))
    d = Vector((math.cos(yaw), math.sin(yaw), 0)) * (1 if front else -1)
    dist, s = F5_DIST, 0.0
    while s < F5_DIST:                                       # the game pulls the camera in front of walls
        p = eye + d * (s + 0.1)
        if p.z < mc.course_top(round(p.x)) + 0.1:
            dist = s
            break
        s += 0.05
    return Matrix.Translation(eye + d * dist) @ view_rot(yaw + (math.pi if front else 0))


def smooth(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def cine_orbit(t):
    """Establishing: slow rising half-orbit around Red, Linear + Smooth."""
    x, z = frames[t][0][:2]
    u = smooth(t / mc.TPS / 3.0)
    a = math.radians(-120 + 50 * u)
    r, hgt = 5 + 9 * u, 1.5 + 11 * u          # ends high enough to show the valley and mountains
    target = Vector((x + 0.8, 0, z + 1.1))
    return look_at(target + Vector((r * math.cos(a), r * math.sin(a), hgt)), target)


track_x = [frames[0][1][0]]
for _r, b in frames[1:]:
    track_x.append(track_x[-1] + (b[0] - track_x[-1]) * 0.15)


def cine_track(t):
    """Low side truck alongside Blue's sprint, lead room ahead (Blue on the left third), shallow focus."""
    bx, bz = frames[t][1][:2]
    return look_at(Vector((track_x[t] + 1.0, -9.0, bz + 1.8)), Vector((track_x[t] + 3.2, 0, bz + 1.2)))


def lens_for(fov_deg):
    return SENSOR / 2 / math.tan(math.radians(fov_deg) / 2)


def new_cam(name, lens=None):
    cam = bpy.data.objects.new(f"Cam_{name}", bpy.data.cameras.new(f"Cam_{name}"))
    sc.collection.objects.link(cam)
    cam.data.sensor_fit, cam.data.sensor_height = "VERTICAL", SENSOR
    cam.data.clip_start = 0.05                               # game near plane
    if lens:
        cam.data.lens = lens
    return cam


prefs = bpy.context.preferences.edit
old_interp = prefs.keyframe_new_interpolation_type
prefs.keyframe_new_interpolation_type = "LINEAR"
cams = {"POV": new_cam("POV"), "F5_front": new_cam("F5_front"), "F5_back": new_cam("F5_back"),
        "CINE_orbit": new_cam("CINE_orbit", lens=28), "CINE_track": new_cam("CINE_track", lens=40)}
track = cams["CINE_track"].data
track.dof.use_dof, track.dof.focus_object, track.dof.aperture_fstop = True, bpy.data.objects["Blue_S_body"], 2.0

makers = {"POV": lambda t: pov_matrix(states[t]), "F5_front": lambda t: f5_matrix(states[t], True),
          "F5_back": lambda t: f5_matrix(states[t], False), "CINE_orbit": cine_orbit, "CINE_track": cine_track}
for name, cam in cams.items():
    prev = None
    for t in range(len(frames)):
        fr = frame_of_tick(t)
        m = makers[name](t)
        cam.location = m.to_translation()
        cam.rotation_euler = prev = m.to_euler("XYZ", prev) if prev else m.to_euler("XYZ")
        cam.keyframe_insert("location", frame=fr)
        cam.keyframe_insert("rotation_euler", frame=fr)
        if name.startswith(("POV", "F5")):
            cam.data.lens = lens_for(FOV * states[t][5])
            cam.data.keyframe_insert("lens", frame=fr)

# --- held item: in POV the game shows the item instead of the arm -----------------------------
# Item meshes use Blender axes (game x, -z, y); C maps them back to game model axes, which in first
# person line up with the camera's own axes (x right, y up, -z forward).
C = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))


def display_matrix(d):
    r = d.get("rotation", (0, 0, 0))
    # shortcut: Y sign flipped by eye (the sword pointed the wrong way otherwise); check other items before reusing
    rot = Matrix.Rotation(math.radians(r[0]), 4, "X") @ Matrix.Rotation(math.radians(-r[1]), 4, "Y") \
        @ Matrix.Rotation(math.radians(r[2]), 4, "Z")
    return Matrix.Translation(Vector(d.get("translation", (0, 0, 0))) / 16) @ rot \
        @ Matrix.Diagonal((*d.get("scale", (1, 1, 1)), 1))


arm, display = mc_models.build_item(HELD, "RedC_fpitem", sc.collection)
arm.parent = cams["POV"]
# ItemInHandRenderer: right hand sits at (0.56, -0.52, -0.72) in view space, then the model's display transform
arm.matrix_basis = Matrix.Translation((0.56, -0.52, -0.72)) @ display_matrix(display["firstperson_righthand"]) @ C

# third person: the same item in Red's right fist, blade forward (+x), flat side facing out
tp, _ = mc_models.build_item(HELD, "RedC_tpitem", sc.collection)
tp.parent = red["armR"]
grip = 7 / 16 * 0.8                           # sprite grip sits ~7 px behind the model centre once turned 45 degrees
tp.matrix_basis = (Matrix.Translation((grip + 1 * mc_assets.PX, -1 * mc_assets.PX, -10 * mc_assets.PX))
                   @ Matrix.Rotation(math.radians(45), 4, "Y") @ Matrix.Diagonal((0.8, 0.8, 0.8, 1)))
red["tpitem"] = tp                            # hidden with the body in POV

# --- the cut: markers bind cameras; Red's body hidden in POV, the arm only in POV -----------
pov_flag = []
for start, name in CUTS:
    fr = frame_of_sec(start)
    sc.timeline_markers.new(name, frame=fr).camera = cams[name]
    pov = name == "POV"
    for ob in [*red.values(), arm]:          # arm: the first-person held item
        ob.hide_render = pov if ob is not arm else not pov
        ob.keyframe_insert("hide_render", frame=fr)
    pov_flag.append(pov)
sc.camera = cams[CUTS[0][1]]
prefs.keyframe_new_interpolation_type = old_interp

ends = [s for s, _ in CUTS[1:]] + [SECONDS]
POV_RANGES = [(s, e) for (s, n), e in zip(CUTS, ends) if n == "POV"]
assert POV_RANGES == [(3.0, 9.5), (19.3, 25.5), (27.0, 30)], POV_RANGES
print("Demo_Cameras built; POV ranges (for the HUD overlay):", POV_RANGES)
