# video-playground

Scripts that build and render a short Minecraft-style animation in Blender: a voxel forest, a game-accurate movement and PvP simulation, camera work, a HUD, sound and post effects.

The main piece is a 15-second, 60 fps duel. A tick-by-tick simulation (`demo/fight.py`) plays out a fight under the game's own rules: mace smash damage, wind-charge launches, ender pearls, spear charges, crits, knockback and a totem pop. The Blender build then turns that simulation into shots, slow motion and effects.

## What's here

| Path | What it does |
|---|---|
| `pipeline/mc_assets.py` | Skins, block textures and characters from the asset folder |
| `pipeline/mc_models.py` | Loader for Minecraft JSON block and item models (blockstates, item definitions, display transforms) |
| `demo/mc_physics.py` | Player movement physics: walking, sprinting, jumping, drag, gravity (self-check included) |
| `demo/fight.py` | The duel simulation and its self-check |
| `demo/combat_plan.py` | Timing: game ticks to video frames, slow motion, hit-stops, the shot list |
| `demo/build_forest.py` | The voxel forest terrain and the clearing the fight happens in |
| `demo/build_combat.py` | Builds the `Demo_Combat` scene: fighters, items, cameras, particles, motion blur |
| `demo/make_combat_post.py` | HUD, speed lines, impact frames, sound mix and the final encode |
| `demo/make_hud.py`, `demo/make_sfx.py` | HUD drawing and sound placement, shared by the demos |
| `demo/build_demo.py`, `demo/build_cameras.py` | Earlier demos: hand-animated vs scripted, and four camera modes |
| `docs/camera-style-guide.md` | Notes on camera style |

## Not included

Game assets are not in this repo and never should be. To run the scripts you need:

- **Minecraft resources**, extracted from your own copy of the game into `assets/minecraft-assets-<version>/assets/minecraft/` (textures, models, sounds and `sounds.json`).
- **Player skins** at `assets/skins/red.png` and `assets/skins/blue.png` (standard 64×64 skins).
- Optionally, the [Kenney Voxel Pack](https://kenney.nl/assets/voxel-pack) (CC0) in `assets/kenney-voxel-pack/` as a texture fallback.

Renders, `.blend` files and videos are not included either.

## Running

Requirements: Blender 5.3, Python 3.10+ with Pillow and NumPy, and ffmpeg with the `h264_mf` encoder (Windows). ffmpeg is found through the `FFMPEG` environment variable, then `PATH`.

The scripts expect the project at `D:/personal/video-playground`. Change that path at the top of the `build_*.py` files and in `pipeline/mc_assets.py` if yours is somewhere else.

1. Check the simulation: `python demo/fight.py` and `python demo/combat_plan.py`.
2. In Blender, with a file that already has the `Demo_Course` and `Demo_Cameras` scenes from `build_forest.py` and `build_cameras.py`:
   `exec(open(r"D:/personal/video-playground/demo/build_combat.py").read())`
3. Save, then render headless:
   `blender -b mc_demo.blend --scene Demo_Combat -a`
4. Run `python demo/make_combat_post.py` to write `demo/combat.mp4`.

Not affiliated with Mojang or Microsoft. Minecraft is a trademark of Mojang Synergies AB.
