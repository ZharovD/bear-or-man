"""AY Idle-only reimport; read-only preflight unless RAVEN_AY_IDLE_APPLY=1. Existing project importer helpers retained. No project code or skeleton IDs changed."""
import unreal as u
import os
import json
import hashlib
from pathlib import Path

HERE=Path(__file__).resolve().parent


ROOT='/Game/Ravenwood/Enemies'
IDS=('CH_Tall_Ranger','CH_Broad_Craftsman','CH_Average_Traveler')
CLIPS=('Idle','Walk','Run','Attack','Death')
LIB=u.EditorAssetLibrary
TOOLS=u.AssetToolsHelpers.get_asset_tools()
MISSING=object()

def check(ok,details):
    if not ok: raise RuntimeError('RAVEN_AY_IDLE_ABORT: '+str(details))

def props(obj,kw):
    for k,v in kw.items(): obj.set_editor_property(k,v)

def optional(obj,name):
    try:
        return obj.get_editor_property(name)
    except Exception:
        return MISSING

def normalized(value):
    if value is MISSING: return '<unexposed>'
    if hasattr(value,'get_path_name'): return value.get_path_name()
    if isinstance(value,(int,float,str,bool,type(None))): return value
    try:
        return value.export_text()
    except Exception:
        pass
    for fields in (('pitch','yaw','roll'),('x','y','z','w'),('x','y','z'),('x','y'),('min','max')):
        try: return tuple(normalized(getattr(value,k)) for k in fields)
        except Exception: pass
    # Unreal reflected Arrays and Names have stable textual representations,
    # but normalize sequences recursively if they expose Python iteration.
    if type(value).__name__ in ('Array','Set','ArrayBase'):
        try: return tuple(normalized(v) for v in value)
        except Exception: pass
    return str(value)

def path(obj):
    return obj.get_path_name()

def asset(package,name,typ):
    exact=package+'/'+name+'.'+name
    obj=LIB.load_asset(exact)
    check(isinstance(obj,typ),(exact,'unexpected asset type',obj))
    check(path(obj)==exact,(exact,'redirected asset',path(obj)))
    return obj

# Existing import options and gameplay-facing sequence settings. Retrieve
# only API-exposed fields; leave inaccessible defaults in the asset untouched.
IMPORT_KEYS=(
    'convert_scene','convert_scene_unit','force_front_x_axis',
    'import_translation','import_rotation','import_uniform_scale',
    'animation_length','frame_import_range','use_default_sample_rate',
    'custom_sample_rate','snap_to_closest_frame_boundary',
    'import_bone_tracks','import_custom_attribute','import_meshes_in_bone_hierarchy',
    'delete_existing_custom_attribute_curves','delete_existing_non_curve_custom_attributes',
    'delete_existing_morph_target_curves','do_not_import_curve_with_zero',
    'remove_redundant_keys','set_material_drive_parameter_on_custom_attribute',
    'material_curve_suffixes','preserve_local_transform','import_attribute_curve',
)
SEQUENCE_KEYS=(
    'rate_scale','interpolation','additive_anim_type','ref_pose_type',
    'ref_frame_index','ref_pose_seq','enable_root_motion','root_motion_root_lock',
    'force_root_lock','use_normalized_root_motion_scale','bone_compression_settings',
    'curve_compression_settings','variable_frame_stripping_settings',
    'retarget_source','retarget_source_asset','enable_retargeting',
)

def snapshot(obj,keys):
    found={}
    for k in keys:
        v=optional(obj,k)
        if v is not MISSING: found[k]=v
    return found

def values(snapshot):
    return {k:normalized(v) for k,v in snapshot.items()}

def sample_keys(anim):
    for fn in ('get_number_of_sampled_keys','get_number_of_keys'):
        try:
            method=getattr(anim,fn)
            return int(method())
        except Exception:
            pass
    for cname in ('AnimationLibrary','AnimationBlueprintLibrary'):
        obj=getattr(u,cname,None)
        for fn in ('get_num_frames','get_number_of_frames','get_num_keys'):
            try:
                return int(getattr(obj,fn)(anim))
            except Exception:
                pass
    return None

def dirty():
    # If this engine exposes dirty package inspection, do not persist
    # a skeleton or any unintended package modified by the factory.
    utility=getattr(u,'EditorLoadingAndSavingUtils',None)
    try: return {p.get_name() for p in utility.get_dirty_content_packages()}
    except Exception: return None

def hashfile(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):
            h.update(chunk)
    return h.hexdigest()


# AY-only guard. Default action is read-only preflight; actual import+save requires
# RAVEN_AY_IDLE_APPLY=1 and a clean, matching production baseline.
import math
PROJECT=next((parent for parent in HERE.parents if (parent/'Bear_or_man.uproject').is_file()),None)
check(PROJECT is not None,'could not locate project root from importer path')
SRC=Path(os.environ.get('RAVEN_AY_IDLE_SOURCE',str(HERE/'Candidate'))).resolve()
QA=SRC/'Idle_QA_Manifest.json'
check(QA.is_file(),('manifest absent',QA))
manifest=json.loads(QA.read_text(encoding='utf-8'))
check(manifest['version']=='RAVENWOOD_QUIET_IDLE_AY_V1','wrong manifest version')
check(manifest['base_tree']=='455fd279b4684272abd6d70e8cb25a089af856ca','wrong authored base')
qa=manifest['variants']
check(set(qa)==set(IDS),('wrong variants',qa.keys()))
protected_hashes=manifest['protected_paths_sha256']
old_idle_hashes=manifest['replaced_idle_base_sha256']
def verify_disk(hashes):
    for relative,expected in hashes.items():
        p=(PROJECT/relative).resolve()
        check(p.is_relative_to(PROJECT) and p.is_file() and hashfile(p)==expected,
              ('disk baseline changed; abort, do not overwrite',relative))
verify_disk(protected_hashes)
verify_disk(old_idle_hashes)
check(hashfile(PROJECT/manifest['source_blend'])==manifest['source_blend_sha256'],'refined blend baseline changed')

EXT=u.AnimPoseExtensions
LOCAL=u.AnimPoseSpaces.LOCAL
WORLD=u.AnimPoseSpaces.WORLD
def vec(v):
    return tuple(float(getattr(v,k)) for k in ('x','y','z'))
def quat(v):
    return tuple(float(getattr(v,k)) for k in ('x','y','z','w'))
def tr(t):
    return dict(t=vec(t.get_editor_property('translation')),s=vec(t.get_editor_property('scale3d')),
                q=quat(t.get_editor_property('rotation')))
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def scale(a,f):return tuple(x*f for x in a)
def length(a):return math.sqrt(dot(a,a))
def dist(a,b):return length(sub(a,b))
def normal(a):
    d=length(a);check(d>1e-6,'degenerate vector');return scale(a,1./d)
def qdiff(a,b):return min(dist(a,b),dist(a,scale(b,-1.)))
def angle(a,b):return math.degrees(2*math.acos(max(0.,min(1.,abs(dot(a,b))))))
def pose(anim,mesh,time,mode,retarget,expected_names):
    opts=u.AnimPoseEvaluationOptions()
    props(opts,dict(evaluation_type=getattr(u.AnimDataEvalType,mode),should_retarget=retarget,
          extract_root_motion=False,incorporate_root_motion_into_pose=True,optional_skeletal_mesh=mesh,
          retrieve_additive_as_full_pose=True,evaluate_curves=False))
    p=EXT.get_anim_pose_at_time(anim,time,opts)
    names=[str(n) for n in EXT.get_bone_names(p)]
    check(set(names)==set(expected_names),(anim.get_name(),'pose bones',time,names))
    return {n:dict(local=tr(EXT.get_bone_pose(p,n,LOCAL)),world=tr(EXT.get_bone_pose(p,n,WORLD))) for n in names}
def frame_rate(m):
    r=m.get_frame_rate()
    return int(r.get_editor_property('numerator')),int(r.get_editor_property('denominator'))
def head_foot_height(p):return abs(p['Head']['world']['t'][2]-p['Foot_L']['world']['t'][2])
def knee_forward(p,s):
    hip=p['Thigh_'+s]['world']['t'];knee=p['Shin_'+s]['world']['t'];ankle=p['Foot_'+s]['world']['t']
    line=normal(sub(ankle,hip))
    # Blender -Y forward becomes UE +Y in this existing FBX rig; component yaw -90 unchanged.
    pole=normal(sub((0.,1.,0.),scale(line,dot((0.,1.,0.),line))))
    mid=sub(knee,hip)
    return dot(sub(mid,scale(line,dot(mid,line))),pole)
def validate_scale(p,ident,expected_main):
    check(dist(p[expected_main]['local']['s'],(100.,100.,100.))<.8,(ident,'main scale',p[expected_main]['local']))
    root_scale=(100.,100.,100.) if ident==IDS[0] else (1.,1.,1.)
    check(dist(p['Root']['local']['s'],root_scale)<.02,(ident,'root scale',p['Root']['local']))
    check(length(p['Root']['local']['t'])<.02 and length(p[expected_main]['local']['t'])<.02,
          (ident,'unwanted root motion'))
def validate_cycle(samples,ident,expected_main,old_height,compressed=False):
    first=samples[0]
    max_drift=0.;min_knee=999.;head_variation=0.;max_height=0.;min_height=999.
    for p in samples:
        validate_scale(p,ident,expected_main)
        h=head_foot_height(p)
        min_height=min(min_height,h);max_height=max(max_height,h)
        check(abs(h-old_height)<8. and h>110.,(ident,'body scale/height regressed',h,old_height))
        for side in ('L','R'):
            drift=dist(first['Foot_'+side]['world']['t'],p['Foot_'+side]['world']['t'])
            knee=knee_forward(p,side)
            max_drift=max(max_drift,drift);min_knee=min(min_knee,knee)
            check(drift<(1.25 if compressed else .35),(ident,'foot sliding',compressed,side,drift))
            check(knee>1.0,(ident,'knee behind in idle',compressed,side,knee))
        head_variation=max(head_variation,angle(first['Head']['local']['q'],p['Head']['local']['q']))
    check(.5<head_variation<10.,(ident,'head motion too little/excessive',compressed,head_variation))
    last=samples[-1]
    loop=max(dist(first[n]['world']['t'],last[n]['world']['t']) for n in first)
    check(loop<(1.25 if compressed else .35),(ident,'loop position mismatch',compressed,loop))
    return dict(max_ankle_drift_cm=max_drift,min_knee_forward_cm=min_knee,head_variation_deg=head_variation,
                head_foot_height_range_cm=[min_height,max_height],max_loop_error_cm=loop)
def uvec(t):return u.Vector(*map(float,t))
def uquat(t):return u.Quat(*map(float,t))

plans=[]
protected={}
allowed=set()
before_dirty=dirty()
check(before_dirty is not None,'dirty package inspection unavailable: fail closed')
for ident in IDS:
    dest=ROOT+'/'+ident
    mesh=asset(dest,ident,u.SkeletalMesh)
    skel=asset(dest,ident+'_Skeleton',u.Skeleton)
    check(path(mesh.get_editor_property('skeleton'))==path(skel),(ident,'mesh skeleton mismatch'))
    protected[dest+'/'+ident]=mesh
    protected[dest+'/'+ident+'_Skeleton']=skel
    comp=u.SkeletalMeshComponent();comp.set_skeletal_mesh_asset(mesh)
    names=[str(comp.get_bone_name(i)) for i in range(comp.get_num_bones())]
    expected_main='Root' if ident==IDS[0] else ('Armature_001' if ident==IDS[1] else 'Armature_002')
    check(len(names)==(16 if ident==IDS[0] else 17) and names[0]==expected_main,
          (ident,'unexpected top bone hierarchy',names))
    ref_main=tr(comp.get_ref_pose_transform(0))
    check(dist(ref_main['s'],(100.,100.,100.))<5e-5 and length(ref_main['t'])<1e-5,
          (ident,'unexpected main bone reference scale',ref_main))
    ref_root=tr(comp.get_ref_pose_transform(comp.get_bone_index('Root')))
    check(dist(ref_root['s'],(100.,100.,100.) if ident==IDS[0] else (1.,1.,1.))<(5e-5 if ident==IDS[0] else 1e-5),
          (ident,'unexpected Root reference scale',ref_root))
    for clip in CLIPS:
        name=ident+'_'+clip
        seq=asset(dest,name,u.AnimSequence)
        check(path(seq.get_editor_property('skeleton'))==path(skel),(name,'sequence skeleton mismatch'))
        if clip!='Idle':
            protected[dest+'/'+name]=seq
            continue
        record=qa[ident]
        f=(SRC/record['fbx_relpath']).resolve()
        check(f.is_relative_to(SRC) and f.is_file() and hashfile(f)==record['fbx_sha256'],
              (ident,'wrong generated FBX',f))
        check(record['clip']=='Idle' and 5.5<record['duration_sec']<7.5 and record['frame_count']>=130 and
              record['max_ankle_drift_cm']<.15 and record['min_knee_forward_cm']>.30 and record['max_head_local_deg']<6,
              (ident,'candidate source QA failed'))
        old_model=seq.get_editor_property('data_model_interface')
        check(abs(seq.get_play_length()-2.)<.01 and int(old_model.get_number_of_keys())==49 and int(old_model.get_number_of_frames())==48 and frame_rate(old_model)==(24,1),(ident,'old Idle timing changed'))
        notifies=optional(seq,'notifies')
        if notifies is not MISSING: check(len(notifies)==0,(name,'existing notifications require deliberate retiming'))
        imp=optional(seq,'asset_import_data')
        check(imp is not MISSING and imp is not None,(name,'no original FBX import data'))
        settings=snapshot(imp,IMPORT_KEYS)
        old_seq=snapshot(seq,SEQUENCE_KEYS)
        check(not old_seq.get('enable_root_motion',False),(name,'root motion enabled unexpectedly'))
        if 'animation_length' in settings:
            check(settings['animation_length']==u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME,
                  (name,'original length mode not exported time'))
        old_pose=pose(seq,mesh,0.,'SOURCE',False,names)
        old_compressed=pose(seq,mesh,0.,'COMPRESSED',True,names)
        validate_scale(old_pose,ident,expected_main);validate_scale(old_compressed,ident,expected_main)
        old_height=head_foot_height(old_pose)
        check(110.<old_height<195.,(ident,'existing Idle scale wrong',old_height))
        package=dest+'/'+name;allowed.add(package)
        plans.append(dict(ident=ident,name=name,dest=dest,package=package,exact=package+'.'+name,
                          file=f,mesh=mesh,skel=skel,names=names,expected_main=expected_main,
                          previous_height=old_height,old_seq=old_seq,old_import=settings,
                          record=record,ref_root=ref_root))
check(len(plans)==3 and len(allowed)==3,'must be exactly three existing Idle sequences')
check(not (before_dirty & (set(protected)|allowed)),'target/protected asset packages already dirty')
u.log('RAVEN_AY_IDLE_PREFLIGHT_OK clips=3 original_idle=49keys/2sec root_reference_validated')
if os.environ.get('RAVEN_AY_IDLE_APPLY')!='1':
    u.log('RAVEN_AY_IDLE_READ_ONLY: set RAVEN_AY_IDLE_APPLY=1 deliberately to import, validate all and then save ONLY three Idle packages.')
else:
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
    check(u.SystemLibrary.get_console_variable_int_value('Interchange.FeatureFlags.Import.FBX')==0,'legacy FBX unavailable')
    imported=[]
    report={}
    for plan in plans:
        ident=plan['ident'];name=plan['name'];record=plan['record'];mesh=plan['mesh'];names=plan['names']
        opts=u.FbxImportUI()
        props(opts,dict(automated_import_should_detect_type=False,
            mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION,import_mesh=False,import_as_skeletal=True,
            import_animations=True,import_materials=False,import_textures=False,create_physics_asset=False,skeleton=plan['skel']))
        data=opts.get_editor_property('anim_sequence_import_data')
        props(data,dict(convert_scene=True,convert_scene_unit=True,import_uniform_scale=1.0,
                        animation_length=u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME))
        for k,v in plan['old_import'].items():
            if optional(data,k) is not MISSING:data.set_editor_property(k,v)
        task=u.AssetImportTask()
        props(task,dict(filename=str(plan['file']),destination_path=plan['dest'],destination_name=name,
            automated=True,replace_existing=True,replace_existing_settings=False,save=False,options=opts,factory=u.FbxFactory()))
        TOOLS.import_asset_tasks([task])
        returned=task.get_editor_property('imported_object_paths')
        objects=[LIB.load_asset(str(p)) for p in returned]
        check(len(objects)==1 and isinstance(objects[0],u.AnimSequence),(name,'factory returned unexpected paths',str(returned)))
        anim=objects[0]
        check(path(anim)==plan['exact'] and path(anim.get_editor_property('skeleton'))==path(plan['skel']),
              (name,'target or skeleton changed'))
        sec=float(anim.get_play_length())
        check(abs(sec-record['duration_sec'])<=.01,(name,'length mismatch',sec,record['duration_sec']))
        # Preserve every exposed existing sequence/FBX setting from the exact base.
        found=snapshot(anim,SEQUENCE_KEYS)
        for k,old in plan['old_seq'].items():
            now=found.get(k,MISSING)
            check(now is not MISSING,(name,'previous property inaccessible',k))
            if normalized(now)!=normalized(old):anim.set_editor_property(k,old)
        check(values(snapshot(anim,SEQUENCE_KEYS))==values(plan['old_seq']),(name,'sequence settings changed'))
        check(values(snapshot(anim.get_editor_property('asset_import_data'),IMPORT_KEYS))==values(plan['old_import']),
              (name,'FBX import settings changed'))
        model=anim.get_editor_property('data_model_interface');ctrl=anim.get_editor_property('controller')
        track_names=[str(n) for n in model.get_bone_track_names()]
        n=int(model.get_number_of_keys());nf=int(model.get_number_of_frames());rate=frame_rate(model)
        check(n==record['frame_count'] and nf==n-1 and rate==(24,1) and abs(sec-nf/24.)<.0001,
              (name,'key/frame rate differs',n,nf,rate))
        times=[min(sec,i/24.) for i in range(n)]
        source=[pose(anim,mesh,t,'SOURCE',False,names) for t in times]
        repaired=False
        if ident==IDS[0] and dist(source[0]['Root']['local']['s'],(1.,1.,1.))<.001:
            # This exact legacy importer failure was previously measured and repaired.
            # Do NOT modify any other track, sequence, skeleton, or an already-correct Root.
            check(plan['expected_main']=='Root' and dist(plan['ref_root']['s'],(100.,100.,100.))<5e-5 and sum(t.casefold()=='root' for t in track_names)==1,
                  (name,'root repair preconditions wrong',plan['expected_main'],plan['ref_root'],track_names,source[0]['Root'],head_foot_height(source[0])))
            pos=[];rots=[];scales=[];prev=None
            for i,p in enumerate(source):
                r=p['Root']['local']
                check(dist(r['s'],(1.,1.,1.))<.001 and length(r['t'])<.0001 and
                      1.0<head_foot_height(p)<2.1 and .85<length(p['Pelvis']['local']['t'])<1.10,
                      (name,'unexpected unit repair input',i,r))
                q=r['q']
                if prev is not None and dot(prev,q)<0:q=scale(q,-1.)
                prev=q
                pos.append(uvec(scale(r['t'],100.)));rots.append(uquat(q));scales.append(uvec(plan['ref_root']['s']))
            ctrl.open_bracket('Repair proven Ranger Idle root cm mismatch only',False)
            try:check(bool(ctrl.set_bone_track_keys(next(t for t in track_names if t.casefold()=='root'),pos,rots,scales,False)),(name,'root track repair failed'))
            finally:ctrl.close_bracket(False)
            after=[pose(anim,mesh,t,'SOURCE',False,names) for t in times]
            for i,(old,new) in enumerate(zip(source,after)):
                for bone in names:
                    if bone!='Root':
                        a=old[bone]['local'];b=new[bone]['local']
                        check(dist(a['t'],b['t'])<.00012 and dist(a['s'],b['s'])<.00012 and qdiff(a['q'],b['q'])<.00012,
                              (name,'non-root local track changed',bone,i))
            source=after;repaired=True
        # Both Ranger formats (already-correct or exact repaired) and the two valid
        # dummy-parent variants must match real mesh dimensions, feet and one loop.
        check(int(model.get_number_of_keys())==n and int(model.get_number_of_frames())==nf and
              frame_rate(model)==rate and [str(x) for x in model.get_bone_track_names()]==track_names and
              values(snapshot(anim,SEQUENCE_KEYS))==values(plan['old_seq']),(name,'timing/metadata changed after validation'))
        src_metrics=validate_cycle(source,ident,plan['expected_main'],plan['previous_height'])
        indices=sorted({round((n-1)*i/16.) for i in range(17)})
        compressed=[pose(anim,mesh,times[i],'COMPRESSED',True,names) for i in indices]
        cmp_metrics=validate_cycle(compressed,ident,plan['expected_main'],plan['previous_height'],compressed=True)
        for i,p in zip(indices,compressed):
            for joint in names:
                check(dist(p[joint]['world']['t'],source[i][joint]['world']['t'])<4.,
                      (name,'compressed world pose differs',i,joint))
        report[ident]=dict(keys=n,duration_sec=sec,root_repaired=repaired,source=src_metrics,compressed=cmp_metrics)
        u.log('RAVEN_AY_IDLE_VALIDATED '+ident+' '+json.dumps(report[ident]))
        imported.append(anim)
    # No package saves above. Verify scope, base bytes, and then save the batch.
    after_dirty=dirty()
    check(after_dirty is not None and not ((after_dirty-before_dirty)-allowed),
          ('unexpected dirty package; abort unsaved',sorted((after_dirty or set())-before_dirty-allowed)))
    check({path(obj).split('.')[0] for obj in imported}==allowed,'save scope mismatch')
    verify_disk(protected_hashes);verify_disk(old_idle_hashes)
    for obj in imported:check(LIB.save_loaded_asset(obj,False),('save failed',path(obj)))
    verify_disk(protected_hashes)
    u.log('RAVEN_AY_IDLE_IMPORT_READY clips=3 '+json.dumps(report))
