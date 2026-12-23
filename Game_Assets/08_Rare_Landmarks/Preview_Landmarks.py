import bpy
from pathlib import Path
from mathutils import Vector
D=Path(r'G:\Bear_or_man_UE59\Game_Assets\08_Rare_Landmarks')
s=bpy.context.scene
bpy.ops.object.camera_add(location=(13,-25,12.7))
cam=bpy.context.object
cam.rotation_euler=(Vector((4.55,-.15,3.55))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.type='ORTHO'
cam.data.ortho_scale=18.8;s.camera=cam
s.render.engine='BLENDER_WORKBENCH'
s.display.shading.light='STUDIO'
s.display.shading.color_type='MATERIAL'
s.display.shading.show_shadows=True
s.display.shading.show_cavity=True
s.display.shading.cavity_type='BOTH'
s.display.shading.background_type='WORLD'
s.world=bpy.data.worlds.new('Slate backdrop')
s.world.color=(.091,.102,.107)
s.render.resolution_x=930;s.render.resolution_y=530;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG'
s.render.filepath=str(D/'Rare_Landmarks_Viewport.png')
bpy.ops.render.render(write_still=True)