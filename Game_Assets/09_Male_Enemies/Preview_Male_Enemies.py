import bpy,sys,math
from mathutils import Vector
from pathlib import Path
out=Path(sys.argv[sys.argv.index('--')+1])
sc=bpy.context.scene
for i,clip in enumerate(('Walk','Attack','Run')):
    prefix=('CH_Tall_Ranger','CH_Broad_Craftsman','CH_Average_Traveler')[i]
    arm=bpy.data.objects[prefix+'_Rig']
    action=bpy.data.actions[prefix+'_'+clip]
    arm.animation_data_create();arm.animation_data.action=action
    if hasattr(action,'slots') and len(action.slots):
        arm.animation_data.action_slot=action.slots[0]
sc.frame_set(9)
for o in bpy.data.objects:
    if o.type=='MESH':
        bad=sum(1 for v in o.data.vertices if not any(g.weight>.0001 for g in v.groups))
        print('WEIGHTS',o.name,len(o.data.vertices),'unweighted',bad,flush=True)
        assert not bad
bpy.ops.object.camera_add(location=(4.5,-8.4,3.5))
cam=bpy.context.object
cam.rotation_euler=(Vector((0,0,1.05))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.type='ORTHO';cam.data.ortho_scale=5.8;sc.camera=cam
sc.render.engine='BLENDER_WORKBENCH'
sc.display.shading.light='STUDIO'
sc.display.shading.color_type='MATERIAL'
sc.display.shading.show_shadows=True
sc.display.shading.show_cavity=True
sc.display.shading.cavity_type='BOTH'
sc.display.shading.background_type='WORLD'
sc.world=bpy.data.worlds.new('PreviewWorld') if sc.world is None else sc.world
sc.world.color=(.042,.05,.058)
sc.render.resolution_x=1000;sc.render.resolution_y=640;sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG';sc.render.filepath=str(out/'Male_Enemies_Animation_Preview.png')
bpy.ops.render.render(write_still=True)
print('PREVIEW_READY',flush=True)

