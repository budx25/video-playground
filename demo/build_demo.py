"""Spike: builds two scenes in the open Blender file, the same 30 s beat animated two ways.

Demo_Scripted: keyframes baked from mc_physics (one key per game tick, linear, like the game client).
Demo_Hand:     keyframes placed by eye at key poses, bezier, squash and stretch, no simulation.
Run inside Blender: exec(open(r"D:/personal/video-playground/demo/build_demo.py").read())
"""
import bpy, bmesh, math, sys, importlib
DEMO = "D:/personal/video-playground/demo"
for p in (DEMO, "D:/personal/video-playground/pipeline"):
    if p not in sys.path:
        sys.path.insert(0, p)
import mc_physics as mc
import mc_assets
importlib.reload(mc)
importlib.reload(mc_assets)
print("block textures:", mc_assets.setup_block_materials())

FPS, SECONDS = 30, 30
prefs = bpy.context.preferences.edit
old_interp = prefs.keyframe_new_interpolation_type
base_scene = bpy.data.scenes.get("Scene") or bpy.context.scene


def frame_of_sec(sec):
    return 1 + sec * FPS


def frame_of_tick(t):
    return 1 + t * FPS / mc.TPS


# --- shared course -------------------------------------------------------------
def build_course():
    coll = bpy.data.collections.get("Demo_Course")
    if coll:
        for ob in list(coll.objects):
            bpy.data.objects.remove(ob)
    else:
        coll = bpy.data.collections.new("Demo_Course")
    me = bpy.data.meshes.new("Demo_Course")
    for n in ("Voxel_Grass", "Voxel_Dirt", "Voxel_Stone"):
        me.materials.append(bpy.data.materials[n])
    bm = bmesh.new()
    for c, h in mc.COURSE.items():
        for y in range(-5, 6):
            for z in range(h):
                depth = h - 1 - z
                mi = 0 if depth == 0 else 1 if depth <= 3 else 2
                r = bmesh.ops.create_cube(bm, size=1.0)
                bmesh.ops.translate(bm, vec=(c, y, z), verts=r["verts"])
                for f in {f for v in r["verts"] for f in v.link_faces}:
                    f.material_index = mi
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new("Demo_Course", me)
    coll.objects.link(ob)
    return coll


# --- characters ----------------------------------------------------------------
def build_character(tag, coll):
    """tag like 'Red_S': skin assets/skins/red.png (an astral placeholder is painted if it's missing)."""
    return mc_assets.skin_character(tag, mc_assets.ensure_skin(tag.split("_")[0].lower()), coll)


def make_scene(name):
    old = bpy.data.scenes.get(name)
    if old:
        for ob in list(old.collection.objects):
            if ob.name not in ("VoxelSun",):
                bpy.data.objects.remove(ob)
        bpy.data.scenes.remove(old)
    sc = bpy.data.scenes.new(name)
    sc.world = base_scene.world
    sc.render.engine = base_scene.render.engine
    sc.render.fps = FPS
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.frame_start, sc.frame_end = 1, FPS * SECONDS
    sc.view_settings.view_transform = base_scene.view_settings.view_transform
    sc.render.filepath = f"{DEMO}/render/{name}/"
    try:
        sc.eevee.taa_render_samples = 32
    except AttributeError:
        pass
    sc.collection.children.link(course)
    sun = bpy.data.objects.get("VoxelSun")
    if sun:
        sc.collection.objects.link(sun)
    return sc


def key(ob, frame, loc=None, rot=None, scale=None):
    if loc is not None:
        ob.location = loc; ob.keyframe_insert("location", frame=frame)
    if rot is not None:
        ob.rotation_euler = rot; ob.keyframe_insert("rotation_euler", frame=frame)
    if scale is not None:
        ob.scale = scale; ob.keyframe_insert("scale", frame=frame)


def add_camera(sc, track):
    cam = bpy.data.objects.new(f"{sc.name}_cam", bpy.data.cameras.new(f"{sc.name}_cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.lens = 32
    cx, cz = track[0]
    for t, (x, z) in enumerate(track):
        cx += (x - cx) * 0.06
        cz += (z - cz) * 0.06
        key(cam, frame_of_tick(t), loc=(cx + 1.0, -9.0, cz + 3.2), rot=(math.radians(76), 0, 0))
    return cam


# --- build -----------------------------------------------------------------------
course = build_course()
frames, events = mc.run_demo(SECONDS * mc.TPS)
red_track = [(f[0][0], f[0][1]) for f in frames]

# scripted: one linear key per tick, exactly what the simulation produced
prefs.keyframe_new_interpolation_type = "LINEAR"
s_sc = make_scene("Demo_Scripted")
chars_s = [build_character("Red_S", s_sc.collection), build_character("Blue_S", s_sc.collection)]
for t, state in enumerate(frames):
    fr = frame_of_tick(t)
    for parts, (x, z, facing, rleg, lleg, rarm, larm) in zip(chars_s, state):
        key(parts["root"], fr, loc=(x, 0.0, z), rot=(0, 0, 0 if facing > 0 else math.pi))
        key(parts["legR"], fr, rot=(0, rleg, 0)); key(parts["legL"], fr, rot=(0, lleg, 0))
        key(parts["armR"], fr, rot=(0, rarm, 0)); key(parts["armL"], fr, rot=(0, larm, 0))
add_camera(s_sc, red_track)

# hand: key poses placed by eye, bezier in between
prefs.keyframe_new_interpolation_type = "BEZIER"
h_sc = make_scene("Demo_Hand")
red_h = build_character("Red_H", h_sc.collection)
blue_h = build_character("Blue_H", h_sc.collection)

RED_PATH = [(0, 2, 3.5), (3.0, 2, 3.5), (5.6, 13.2, 3.5), (6.05, 14.6, 5.1), (6.3, 15.5, 4.5),
            (7.3, 21.5, 4.5), (7.6, 23.4, 6.2), (7.95, 25.6, 4.5), (9.4, 31.6, 4.5), (18.45, 31.6, 4.5),
            (18.75, 33.5, 5.6), (19.25, 36.0, 1.5), (19.45, 36.4, 1.5), (20.3, 36.4, 1.5),
            (21.8, 44.6, 1.5), (22.0, 45.4, 3.0), (22.2, 46.0, 2.5), (22.45, 46.9, 2.5),
            (22.65, 47.7, 4.0), (22.85, 48.4, 3.5), (24.6, 56.5, 3.5), (30, 56.5, 3.5)]
BLUE_PATH = [(0, -8, 3.5), (11.5, -8, 3.5), (15.4, 13.7, 3.5), (15.65, 14.9, 5.1), (15.9, 15.8, 4.5),
             (17.1, 21.6, 4.5), (17.4, 23.5, 6.2), (17.75, 25.6, 4.5), (18.45, 29.6, 4.5), (20.5, 29.6, 4.5),
             (21.9, 33.6, 4.5), (22.2, 34.6, 1.5), (23.9, 44.6, 1.5), (24.1, 45.4, 3.0), (24.3, 46.1, 2.5),
             (24.5, 46.8, 2.5), (24.7, 47.6, 4.0), (24.9, 48.3, 3.5), (26.0, 50.4, 3.5), (30, 50.4, 3.5)]
RED_GAIT = [(3.0, 5.6, 0.6), (6.3, 7.3, 1.0), (7.95, 9.4, 1.0), (20.3, 21.8, 1.0), (22.2, 22.45, 1.0), (22.85, 24.6, 1.0)]
BLUE_GAIT = [(11.5, 15.4, 1.0), (15.9, 17.1, 1.0), (17.75, 18.45, 1.0), (20.5, 21.9, 0.6), (22.2, 23.9, 0.6),
             (24.3, 24.5, 0.6), (24.9, 26.0, 0.6)]
RED_JUMPS = [5.75, 7.35, 21.85, 22.5]
BLUE_JUMPS = [15.45, 17.2, 24.0, 24.6]


def hand_animate(parts, path, gait, jumps, turn_at=None):
    root = parts["root"]
    for sec, x, z in path:
        key(root, frame_of_sec(sec), loc=(x, 0.0, z), rot=(0, 0, 0))
    if turn_at:
        key(root, frame_of_sec(turn_at), rot=(0, 0, 0))
        key(root, frame_of_sec(turn_at + 0.35), rot=(0, 0, math.pi))
        key(root, frame_of_sec(30), rot=(0, 0, math.pi))
    # squash before take-off, stretch in the air, squash on landing
    for j in jumps:
        key(root, frame_of_sec(j - 0.15), scale=(1, 1, 1))
        key(root, frame_of_sec(j - 0.03), scale=(1.08, 1.08, 0.82))
        key(root, frame_of_sec(j + 0.12), scale=(0.94, 0.94, 1.12))
        key(root, frame_of_sec(j + 0.45), scale=(1.1, 1.1, 0.85))
        key(root, frame_of_sec(j + 0.6), scale=(1, 1, 1))
    # walk/run cycles: contact poses every quarter second, arms opposite legs
    rest = [(0, 0)]
    for start, end, amp in gait:
        a = math.radians(55 * amp)
        n = 0
        for part in ("legR", "legL", "armR", "armL"):
            key(parts[part], frame_of_sec(start), rot=(0, 0, 0))
        sec = start + 0.125
        while sec < end - 0.1:
            s = 1 if n % 2 == 0 else -1
            key(parts["legR"], frame_of_sec(sec), rot=(0, s * a, 0))
            key(parts["legL"], frame_of_sec(sec), rot=(0, -s * a, 0))
            key(parts["armR"], frame_of_sec(sec), rot=(0, -s * a * 0.8, 0))
            key(parts["armL"], frame_of_sec(sec), rot=(0, s * a * 0.8, 0))
            sec += 0.25; n += 1
        for part in ("legR", "legL", "armR", "armL"):
            key(parts[part], frame_of_sec(end), rot=(0, 0, 0))
    for j in jumps:                       # tuck pose mid-air
        key(parts["legR"], frame_of_sec(j + 0.15), rot=(0, math.radians(-35), 0))
        key(parts["legL"], frame_of_sec(j + 0.15), rot=(0, math.radians(25), 0))
        key(parts["armR"], frame_of_sec(j + 0.15), rot=(0, math.radians(-70), 0))
        key(parts["armL"], frame_of_sec(j + 0.15), rot=(0, math.radians(-70), 0))


hand_animate(red_h, RED_PATH, RED_GAIT, RED_JUMPS, turn_at=27.0)
hand_animate(blue_h, BLUE_PATH, BLUE_GAIT, BLUE_JUMPS)
# blue's punch and red's hit reaction
for sec, ang in ((18.3, 0), (18.45, -100), (18.7, 0)):
    key(blue_h["armR"], frame_of_sec(sec), rot=(0, math.radians(ang), 0))
for sec, ang in ((18.45, 0), (18.6, -25), (19.2, -10), (19.5, 0)):
    key(red_h["body"], frame_of_sec(sec), rot=(0, math.radians(ang), 0))
add_camera(h_sc, red_track)

prefs.keyframe_new_interpolation_type = old_interp
print("events:", events)
print("scenes:", s_sc.name, h_sc.name, "frames", s_sc.frame_end)
