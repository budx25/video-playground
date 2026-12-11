Put your own files here; the Blender scenes pick them up when rebuilt.

textures\block\   16x16 (or any square) PNGs with these names:
    grass_block_top.png            greyscale grass gets tinted green automatically
    grass_block_side.png
    grass_block_side_overlay.png   optional greyscale fringe, tinted and drawn over the side
    dirt.png
    stone.png
  Missing files fall back to the Kenney Voxel Pack (CC0) in kenney-voxel-pack\.

skins\            standard 64x64 player skin PNGs (legacy 64x32 also works)
    red.png, blue.png              used by the demo; the current ones are placeholders, overwrite them

After changing files, rerun in Blender:
    exec(open(r"D:/personal/video-playground/demo/build_demo.py").read())
