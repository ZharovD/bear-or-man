"""Rebuild walk/run ONLY from the existing Blender rig; no mesh/skeleton edits.
Usage:
  blender.exe -b "<existing Rigged_Death.blend>" --python Build_Planted_Gaits.py -- "<output dir>"
The output is six animation-only FBXs plus a copy of the editable .blend and QA JSON.
Blender source forward is -Y, up +Z. Positive local flexion is anatomically correct.
"""
import bpy
import sys
import math
import json
from pathlib import Path
from mathutils import Vector, Quaternion, Matrix

OUT = Path(sys.argv[sys.argv.index('--') + 1])
OUT.mkdir(parents=True, exist_ok=True)
SC = bpy.context.scene
SC.render.fps = 24
SC.render.fps_base = 1.0
X = Vector((1, 0, 0))
Y = Vector((0, 1, 0))
FWD = Vector((0, -1, 0))
Z = Vector((0, 0, 1))
VARIANTS = [
    ('CH_Tall_Ranger', 203.0, 150.0, 500.0),
    ('CH_Broad_Craftsman', 181.0, 120.0, 350.0),
    ('CH_Average_Traveler', 185.0, 150.0, 445.0),
]
BONES = {'Root','Pelvis','Spine','Head'} | {
    prefix+'_'+side for prefix in ('UpperArm','Forearm','Hand','Thigh','Shin','Foot')
    for side in ('L','R')
}

def update():
    bpy.context.view_layer.update()

def clamp(v, a, b):
    return min(b, max(a, v))

def smooth(x):
    x=clamp(x,0.,1.)
    return x*x*(3-2*x)

def mix(a,b,x):
    return a+(b-a)*x

def clear(rig):
    for pb in rig.pose.bones:
        pb.rotation_mode='QUATERNION'
        pb.rotation_quaternion=Quaternion()
        pb.location=(0,0,0)
        pb.scale=(1,1,1)

def rest_quat(pb):
    return pb.bone.matrix_local.to_quaternion().normalized()

def q(rig,name,armature_axis,degree):
    pb=rig.pose.bones[name]
    axis=rest_quat(pb).inverted() @ Vector(armature_axis)
    pb.rotation_quaternion=Quaternion(axis,math.radians(degree))

def loc(rig,name,armature_translation):
    pb=rig.pose.bones[name]
    pb.location=rest_quat(pb).inverted() @ Vector(armature_translation)

def rotation_global(pb, rotation):
    """Set exact armature-space rotation without changing that joint's head."""
    pb.matrix = Matrix.Translation(pb.head.copy()) @ rotation.to_matrix().to_4x4()
    # Existing skeleton parent offsets must remain unchanged.
    pb.location=(0,0,0)
    pb.scale=(1,1,1)
    update()

def aim(pb,end):
    delta=end-pb.head
    assert delta.length>1e-6, (pb.name, 'zero aim length')
    cur=pb.matrix.to_quaternion().normalized()
    direction=cur @ Y
    rot=direction.rotation_difference(delta.normalized()) @ cur
    rotation_global(pb,rot.normalized())

def pole_dir(hip,ankle,side):
    line=(ankle-hip).normalized()
    pole=Vector((-.045 if side=='L' else .045,-1,0))
    pole-=line*pole.dot(line)
    assert pole.length>1e-4, (side,'degenerate pole')
    return pole.normalized()

def solve_leg(rig,side,target,foot_rotation):
    thigh,shin,foot=[rig.pose.bones[p+'_'+side] for p in ('Thigh','Shin','Foot')]
    hip=thigh.head.copy()
    delta=target-hip
    d=delta.length
    l1,l2=thigh.bone.length,shin.bone.length
    assert abs(l1-l2)+1e-4<d<(l1+l2)-1e-5, (side,'unreachable ankle',d,l1,l2)
    line=delta/d
    pole=pole_dir(hip,target,side)
    along=(l1*l1-l2*l2+d*d)/(2*d)
    height=math.sqrt(max(0,l1*l1-along*along))
    knee=hip+line*along+pole*height
    aim(thigh,knee)
    aim(shin,target)
    rotation_global(foot,foot_rotation)
    actual_ankle=foot.head.copy()
    actual_knee=shin.head.copy()
    error=(actual_ankle-target).length
    actual_line=(actual_ankle-thigh.head).normalized()
    mid=actual_knee-thigh.head
    bend=(mid-actual_line*mid.dot(actual_line)).dot(pole_dir(thigh.head,actual_ankle,side))
    assert error<.002, (side,'ankle error',error)
    assert bend>.003, (side,'knee behind line',bend)
    return error,bend

def export_fbx(rig,path):
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    SC.frame_set(SC.frame_start)
    bpy.ops.export_scene.fbx(
        filepath=str(path), use_selection=True,
        object_types={'ARMATURE'}, apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_UNITS', axis_forward='-Y', axis_up='Z',
        add_leaf_bones=False, armature_nodetype='NULL', use_armature_deform_only=False,
        bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True,
        bake_anim_simplify_factor=0)
    assert path.is_file() and path.stat().st_size>10000,path

def build_clip(rig, mesh, ident, clip, target_height_cm, nominal_cm_s, boot):
    run=clip=='Run'
    clear(rig);update()
    rest={side:rig.pose.bones['Foot_'+side].bone.head_local.copy() for side in ('L','R')}
    lengths={side:sum(rig.pose.bones[p+'_'+side].bone.length for p in ('Thigh','Shin')) for side in ('L','R')}
    min_leg=min(lengths.values())
    rig_from_mesh=rig.matrix_world.inverted() @ mesh.matrix_world
    zcoords=[(rig_from_mesh @ v.co).z for v in mesh.data.vertices]
    mesh_height=max(zcoords)-min(zcoords)
    assert .9<mesh_height<2.6,(ident,'mesh height',mesh_height)
    # Adjust for HostileMan's ImportedBounds scaling to real-world actor height.
    world_cm_per_model_unit=target_height_cm/mesh_height
    v_model=nominal_cm_s/world_cm_per_model_unit
    stance=.30 if run else .57
    desired_period=.70 if run else (1.02 if ident=='CH_Broad_Craftsman' else .96)
    reach_ratio=.60 if run else .52
    # Ensure lead/trailing targets are within the original short leg geometry.
    limit_period=(2*reach_ratio*min_leg)/(v_model*stance)
    intervals=max(13 if run else 18, min(round(desired_period*24),math.floor(limit_period*24)))
    period=intervals/24
    frames=intervals+1
    plant_range=v_model*period*stance
    lift=(.24 if run else .10)*(min_leg/.72)
    heel=(7 if run else 10)
    toe=(17 if run else 13)
    # Foot pitch from heel strike through flat support and toe-off;
    # continuous into raised swing, no ground penetration from the rotating boot.
    def foot_goal(side,u):
        u=u%1.
        planted=u<stance
        if planted:
            t=u/stance
            y=mix(-plant_range*.5,plant_range*.5,t)
            pitch=mix(-heel,0.,smooth(t/.18)) if t<=.18 else mix(0.,toe,smooth((t-.78)/.22))
            up=0.
        else:
            t=(u-stance)/(1-stance)
            # Hermite endpoint derivatives equal stance foot velocity, removing
            # discontinuities at heel strike/toe-off in the in-place cycle.
            h00=2*t**3-3*t*t+1
            h10=t**3-2*t*t+t
            h01=-2*t**3+3*t*t
            h11=t**3-t*t
            tangent=v_model*period*(1-stance)
            y=h00*(plant_range*.5)+h10*tangent+h01*(-plant_range*.5)+h11*tangent
            pitch=toe*(1-smooth(t/.35))-heel*smooth((t-.65)/.35)
            up=lift*math.sin(math.pi*t)**1.45
        pitchq=Quaternion(X,math.radians(pitch))
        # boot points were captured relative to Foot bone rest head
        low=min((pitchq @ p).z for p in boot[side])
        target=Vector((rest[side].x,rest[side].y+y,.0025-low+up))
        return target,pitchq,planted,up
    old=bpy.data.actions.get(ident+'_'+clip)
    if old:
        # Keep the original in the edited .blend, leaving the source untouched.
        old.name=ident+'_'+clip+'_Legacy'
        old.use_fake_user=True
    action=bpy.data.actions.new(ident+'_'+clip)
    assert action.name==ident+'_'+clip, action.name
    action.use_fake_user=True
    rig.animation_data_create()
    rig.animation_data.action=None
    rig.animation_data.action=action
    SC.frame_start=1;SC.frame_end=frames
    previous={}
    max_error=0.; min_bend=99.; min_sole=99.; max_plant_sole=-99.; max_drop=0.
    foot_trace=[]
    first_pose={}
    for frame in range(1,frames+1):
        a=(frame-1)/intervals
        phase=(a%1.)*2*math.pi
        clear(rig)
        # Pelvis sway and trunk movement stay moderate. In-place Root is fixed.
        q(rig,'Pelvis',Z,(3.0 if run else 4.0)*math.sin(phase))
        q(rig,'Pelvis',Y,(2.0 if run else 2.6)*math.sin(phase+math.pi*.2))
        q(rig,'Spine',X,(11.0 if run else 3.0)+(1.8 if run else 1.1)*math.sin(2*phase))
        q(rig,'Head',X,-(4.0 if run else 1.0))
        q(rig,'Head',Z,-1.7*math.sin(phase))
        pelvis=Vector(((.017 if run else .012)*math.sin(phase),.006*math.cos(2*phase),
                       (-.070 if run else -.043)+(.032 if run else .020)*(.5-.5*math.cos(2*phase))))
        loc(rig,'Pelvis',pelvis)
        for side,offset in [('L',0.),('R',.5)]:
            p=((a+offset)%1.)*2*math.pi
            q(rig,'UpperArm_'+side,X,(35. if run else 19.)*math.cos(p))
            q(rig,'Forearm_'+side,X,(-54. if run else -15.)+(9. if run else 5.)*math.cos(p))
        update()
        goals={side:foot_goal(side,a+offset) for side,offset in [('L',0.),('R',.5)]}
        # Only lower the pelvis if needed for a planted foot's actual reachable arc.
        # Both ankles constrained, so no one-leg ground clipping or hyperextension.
        extra=0.
        for side,(target,pitchq,planted,up) in goals.items():
            hip=rig.pose.bones['Thigh_'+side].head
            lateral=(Vector((target.x-hip.x,target.y-hip.y))).length
            reach=lengths[side]*.985
            assert lateral<reach,(ident,clip,side,frame,'horizontal reach',lateral,reach)
            zmax=target.z+math.sqrt(reach*reach-lateral*lateral)
            extra=min(extra,zmax-hip.z)
        pelvis.z+=extra
        max_drop=max(max_drop,-pelvis.z)
        assert pelvis.z>-.25,(ident,clip,frame,'excessive pelvis drop',pelvis.z)
        loc(rig,'Pelvis',pelvis);update()
        samples={}
        for side,(target,pitchq,planted,up) in goals.items():
            foot=rig.pose.bones['Foot_'+side]
            desired=(pitchq @ rest_quat(foot)).normalized()
            error,bend=solve_leg(rig,side,target,desired)
            max_error=max(max_error,error);min_bend=min(min_bend,bend)
            # Evaluate sole plane using every rigid boot vertex in armature space.
            # Rest-relative vectors rotated by the pitch (same solved orientation).
            sole=min((foot.head+pitchq@p).z for p in boot[side])
            min_sole=min(min_sole,sole)
            if planted: max_plant_sole=max(max_plant_sole,sole)
            assert sole>-.001,(ident,clip,frame,side,'sole penetrates plane',sole)
            assert abs(sole-(.0025+up))<.003,(ident,clip,frame,side,'sole clearance',sole,up)
            samples[side]=dict(y=round(foot.head.y,6),z=round(foot.head.z,6),sole=round(sole,6),
                               knee_forward=round(bend,6),stance=planted)
        for pb in rig.pose.bones:
            rot=pb.rotation_quaternion.copy().normalized()
            if pb.name in previous and previous[pb.name].dot(rot)<0:
                rot.negate()
            pb.rotation_quaternion=rot;previous[pb.name]=rot.copy()
            pb.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=pb.name)
            pb.keyframe_insert(data_path='location',frame=frame,group=pb.name)
            if frame==1:
                first_pose[pb.name]=(rot.copy(),pb.location.copy())
            if frame==frames:
                oldq,oldloc=first_pose[pb.name]
                assert abs(oldq.dot(rot))>.9998 and (oldloc-pb.location).length<.001, (ident,clip,pb.name,'loop mismatch')
        foot_trace.append(samples)
    folder=OUT/ident;folder.mkdir(exist_ok=True)
    export_fbx(rig,folder/(ident+'_'+clip+'.fbx'))
    rig.animation_data.action=None
    clear(rig);update()
    metrics=dict(clip=clip,frame_count=frames,period_sec=period,stance_fraction=stance,
                 nominal_cm_s=nominal_cm_s,estimated_cm_per_model_unit=world_cm_per_model_unit,
                 plant_travel_cm=plant_range*world_cm_per_model_unit,
                 min_knee_forward_cm=min_bend*world_cm_per_model_unit,
                 max_ankle_error_cm=max_error*world_cm_per_model_unit,
                 min_sole_cm=min_sole*world_cm_per_model_unit,
                 max_planted_sole_cm=max_plant_sole*world_cm_per_model_unit,
                 max_pelvis_drop_cm=max_drop*world_cm_per_model_unit,trace=foot_trace)
    print('RAVEN_PLANTED_GAIT',ident,clip,json.dumps({k:v for k,v in metrics.items() if k!='trace'}),flush=True)
    return metrics

result={}
for i,(ident,target_height,walk,run) in enumerate(VARIANTS):
    rig=bpy.data.objects.get(ident+'_Rig')
    mesh=bpy.data.objects.get(ident)
    assert rig and rig.type=='ARMATURE' and mesh and mesh.type=='MESH',ident
    assert set(rig.pose.bones.keys())==BONES,(ident,'unexpected skeleton',list(rig.pose.bones.keys()))
    rig.animation_data_create();rig.animation_data.action=None
    saved_name=rig.name
    saved_matrix=rig.matrix_world.copy()
    rig.location=(0,0,0);rig.rotation_euler=(0,0,0)
    rig.name='Armature' if i==0 else f'Armature.{i:03}'
    assert rig.name==('Armature' if i==0 else f'Armature.{i:03}'),rig.name
    clear(rig);update()
    # Rigidly foot-weighted vertices are the boot uppers/soles. No geometry edits.
    rig_from_mesh=rig.matrix_world.inverted()@mesh.matrix_world
    boot={}
    for side in ('L','R'):
        group=mesh.vertex_groups.get('Foot_'+side)
        assert group, (ident,side,'missing foot group')
        head=rig.pose.bones['Foot_'+side].bone.head_local
        pts=[(rig_from_mesh@v.co)-head for v in mesh.data.vertices
             if any(g.group==group.index and g.weight>.95 for g in v.groups)]
        assert len(pts)>30,(ident,side,'not enough rigid boot verts',len(pts))
        boot[side]=pts
    result[ident]=[build_clip(rig,mesh,ident,'Walk',target_height,walk,boot),
                   build_clip(rig,mesh,ident,'Run',target_height,run,boot)]
    rig.name=saved_name;rig.matrix_world=saved_matrix
    clear(rig);update()
SC.frame_start=1;SC.frame_end=49;SC.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'Pinewatch_Male_Enemies_PlantedGait_Candidate.blend'))
(OUT/'Gait_QA.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print('RAVEN_PLANTED_GAIT_ALL_READY',len(result)*2, flush=True)
