"""Self-check for pipeline/mc_models.py: builds a row of tricky blocks and an item in a 'Model_Test' scene,
asserts on face counts and culling. Run inside Blender:
exec(open(r"D:/personal/video-playground/demo/test_models.py").read())
"""
import bpy, sys, importlib
sys.path.insert(0, "D:/personal/video-playground/pipeline")
import mc_assets
importlib.reload(mc_assets)                   # before mc_models, which reads it at import
import mc_models
importlib.reload(mc_models)
M = mc_models

sc = bpy.data.scenes.get("Model_Test") or bpy.data.scenes.new("Model_Test")
for ob in list(sc.collection.objects):
    if ob.name.startswith(("Model_", "tmp")):      # only this script's objects; the sun is shared
        bpy.data.objects.remove(ob)
coll = sc.collection


def faces(blocks, **kw):
    ob = M.build_blocks(blocks, "tmp", coll, **kw)
    n = len(ob.data.polygons)
    bpy.data.objects.remove(ob)
    return n


# culling and counts
assert faces({(0, 0, 0): ("stone", {})}) == 6
assert faces({(0, 0, 0): ("stone", {}), (1, 0, 0): ("stone", {})}) == 10           # shared faces culled
assert faces({(0, 0, 0): ("stone", {})}, solid=lambda p: p[2] < 0) == 5             # buried bottom culled
assert faces({(0, 0, 0): ("oak_leaves", {}), (1, 0, 0): ("oak_leaves", {})}) == 12  # leaves don't cull
assert faces({(0, 0, 0): ("oak_leaves", {}), (1, 0, 0): ("oak_leaves", {})}, fast_leaves=True) == 10
assert faces({(0, 0, 0): ("glass", {}), (1, 0, 0): ("glass", {})}) == 10           # glass culls glass
assert faces({(0, 0, 0): ("oak_stairs", {"facing": "east", "half": "bottom", "shape": "straight"})}) == 11
assert faces({(0, 0, 0): ("poppy", {})}) == 4
assert len(M.block_models("oak_fence", {"north": "true", "east": "true"})) == 3
assert not M.block_occludes("glass") and M.block_occludes("stone") and M.block_occludes("grass_block", {"snowy": "false"})

# the display row: one of each, 2 blocks apart
row = [("grass_block", {"snowy": "false"}), ("oak_stairs", {"facing": "north", "half": "bottom", "shape": "straight"}),
       ("oak_stairs", {"facing": "east", "half": "top", "shape": "straight"}),
       ("oak_fence", {"north": "true", "east": "true", "south": "false", "west": "false"}),
       ("oak_log", {"axis": "x"}), ("oak_leaves", {}), ("glass", {}), ("poppy", {}), ("short_grass", {}),
       ("torch", {}), ("lantern", {"hanging": "false"}), ("mossy_cobblestone", {}), ("podzol", {"snowy": "false"})]
blocks = {(i * 2, 0, 0): b for i, b in enumerate(row)}
blocks[(26, 0, 0)] = ("oak_door", {"facing": "south", "half": "lower", "hinge": "left", "open": "false"})
blocks[(26, 0, 1)] = ("oak_door", {"facing": "south", "half": "upper", "hinge": "left", "open": "false"})
M.build_blocks(blocks, "Model_Row", coll)
sword, display = M.build_item("diamond_sword", "Model_Sword", coll)
sword.location = (29, 0, 0.5)
assert "firstperson_righthand" in display and len(sword.data.polygons) > 20
print("mc_models self-check ok; sword faces", len(sword.data.polygons))
