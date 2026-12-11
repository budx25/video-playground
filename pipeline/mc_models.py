"""Minecraft-format JSON block and item models -> Blender meshes.

Blocks: blockstates/<block>.json picks models for a block state (variants or multipart); models/*.json give
cuboid elements, merged through their parent chain. Items: generated sprites are extruded 1 px thick, the
way the game does it. Reads the asset tree mc_assets.MC_DIR found.
Coordinates: 1 block = 1 m, blocks centred on integers; game east/up/south = Blender +x/+z/-y.
Self-check: demo/test_models.py builds a row of tricky blocks and asserts on them.
"""
import json
import math
import os
import bpy
from mathutils import Matrix, Vector
import mc_assets

MC = mc_assets.MC_DIR
_cache, _alpha = {}, {}
DIRS = {"north": (0, 0, -1), "south": (0, 0, 1), "west": (-1, 0, 0), "east": (1, 0, 0), "up": (0, 1, 0), "down": (0, -1, 0)}
_DIR_NAME = {v: k for k, v in DIRS.items()}


def _json(kind, name):
    name = name.split(":")[-1]
    if (kind, name) not in _cache:
        with open(f"{MC}/{kind}/{name}.json", encoding="utf-8") as f:
            _cache[(kind, name)] = json.load(f)
    return _cache[(kind, name)]


def resolve_model(name):
    """A model merged with its parents: elements (nearest that has any), textures and display (child wins)."""
    textures, display, elements, chain = {}, {}, None, []
    while name:
        name = name.split(":")[-1]
        chain.append(name)
        if name.startswith("builtin/"):
            break
        m = _json("models", name)
        for k, v in m.get("textures", {}).items():
            textures.setdefault(k, v)
        for k, v in m.get("display", {}).items():
            display.setdefault(k, v)
        if elements is None and "elements" in m:
            elements = m["elements"]
        name = m.get("parent")
    return {"elements": elements or [], "textures": textures, "display": display, "chain": chain}


def _tex(textures, ref):
    for _ in range(16):                     # '#side' -> '#all' -> 'minecraft:block/stone'
        if isinstance(ref, dict):           # newer form: {"sprite": ..., "force_translucent": ...}
            ref = ref.get("sprite", "")
        if not ref.startswith("#"):
            return ref.split(":")[-1]
        ref = textures.get(ref[1:], "")
    return None


# --- textures, tints, materials -----------------------------------------------------------------
def texture_image(path):
    """path like 'block/oak_planks' or 'item/diamond_sword'."""
    if not path:
        return None
    p = f"{MC}/textures/{path}.png"
    if os.path.isfile(p):
        return bpy.data.images.load(p, check_existing=True)
    return mc_assets.block_image(path[6:])[0] if path.startswith("block/") else None


def has_alpha(img):
    if img.name not in _alpha:
        _alpha[img.name] = any(a < 0.99 for a in img.pixels[3::4])
    return _alpha[img.name]


def _hex(h):
    return (*(mc_assets.srgb_to_linear(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)), 1.0)


def _to_srgb(c):
    return 1.055 * c ** (1 / 2.4) - 0.055 if c > 0.0031308 else c * 12.92


BIOME = {"grass": mc_assets.GRASS_TINT, "foliage": mc_assets.FOLIAGE_TINT}   # set_biome() changes these
FIXED_TINT = {"birch_leaves": _hex("80A755"), "spruce_leaves": _hex("619961")}   # hardcoded in the game


def set_biome(temperature, downfall, dark_forest=False):
    """Grass and foliage tints from the colormaps, like a biome with these climate values."""
    BIOME["grass"] = mc_assets.colormap_tint("grass", temperature, downfall)
    BIOME["foliage"] = mc_assets.colormap_tint("foliage", temperature, downfall)
    if dark_forest:                         # dark forest grass: (color + 0x28340A) / 2
        BIOME["grass"] = (*(mc_assets.srgb_to_linear((_to_srgb(c) + a / 255) / 2)
                            for c, a in zip(BIOME["grass"][:3], (0x28, 0x34, 0x0A))), 1.0)


def tint_for(block):
    if block in FIXED_TINT:
        return FIXED_TINT[block]
    return BIOME["foliage"] if block.endswith("leaves") or block == "vine" else BIOME["grass"]


def material(ref, tint=None):
    img = texture_image(ref)
    name = f"MC_{ref}" + ("" if tint is None else "_%02x%02x%02x" % tuple(round(_to_srgb(c) * 255) for c in tint[:3]))
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = img; t.interpolation = "Closest"; t.location = (-500, 0)
        color = t.outputs["Color"]
        if tint is not None:
            m = nt.nodes.new("ShaderNodeMix"); m.data_type = "RGBA"; m.blend_type = "MULTIPLY"; m.location = (-250, 0)
            m.inputs["Factor"].default_value = 1.0
            nt.links.new(color, m.inputs[6]); m.inputs[7].default_value = tint
            color = m.outputs[2]
        nt.links.new(color, bsdf.inputs["Base Color"])
        if img is not None and has_alpha(img):
            nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
            if hasattr(mat, "use_transparent_shadow"):
                mat.use_transparent_shadow = True
        bsdf.inputs["Roughness"].default_value = 0.9
    return mat, img


# --- geometry ------------------------------------------------------------------------------------
def _corners(d, f, t):
    """Face corners top-left, bottom-left, bottom-right, top-right as seen from outside (game coords, px)."""
    fx, fy, fz = f
    tx, ty, tz = t
    return {"north": [(tx, ty, fz), (tx, fy, fz), (fx, fy, fz), (fx, ty, fz)],
            "south": [(fx, ty, tz), (fx, fy, tz), (tx, fy, tz), (tx, ty, tz)],
            "west": [(fx, ty, fz), (fx, fy, fz), (fx, fy, tz), (fx, ty, tz)],
            "east": [(tx, ty, tz), (tx, fy, tz), (tx, fy, fz), (tx, ty, fz)],
            "up": [(fx, ty, fz), (fx, ty, tz), (tx, ty, tz), (tx, ty, fz)],
            "down": [(fx, fy, tz), (fx, fy, fz), (tx, fy, fz), (tx, fy, tz)]}[d]


def _proj(d, p):
    """The game's default UV (px) of a point on a face facing d."""
    x, y, z = p
    return {"up": (x, z), "down": (x, 16 - z), "north": (16 - x, 16 - y), "south": (x, 16 - y),
            "west": (z, 16 - y), "east": (16 - z, 16 - y)}[d]


class Builder:
    def __init__(self):
        self.verts, self.faces, self.uvs, self.mats, self.keys = [], [], [], [], {}

    def quad(self, pts, uvs_px, ref, tint=None):
        """pts: 4 Blender-space corners; uvs_px: matching (u, v) in texture pixels, 0-16, v down."""
        key = (ref, tint)
        if key not in self.keys:
            mat, img = material(ref, tint)
            w, h = img.size if img else (16, 16)
            self.keys[key] = (len(self.keys), mat, w / h if h > w else 1.0)   # animated strips: first frame
        idx, _, aspect = self.keys[key]
        n = len(self.verts)
        self.verts.extend(pts)
        self.faces.append((n, n + 1, n + 2, n + 3))
        self.uvs.extend((u / 16, 1 - v / 16 * aspect) for u, v in uvs_px)
        self.mats.append(idx)

    def to_object(self, name, coll):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.verts, [], self.faces)
        me.polygons.foreach_set("material_index", self.mats)
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", [c for uv in self.uvs for c in uv])
        for _, mat, _ in sorted(self.keys.values(), key=lambda k: k[0]):
            me.materials.append(mat)
        me.update()
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        return ob


def _element_matrix(er):
    if "axis" in er:
        a = math.radians(er.get("angle", 0))
        m = Matrix.Rotation(a, 3, er["axis"].upper())
        if er.get("rescale") and abs(math.cos(a)) > 1e-6:
            s = 1 / math.cos(a)                 # stretch back to full size across the rotation plane
            m = Matrix.Diagonal([1 if ax == er["axis"] else s for ax in "xyz"]) @ m
        return m
    r = lambda ax: Matrix.Rotation(math.radians(er.get(ax, 0)), 3, ax.upper())
    return r("x") @ r("y") @ r("z")


def model_faces(model, x_rot=0, y_rot=0, uvlock=False, tint=None):
    """A resolved model's faces, rotated like a blockstate variant: [(cull, pts, uvs, ref, tint)].
    cull: Blender offset of the neighbour whose full face hides this one, or None.
    pts: 4 Blender-space corners around the block centre."""
    out = []
    R = Matrix.Rotation(math.radians(-y_rot), 3, "Y") @ Matrix.Rotation(math.radians(-x_rot), 3, "X")
    C = Vector((8, 8, 8))
    seen = set()
    for el in model["elements"]:
        box = (tuple(el["from"]), tuple(el["to"]))
        if box in seen:                       # overlay on the same box (grass sides): lift it off the base faces
            el = {**el, "from": [c - 0.02 for c in el["from"]], "to": [c + 0.02 for c in el["to"]]}
        seen.add(box)
        er = el.get("rotation")
        E, O = (_element_matrix(er), Vector(er["origin"])) if er else (None, None)
        for d, face in el["faces"].items():
            ref = _tex(model["textures"], face["texture"])
            if not ref:
                continue
            cull = None
            if face.get("cullface"):
                n = tuple(round(c) for c in R @ Vector(DIRS[face["cullface"]]))
                cull = (n[0], -n[2], n[1])
            corners = [Vector(c) for c in _corners(d, el["from"], el["to"])]
            if "uv" in face and not uvlock:
                u1, v1, u2, v2 = face["uv"]
                uvs = [(u1, v1), (u1, v2), (u2, v2), (u2, v1)]
            else:
                uvs = None if uvlock else [_proj(d, c) for c in corners]
            pts = [R @ ((E @ (c - O) + O if E else c) - C) + C for c in corners]
            if uvs is None:
                # shortcut: uvlock re-projects UVs in world space; exact for faces whose uv is the default region
                wd = _DIR_NAME.get(tuple(round(c) for c in R @ Vector(DIRS[d])), d)
                uvs = [_proj(wd, p) for p in pts]
            r = face.get("rotation", 0) // 90 % 4
            uvs = uvs[r:] + uvs[:r]
            out.append((cull, [(p.x / 16 - 0.5, 0.5 - p.z / 16, p.y / 16 - 0.5) for p in pts],
                        uvs, ref, tint if "tintindex" in face else None))
    return out


# --- blocks ----------------------------------------------------------------------------------------
def _when(cond, props):
    if "OR" in cond:
        return any(_when(c, props) for c in cond["OR"])
    if "AND" in cond:
        return all(_when(c, props) for c in cond["AND"])
    return all(str(props.get(k, "")).lower() in str(v).lower().split("|") for k, v in cond.items())


def block_models(block, props=None):
    """[{model, x, y, uvlock}] the blockstate picks; properties left out match any value."""
    props = props or {}
    bs = _json("blockstates", block)
    first = lambda a: a[0] if isinstance(a, list) else a   # shortcut: weighted random variants -> first one
    if "variants" in bs:
        for key, v in bs["variants"].items():
            pairs = [kv.split("=") for kv in key.split(",")] if key else []
            if all(str(props.get(k, val)).lower() == val for k, val in pairs):
                return [first(v)]
        raise KeyError(f"{block}: no variant for {props}")
    return [first(p["apply"]) for p in bs["multipart"] if "when" not in p or _when(p["when"], props)]


_occl = {}


def block_occludes(block, props=None):
    """True if the block hides its neighbours' touching faces: a full opaque cube element."""
    key = (block, tuple(sorted((props or {}).items())))
    if key not in _occl:
        _occl[key] = False
        for ap in block_models(block, props):
            m = resolve_model(ap["model"])
            for el in m["elements"]:
                if list(el["from"]) == [0, 0, 0] and list(el["to"]) == [16, 16, 16] and "rotation" not in el \
                        and len(el["faces"]) == 6:
                    imgs = [texture_image(_tex(m["textures"], f["texture"])) for f in el["faces"].values()]
                    if all(i is not None and not has_alpha(i) for i in imgs):
                        _occl[key] = True
    return _occl[key]


_faces = {}


def state_faces(block, props=None):
    """All faces of a block state, computed once per state and tint."""
    props = props or {}
    tint = tint_for(block)
    key = (block, tuple(sorted(props.items())), tint)
    if key not in _faces:
        _faces[key] = [f for ap in block_models(block, props)
                       for f in model_faces(resolve_model(ap["model"]), ap.get("x", 0), ap.get("y", 0),
                                            ap.get("uvlock", False), tint)]
    return _faces[key]


def build_blocks(blocks, name, coll, solid=None, fast_leaves=False):
    """blocks: {(x, y, z): (block, props)} in Blender block coords -> one mesh object.
    solid(pos): optional, True for positions left out of `blocks` that still hide faces (buried ground).
    fast_leaves: leaves hide faces against leaves of the same kind (the game's fast graphics; far fewer faces)."""
    def occludes(p, block):
        b = blocks.get(p)
        if b is None:
            return bool(solid and solid(p))
        if b[0] == block and (block.endswith("glass") or (fast_leaves and block.endswith("leaves"))):
            return True                       # glass never draws faces between two glass blocks
        return block_occludes(*b)

    bld = Builder()
    for (x, y, z), (block, props) in blocks.items():
        for cull, pts, uvs, ref, tint in state_faces(block, props):
            if cull and occludes((x + cull[0], y + cull[1], z + cull[2]), block):
                continue
            bld.quad([(x + px, y + py, z + pz) for px, py, pz in pts], uvs, ref, tint)
    return bld.to_object(name, coll)


# --- items -------------------------------------------------------------------------------------------
def item_model(item):
    try:
        m = _json("items", item)["model"]
        if m.get("type", "").endswith(":select") and "fallback" in m:
            m = m["fallback"]                  # display-context select: the fallback is the in-hand model
        if m.get("type", "").endswith(":model"):
            return m["model"]
    except (FileNotFoundError, KeyError):
        pass
    return f"item/{item}"                      # shortcut: select/condition/special item definitions -> base model


def _extrude(bld, ref, z0=7.5, z1=8.5):
    img = texture_image(ref)
    w, h = img.size
    fh = min(w, h)
    px = img.pixels[:]
    s = 16 / w
    opaque = lambda i, j: 0 <= i < w and 0 <= j < fh and px[((h - 1 - j) * w + i) * 4 + 3] > 0.1
    to_b = lambda pts: [(x / 16 - 0.5, -(z / 16 - 0.5), y / 16 - 0.5) for x, y, z in pts]
    bld.quad(to_b(_corners("south", (0, 0, z0), (16, 16, z1))), [(0, 0), (0, 16), (16, 16), (16, 0)], ref)
    bld.quad(to_b(_corners("north", (0, 0, z0), (16, 16, z1))), [(16, 0), (16, 16), (0, 16), (0, 0)], ref)
    for j in range(fh):
        for i in range(w):
            if not opaque(i, j):
                continue
            x0, x1, y0, y1 = i * s, (i + 1) * s, 16 - (j + 1) * s, 16 - j * s
            q = 0.25 * s                       # sample inside the pixel, not on its transparent border
            uv = [(x0 + q, j * s + q), (x0 + q, y1 - y0 + j * s - q), (x1 - q, y1 - y0 + j * s - q), (x1 - q, j * s + q)]
            for ok, d, f, t in ((opaque(i - 1, j), "west", (x0, y0, z0), (x0, y1, z1)),
                                (opaque(i + 1, j), "east", (x1, y0, z0), (x1, y1, z1)),
                                (opaque(i, j - 1), "up", (x0, y1, z0), (x1, y1, z1)),
                                (opaque(i, j + 1), "down", (x0, y0, z0), (x1, y0, z1))):
                if not ok:
                    bld.quad(to_b(_corners(d, f, t)), uv, ref)


def build_item(item, name, coll):
    """Item as a mesh centred on its model centre; returns (object, display transforms from the model)."""
    m = resolve_model(item_model(item))
    bld = Builder()
    if "builtin/generated" in m["chain"]:
        for i in range(8):
            ref = m["textures"].get(f"layer{i}")
            if not ref:
                break
            _extrude(bld, _tex(m["textures"], ref), 7.5 - 0.01 * i, 8.5 + 0.01 * i)
    else:
        for _, pts, uvs, ref, tint in model_faces(m):
            bld.quad(pts, uvs, ref, tint)
    return bld.to_object(name, coll), m["display"]
