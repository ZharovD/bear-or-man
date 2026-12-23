import bpy, math, random
from pathlib import Path
from mathutils import Vector
out=Path(r'G:\Bear_or_man_UE59\Game_Assets\03_Forest_Floor')
s=bpy.context.scene
s.render.threads_mode='FIXED';s.render.threads=3
s.cycles.samples=13
s.render.resolution_x=1500;s.render.resolution_y=820
s.render.filepath=str(out/'Ravenwood_Forest_Floor_Preview.png')
bpy.ops.render.render(write_still=True)
print('FLOOR_PREVIEW_READY',flush=True)

