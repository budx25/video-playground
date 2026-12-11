"""Dark forest terrain for the demo shots, built from the game's block models (pipeline/mc_models.py).

Replaces Demo_Course's objects in every scene that uses it: rolling hills rising to ridged mountains,
cliffs with stone layers, dark oak / spruce / oak / birch trees, boulders, ferns, berry bushes, mushrooms
and a trail, with dark-forest tints and moody light.
The lane (|y| <= LANE) keeps mc_physics.COURSE heights exactly, so the simulated movement stays valid.
Hills, trees and plants are kept out of the cinematic cameras' sight lines.
Order: build_demo.py, build_cameras.py, then this.
Run inside Blender: exec(open(r"D:/personal/video-playground/demo/build_forest.py").read())
"""
import bpy, math, random, sys, importlib, time
from mathutils import Vector, noise
for p in ("D:/personal/video-playground/demo", "D:/personal/video-playground/pipeline"):
    if p not in sys.path:
        sys.path.insert(0, p)
import mc_physics as mc
import mc_assets
importlib.reload(mc)
importlib.reload(mc_assets)                   # before mc_models, which reads it at import
import mc_models as M
importlib.reload(M)

t0 = time.time()
X0, X1, Y0, Y1 = -80, 140, -90, 90            # map extent in blocks
LANE = 3                                      # half-width of the strip that keeps the course heights
ARENA = (100, 0, 13)                          # combat clearing: centre x, y and flat radius (fight.py lane runs along x)
rng = random.Random(11)
M.set_biome(0.7, 0.8, dark_forest=True)       # dark forest grass and foliage


def smooth(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def fbm(x, y, f, octaves, z):
    s = tot = 0.0
    a = 1.0
    for i in range(octaves):
        s += a * noise.noise(Vector((x * f, y * f, z + i * 17.3)))
        tot += a
        a *= 0.5
        f *= 2.03
    return s / tot


def arena_d(x, y):
    return math.hypot(x - ARENA[0], y - ARENA[1])


def wild_height(x, y):
    hills = 8 + 9 * fbm(x, y, 0.018, 4, 1.0)
    walls = 0.18 * max(0.0, abs(y) - 8)                     # the trail runs along a valley floor
    ridge = 1 - abs(fbm(x, y, 0.009, 3, 9.0))
    return hills + walls + max(0.0, ridge - 0.4) * 45 * smooth((abs(y) - 22) / 35)   # mountains beyond


# --- sight lines of the cinematic cameras (3D), so no hill or tree blocks a shot ------------------------
SUBJECT = {"CINE_orbit": "RedC_root", "CINE_track": "Blue_S_root"}
sc = bpy.data.scenes["Demo_Cameras"]
marks = sorted(sc.timeline_markers, key=lambda m: m.frame)
sight = []
for m, nxt in zip(marks, marks[1:] + [None]):
    if m.name in SUBJECT:
        for f in range(m.frame, nxt.frame if nxt else sc.frame_end, 4):
            sc.frame_set(f)
            sight.append((m.camera.matrix_world.translation.copy(),
                          bpy.data.objects[SUBJECT[m.name]].matrix_world.translation + Vector((0, 0, 1.2))))
assert sight, "no cinematic camera markers found: run build_cameras.py first"
SX0 = min(min(a.x, b.x) for a, b in sight) - 4; SX1 = max(max(a.x, b.x) for a, b in sight) + 4
SY0 = min(min(a.y, b.y) for a, b in sight) - 4; SY1 = max(max(a.y, b.y) for a, b in sight) + 4


def near_sight(x, y, clear):
    """Height of the nearest sight line passing within `clear` blocks of (x, y), or None."""
    if not (SX0 <= x <= SX1 and SY0 <= y <= SY1):
        return None
    p, best = Vector((x, y)), None
    for a, b in sight:
        ab = b.xy - a.xy
        u = min(max((p - a.xy).dot(ab) / max(ab.length_squared, 1e-9), 0.0), 1.0)
        if (a.xy + ab * u - p).length < clear:
            z = a.z + (b.z - a.z) * u
            best = z if best is None else min(best, z)
    return best


# --- heights ---------------------------------------------------------------------------------------------
H = {}
for x in range(X0, X1 + 1):
    for y in range(Y0, Y1 + 1):
        lane = mc.COURSE.get(x, 4)
        h = max(1, round(lane + (wild_height(x, y) - lane) * smooth((abs(y) - LANE) / 10)))
        if abs(y) > LANE:
            z = near_sight(x, y, 2.5)
            if z is not None:
                h = min(h, max(1, math.floor(z - 0.3)))      # ground stays below every sight line
        h = round(lane + (h - lane) * smooth((arena_d(x, y) - ARENA[2]) / 8))   # flat clearing, eased edge
        H[(x, y)] = h
assert all(H[(x, y)] == mc.COURSE.get(x, 4) for x in range(X0, X1 + 1) for y in range(-LANE, LANE + 1))
SIDES = ((1, 0), (-1, 0), (0, 1), (0, -1))


def slope(x, y):
    return max(abs(H[(x, y)] - H.get((x + dx, y + dy), H[(x, y)])) for dx, dy in SIDES)


def surface(x, y, h, s):
    if abs(y) <= 1:                                         # the trail
        n = noise.noise(Vector((x * 0.3, y * 0.3, 2.0)))
        return "gravel" if n > 0.3 else "coarse_dirt" if n > -0.35 else "podzol"
    if s >= 3 or h >= 44:                                   # cliffs and peaks; gentler high slopes stay green
        if s < 2 and noise.noise(Vector((x * 0.1, y * 0.1, 7.0))) > 0.2:
            return "gravel"
        return "andesite" if noise.noise(Vector((x * 0.07, y * 0.07, 3.0))) > 0.25 else "stone"
    m = fbm(x, y, 0.06, 2, 5.0)
    if m > 0.25:
        return "podzol"
    if m < -0.3:
        return "moss_block"
    if noise.noise(Vector((x * 0.15, y * 0.15, 3.3))) > 0.45:
        return "coarse_dirt"
    return "grass_block"


def underground(x, y, z, depth, top):
    if depth <= 3 and top not in ("stone", "andesite", "gravel"):
        return "dirt"
    n = noise.noise(Vector((x * 0.08, y * 0.08, z * 0.12)))
    return "andesite" if n > 0.3 else "granite" if n < -0.35 else "tuff" if z < 5 and n > 0.1 else "stone"


SNOWLESS = {"grass_block", "podzol"}


def state(block):
    return (block, {"snowy": "false"} if block in SNOWLESS else {})


terrain, TOP = {}, {}
for (x, y), h in H.items():
    top = surface(x, y, h, slope(x, y))
    TOP[(x, y)] = top
    low = min([h - 1] + [H.get((x + dx, y + dy), 0) for dx, dy in SIDES])   # the top block always counts
    for z in range(max(0, low), h):                         # only blocks with a face open to the air
        d = h - 1 - z
        terrain[(x, y, z)] = state(top if d == 0 else underground(x, y, z, d, top))


def buried(p):
    return 0 <= p[2] < H.get((p[0], p[1]), 0)


# --- trees ----------------------------------------------------------------------------------------------
trees, trunks = {}, set()


def put(p, block, props=None):
    if p not in trees and p[2] >= H.get((p[0], p[1]), 0):
        trees[p] = (block, props or {})


def log(x, y, z, kind):
    trees[(x, y, z)] = (f"{kind}_log", {"axis": "y"})
    trunks.add((x, y))


def blob(cx, cy, z, r, kind, ragged=0.4):
    for dx in range(-math.ceil(r), math.ceil(r) + 1):
        for dy in range(-math.ceil(r), math.ceil(r) + 1):
            d2 = (dx - (cx % 1)) ** 2 + (dy - (cy % 1)) ** 2
            if d2 <= r * r + 0.5 and not (d2 > (r - 0.7) ** 2 and rng.random() < ragged):
                put((math.floor(cx) + dx, math.floor(cy) + dy, z), f"{kind}_leaves")


def oak(x, y, base, kind="oak"):
    top = base + (rng.randint(5, 7) if kind == "birch" else rng.randint(4, 6)) - 1
    for z in range(base, top + 1):
        log(x, y, z, kind)
    for z, r in ((top - 1, 2.2), (top, 2.2), (top + 1, 1.2), (top + 2, 0.8)):
        blob(x, y, z, r, kind)


def spruce(x, y, base):
    top = base + rng.randint(9, 15) - 1
    for z in range(base, top + 1):
        log(x, y, z, "spruce")
    for k, z in enumerate(range(top + 1, base + 2, -1)):   # cone from the tip down, alternating rings
        blob(x, y, z, 0 if k == 0 else min(3, (k + 1) // 3 + k % 2), "spruce", ragged=0.15)


def dark_oak(x, y, base):
    top = base + rng.randint(6, 8) - 1
    for dx in (0, 1):
        for dy in (0, 1):
            for z in range(min(H[(x + dx, y + dy)] for dx in (0, 1) for dy in (0, 1)), top + 1):
                log(x + dx, y + dy, z, "dark_oak")
    for z, r in ((top - 1, 4.2), (top, 4.5), (top + 1, 3.3), (top + 2, 2.0)):
        blob(x + 0.5, y + 0.5, z, r, "dark_oak", ragged=0.5)


for gx in range(X0 + 3, X1 - 2, 4):
    for gy in range(Y0 + 3, Y1 - 2, 4):
        x, y = gx + rng.randint(-1, 1), gy + rng.randint(-1, 1)
        h, roll, pick = H[(x, y)], rng.random(), rng.random()
        if roll > 0.5 + 0.35 * noise.noise(Vector((x * 0.03, y * 0.03, 2.2))):   # clearings
            continue
        if TOP[(x, y)] not in ("grass_block", "podzol", "moss_block", "coarse_dirt") or slope(x, y) > 2:
            continue
        region = noise.noise(Vector((x * 0.02, y * 0.02, 4.4)))
        kind = ("spruce" if h >= 18 or region < -0.2 else "birch" if pick < 0.08
                else "dark_oak" if region > 0.05 and pick < 0.55 else "oak")
        margin = 5.5 if kind == "dark_oak" else 3.5
        if abs(y) < LANE + margin or near_sight(x, y, margin) is not None or arena_d(x, y) < ARENA[2] + margin - 2:
            continue
        {"spruce": spruce, "dark_oak": dark_oak}.get(kind, lambda a, b, c: oak(a, b, c, kind))(x, y, h)

# boulders: little mossy piles, part of the solid terrain
for (x, y), h in H.items():
    if abs(y) >= LANE + 2 and rng.random() < 0.003 and TOP[(x, y)] != "gravel" and near_sight(x, y, 3) is None:
        for dx, dy, dz in ((0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0), (0, 0, 1), (1, 0, 1)):
            if rng.random() < 0.8 and (x + dx, y + dy) in H:
                terrain[(x + dx, y + dy, H[(x + dx, y + dy)] + dz)] = (
                    rng.choice(["mossy_cobblestone", "mossy_cobblestone", "cobblestone", "andesite"]), {})
for k in [k for k in terrain if arena_d(k[0], k[1]) < ARENA[2] + 2 and k[2] >= H[(k[0], k[1])]]:
    del terrain[k]                            # no boulders in the clearing

# --- ground plants ----------------------------------------------------------------------------------------
plants = {}
FLOWERS = ["lily_of_the_valley", "cornflower", "poppy", "azure_bluet"]
for (x, y), h in H.items():
    r = rng.random()
    if TOP[(x, y)] not in ("grass_block", "podzol", "moss_block") or abs(y) < 1.5 or (x, y) in trunks \
            or (x, y, h) in trees or (x, y, h) in terrain or near_sight(x, y, 1.5) is not None:
        continue
    if arena_d(x, y) < ARENA[2] and (arena_d(x, y) < 10 or not (r < 0.1 or 0.37 <= r < 0.38)):
        continue                              # clearing: only short grass and flowers, nothing to hide feet
    if r < 0.18:
        plants[(x, y, h)] = ("short_grass", {})
    elif r < 0.28:
        plants[(x, y, h)] = ("fern", {})
    elif r < 0.33 or r < 0.35:
        tall = "large_fern" if r < 0.33 else "tall_grass"
        if (x, y, h + 1) not in trees:
            plants[(x, y, h)] = (tall, {"half": "lower"})
            plants[(x, y, h + 1)] = (tall, {"half": "upper"})
    elif r < 0.36:
        plants[(x, y, h)] = ("sweet_berry_bush", {"age": "3"})
    elif r < 0.37:
        plants[(x, y, h)] = (rng.choice(["brown_mushroom", "red_mushroom"]), {})
    elif r < 0.38:
        plants[(x, y, h)] = (rng.choice(FLOWERS), {})

# --- objects ----------------------------------------------------------------------------------------------
coll = bpy.data.collections["Demo_Course"]
for ob in list(coll.objects):
    me = ob.data
    bpy.data.objects.remove(ob)
    if me and me.users == 0:
        bpy.data.meshes.remove(me)
t1 = time.time()
obs = [M.build_blocks(terrain, "Forest_Terrain", coll, solid=buried),
       M.build_blocks(trees, "Forest_Trees", coll, solid=buried, fast_leaves=True),
       M.build_blocks(plants, "Forest_Plants", coll)]

# --- mood: low warm sun, duller sky, light fog ---------------------------------------------------------------
world = bpy.data.scenes["Demo_Scripted"].world
nt = world.node_tree
bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.23, 0.29, 0.37, 1.0)
bg.inputs["Strength"].default_value = 0.8
for n in [n for n in nt.nodes if n.type == "PRINCIPLED_VOLUME"]:
    nt.nodes.remove(n)                        # a world volume is infinitely deep in EEVEE: it eats the sun
fog_mat = bpy.data.materials.get("Forest_Fog") or bpy.data.materials.new("Forest_Fog")
fog_mat.use_nodes = True
fnt = fog_mat.node_tree
for n in list(fnt.nodes):
    fnt.nodes.remove(n)
vol = fnt.nodes.new("ShaderNodeVolumePrincipled")
vol.inputs["Density"].default_value = 0.004
vol.inputs["Color"].default_value = (0.55, 0.62, 0.70, 1.0)
fnt.links.new(vol.outputs[0], fnt.nodes.new("ShaderNodeOutputMaterial").inputs["Volume"])
fog_me = bpy.data.meshes.new("Forest_Fog")
fog_me.from_pydata([(x, y, z) for x in (X0, X1) for y in (Y0, Y1) for z in (-1, 60)], [],
                   [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
# shortcut: fog box only covers the map up to 60 blocks high; raise it if mountains go higher
fog_me.materials.append(fog_mat)
fog = bpy.data.objects.new("Forest_Fog", fog_me)
coll.objects.link(fog)
sun = bpy.data.objects["VoxelSun"]
sun.rotation_euler = (math.radians(64), 0, math.radians(-35))          # ~26 degrees above the horizon
sun.data.energy, sun.data.color = 3.6, (1.0, 0.86, 0.70)
for s in bpy.data.scenes:
    if hasattr(s.eevee, "volumetric_end"):
        s.eevee.volumetric_end = 160

print(f"forest: {len(H)} columns, heights {min(H.values())}-{max(H.values())}, {len(trunks)} trunk columns, "
      f"{sum(1 for b in trees.values() if b[0].endswith('leaves'))} leaves, {len(plants)} plant blocks; faces: "
      + ", ".join(f"{o.name} {len(o.data.polygons)}" for o in obs)
      + f"; {len(sight)} sight lines; build {t1 - t0:.0f}s + mesh {time.time() - t1:.0f}s")
