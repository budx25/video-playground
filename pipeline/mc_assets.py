"""Block textures from folders you fill, and characters skinned from standard 64x64 skin PNGs.

Run inside Blender. Block textures:   assets/minecraft-assets-*/assets/minecraft/textures/block/<name>.png,
                                      then assets/textures/block/<name>.png, then the Kenney pack
                     Player skins:    assets/skins/<name>.png           (64x64, or legacy 64x32)
"""
import glob
import os
import bpy
import bmesh

ROOT = "D:/personal/video-playground"
MC_DIR = (sorted(glob.glob(f"{ROOT}/assets/minecraft-assets-*/assets/minecraft")) or [None])[-1]
BLOCK_DIR = f"{ROOT}/assets/textures/block"
BLOCK_DIRS = ([f"{MC_DIR}/textures/block"] if MC_DIR else []) + [BLOCK_DIR]
SKIN_DIR = f"{ROOT}/assets/skins"
FALLBACK_DIR = f"{ROOT}/assets/kenney-voxel-pack/extracted/PNG/Tiles"
FALLBACK = {"grass_block_top": "grass_top", "grass_block_side": "dirt_grass", "dirt": "dirt", "stone": "stone"}
PX = 1.875 / 32                            # one model pixel: the 32 px player is 1.875 blocks tall
GLOW_THRESHOLD = 0.97                      # skin pixels whose brightest channel is above this glow
GLOW_STRENGTH = 4.0


def srgb_to_linear(c):
    return ((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92


def colormap_tint(kind, temperature=0.8, downfall=0.4, default=(0.283, 0.509, 0.100, 1.0)):
    """Linear RGBA biome tint from textures/colormap/<kind>.png, looked up like the game (default: plains)."""
    path = f"{MC_DIR}/textures/colormap/{kind}.png" if MC_DIR else ""
    if not os.path.isfile(path):
        return default
    img = bpy.data.images.load(path, check_existing=True)
    w, h = img.size
    t = min(max(temperature, 0.0), 1.0)
    d = min(max(downfall, 0.0), 1.0) * t
    x, y = int((1 - t) * (w - 1)), int((1 - d) * (h - 1))
    i = ((h - 1 - y) * w + x) * 4                 # Blender rows start at the bottom
    return (*(srgb_to_linear(c) for c in img.pixels[i:i + 3]), 1.0)


GRASS_TINT = colormap_tint("grass")         # applied to greyscale grass textures
FOLIAGE_TINT = colormap_tint("foliage")


# --- block textures -----------------------------------------------------------------
def block_image(name):
    """Image for a block texture name; returns (image, from_user_folder) or (None, False)."""
    paths = [(f"{d}/{name}.png", True) for d in BLOCK_DIRS] + [(f"{FALLBACK_DIR}/{FALLBACK.get(name, '')}.png", False)]
    for path, user in paths:
        if os.path.isfile(path):
            return bpy.data.images.load(path, check_existing=True), user
    return None, False


def is_greyscale(img):
    px = img.pixels[:]
    for i in range(0, len(px), 4 * 7):     # every 7th pixel is plenty
        if px[i + 3] > 0.5 and (abs(px[i] - px[i + 1]) > 0.03 or abs(px[i + 1] - px[i + 2]) > 0.03):
            return False
    return True


def _projected_uv(nt):
    """UV from object position, picked per face by normal. Blocks are 1 m, centred on integers."""
    N, L = nt.nodes.new, nt.links.new
    tc = N("ShaderNodeTexCoord"); tc.location = (-1600, 0)
    add = N("ShaderNodeVectorMath"); add.operation = "ADD"; add.inputs[1].default_value = (0.5, 0.5, 0.5)
    add.location = (-1400, 100); L(tc.outputs["Object"], add.inputs[0])
    sp = N("ShaderNodeSeparateXYZ"); sp.location = (-1250, 100); L(add.outputs[0], sp.inputs[0])
    sn = N("ShaderNodeSeparateXYZ"); sn.location = (-1250, -250); L(tc.outputs["Normal"], sn.inputs[0])

    def comb(a, b, y):
        c = N("ShaderNodeCombineXYZ"); c.location = (-1050, y)
        L(sp.outputs[a], c.inputs[0]); L(sp.outputs[b], c.inputs[1]); return c

    def facing(axis, y):
        a = N("ShaderNodeMath"); a.operation = "ABSOLUTE"; a.location = (-1050, y); L(sn.outputs[axis], a.inputs[0])
        g = N("ShaderNodeMath"); g.operation = "GREATER_THAN"; g.inputs[1].default_value = 0.5
        g.location = (-900, y); L(a.outputs[0], g.inputs[0]); return g

    m1 = N("ShaderNodeMix"); m1.data_type = "VECTOR"; m1.location = (-750, 0)
    L(facing("X", -300).outputs[0], m1.inputs["Factor"])
    L(comb("X", "Z", -100).outputs[0], m1.inputs[4]); L(comb("Y", "Z", 50).outputs[0], m1.inputs[5])
    m2 = N("ShaderNodeMix"); m2.data_type = "VECTOR"; m2.location = (-600, 0)
    L(facing("Z", -450).outputs[0], m2.inputs["Factor"])
    L(m1.outputs[1], m2.inputs[4]); L(comb("X", "Y", 200).outputs[0], m2.inputs[5])
    return m2.outputs[1], sn.outputs["Z"]


def _face_color(nt, uv, name, y, tint_greyscale=True, tint=GRASS_TINT):
    N, L = nt.nodes.new, nt.links.new
    img, user = block_image(name)
    if img is None:
        raise FileNotFoundError(f"no texture for {name}: put {name}.png in one of {BLOCK_DIRS}")
    t = N("ShaderNodeTexImage"); t.image = img; t.interpolation = "Closest"; t.location = (-400, y)
    L(uv, t.inputs["Vector"])
    color = t.outputs["Color"]
    if tint_greyscale and user and is_greyscale(img):
        m = N("ShaderNodeMix"); m.data_type = "RGBA"; m.blend_type = "MULTIPLY"; m.location = (-150, y)
        m.inputs["Factor"].default_value = 1.0
        L(color, m.inputs[6]); m.inputs[7].default_value = tint
        color = m.outputs[2]
    return color, t, user


def block_material(mat_name, top, side, bottom, side_overlay=None):
    mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        if n.type not in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL"):
            nt.nodes.remove(n)
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    N, L = nt.nodes.new, nt.links.new
    uv, nz = _projected_uv(nt)
    used = {}
    if top == side == bottom:
        color, _, used[top] = _face_color(nt, uv, top, 0, tint_greyscale=False)
    else:
        c_top, _, used[top] = _face_color(nt, uv, top, 300)
        c_side, _, used[side] = _face_color(nt, uv, side, 0, tint_greyscale=False)
        c_bot, _, used[bottom] = _face_color(nt, uv, bottom, -300, tint_greyscale=False)
        ov_img = block_image(side_overlay)[1] if side_overlay else False
        if ov_img:                          # greyscale fringe drawn over the side, tinted green
            c_ov, t_ov, _ = _face_color(nt, uv, side_overlay, -600)
            mo = N("ShaderNodeMix"); mo.data_type = "RGBA"; mo.location = (100, 0)
            L(t_ov.outputs["Alpha"], mo.inputs["Factor"]); L(c_side, mo.inputs[6]); L(c_ov, mo.inputs[7])
            c_side = mo.outputs[2]
        up = N("ShaderNodeMath"); up.operation = "GREATER_THAN"; up.inputs[1].default_value = 0.5
        up.location = (100, -400); L(nz, up.inputs[0])
        dn = N("ShaderNodeMath"); dn.operation = "LESS_THAN"; dn.inputs[1].default_value = -0.5
        dn.location = (100, -550); L(nz, dn.inputs[0])
        ma = N("ShaderNodeMix"); ma.data_type = "RGBA"; ma.location = (300, 100)
        L(up.outputs[0], ma.inputs["Factor"]); L(c_side, ma.inputs[6]); L(c_top, ma.inputs[7])
        mb = N("ShaderNodeMix"); mb.data_type = "RGBA"; mb.location = (480, 100)
        L(dn.outputs[0], mb.inputs["Factor"]); L(ma.outputs[2], mb.inputs[6]); L(c_bot, mb.inputs[7])
        color = mb.outputs[2]
    L(color, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.9
    bsdf.location = (700, 0); out.location = (1000, 0)
    return mat, used


def cutout_material(mat_name, name, tint=GRASS_TINT, projected=False):
    """Alpha-cutout texture (leaves, plants); greyscale textures are multiplied by tint (linear RGBA).
    projected: UV from block position (leaf cubes); otherwise the mesh's UV map (crossed plant quads)."""
    mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        if n.type not in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL"):
            nt.nodes.remove(n)
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    uv = _projected_uv(nt)[0] if projected else nt.nodes.new("ShaderNodeTexCoord").outputs["UV"]
    color, t, _ = _face_color(nt, uv, name, 0, tint=tint)
    nt.links.new(color, bsdf.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Roughness"].default_value = 0.9
    if hasattr(mat, "use_transparent_shadow"):
        mat.use_transparent_shadow = True        # leaf gaps let sunlight through
    return mat


def setup_block_materials():
    """(Re)builds Voxel_Grass/Dirt/Stone from the texture folder. Returns which files came from you."""
    report = {}
    for mat_name, faces in (("Voxel_Grass", ("grass_block_top", "grass_block_side", "dirt", "grass_block_side_overlay")),
                            ("Voxel_Dirt", ("dirt", "dirt", "dirt", None)),
                            ("Voxel_Stone", ("stone", "stone", "stone", None))):
        _, used = block_material(mat_name, *faces[:3], side_overlay=faces[3])
        report.update(used)
    return {k: ("your folder" if v else "Kenney fallback") for k, v in report.items()}


# --- player skins ---------------------------------------------------------------------
def box_rects(u, v, w, h, d):
    """Standard skin unfold of a w x h x d box at (u, v): face -> (x, y, width, height), y down."""
    return {"top": (u + d, v, w, d), "bottom": (u + d + w, v, w, d),
            "right": (u, v + d, d, h), "front": (u + d, v + d, w, h),
            "left": (u + d + w, v + d, d, h), "back": (u + 2 * d + w, v + d, w, h)}


# part: (size w,h,d in px, base uv origin, overlay uv origin, overlay inflate px)
SKIN_PARTS = {
    "head": ((8, 8, 8), (0, 0), (32, 0), 0.5),
    "body": ((8, 12, 4), (16, 16), (16, 32), 0.25),
    "armR": ((4, 12, 4), (40, 16), (40, 32), 0.25),
    "armL": ((4, 12, 4), (32, 48), (48, 48), 0.25),
    "legR": ((4, 12, 4), (0, 16), (0, 32), 0.25),
    "legL": ((4, 12, 4), (16, 48), (0, 48), 0.25),
}


def _face_corners(x, y, z):
    """Corners BL, BR, TR, TL as the texture sees each face; the model faces +X, its right is -Y."""
    return {"front": [(x, -y, -z), (x, y, -z), (x, y, z), (x, -y, z)],
            "back": [(-x, y, -z), (-x, -y, -z), (-x, -y, z), (-x, y, z)],
            "right": [(-x, -y, -z), (x, -y, -z), (x, -y, z), (-x, -y, z)],
            "left": [(x, y, -z), (-x, y, -z), (-x, y, z), (x, y, z)],
            "top": [(x, -y, z), (x, y, z), (-x, y, z), (-x, -y, z)],
            "bottom": [(-x, -y, -z), (-x, y, -z), (x, y, -z), (x, -y, -z)]}


def _add_skin_box(bm, uv_layer, size, uv_origin, inflate, offset, tex_w, tex_h):
    w, h, d = size
    hx, hy, hz = (d / 2 + inflate) * PX, (w / 2 + inflate) * PX, (h / 2 + inflate) * PX
    rects = box_rects(*uv_origin, w, h, d)
    for face, corners in _face_corners(hx, hy, hz).items():
        verts = [bm.verts.new((cx + offset[0], cy + offset[1], cz + offset[2])) for cx, cy, cz in corners]
        f = bm.faces.new(verts)
        rx, ry, rw, rh = rects[face]
        uvs = [(rx, ry + rh), (rx + rw, ry + rh), (rx + rw, ry), (rx, ry)]
        for loop, (px, py) in zip(f.loops, uvs):
            loop[uv_layer].uv = (px / tex_w, 1 - py / tex_h)


def skin_material(skin_path):
    name = "Skin_" + os.path.splitext(os.path.basename(skin_path))[0]
    img = bpy.data.images.load(skin_path, check_existing=True)
    img.reload()
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        if n.type not in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL"):
            nt.nodes.remove(n)
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = img; t.interpolation = "Closest"; t.location = (-400, 0)
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Roughness"].default_value = 0.9
    # pure-bright pixels (eyes, stars) glow: emission where the brightest channel is ~1.0
    N, L = nt.nodes.new, nt.links.new
    sep = N("ShaderNodeSeparateColor"); sep.location = (-150, -300); L(t.outputs["Color"], sep.inputs[0])
    m1 = N("ShaderNodeMath"); m1.operation = "MAXIMUM"; m1.location = (0, -300)
    L(sep.outputs[0], m1.inputs[0]); L(sep.outputs[1], m1.inputs[1])
    m2 = N("ShaderNodeMath"); m2.operation = "MAXIMUM"; m2.location = (150, -300)
    L(m1.outputs[0], m2.inputs[0]); L(sep.outputs[2], m2.inputs[1])
    gt = N("ShaderNodeMath"); gt.operation = "GREATER_THAN"; gt.inputs[1].default_value = GLOW_THRESHOLD
    gt.location = (300, -300); L(m2.outputs[0], gt.inputs[0])
    st = N("ShaderNodeMath"); st.operation = "MULTIPLY"; st.inputs[1].default_value = GLOW_STRENGTH
    st.location = (450, -300); L(gt.outputs[0], st.inputs[0])
    L(t.outputs["Color"], bsdf.inputs["Emission Color"])
    L(st.outputs[0], bsdf.inputs["Emission Strength"])
    return mat, img


def skin_character(tag, skin_path, coll, slim=False):
    """Blocky player with the game's proportions and pivots, UV-mapped to the skin. Faces +X."""
    mat, img = skin_material(skin_path)
    tex_w, tex_h = img.size
    legacy = tex_h == 32                  # 64x32: no overlays except the hat, left limbs reuse the right
    root = bpy.data.objects.new(f"{tag}_root", None)
    root.empty_display_type = "PLAIN_AXES"
    coll.objects.link(root)
    parts = {"root": root}
    aw = 3 if slim else 4
    # part: (pivot in px, mesh offset from pivot in px)
    layout = {"body": ((0, 0, 12), (0, 0, 6)), "head": ((0, 0, 24), (0, 0, 4)),
              "armR": ((0, -5, 22), (0, -(aw - 2) / 2, -4)),   # arm centre sits 1 px (slim 0.5) outside its pivot
              "armL": ((0, 5, 22), (0, (aw - 2) / 2, -4)),
              "legR": ((0, -1.9, 12), (0, 0, -6)), "legL": ((0, 1.9, 12), (0, 0, -6))}
    for part, (size, base_uv, over_uv, inflate) in SKIN_PARTS.items():
        if part.startswith("arm"):
            size = (aw, 12, 4)
        if legacy and part.endswith("L"):
            base_uv = SKIN_PARTS[part[:-1] + "R"][1]
        pivot, off = layout[part]
        off_m = tuple(o * PX for o in off)
        me = bpy.data.meshes.new(f"{tag}_{part}")
        bm = bmesh.new()
        uv_layer = bm.loops.layers.uv.new("UVMap")
        _add_skin_box(bm, uv_layer, size, base_uv, 0, off_m, tex_w, tex_h)
        if not legacy or part == "head":
            _add_skin_box(bm, uv_layer, size, over_uv, inflate, off_m, tex_w, tex_h)
        bm.to_mesh(me); bm.free()
        me.materials.append(mat)
        ob = bpy.data.objects.new(f"{tag}_{part}", me)
        coll.objects.link(ob)
        ob.parent = root
        ob.location = tuple(p * PX for p in pivot)
        parts[part] = ob
    return parts


# --- astral placeholder skins (original designs; overwrite the PNGs with your own) ------
SKIN_PALETTES = {
    "red": dict(skin=(0.78, 0.56, 0.44), hair=(0.10, 0.04, 0.04), robe=(0.10, 0.02, 0.05),
                nebula=(0.42, 0.05, 0.12), accent=(0.85, 0.32, 0.12), trim=(0.90, 0.66, 0.22),
                star=(1.0, 0.93, 0.75), eye=(1.0, 0.72, 0.18), glove=(0.09, 0.05, 0.05), seed=7),
    "blue": dict(skin=(0.70, 0.56, 0.52), hair=(0.86, 0.88, 0.95), robe=(0.03, 0.03, 0.11),
                 nebula=(0.13, 0.10, 0.42), accent=(0.28, 0.62, 0.92), trim=(0.80, 0.85, 0.93),
                 star=(0.92, 0.97, 1.0), eye=(0.40, 1.0, 1.0), glove=(0.05, 0.05, 0.10), seed=11),
}
FACE_LIGHT = {"top": 1.12, "bottom": 0.68}   # side faces fade from 1.06 at the top to 0.86 at the bottom


def _hash01(x, y, seed):
    h = ((x * 73856093) ^ (y * 19349663) ^ (seed * 83492791)) & 0xFFFFFFFF
    h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
    return (h ^ (h >> 16)) / 0xFFFFFFFF


def _lerp(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def paint_astral_skin(path, skin, hair, robe, nebula, accent, trim, star, eye, glove, seed=1):
    """64x64 skin: hooded shadowed face with glowing eyes, starry nebula robe, metal trim.
    Glowing pixels are written at full brightness; everything else is capped below the glow threshold."""
    W = H = 64
    buf = [0.0] * (W * H * 4)

    def vnoise(x, y, cell):
        gx, gy = x / cell, y / cell
        ix, iy = int(gx), int(gy)
        fx, fy = gx - ix, gy - iy
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        r = lambda a, b: _hash01(a, b, seed + cell)
        top = r(ix, iy) + (r(ix + 1, iy) - r(ix, iy)) * fx
        bot = r(ix, iy + 1) + (r(ix + 1, iy + 1) - r(ix, iy + 1)) * fx
        return top + (bot - top) * fy

    def astral(x, y, stars=True, base=robe):
        c = _lerp(base, nebula, (vnoise(x, y, 5) - 0.35) * 2.2)
        wisp = vnoise(x + 31, y + 17, 3)
        if wisp > 0.72:
            c = _lerp(c, accent, (wisp - 0.72) * 2.5)
        if stars:
            s = _hash01(x * 7 + 1, y * 13 + 5, seed)
            if s > 0.965:
                return ("glow", star)
            if s > 0.93:
                return _lerp(c, star, 0.45)
        return c

    def put(x, y, value, face, v_frac, edge):
        if value is None:
            return
        i = ((H - 1 - y) * W + x) * 4
        if isinstance(value, tuple) and value and value[0] == "glow":
            buf[i:i + 4] = [*value[1], 1.0]
            return
        light = FACE_LIGHT.get(face, 1.06 - 0.2 * v_frac)
        light *= (0.9 if edge else 1.0) * (0.94 + 0.12 * _hash01(x, y, seed + 99))
        c = [min(1.0, ch * light) for ch in value]
        m = max(c)
        if m > 0.93:                        # keep ordinary pixels out of the glow range
            c = [ch * 0.93 / m for ch in c]
        buf[i:i + 4] = [*c, 1.0]

    def paint_box(origin, size, fn):
        for face, (rx, ry, rw, rh) in box_rects(*origin, *size).items():
            for py in range(rh):
                for px in range(rw):
                    edge = px in (0, rw - 1) or py in (0, rh - 1)
                    put(rx + px, ry + py, fn(face, px, py, rw, rh, rx + px, ry + py),
                        face, py / max(1, rh - 1), edge and face not in ("top", "bottom"))

    def head(face, u, v, w, h, x, y):
        if face in ("top", "back") or (face in ("right", "left") and v < 3):
            return _lerp(hair, robe, 0.2 * vnoise(x, y, 2))
        if face == "front":
            if v < 3:
                return _lerp(skin, robe, 0.85)                 # hood shadow over the brow
            if v == 4 and u in (2, 5):
                return ("glow", eye)
            if v == 4 and u in (1, 6):
                return _lerp(eye, robe, 0.55)
            return _lerp(skin, robe, 0.8 - 0.05 * (v - 3))    # face fades out of the dark
        return _lerp(skin, robe, 0.25 if face != "bottom" else 0.6)

    def hood(face, u, v, w, h, x, y):
        if face == "bottom":
            return None
        if face == "front":
            if v == 1 and 0 < u < w - 1:
                return trim
            return astral(x, y, stars=False) if v < 2 or u in (0, w - 1) else None
        front_edge = (face == "right" and u == w - 1) or (face == "left" and u == 0) or (face == "top" and v == h - 1)
        return trim if front_edge else astral(x, y)

    def body(face, u, v, w, h, x, y):
        if face in ("top", "bottom"):
            return astral(x, y, stars=False)
        if v == 8:
            return trim                                         # belt
        if face == "front":
            if u in (3, 4):
                return _lerp(trim, robe, 0.25)                 # robe opening
            if (u, v) in ((5, 2), (7, 3), (6, 5)):
                return ("glow", star)                          # constellation emblem
            if (u, v) in ((6, 2), (6, 3), (6, 4)):
                return _lerp(trim, robe, 0.5)
        return astral(x, y)

    def cloak(face, u, v, w, h, x, y):
        if face == "bottom":
            return None
        if face == "front":
            return astral(x, y, base=_lerp(robe, glove, 0.4)) if u in (0, w - 1) else None
        return astral(x, y, base=_lerp(robe, glove, 0.4))

    def arm(face, u, v, w, h, x, y):
        if face == "bottom" or (face != "top" and v == h - 1):
            return glove
        if face != "top" and v in (h - 3, h - 2):
            return trim                                         # cuff
        return astral(x, y, stars=face != "top")

    def pauldron(face, u, v, w, h, x, y):
        if face == "top":
            return _lerp(robe, trim, 0.3)
        if face == "bottom" or v > 3:
            return None
        return trim if v == 3 else _lerp(astral(x, y, stars=False), trim, 0.3)

    def leg(face, u, v, w, h, x, y):
        if face == "bottom" or (face != "top" and v > 8):
            return _lerp(glove, robe, 0.3)                     # boots
        if face != "top" and v == 8:
            return trim
        return astral(x, y, stars=False, base=_lerp(robe, glove, 0.5))

    paint_box((0, 0), (8, 8, 8), head)
    paint_box((32, 0), (8, 8, 8), hood)
    paint_box((16, 16), (8, 12, 4), body)
    paint_box((16, 32), (8, 12, 4), cloak)
    for base, over in (((40, 16), (40, 32)), ((32, 48), (48, 48))):
        paint_box(base, (4, 12, 4), arm)
        paint_box(over, (4, 12, 4), pauldron)
    for base in ((0, 16), (16, 48)):
        paint_box(base, (4, 12, 4), leg)

    img = bpy.data.images.new(os.path.basename(path), W, H, alpha=True)
    img.pixels[:] = buf
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return path


def ensure_skin(name, force=False):
    """Path to assets/skins/<name>.png, painting the astral placeholder if it's missing (or force)."""
    path = f"{SKIN_DIR}/{name}.png"
    if force or not os.path.isfile(path):
        os.makedirs(SKIN_DIR, exist_ok=True)
        paint_astral_skin(path, **SKIN_PALETTES[name])
    return path


assert box_rects(0, 0, 8, 8, 8)["front"] == (8, 8, 8, 8)
assert box_rects(16, 16, 8, 12, 4)["back"] == (32, 20, 8, 12)
assert box_rects(40, 16, 4, 12, 4)["right"] == (40, 20, 4, 12)
