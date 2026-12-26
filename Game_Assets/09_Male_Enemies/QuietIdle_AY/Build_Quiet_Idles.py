"""AY: subtle male NPC Idle animation only, authored from the verified refined rig.
No live files, UE, materials, model/skeleton geometry, gait or gameplay edits.
Run: G:\blender.exe -b -t 2 --python Build_Quiet_Idles.py -- <project> <fresh audit output>
"""
import bpy
import sys
import math
import json
import hashlib
import subprocess
from pathlib import Path
from mathutils import Vector, Quaternion, Matrix

PROJECT, OUT = map(Path, sys.argv[sys.argv.index('--')+1:sys.argv.index('--')+3])
PROJECT, OUT = PROJECT.resolve(), OUT.resolve()
AUDIT = (PROJECT/'Saved'/'HorrorNPCPolish_Audit').resolve()
assert OUT.is_relative_to(AUDIT) and OUT!=AUDIT and not OUT.exists(), OUT
BASE_TREE='455fd279b4684272abd6d70e8cb25a089af856ca'
BASE_COMMIT=subprocess.check_output(['git','-C',str(PROJECT),'rev-parse','HEAD'],text=True).strip()
TREE=subprocess.check_output(['git','-C',str(PROJECT),'rev-parse','HEAD^{tree}'],text=True).strip()
assert TREE==BASE_TREE, ('wrong base tree',TREE)
SOURCE=PROJECT/'Game_Assets'/'09_Male_Enemies'/'Male_Visual'/'GeometryV2'/'Pinewatch_Male_Enemies_Refined.blend'
IDS=('CH_Tall_Ranger','CH_Broad_Craftsman','CH_Average_Traveler')
BONES={'Root','Pelvis','Spine','Head'}|{p+'_'+s for p in ('UpperArm','Forearm','Hand','Thigh','Shin','Foot') for s in ('L','R')}
# More than one breath in the loop, restrained motion, variant-specific timing/asymmetry.
SPECS=(
    dict(id=IDS[0],height=203.,sec=6.,phase=.32,weight=.013,breath=.9,head=3.8,lean=1.0,arm=-1.7),
    dict(id=IDS[1],height=181.,sec=7.,phase=1.04,weight=.009,breath=.65,head=2.7,lean=1.9,arm=1.2),
    dict(id=IDS[2],height=185.,sec=6.5,phase=1.77,weight=.016,breath=1.05,head=4.4,lean=.7,arm=-.9),
)
X,Y,Z=Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))
TAU=math.tau

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def digest(obj):return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def update():bpy.context.view_layer.update()
def rests(pb):return pb.bone.matrix_local.to_quaternion().normalized()
def clear(rig):
    for pb in rig.pose.bones:
        pb.rotation_mode='QUATERNION'
        pb.rotation_quaternion=Quaternion()
        pb.location=(0,0,0)
        pb.scale=(1,1,1)
def qaxis(pb,axis,degrees):
    return Quaternion(rests(pb).inverted()@axis,math.radians(degrees))
def orient(rig,name,pitch=0.,roll=0.,yaw=0.):
    pb=rig.pose.bones[name]
    pb.rotation_quaternion=(qaxis(pb,Z,yaw)@qaxis(pb,Y,roll)@qaxis(pb,X,pitch)).normalized()
def loc(rig,name,v):
    pb=rig.pose.bones[name]
    pb.location=rests(pb).inverted()@Vector(v)
def glob_rot(pb,rotation):
    pb.matrix=Matrix.Translation(pb.head.copy())@rotation.to_matrix().to_4x4()
    pb.location=(0,0,0)
    pb.scale=(1,1,1)
    update()
def aim(pb,end):
    delta=end-pb.head
    assert delta.length>1e-6,(pb.name,'zero aim length')
    cur=pb.matrix.to_quaternion().normalized()
    rot=(cur@Y).rotation_difference(delta.normalized())@cur
    glob_rot(pb,rot.normalized())
def pole_dir(hip,ankle,side):
    line=(ankle-hip).normalized()
    pole=Vector((-.045 if side=='L' else .045,-1,0))
    pole-=line*pole.dot(line)
    assert pole.length>1e-4,(side,'degenerate pole')
    return pole.normalized()
def solve_leg(rig,side,target,foot_rotation):
    # Same analytic two-link solver as the already verified planted-gait source.
    thigh,shin,foot=[rig.pose.bones[p+'_'+side] for p in ('Thigh','Shin','Foot')]
    hip=thigh.head.copy(); delta=target-hip; dist=delta.length
    l1,l2=thigh.bone.length,shin.bone.length
    assert abs(l1-l2)+1e-4<dist<(l1+l2)-1e-5,(side,'unreachable ankle',dist,l1,l2)
    line=delta/dist
    pole=pole_dir(hip,target,side)
    along=(l1*l1-l2*l2+dist*dist)/(2*dist)
    knee=hip+line*along+pole*math.sqrt(max(0,l1*l1-along*along))
    aim(thigh,knee)
    aim(shin,target)
    glob_rot(foot,foot_rotation)
    actual=foot.head.copy()
    l=(actual-thigh.head).normalized()
    mid=shin.head-thigh.head
    bend=(mid-l*mid.dot(l)).dot(pole_dir(thigh.head,actual,side))
    error=(actual-target).length
    assert bend>.003 and error<.002,(side,bend,error)
    return error,bend
def geom_hash(rig,mesh):
    bone={b.name:[b.parent.name if b.parent else None,bool(b.use_deform),[float(x) for row in b.matrix_local for x in row]]
          for b in rig.data.bones}
    geom={'verts':[[list(v.co),sorted((g.group,float(g.weight)) for g in v.groups)] for v in mesh.data.vertices],
          'faces':[list(p.vertices) for p in mesh.data.polygons],'materials':[m.name for m in mesh.data.materials]}
    return digest(bone),digest(geom)
def export(rig,path,sc):
    assert not path.exists(),path
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True);bpy.context.view_layer.objects.active=rig
    sc.frame_set(sc.frame_start)
    bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={'ARMATURE'},
       apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',axis_forward='-Y',axis_up='Z',
       add_leaf_bones=False,armature_nodetype='NULL',use_armature_deform_only=False,
       bake_anim=True,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,
       bake_anim_use_all_actions=False,bake_anim_force_startend_keying=True,bake_anim_simplify_factor=0)
    assert path.is_file() and path.stat().st_size>10000,path

OUT.mkdir(parents=True)
source_hash=sha(SOURCE)
protected={}
replacements={}
for ident in IDS:
    for root,extension in [(PROJECT/'Game_Assets'/'09_Male_Enemies'/ident,'.fbx'),
            (PROJECT/'Content'/'Ravenwood'/'Enemies'/ident,'.uasset')]:
        for clip in ('Idle','Walk','Run','Attack','Death'):
            p=root/(ident+'_'+clip+extension)
            assert p.is_file(),p
            (replacements if clip=='Idle' else protected)[str(p.relative_to(PROJECT))]=sha(p)
        p=root/(ident+extension)
        assert p.is_file(),p
        protected[str(p.relative_to(PROJECT))]=sha(p)
    p=PROJECT/'Content'/'Ravenwood'/'Enemies'/ident/(ident+'_Skeleton.uasset')
    assert p.is_file();protected[str(p.relative_to(PROJECT))]=sha(p)
bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
SC=bpy.context.scene
SC.render.fps=24;SC.render.fps_base=1.
results={}
untouched_actions={a.name:a.as_pointer() for a in bpy.data.actions if not any(a.name==ident+'_Idle' for ident in IDS)}
for idx,spec in enumerate(SPECS):
    ident=spec['id'];rig=bpy.data.objects.get(ident+'_Rig');mesh=bpy.data.objects.get(ident)
    assert rig and rig.type=='ARMATURE' and mesh and mesh.type=='MESH',ident
    assert set(rig.pose.bones.keys())==BONES,(ident,list(rig.pose.bones.keys()))
    before=geom_hash(rig,mesh)
    saved_name=rig.name;saved_matrix=rig.matrix_world.copy()
    rig.animation_data_create();rig.animation_data.action=None
    rig.location=(0,0,0);rig.rotation_euler=(0,0,0)
    rig.name='Armature' if idx==0 else f'Armature.{idx:03}'
    assert rig.name==('Armature' if idx==0 else f'Armature.{idx:03}')
    clear(rig);update()
    rig_from_mesh=rig.matrix_world.inverted()@mesh.matrix_world
    h=[(rig_from_mesh@v.co).z for v in mesh.data.vertices]
    unit=spec['height']/(max(h)-min(h))
    assert 85<unit<115,(ident,unit)
    boot={}; goal={}; lengths={}
    for side in ('L','R'):
        foot=rig.pose.bones['Foot_'+side]
        head=foot.bone.head_local.copy()
        gr=mesh.vertex_groups['Foot_'+side]
        pts=[(rig_from_mesh@v.co)-head for v in mesh.data.vertices if any(g.group==gr.index and g.weight>.95 for g in v.groups)]
        assert len(pts)>30,(ident,side,'rigid boot vertex count',len(pts))
        boot[side]=pts
        goal[side]=Vector((head.x,head.y,.0025-min(v.z for v in pts)))
        lengths[side]=sum(rig.pose.bones[p+'_'+side].bone.length for p in ('Thigh','Shin'))
    old=bpy.data.actions.get(ident+'_Idle')
    assert old,ident
    rig.animation_data.action=old
    old_ankles={}
    for f in (1,13,25,37,49):
        SC.frame_set(f);update()
        old_ankles[f]=[list(rig.pose.bones['Foot_'+side].head) for side in ('L','R')]
    old_drift=max((Vector(old_ankles[f][i])-Vector(old_ankles[1][i])).length for f in old_ankles for i in (0,1))*unit
    rig.animation_data.action=None;clear(rig);update()
    old.name=ident+'_Idle_AW_Original';old.use_fake_user=True
    action=bpy.data.actions.new(ident+'_Idle');action.use_fake_user=True
    assert action.name==ident+'_Idle'
    rig.animation_data.action=action
    intervals=round(spec['sec']*24);frames=intervals+1
    SC.frame_start=1;SC.frame_end=frames
    first={};prev={};max_error=0.;min_bend=99.;min_sole=99.;max_sole=-99.
    max_drop=0.;min_drop=99.;max_drift=0.;max_root=0.;max_head=0.;max_loop_loc=0.;min_loop_dot=1.
    first_ankles={}; head_yaw_min=99.;head_yaw_max=-99.; pelvis_x_min=99.;pelvis_x_max=-99.
    samples=[]
    for f in range(1,frames+1):
        phase=((f-1)%intervals)/intervals*TAU
        phi=spec['phase']
        # Two breaths per loop, with a second low harmonic to avoid a robotic sinusoid.
        breath=math.sin(2*phase+phi)*.83+.14*math.sin(4*phase+phi+.55)
        shift=math.sin(phase+phi*.37)
        # Gentle lateral transfer, never an actual step: both boots stay fixed in space.
        pelvis=Vector((spec['weight']*shift,.004*math.sin(phase+1.1+phi),-.018+.0025*breath))
        clear(rig)
        orient(rig,'Pelvis',pitch=.27*breath,roll=.78*shift,yaw=.65*math.sin(phase+.7+phi))
        loc(rig,'Pelvis',pelvis)
        orient(rig,'Spine',pitch=spec['lean']+spec['breath']*breath,
               roll=-1.0*shift+.15*breath,yaw=.85*math.sin(phase+phi+1.4))
        # Head stays oriented toward the actor's current heading; little gaze correction only.
        head_yaw=spec['head']*(.72*math.sin(phase+phi)+.18*math.sin(2*phase+phi+.6))
        orient(rig,'Head',pitch=-.65*spec['lean']+.67*math.sin(phase+phi+.9),
               roll=.78*math.sin(phase+phi+2.2),yaw=head_yaw)
        for side,s in (('L',-1),('R',1)):
            orient(rig,'UpperArm_'+side,pitch=spec['arm']*s+.65*shift*s+.36*breath,
                   roll=.42*shift*s,yaw=.25*breath*s)
            orient(rig,'Forearm_'+side,pitch=-3.0-.85*s*shift-.45*breath,roll=.2*s*breath)
            orient(rig,'Hand_'+side,pitch=.5*s+.5*breath,roll=.3*shift*s)
        update()
        # Correct only reach height if necessary; preserve tiny posture movements.
        extra=0.
        for side,target in goal.items():
            hip=rig.pose.bones['Thigh_'+side].head
            lateral=math.hypot(target.x-hip.x,target.y-hip.y)
            reach=lengths[side]*.996
            assert lateral<reach,(ident,side,'idle reach')
            zmax=target.z+math.sqrt(reach*reach-lateral*lateral)
            extra=min(extra,zmax-hip.z)
        pelvis.z+=extra
        assert pelvis.z>-.065,(ident,f,'idle pelvis excessive compression',pelvis.z)
        loc(rig,'Pelvis',pelvis);update()
        max_drop=max(max_drop,-pelvis.z*unit);min_drop=min(min_drop,-pelvis.z*unit)
        pelvis_x_min=min(pelvis_x_min,pelvis.x*unit);pelvis_x_max=max(pelvis_x_max,pelvis.x*unit)
        for side,target in goal.items():
            foot=rig.pose.bones['Foot_'+side]
            error,bend=solve_leg(rig,side,target,rests(foot))
            max_error=max(max_error,error*unit);min_bend=min(min_bend,bend*unit)
            actual=foot.head.copy()
            if f==1:first_ankles[side]=actual.copy()
            max_drift=max(max_drift,(actual-first_ankles[side]).length*unit)
            sole=min((actual+v).z for v in boot[side])*unit
            min_sole=min(min_sole,sole);max_sole=max(max_sole,sole)
            assert abs(sole-.0025*unit)<.30,(ident,f,side,'sole error',sole)
        root=rig.pose.bones['Root']
        max_root=max(max_root,root.location.length*unit)
        assert root.location.length<1e-8 and abs(root.rotation_quaternion.w-1)<1e-8,(ident,'root motion')
        head=rig.pose.bones['Head'].rotation_quaternion
        angle=math.degrees(2*math.acos(min(1.,abs(head.w))))
        max_head=max(max_head,angle);head_yaw_min=min(head_yaw_min,head_yaw);head_yaw_max=max(head_yaw_max,head_yaw)
        assert angle<6.,(ident,f,'head motion excessive',angle)
        for pb in rig.pose.bones:
            rot=pb.rotation_quaternion.copy().normalized()
            if pb.name in prev and prev[pb.name].dot(rot)<0:rot.negate()
            pb.rotation_quaternion=rot;prev[pb.name]=rot.copy()
            pb.keyframe_insert(data_path='rotation_quaternion',frame=f,group=pb.name)
            pb.keyframe_insert(data_path='location',frame=f,group=pb.name)
            if f==1:first[pb.name]=(rot.copy(),pb.location.copy())
            if f==frames:
                oldq,oldloc=first[pb.name]
                d=(oldloc-pb.location).length*unit;dot=abs(oldq.dot(rot))
                max_loop_loc=max(max_loop_loc,d);min_loop_dot=min(min_loop_dot,dot)
                assert dot>.9998 and d<.10,(ident,pb.name,'loop mismatch',dot,d)
        if f in (1,round(intervals*.25)+1,round(intervals*.5)+1,round(intervals*.75)+1,frames):
            samples.append(dict(frame=f,head_yaw_deg=head_yaw,pelvis_x_cm=pelvis.x*unit,pelvis_z_cm=pelvis.z*unit,
                                left_ankle=list(rig.pose.bones['Foot_L'].head),right_ankle=list(rig.pose.bones['Foot_R'].head)))
    folder=OUT/ident;folder.mkdir()
    fbx=folder/(ident+'_Idle.fbx')
    export(rig,fbx,SC)
    rig.animation_data.action=None;clear(rig);rig.name=saved_name;rig.matrix_world=saved_matrix;update()
    assert geom_hash(rig,mesh)==before,(ident,'geometry/rest mutated')
    assert max_drift<.15 and max_error<.30 and min_bend>.30 and min_sole>0 and max_sole<.60,(ident,'idle metrics')
    rec=dict(clip='Idle',duration_sec=intervals/24,frame_count=frames,source_old_duration_sec=2.0,
             old_ankle_drift_cm=old_drift,max_ankle_drift_cm=max_drift,max_ankle_error_cm=max_error,
             min_knee_forward_cm=min_bend,min_sole_cm=min_sole,max_sole_cm=max_sole,
             max_pelvis_drop_cm=max_drop,min_pelvis_drop_cm=min_drop,pelvis_x_range_cm=[pelvis_x_min,pelvis_x_max],
             max_head_local_deg=max_head,head_yaw_range_deg=[head_yaw_min,head_yaw_max],root_translation_cm=max_root,
             loop_loc_error_cm=max_loop_loc,loop_quaternion_dot=min_loop_dot,
             rest_sha256=before[0],geometry_sha256=before[1],fbx_sha256=sha(fbx),fbx_relpath=str(fbx.relative_to(OUT)),sample_poses=samples)
    results[ident]=rec
    print('RAVEN_AY_IDLE',ident,json.dumps({k:v for k,v in rec.items() if k!='sample_poses'}),flush=True)
for name,ptr in untouched_actions.items():
    assert bpy.data.actions.get(name) and bpy.data.actions[name].as_pointer()==ptr,('unexpected action mutation',name)
# Editable candidate contains refined geometry, original actions, and new Idle. To inspect
# a phase, choose its exact new action in the Action Editor. No source was overwritten.
SC.frame_start=1;SC.frame_end=169;SC.frame_set(1)
blend=OUT/'Pinewatch_Male_Enemies_QuietIdle_AY.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(blend))
assert sha(SOURCE)==source_hash
for p,h in {**protected,**replacements}.items():assert sha(PROJECT/p)==h,('source changed during run',p)
manifest=dict(version='RAVENWOOD_QUIET_IDLE_AY_V1',base_commit=BASE_COMMIT,base_tree=TREE,
              source_blend=str(SOURCE.relative_to(PROJECT)),source_blend_sha256=source_hash,
              editable_candidate_sha256=sha(blend),protected_paths_sha256=protected,replaced_idle_base_sha256=replacements,variants=results)
(OUT/'Idle_QA_Manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
print('RAVEN_AY_IDLE_ALL_READY',len(results),flush=True)
