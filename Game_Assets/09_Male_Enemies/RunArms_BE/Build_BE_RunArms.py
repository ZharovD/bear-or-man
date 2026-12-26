"""BE: copy the accepted planted Run actions and change only four arm
rotation-quaternion FCurves per model. Never edit production/source assets.
Run Blender -b -t 2 --python Build_BE_RunArms.py -- PROJECT FRESH_OUTPUT
"""
import bpy,sys,math,json,hashlib,subprocess
from pathlib import Path
from mathutils import Vector,Quaternion,Matrix
PROJECT,OUT=map(Path,sys.argv[sys.argv.index('--')+1:sys.argv.index('--')+3])
PROJECT,OUT=PROJECT.resolve(),OUT.resolve()
AUDIT=(PROJECT/'Saved'/'BE_RunArms_Audit').resolve()
assert OUT.is_relative_to(AUDIT) and OUT!=AUDIT and not OUT.exists()
ORIG=PROJECT/'Game_Assets'/'09_Male_Enemies'
SOURCE=ORIG/'Pinewatch_Male_Enemies_PlantedGait.blend'
BB=PROJECT/'Saved'/'BB_MaleVisual_Audit'/'CandidateV2'
BBM=json.loads((BB/'BB_Sleeve_Manifest.json').read_text())
IDS=('CH_Tall_Ranger','CH_Broad_Craftsman','CH_Average_Traveler')
BONES={'Root','Pelvis','Spine','Head'}|{p+'_'+s for p in ('UpperArm','Forearm','Hand','Thigh','Shin','Foot') for s in ('L','R')}
EDIT_BONES={p+'_'+s for p in ('UpperArm','Forearm') for s in ('L','R')}
EDIT_PATHS={f'pose.bones["{b}"].rotation_quaternion' for b in EDIT_BONES}
# pitch front/back (positive is forward), elbow flex at center and pump,
# abduction intentionally wider on broad torso; variant mild asymmetry.
PROFILES={
 IDS[0]:dict(front=15,back=30,flex=100,pump=16,abd=23,phase=.025,asym=.035),
 IDS[1]:dict(front=12,back=23,flex=96,pump=14,abd=32,phase=.055,asym=.055),
 IDS[2]:dict(front=14,back=26,flex=99,pump=15,abd=24,phase=.035,asym=.045)
}
Y=Vector((0,1,0));FWD=Vector((0,-1,0))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(o):return hashlib.sha256(json.dumps(o,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def update():bpy.context.view_layer.update()
def fail(ok,msg):
    if not ok:raise RuntimeError('RAVEN_BE_ABORT '+str(msg))
def set_action(rig,a):
    rig.animation_data_create();rig.animation_data.action=a
    fail(len(a.slots)==1,(a.name,'expected one slot'))
    rig.animation_data.action_slot=a.slots[0]
    update()
def curves(a):
    fail(len(a.layers)==1 and len(a.layers[0].strips)==1,(a.name,'action structure'))
    return a.layers[0].strips[0].channelbag(a.slots[0],ensure=False).fcurves
def curve_record(f):
    return {'path':f.data_path,'index':f.array_index,'extrapolation':f.extrapolation,
            'keys':[[list(k.co),list(k.handle_left),list(k.handle_right),k.handle_left_type,k.handle_right_type,k.interpolation,k.easing,k.type,float(k.amplitude),float(k.back),float(k.period)] for k in f.keyframe_points],
            'modifiers':[m.type for m in f.modifiers]}
def outside_hash(a):return digest(sorted([curve_record(f) for f in curves(a) if f.data_path not in EDIT_PATHS],key=lambda o:(o['path'],o['index'])))
def full_hash(a):return digest(sorted([curve_record(f) for f in curves(a)],key=lambda o:(o['path'],o['index'])))
def flatten(m):return [float(x) for row in m for x in row]
def bone_record(rig):return {b.name:[b.parent.name if b.parent else None,flatten(b.matrix_local),bool(b.use_deform)] for b in rig.data.bones}
def matrix_error(a,b):return max(abs(x-y) for x,y in zip(a,b))
def sample(rig,t):
    sc=bpy.context.scene
    sc.frame_set(int(t),subframe=t-int(t));update()
    return {'local':{b.name:flatten(b.matrix_basis) for b in rig.pose.bones if b.name not in EDIT_BONES},
            'global':{b.name:flatten(rig.matrix_world@b.matrix) for b in rig.pose.bones if b.name not in EDIT_BONES and not b.name.startswith('Hand_')},
            'world_feet':{side:list(rig.matrix_world@rig.pose.bones['Foot_'+side].head) for side in ('L','R')}}
def rotation_to_direction(pb,target):
    # Start from rest-relative orientation in CURRENT parent; shortest swing
    # retains authored bone roll. Avoid fixed world axis on an oblique arm.
    pb.rotation_quaternion=Quaternion();update()
    cur=pb.matrix.to_quaternion().normalized()
    rotation=((cur@Y).rotation_difference(target.normalized())@cur).normalized()
    original_loc=pb.location.copy();original_scale=pb.scale.copy()
    pb.matrix=Matrix.Translation(pb.head.copy())@rotation.to_matrix().to_4x4()
    pb.location=original_loc;pb.scale=original_scale;update()
    return pb.rotation_quaternion.copy().normalized()
def metrics(rig):
    res={}
    for side in ('L','R'):
        u,f,h=[rig.pose.bones[p+'_'+side] for p in ('UpperArm','Forearm','Hand')]
        flex=math.degrees((f.head-u.head).angle(h.head-f.head))
        spine=rig.pose.bones['Spine']
        delta=(spine.matrix.to_quaternion()@spine.bone.matrix_local.to_quaternion().inverted()).normalized()
        hand=delta.inverted()@(h.head-u.head)
        res[side]={'elbow_deg':flex,'wrist_relative_shoulder_cm':[100*x for x in hand]}
    return res
def export(rig,a,path):
    sc=bpy.context.scene;old_name=rig.name;old_matrix=rig.matrix_world.copy()
    name='Armature' if IDS.index(old_name.removesuffix('_Rig'))==0 else f'Armature.{IDS.index(old_name.removesuffix("_Rig")):03}'
    fail(bpy.data.objects.get(name) in (None,rig),('armature name occupied',name))
    rig.name=name;rig.location=(0,0,0);rig.rotation_euler=(0,0,0)
    set_action(rig,a);sc.frame_start=int(a.frame_range[0]);sc.frame_end=int(a.frame_range[1]);sc.frame_set(sc.frame_start)
    bpy.ops.object.select_all(action='DESELECT');rig.select_set(True);bpy.context.view_layer.objects.active=rig
    try:
        bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={'ARMATURE'},
          apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',axis_forward='-Y',axis_up='Z',
          add_leaf_bones=False,armature_nodetype='NULL',use_armature_deform_only=False,
          bake_anim=True,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,
          bake_anim_use_all_actions=False,bake_anim_force_startend_keying=True,bake_anim_simplify_factor=0)
        fail(path.is_file() and path.stat().st_size>10000,path)
    finally:
        rig.name=old_name;rig.matrix_world=old_matrix;update()
    return name
OUT.mkdir(parents=True)
source_hash=sha(SOURCE)
base_commit=subprocess.check_output(['git','-C',str(PROJECT),'rev-parse','HEAD'],text=True).strip()
base_tree=subprocess.check_output(['git','-C',str(PROJECT),'rev-parse','HEAD^{tree}'],text=True).strip()
protected={};replaced={}
for ident in IDS:
    root=PROJECT/'Content'/'Ravenwood'/'Enemies'/ident
    for p in root.glob('*.uasset'):
        (replaced if p.name==ident+'_Run.uasset' else protected)[str(p.relative_to(PROJECT))]=sha(p)
    for clip in ('Idle','Walk','Run','Attack','Death'):
        f=ORIG/ident/(ident+'_'+clip+'.fbx')
        fail(f.is_file(),f);protected[str(f.relative_to(PROJECT))]=sha(f)
for rel,h in json.loads((BB.parent/'BB_ProtectedMaterialHashes.json').read_text()).items():
    fail(sha(PROJECT/rel)==h,('protected material changed',rel));protected[rel]=h
fail(len(replaced)==3 and len(protected)>=80,('protected counts',len(replaced),len(protected)))
bpy.ops.wm.open_mainfile(filepath=str(SOURCE));sc=bpy.context.scene
fail(sc.render.fps==24 and sc.render.fps_base==1.,('not exact gait timing',sc.render.fps))
original_actions={a.name:full_hash(a) for a in bpy.data.actions if a.slots and len(a.layers)==1 and len(a.layers[0].strips)==1 and len(a.slots)==1}
results={}
for ident in IDS:
    rig=bpy.data.objects[ident+'_Rig'];rig.data.pose_position='POSE'
    fail(set(rig.pose.bones.keys())==BONES,(ident,'bone list'))
    bone_hash=digest(bone_record(rig))
    old=bpy.data.actions[ident+'_Run'];set_action(rig,old)
    a,b=map(float,old.frame_range);fail(a==1 and b==int(b) and b>=14,(ident,'range',a,b))
    times=[a+i*.25 for i in range(round((b-a)*4)+1)]
    baseline={str(t):sample(rig,t) for t in times}
    metrics_old=[metrics(rig) for t in times if not (sample(rig,t) is None)]
    profile=PROFILES[ident]
    target={bone:[] for bone in EDIT_BONES}
    previous={}
    for frame in range(int(a),int(b)+1):
        sc.frame_set(frame);update()
        spine=rig.pose.bones['Spine']
        torso=(spine.matrix.to_quaternion()@spine.bone.matrix_local.to_quaternion().inverted()).normalized()
        phase=(frame-a)/(b-a)
        if frame==int(b):phase=0.
        for side,offset in (('L',0.),('R',.5)):
            s=-1 if side=='L' else 1
            # Original left arm is forward when left foot is trailing; keep
            # inverse arm/leg timing of proven gait. Positive cosine is front
            # because original q(X,+) rotates down bone toward +Y (back).
            front=-math.cos(math.tau*(phase+offset+profile['phase']))
            factor=1+profile['asym']*s
            pitch=math.radians((profile['front']*max(front,0)+profile['back']*min(front,0))*factor)
            abd=math.radians(profile['abd']+1.5*s+2.*math.cos(math.tau*(phase+offset+.15)))
            upper=Vector((s*math.sin(abd),-math.sin(pitch)*math.cos(abd),-math.cos(pitch)*math.cos(abd))).normalized()
            pole=FWD-upper*FWD.dot(upper);pole.normalize()
            # Strongly bent both ways, a little tighter at forward peak so
            # wrist does not reach out horizontally into the scene.
            flex=math.radians(profile['flex']+profile['pump']*front+1.5*s)
            lower=(upper*math.cos(flex)+pole*math.sin(flex)+Vector((s*.09,0,0))).normalized()
            for n,d in [('UpperArm_'+side,upper),('Forearm_'+side,lower)]:
                q=rotation_to_direction(rig.pose.bones[n],torso@d)
                if n in previous and previous[n].dot(q)<0:q.negate()
                previous[n]=q.copy();target[n].append(q.copy())
    cand=old.copy();cand.name=ident+'_Run_BE';cand.use_fake_user=True
    before=outside_hash(old);fail(outside_hash(cand)==before,(ident,'copy non-arm curves differ'))
    edits=0
    for f in curves(cand):
        if f.data_path not in EDIT_PATHS:continue
        bone=f.data_path.split('"')[1];axis=f.array_index
        fail(len(f.keyframe_points)==len(target[bone]),(ident,bone,axis,'keys count'))
        for i,k in enumerate(f.keyframe_points):
            fail(abs(float(k.co.x)-(a+i))<1e-6,(ident,bone,'key time'))
            k.co.y=target[bone][i][axis];k.handle_left_type='AUTO_CLAMPED';k.handle_right_type='AUTO_CLAMPED'
        f.update();edits+=1
    fail(edits==16,(ident,'expected four quaternion tracks =16 channels',edits))
    fail(outside_hash(cand)==before and list(cand.frame_range)==list(old.frame_range),(ident,'nonarm/timing changed'))
    set_action(rig,cand);errors={'local':0.,'global':0.,'feet':0.};new_metrics=[]
    for t in times:
        now=sample(rig,t);ref=baseline[str(t)]
        for field in ('local','global'):
            errors[field]=max(errors[field],max(matrix_error(now[field][k],v) for k,v in ref[field].items()))
        errors['feet']=max(errors['feet'],max((Vector(now['world_feet'][k])-Vector(v)).length for k,v in ref['world_feet'].items()))
        new_metrics.append(metrics(rig))
    fail(max(errors.values())<1e-6,(ident,'nonarm pose changed',errors))
    flex=[v['elbow_deg'] for phase in new_metrics for v in phase.values()]
    fail(min(flex)>65 and max(flex)<125,(ident,'elbow range',min(flex),max(flex)))
    # Require real swing both ways in upper bone, not an immobile pose.
    for n,qs in target.items():
        fail(abs(qs[0].dot(qs[-1]))>.999999,(ident,n,'loop seam'))
        fail(min(abs(qs[0].dot(q)) for q in qs)<.999,(ident,n,'motion too small'))
    folder=OUT/ident;folder.mkdir()
    fbx=folder/(ident+'_Run.fbx')
    armature=export(rig,cand,fbx)
    fail(digest(bone_record(rig))==bone_hash,(ident,'rest changed'))
    old_flex=[v['elbow_deg'] for p in metrics_old for v in p.values()]
    results[ident]={'source_action':old.name,'candidate_action':cand.name,'frames':int(b-a+1),'period_sec':(b-a)/24,'nonarm_curve_sha256':before,'candidate_nonarm_curve_sha256':outside_hash(cand),'nonarm_pose_error':errors,'old_elbow_range_deg':[min(old_flex),max(old_flex)],'new_elbow_range_deg':[min(flex),max(flex)],'source_bone_sha256':bone_hash,'source_metrics':metrics_old,'candidate_metrics':new_metrics,'fbx_relpath':str(fbx.relative_to(OUT)),'fbx_sha256':sha(fbx),'fbx_armature_object':armature}
    print('RAVEN_BE_RUN',ident,json.dumps({k:v for k,v in results[ident].items() if k not in ('source_metrics','candidate_metrics')}),flush=True)
for name,h in original_actions.items():fail(full_hash(bpy.data.actions[name])==h,('original action changed',name))
blend=OUT/'Pinewatch_Male_Enemies_RunArms_BE.blend';bpy.ops.wm.save_as_mainfile(filepath=str(blend))
fail(sha(SOURCE)==source_hash,'source blend changed')
for rel,h in {**protected,**replaced}.items():fail(sha(PROJECT/rel)==h,('live/source changed',rel))
manifest={'version':'RAVEN_BE_RUN_ARMS_V1','base_commit':base_commit,'base_tree':base_tree,'source_blend':str(SOURCE.relative_to(PROJECT)),'source_blend_sha256':source_hash,'editable_candidate_sha256':sha(blend),'protected_paths_sha256':protected,'replaced_run_base_sha256':replaced,'variants':results}
(OUT/'BE_Run_Manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
print('RAVEN_BE_SOURCE_PASS',flush=True)
