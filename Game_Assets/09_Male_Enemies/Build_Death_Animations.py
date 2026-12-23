import bpy,sys,math
from pathlib import Path
from mathutils import Vector,Quaternion
out=Path(sys.argv[sys.argv.index('--')+1])
sc=bpy.context.scene
sc.render.fps=24
for i,name in enumerate(('CH_Tall_Ranger','CH_Broad_Craftsman','CH_Average_Traveler')):
    rig=bpy.data.objects[name+'_Rig']; mesh=bpy.data.objects[name]
    rig.location=(0,0,0);rig.rotation_euler=(0,0,0)
    rig.name='Armature' if i==0 else f'Armature.{i:03}'
    rig.animation_data_create()
    action=bpy.data.actions.new(name+'_Death')
    action.use_fake_user=True
    rig.animation_data.action=action
    def q(bone,axis,deg):
        pb=rig.pose.bones[bone];pb.rotation_mode='QUATERNION'
        local=pb.bone.matrix_local.to_quaternion().inverted() @ Vector(axis)
        pb.rotation_quaternion=Quaternion(local,math.radians(deg))
    def loc(bone,xyz):
        pb=rig.pose.bones[bone];pb.location=pb.bone.matrix_local.to_quaternion().inverted() @ Vector(xyz)
    sc.frame_start=1;sc.frame_end=28
    for f in range(1,29):
        for pb in rig.pose.bones:pb.rotation_quaternion=Quaternion();pb.location=(0,0,0)
        t=(f-1)/27
        # First the knees lose support, then the spine/arms recoil, the body topples.
        collapse=math.sin(math.pi*min(1.0,t/.55))
        fall=max(0,min(1,(t-.09)/.72)); angle=-89*(fall**1.85)
        settle=max(0,min(1,(t-.69)/.31))
        q('Root',(1,0,0),angle)
        q('Spine',(1,0,0),-13*collapse+6*settle)
        q('Head',(1,0,0),14*collapse-8*settle)
        q('Head',(0,0,1),10*settle)
        q('Thigh_L',(1,0,0),-18*collapse-6*settle)
        q('Thigh_R',(1,0,0),-13*collapse+3*settle)
        q('Shin_L',(1,0,0),31*collapse+11*settle)
        q('Shin_R',(1,0,0),25*collapse+7*settle)
        q('UpperArm_L',(0,1,0),-24*collapse-15*settle)
        q('UpperArm_R',(0,1,0),24*collapse+21*settle)
        q('Forearm_L',(1,0,0),-25*collapse-13*settle)
        q('Forearm_R',(1,0,0),-34*collapse-9*settle)
        # Keep deformed geometry above the local ground plane throughout the fall.
        bpy.context.view_layer.update()
        eval_obj=mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()); em=eval_obj.to_mesh()
        low=min((eval_obj.matrix_world@v.co).z for v in em.vertices);eval_obj.to_mesh_clear()
        loc('Root',(0,0,max(0,.012-low)))
        for pb in rig.pose.bones:
            pb.keyframe_insert(data_path='rotation_quaternion',frame=f,group=pb.name)
            pb.keyframe_insert(data_path='location',frame=f,group=pb.name)
    bpy.ops.object.select_all(action='DESELECT');rig.select_set(True);bpy.context.view_layer.objects.active=rig
    sc.frame_set(1)
    fbx=out/name/(name+'_Death.fbx')
    bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={'ARMATURE'},apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',axis_forward='-Y',axis_up='Z',add_leaf_bones=False,armature_nodetype='NULL',use_armature_deform_only=False,bake_anim=True,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,bake_anim_force_startend_keying=True,bake_anim_simplify_factor=0)
    rig.animation_data.action=None
    for pb in rig.pose.bones:pb.rotation_quaternion=Quaternion();pb.location=(0,0,0)
    rig.name=name+'_Rig';rig.location.x=(i-1)*1.5
    print('DEATH_FBX_READY',name,flush=True)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Pinewatch_Male_Enemies_Rigged_Death.blend'))

