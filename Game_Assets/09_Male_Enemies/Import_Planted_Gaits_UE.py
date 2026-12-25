"""UE5.9 animation-only reimport of the six verified planted gait FBXs.

Run in UnrealEditor-Cmd Python, in an isolated clean checkout with no other
editor process. The candidate builder emits Gait_QA.json beside its FBXs.
RAVEN_GAIT_SOURCE and RAVEN_GAIT_QA can override these paths; ideally import
from final source FBX locations under Game_Assets for reproducible reimports.
Only six existing Walk/Run AnimSequences are saved. Meshes, skeletons,
materials and Idle/Attack/Death are never imported or saved by this script.
"""
import unreal as u
import os
import json
import hashlib
from pathlib import Path

HERE=Path(__file__).resolve().parent
SRC=Path(os.environ.get('RAVEN_GAIT_SOURCE',str(HERE)))
QA=Path(os.environ.get('RAVEN_GAIT_QA',str(SRC/'Gait_QA.json')))
ROOT='/Game/Ravenwood/Enemies'
IDS=('CH_Tall_Ranger','CH_Broad_Craftsman','CH_Average_Traveler')
CLIPS=('Idle','Walk','Run','Attack','Death')
LIB=u.EditorAssetLibrary
TOOLS=u.AssetToolsHelpers.get_asset_tools()
MISSING=object()

def check(ok,details):
    if not ok: raise RuntimeError('RAVEN_GAIT_IMPORT_PREFLIGHT: '+str(details))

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

check(QA.is_file(),('QA manifest missing',str(QA)))
qa=json.loads(QA.read_text(encoding='utf-8'))
check(set(qa)==set(IDS),('unexpected QA variants',list(qa)))
planned=[]
protected={}
allowed=set()
before_dirty=dirty()
for ident in IDS:
    dest=ROOT+'/'+ident
    mesh=asset(dest,ident,u.SkeletalMesh)
    skel=asset(dest,ident+'_Skeleton',u.Skeleton)
    check(path(mesh.get_editor_property('skeleton'))==path(skel),
          (ident,'mesh skeleton mismatch'))
    protected[dest+'/'+ident]=mesh
    protected[dest+'/'+ident+'_Skeleton']=skel
    expected={m['clip']:m for m in qa[ident]}
    check(set(expected)=={'Walk','Run'},(ident,'expected two gait metrics'))
    # Resolve ALL original sequences and validate their skeleton prior to
    # any import. Existing unchanged clips are additionally protected.
    for clip in CLIPS:
        name=ident+'_'+clip
        seq=asset(dest,name,u.AnimSequence)
        check(path(seq.get_editor_property('skeleton'))==path(skel),
              (name,'sequence skeleton mismatch'))
        if clip not in ('Walk','Run'):
            protected[dest+'/'+name]=seq
            continue
        file=SRC/ident/(name+'.fbx')
        check(file.is_file() and file.stat().st_size>10000,(name,'FBX missing or too small',str(file)))
        record=expected[clip]
        period=float(record['period_sec'])
        check(.45<period<1.6 and int(record['frame_count'])>=14 and
              float(record['min_knee_forward_cm'])>0 and
              float(record['max_ankle_error_cm'])<.30 and
              float(record['min_sole_cm'])>-.2,
              (name,'invalid gait QA',record))
        notifies=optional(seq,'notifies')
        if notifies is not MISSING:
            check(len(notifies)==0,(name,'existing notifications require deliberate retiming'))
        imp=optional(seq,'asset_import_data')
        check(imp is not MISSING and imp is not None,(name,'no original FBX import data'))
        settings=snapshot(imp,IMPORT_KEYS)
        old_seq=snapshot(seq,SEQUENCE_KEYS)
        if 'enable_root_motion' in old_seq:
            check(not old_seq['enable_root_motion'],(name,'existing root motion contradicts in-place gait'))
        if 'animation_length' in settings:
            check(settings['animation_length']==u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME,
                  (name,'original length mode not exported time'))
        package=dest+'/'+name
        allowed.add(package)
        planned.append(dict(ident=ident,clip=clip,name=name,dest=dest,package=package,
                            exact=package+'.'+name,file=file,skel=skel,old_seq=old_seq,
                            old_import=settings,old_length=seq.get_play_length(),period=period,
                            old_keys=sample_keys(seq),sha256=hashfile(file)))

check(len(planned)==6,('planned animation count',len(planned)))
if before_dirty is not None:
    check(not (before_dirty & (set(protected)|allowed)),
          ('target/protected asset packages already dirty',sorted(before_dirty & (set(protected)|allowed))))
u.log('RAVEN_GAIT_IMPORT_PREFLIGHT_OK clips=6 source='+str(SRC))

# Existing clips use legacy FBX import data; UE5.9 defaults to Interchange unless disabled for this process only.
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
check(u.SystemLibrary.get_console_variable_int_value('Interchange.FeatureFlags.Import.FBX')==0,'legacy FBX unavailable')
imported=[]
for plan in planned:
    opts=u.FbxImportUI()
    props(opts,dict(
        automated_import_should_detect_type=False,
        mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION,
        import_mesh=False,import_as_skeletal=True,import_animations=True,
        import_materials=False,import_textures=False,create_physics_asset=False,
        skeleton=plan['skel']))
    data=opts.get_editor_property('anim_sequence_import_data')
    # Preserve the old factory settings. These are known same-rig assets,
    # and the generated clip duration comes from the exported time span.
    props(data,dict(convert_scene=True,convert_scene_unit=True,import_uniform_scale=1.0,
                    animation_length=u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME))
    for k,v in plan['old_import'].items():
        if optional(data,k) is not MISSING:
            data.set_editor_property(k,v)
    task=u.AssetImportTask()
    props(task,dict(
        filename=str(plan['file']),destination_path=plan['dest'],
        destination_name=plan['name'],automated=True,replace_existing=True,
        replace_existing_settings=False,save=False,options=opts,factory=u.FbxFactory()))
    TOOLS.import_asset_tasks([task])
    returned=task.get_editor_property('imported_object_paths')
    objects=[LIB.load_asset(str(p)) for p in returned]
    check(len(objects)==1 and isinstance(objects[0],u.AnimSequence),
          (plan['name'],'factory returned unexpected paths',str(returned)))
    anim=objects[0]
    check(path(anim)==plan['exact'],(plan['name'],'factory modified unexpected asset',path(anim)))
    check(path(anim.get_editor_property('skeleton'))==path(plan['skel']),
          (plan['name'],'skeleton changed'))
    sec=float(anim.get_play_length())
    check(abs(sec-plan['period'])<=.055,
          (plan['name'],'imported clip length differs from Blender',sec,plan['period']))
    found=snapshot(anim,SEQUENCE_KEYS)
    # Restore a gameplay-facing property only if importer unexpectedly reset
    # that property. This still changes no other asset.
    for k,old in plan['old_seq'].items():
        now=found.get(k,MISSING)
        check(now is not MISSING,(plan['name'],'previous property inaccessible',k))
        if normalized(now)!=normalized(old):
            anim.set_editor_property(k,old)
    check(values(snapshot(anim,SEQUENCE_KEYS))==values(plan['old_seq']),
          (plan['name'],'sequence settings not preserved'))
    new_imp=optional(anim,'asset_import_data')
    check(new_imp is not MISSING and new_imp is not None,(plan['name'],'new import data missing'))
    new_import=snapshot(new_imp,IMPORT_KEYS)
    check(values(new_import)==values(plan['old_import']),
          (plan['name'],'original FBX import settings changed',
           values(plan['old_import']),values(new_import)))
    keys=sample_keys(anim)
    if keys is not None: check(keys>=10,(plan['name'],'too few animation keys',keys))
    u.log('RAVEN_GAIT_IMPORT_CLIP '+json.dumps(dict(
        name=plan['name'],path=path(anim),old_length=plan['old_length'],
        new_length=sec,expected=plan['period'],old_keys=plan['old_keys'],
        keys=keys,sha256=plan['sha256'])))
    imported.append(anim)

# No imports above save any package. Validate the entire batch before saving
# the six intended assets, leaving any protected asset package untouched.
after_dirty=dirty()
if before_dirty is not None and after_dirty is not None:
    unexpected=(after_dirty-before_dirty)-allowed
    check(not unexpected,('unintended packages modified by factory, discarding changes',sorted(unexpected)))
for p,obj in protected.items():
    check(path(obj).split('.')[0]==p,('protected asset path changed',p,path(obj)))
check({path(obj).split('.')[0] for obj in imported}==allowed,'save scope mismatch')
for obj in imported:
    check(LIB.save_loaded_asset(obj,False),('saving failed',path(obj)))
u.log('RAVEN_PLANTED_GAIT_IMPORT_READY assets=6')
