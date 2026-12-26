"""BE guarded Run-only animation reimport; no saving by default."""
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
    if not ok: raise RuntimeError('RAVEN_BE_RUN_ABORT: '+str(details))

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




import math
PROJECT=next((parent for parent in HERE.parents if (parent/'Bear_or_man.uproject').is_file()),None)
check(PROJECT is not None,'project root absent')
SRC=Path(os.environ.get('RAVEN_BE_SOURCE',str(HERE/'CandidateV2'))).resolve()
BACKUP=Path(os.environ.get('RAVEN_BE_BACKUP',str(HERE/'PreImport_Backup'))).resolve()
M=SRC/'BE_Run_Manifest.json'
check(M.is_file(),('manifest absent',M))
check(hashfile(M)=='b232585e51fa669f60ad093e7d1f2dc41107ef85aed091f36df296e9e3cf46c4','manifest bytes differ from selected CandidateV2')
manifest=json.loads(M.read_text(encoding='utf-8'))
check(manifest['version']=='RAVEN_BE_RUN_ARMS_V1','wrong manifest')
qa=manifest['variants'];check(set(qa)==set(IDS),'wrong variants')
protected_hashes=manifest['protected_paths_sha256']
old_hashes=manifest['replaced_run_base_sha256']
def rel(ident,stem):return str(Path('Content')/'Ravenwood'/'Enemies'/ident/(stem+'.uasset'))
check(set(old_hashes)=={rel(i,i+'_Run') for i in IDS},'unexpected targets')
required={rel(i,stem) for i in IDS for stem in (i,i+'_Skeleton',*(i+'_'+c for c in CLIPS if c!='Run'))}
check(required<=set(protected_hashes),'required protected live packages missing')
check(not (set(protected_hashes)&set(old_hashes)),'target is protected')
def verify_disk(hashes,root=PROJECT):
    for relative,expected in hashes.items():
        p=(root/relative).resolve()
        check(p.is_relative_to(root) and p.is_file() and hashfile(p)==expected,('disk baseline changed',relative))
verify_disk(protected_hashes);verify_disk(old_hashes);verify_disk(old_hashes,BACKUP)
check(hashfile(PROJECT/manifest['source_blend'])==manifest['source_blend_sha256'],'planted source changed')
check(hashfile(SRC/'Pinewatch_Male_Enemies_RunArms_BE.blend')==manifest['editable_candidate_sha256'],'candidate blend changed')
check(hashfile(SRC/'BE_BB_Pose_QA.json')=='204fc068e20ec9c17f0700a20913f7987f41eff37ab7584a7c65249a6f683e44','BB pose QA bytes differ')
qa_pose=json.loads((SRC/'BE_BB_Pose_QA.json').read_text(encoding='utf-8'))
check(set(qa_pose)==set(IDS) and all(v['distal_inside_samples']['After']==0 and v['world_foot_max_error_m']<1e-6 for v in qa_pose.values()),'actual BB pose QA failed')
# In-place factory scope cannot tolerate unrelated dirty assets.
check(dirty()==set(),'preflight requires clean content packages')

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
    actual={n.casefold():n for n in names}
    check(len(actual)==len(names) and set(actual)=={n.casefold() for n in expected_names},(anim.get_name(),'pose bones',time,names))
    return {n:dict(local=tr(EXT.get_bone_pose(p,actual[n.casefold()],LOCAL)),world=tr(EXT.get_bone_pose(p,actual[n.casefold()],WORLD))) for n in expected_names}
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


EDIT={p+'_'+s for p in ('UpperArm','Forearm') for s in ('L','R')}
# Proven earlier root-repair source tolerance, world-source tolerance in cm;
# stringent fixed compressed comparison across actual old/new animations
# (not merely each candidate vs its own SOURCE). No fallback widening.
TOL={'SOURCE':dict(local_t=.00012,local_q=.00012,local_s=.00012,foot_t=.12,foot_q=.00020,foot_s=.08),
     'COMPRESSED':dict(local_t=.003,local_q=.002,local_s=.003,foot_t=.35,foot_q=.003,foot_s=.10)}
def cmp_nonarm(old,new,mode,where):
    limits=TOL[mode];worst={k:0. for k in limits}
    for b in old:
        # Even Hand's LOCAL unchanged is required: Hand world must move with
        # new arm rotation. Only four arm rotations may differ, not t/scale.
        a,c=old[b]['local'],new[b]['local']
        pairs={'local_t':dist(a['t'],c['t']),'local_s':dist(a['s'],c['s'])}
        if b not in EDIT:pairs['local_q']=qdiff(a['q'],c['q'])
        if b in ('Foot_L','Foot_R'):
            a,c=old[b]['world'],new[b]['world']
            pairs.update(foot_t=dist(a['t'],c['t']),foot_q=qdiff(a['q'],c['q']),foot_s=dist(a['s'],c['s']))
        for k,v in pairs.items():
            worst[k]=max(worst[k],v)
            check(v<limits[k],(where,b,k,v,limits[k]))
    return worst
def elbow(p,s):
    a=normal(sub(p['Forearm_'+s]['world']['t'],p['UpperArm_'+s]['world']['t']))
    b=normal(sub(p['Hand_'+s]['world']['t'],p['Forearm_'+s]['world']['t']))
    return math.degrees(math.acos(max(-1.,min(1.,dot(a,b)))))
def trackset(m):return [str(n) for n in m.get_bone_track_names()]
def timing(seq):
    mod=seq.get_editor_property('data_model_interface')
    return (int(mod.get_number_of_keys()),int(mod.get_number_of_frames()),frame_rate(mod),float(seq.get_play_length()))
def uvec(t):return u.Vector(*map(float,t))
def uquat(t):return u.Quat(*map(float,t))
def samples(seq,mesh,times,mode,names):
    return [pose(seq,mesh,t,mode,mode=='COMPRESSED',names) for t in times]
plans=[];allowed=set();protected={};protected_meta={}
for ident in IDS:
    dest=ROOT+'/'+ident
    mesh=asset(dest,ident,u.SkeletalMesh);skel=asset(dest,ident+'_Skeleton',u.Skeleton)
    check(path(mesh.get_editor_property('skeleton'))==path(skel),(ident,'mesh skeleton mismatch'))
    protected[dest+'/'+ident]=mesh;protected[dest+'/'+ident+'_Skeleton']=skel
    comp=u.SkeletalMeshComponent();comp.set_skeletal_mesh_asset(mesh)
    names=[str(comp.get_bone_name(i)) for i in range(comp.get_num_bones())]
    main='Root' if ident==IDS[0] else ('Armature_001' if ident==IDS[1] else 'Armature_002')
    check(len(names)==(16 if ident==IDS[0] else 17) and names[0].casefold()==main.casefold(),(ident,'bone hierarchy',names))
    # Canonical FNames from the current real reference mesh. Standard names
    # are used by pose helpers while lookup uses case-folded FNames.
    expected_names=['Root','Pelvis','Spine','Head']+[p+'_'+s for p in ('UpperArm','Forearm','Hand','Thigh','Shin','Foot') for s in ('L','R')]
    if ident!=IDS[0]:expected_names.insert(0,main)
    check({n.casefold() for n in expected_names}=={n.casefold() for n in names},(ident,'bone names',names))
    names=expected_names
    ref_main=tr(comp.get_ref_pose_transform(0))
    ref_root=tr(comp.get_ref_pose_transform(comp.get_bone_index('Root')))
    check(dist(ref_main['s'],(100.,100.,100.))<5e-5 and length(ref_main['t'])<1e-5,(ident,'main ref',ref_main))
    check(dist(ref_root['s'],(100.,100.,100.) if ident==IDS[0] else (1.,1.,1.))<5e-5,(ident,'root ref',ref_root))
    for clip in CLIPS:
        name=ident+'_'+clip;seq=asset(dest,name,u.AnimSequence)
        check(path(seq.get_editor_property('skeleton'))==path(skel),(name,'sequence skeleton mismatch'))
        if clip!='Run':
            protected[dest+'/'+name]=seq
            protected_meta[dest+'/'+name]=(path(skel),timing(seq),trackset(seq.get_editor_property('data_model_interface')),values(snapshot(seq,SEQUENCE_KEYS)))
            continue
        record=qa[ident]
        check(record['nonarm_curve_sha256']==record['candidate_nonarm_curve_sha256'] and max(record['nonarm_pose_error'].values())<1e-6,(ident,'source nonarm QA'))
        file=(SRC/record['fbx_relpath']).resolve()
        check(file.is_relative_to(SRC) and file.is_file() and hashfile(file)==record['fbx_sha256'],(ident,'FBX hash'))
        t=timing(seq);n,nf,rate,secs=t
        expected=(16,18,16)[IDS.index(ident)]
        check(n==expected==record['frames'] and nf==n-1 and rate==(24,1) and abs(secs-record['period_sec'])<.0001,(ident,'old actual Run timing',t))
        model=seq.get_editor_property('data_model_interface');tracks=trackset(model)
        check(len({q.casefold() for q in tracks})==len(tracks) and {q.casefold() for q in tracks}<={q.casefold() for q in names} and {q.casefold() for q in EDIT|{'Root'}}<={q.casefold() for q in tracks},(ident,'actual track names',tracks))
        notifies=optional(seq,'notifies')
        if notifies is not MISSING:check(len(notifies)==0,(name,'notifies present'))
        imp=optional(seq,'asset_import_data');check(imp is not MISSING and imp is not None,(name,'no import data'))
        settings=snapshot(imp,IMPORT_KEYS);old_seq=snapshot(seq,SEQUENCE_KEYS)
        check(not old_seq.get('enable_root_motion',False),(name,'unexpected root motion'))
        if 'animation_length' in settings:check(settings['animation_length']==u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME,(name,'length mode'))
        times=[min(secs,i/24.) for i in range(n)]
        baseline={mode:samples(seq,mesh,times,mode,names) for mode in TOL}
        for mode,poses in baseline.items():
            for sample in poses:validate_scale(sample,ident,main)
        old_flex=[elbow(p,s) for p in baseline['SOURCE'] for s in ('L','R')]
        check(min(old_flex)>35 and max(old_flex)<75,(name,'old Run no longer expected arm pose',min(old_flex),max(old_flex)))
        package=dest+'/'+name;allowed.add(package)
        plans.append(dict(ident=ident,name=name,dest=dest,package=package,exact=package+'.'+name,
                          file=file,mesh=mesh,skel=skel,names=names,expected_main=main,timing=t,tracks=tracks,
                          ref_root=ref_root,old_seq=old_seq,old_import=settings,times=times,baseline=baseline,old_flex=old_flex))
check(len(plans)==len(allowed)==3 and len(protected)==18 and dirty()==set(),'preflight scope')
u.log('RAVEN_BE_PREFLIGHT_OK targets=3 exact_keys=16/18/16 original_frames_all_source_compressed_sampled')
if os.environ.get('RAVEN_BE_IMPORT')!='1':
    check(os.environ.get('RAVEN_BE_SAVE')!='1','save requires import opt-in')
    u.log('RAVEN_BE_READ_ONLY default; RAVEN_BE_IMPORT=1 unsaved validation; RAVEN_BE_SAVE=1 additionally saves only three Run packages')
else:
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
    check(u.SystemLibrary.get_console_variable_int_value('Interchange.FeatureFlags.Import.FBX')==0,'legacy FBX unavailable')
    imported=[];report={}
    for plan in plans:
        ident,name,mesh,skel,names,main,times=[plan[k] for k in ('ident','name','mesh','skel','names','expected_main','times')]
        opts=u.FbxImportUI()
        props(opts,dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION,
          import_mesh=False,import_as_skeletal=True,import_animations=True,import_materials=False,
          import_textures=False,create_physics_asset=False,skeleton=skel))
        data=opts.get_editor_property('anim_sequence_import_data')
        props(data,dict(convert_scene=True,convert_scene_unit=True,import_uniform_scale=1.,
          animation_length=u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME))
        for k,v in plan['old_import'].items():
            if optional(data,k) is not MISSING:data.set_editor_property(k,v)
        task=u.AssetImportTask()
        props(task,dict(filename=str(plan['file']),destination_path=plan['dest'],destination_name=name,
            automated=True,replace_existing=True,replace_existing_settings=False,save=False,options=opts,factory=u.FbxFactory()))
        TOOLS.import_asset_tasks([task])
        returned=task.get_editor_property('imported_object_paths')
        objects=[LIB.load_asset(str(p)) for p in returned]
        check(len(objects)==1 and isinstance(objects[0],u.AnimSequence),(name,'unexpected import paths',str(returned)))
        anim=objects[0]
        check(path(anim)==plan['exact'] and path(anim.get_editor_property('skeleton'))==path(skel),(name,'target/skeleton changed'))
        found=snapshot(anim,SEQUENCE_KEYS)
        for k,old in plan['old_seq'].items():
            now=found.get(k,MISSING);check(now is not MISSING,(name,'setting inaccessible',k))
            if normalized(old)!=normalized(now):anim.set_editor_property(k,old)
        check(values(snapshot(anim,SEQUENCE_KEYS))==values(plan['old_seq']),(name,'sequence settings changed'))
        check(values(snapshot(anim.get_editor_property('asset_import_data'),IMPORT_KEYS))==values(plan['old_import']),(name,'FBX options changed'))
        model=anim.get_editor_property('data_model_interface');ctrl=anim.get_editor_property('controller')
        track_names=trackset(model)
        check([n.casefold() for n in track_names]==[n.casefold() for n in plan['tracks']],(name,'track structure changed'))
        now=timing(anim);old=plan['timing']
        check(now[:3]==old[:3] and abs(now[3]-old[3])<1e-6,(name,'actual exact timing changed',now,old))
        source=samples(anim,mesh,times,'SOURCE',names)
        repaired=False
        if ident==IDS[0] and dist(source[0]['Root']['local']['s'],(1.,1.,1.))<.001:
            # Proven original Ranger collapsed Armature unit mismatch only.
            # Do NOT modify any other track, sequence or skeleton.
            check(main=='Root' and dist(plan['ref_root']['s'],(100.,100.,100.))<5e-5 and sum(n.casefold()=='root' for n in track_names)==1,(name,'root repair preconditions'))
            pos=[];rots=[];scales=[];prev=None
            for i,p in enumerate(source):
                r=p['Root']['local'];old=plan['baseline']['SOURCE'][i]['Root']['local']
                check(dist(r['s'],(1.,1.,1.))<.001 and length(r['t'])<.0001 and 1.0<head_foot_height(p)<2.1
                      and dist(scale(r['t'],100),old['t'])<.00012 and qdiff(r['q'],old['q'])<.00012,(name,'unexpected root repair input',i,r))
                q=r['q']
                if prev is not None and dot(prev,q)<0:q=scale(q,-1.)
                prev=q;pos.append(uvec(scale(r['t'],100.)));rots.append(uquat(q));scales.append(uvec(plan['ref_root']['s']))
            ctrl.open_bracket('Repair proven Ranger Run FBX Root units only',False)
            try:check(bool(ctrl.set_bone_track_keys(next(n for n in track_names if n.casefold()=='root'),pos,rots,scales,False)),(name,'root repair failed'))
            finally:ctrl.close_bracket(False)
            after=samples(anim,mesh,times,'SOURCE',names)
            for i,(before,p) in enumerate(zip(source,after)):
                for bone in names:
                    if bone=='Root':continue
                    a,b=before[bone]['local'],p[bone]['local']
                    check(dist(a['t'],b['t'])<.00012 and dist(a['s'],b['s'])<.00012 and qdiff(a['q'],b['q'])<.00012,(name,'root repair modified child',bone,i))
            source=after;repaired=True
        now=timing(anim);old=plan['timing']
        check(now[:3]==old[:3] and abs(now[3]-old[3])<1e-6 and [n.casefold() for n in trackset(model)]==[n.casefold() for n in track_names],(name,'postrepair timing/tracks changed'))
        compressed=samples(anim,mesh,times,'COMPRESSED',names)
        row={'root_repaired':repaired,'keys':len(times),'period_sec':now[3]}
        for mode,poses in (('SOURCE',source),('COMPRESSED',compressed)):
            worst={k:0. for k in TOL[mode]};flex=[];arm_change=0.
            for i,(old,p) in enumerate(zip(plan['baseline'][mode],poses)):
                validate_scale(p,ident,main)
                errs=cmp_nonarm(old,p,mode,(name,mode,i))
                for k,v in errs.items():worst[k]=max(worst[k],v)
                flex.extend(elbow(p,s) for s in ('L','R'))
                arm_change=max(arm_change,max(angle(old[b]['local']['q'],p[b]['local']['q']) for b in EDIT))
            check(min(flex)>65 and max(flex)<125 and arm_change>12.,(name,mode,'arm change invalid',min(flex),max(flex),arm_change))
            row[mode]={'max_errors':worst,'elbow_range_deg':[min(flex),max(flex)],'max_local_arm_change_deg':arm_change}
        check(values(snapshot(anim,SEQUENCE_KEYS))==values(plan['old_seq']),(name,'sequence settings postvalidation'))
        check(values(snapshot(anim.get_editor_property('asset_import_data'),IMPORT_KEYS))==values(plan['old_import']),(name,'FBX options postvalidation'))
        report[ident]=row;u.log('RAVEN_BE_RUN_VALIDATED '+ident+' '+json.dumps(row));imported.append(anim)
    for package,obj in protected.items():
        check(path(obj).split('.')[0]==package,('protected package identity changed',package))
        if package in protected_meta:
            now=(path(obj.get_editor_property('skeleton')),timing(obj),trackset(obj.get_editor_property('data_model_interface')),values(snapshot(obj,SEQUENCE_KEYS)))
            check(now==protected_meta[package],('protected animation metadata changed',package))
    for plan in plans:check(path(plan['mesh'].get_editor_property('skeleton'))==path(plan['skel']),('mesh skeleton reference changed',plan['ident']))
    check({path(x).split('.')[0] for x in imported}==allowed,'save scope mismatch')
    check(dirty()==allowed,('dirty packages must equal exact three Run packages',dirty(),allowed))
    verify_disk(protected_hashes);verify_disk(old_hashes);verify_disk(old_hashes,BACKUP)
    u.log('RAVEN_BE_ALL_VALIDATED_DIRTY_RUN_ONLY '+json.dumps(report))
    if os.environ.get('RAVEN_BE_SAVE')=='1':
        for anim in imported:check(LIB.save_loaded_asset(anim,False),('Run save failed; use exact backup',path(anim)))
        check(dirty()==set(),'unexpected dirty packages remain')
        verify_disk(protected_hashes);verify_disk(old_hashes,BACKUP)
        check(all(hashfile(PROJECT/k)!=v for k,v in old_hashes.items()),'not all intended runs changed on disk')
        u.log('RAVEN_BE_RUN_IMPORT_READY clips=3 '+json.dumps(report))
    else:u.log('RAVEN_BE_UNSAVED_READY: close process without saving; disk unchanged')
