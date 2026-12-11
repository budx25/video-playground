# POV HUD overlay (1280x720, transparent) from the game's own GUI sprites, at GUI scale 3 (720p).
# Layout follows the vanilla Gui: hotbar bottom centre, XP bar 7 px above it, hearts left and food right
# 10 px above that. Slot 0 holds the sword, selected, matching the POV.
# Usage: python demo/make_hud.py  -> demo/hud.png
import glob
import math
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
TEX = Path(sorted(glob.glob(str(ROOT / "assets/minecraft-assets-*/assets/minecraft/textures")))[-1])
HUD = TEX / "gui/sprites/hud"
S, W, H = 3, 1280, 720


def sprite(path):
    return Image.open(path).convert("RGBA")


def tinted(img, rgb):
    r, g, b, a = img.split()
    return Image.merge("RGBA", [c.point(lambda v, k=k: v * k // 255) for c, k in zip((r, g, b), rgb)] + [a])


def iso_block(top, left, right):
    """16x16 GUI block icon, drawn at S x resolution: top rhombus plus two shaded sides."""
    n = 16 * S
    out = Image.new("RGBA", (n, n))
    faces = [  # origin, axis u, axis v (icon px), texture, brightness
        ((1, 5), (7, -3.5), (7, 3.5), top, 1.0),
        ((1, 5), (7, 3.5), (0, 7.5), left, 0.8),
        ((8, 8.5), (7, -3.5), (0, 7.5), right, 0.6),
    ]
    px = out.load()
    for (ox, oy), (ux, uy), (vx, vy), tex, k in faces:
        src = tex.load()
        det = ux * vy - uy * vx
        for j in range(n):
            for i in range(n):
                x, y = (i + 0.5) / S - ox, (j + 0.5) / S - oy
                u, v = (x * vy - y * vx) / det, (ux * y - uy * x) / det
                if 0 <= u < 1 and 0 <= v < 1:
                    c = src[int(u * 16), int(v * 16)]
                    if c[3]:
                        px[i, j] = (int(c[0] * k), int(c[1] * k), int(c[2] * k), 255)
    return out


def flat(img):
    return img.resize((16 * S, 16 * S), Image.NEAREST)


B = lambda n: sprite(TEX / "block" / f"{n}.png").crop((0, 0, 16, 16))   # first frame of animated strips
grass_rgb = Image.open(TEX / "colormap/grass.png").convert("RGB").getpixel((127, 127))  # GUI item tint: t=0.5, d=1.0
grass_top = tinted(B("grass_block_top"), grass_rgb)
grass_side = Image.alpha_composite(B("grass_block_side"), tinted(B("grass_block_side_overlay"), grass_rgb))
DEMO_ICONS = [
    flat(sprite(TEX / "item/diamond_sword.png")),
    iso_block(grass_top, grass_side, grass_side),
    iso_block(B("oak_log_top"), B("oak_log"), B("oak_log")),
    iso_block(B("cobblestone"), B("cobblestone"), B("cobblestone")),
    iso_block(B("oak_planks"), B("oak_planks"), B("oak_planks")),
    flat(B("torch")),
    flat(sprite(TEX / "item/bread.png")),
    flat(sprite(TEX / "item/apple.png")),
]


def item(name):
    return flat(sprite(TEX / "item" / f"{name}.png"))


def draw(icons, selected=0, hp=20.0, offhand=None):
    """HUD image: icons are 16*S px tiles for hotbar slots 0..8; hp in half-hearts like the game (ceil)."""
    hud = Image.new("RGBA", (W, H))
    put = lambda img, x, y: hud.alpha_composite(img.resize((img.width * S, img.height * S), Image.NEAREST),
                                                (int(x * S), int(y * S)))
    gw, gh = W // S, H // S                                       # 426 x 240 GUI px
    hx, hy = (gw - 182) // 2, gh - 22
    put(sprite(HUD / "hotbar.png"), hx, hy)
    for i, ic in enumerate(icons):
        hud.alpha_composite(ic, ((hx + 3 + 20 * i) * S, (hy + 3) * S))
    put(sprite(HUD / "hotbar_selection.png"), hx - 1 + 20 * selected, hy - 1)
    if offhand is not None:                                       # off-hand slot, left of the hotbar
        put(sprite(HUD / "hotbar_offhand_left.png"), hx - 29, hy - 1)
        hud.alpha_composite(offhand, ((hx - 26) * S, (hy + 3) * S))

    xy = gh - 29
    put(sprite(HUD / "experience_bar_background.png"), hx, xy)
    put(sprite(HUD / "experience_bar_progress.png").crop((0, 0, 118, 5)), hx, xy)   # ~65% to the next level

    ty = gh - 39
    halves = math.ceil(hp)
    for k in range(10):
        put(sprite(HUD / "heart/container.png"), hx + 8 * k, ty)
        if halves >= 2 * k + 2:
            put(sprite(HUD / "heart/full.png"), hx + 8 * k, ty)
        elif halves == 2 * k + 1:
            put(sprite(HUD / "heart/half.png"), hx + 8 * k, ty)
        put(sprite(HUD / "food_empty.png"), hx + 182 - 9 - 8 * k, ty)
        put(sprite(HUD / "food_full.png"), hx + 182 - 9 - 8 * k, ty)

    put(sprite(HUD / "crosshair.png"), (gw - 15) / 2, (gh - 15) / 2)
    assert hud.size == (W, H) and hud.getpixel((W // 2, H // 2))[3] > 0, "crosshair missing"
    return hud


if __name__ == "__main__":
    draw(DEMO_ICONS).save(ROOT / "demo/hud.png")
    print("hud.png written:", ROOT / "demo/hud.png")
