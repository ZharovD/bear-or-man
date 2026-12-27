"""CY guarded Ranger hand geometry geometry-only UE5.9 reimport.
Adapted from the previously verified Refined_Male_Geometry and Ranger LegacyUnits
procedures, preserving the proven actual-asset legacy units workaround.

Default: NO import, NO save, read-only detailed preflight. Explicit
RAVEN_CY_IMPORT=1 enables unsaved import+full validation. Additionally
RAVEN_CY_SAVE=1 saves ONLY the selected verified mesh packages. Default selection
is all 3, or fixed CH_Average_Traveler only
for separate clean processes. Never use the full-character importer.
"""
import json
import hashlib
import math
import os
import re
from pathlib import Path
import unreal as u

HERE=Path(__file__).resolve().parent
PROJECT=next((p for p in HERE.parents if (p/'Bear_or_man.uproject').is_file()),None)
SRC=Path(os.environ.get('RAVEN_CY_HOOD_SOURCE',str(HERE/'CandidateV1'))).resolve()
BACKUP=Path(os.environ.get('RAVEN_CY_BACKUP',str(HERE/'PreImport_Backup'))).resolve()
MATERIALS=PROJECT/'Game_Assets'/'09_Male_Enemies'/'RoundedSleeves_BB'/'BB_ProtectedMaterialHashes.json'
ROOT='/Game/Ravenwood/Enemies'
IDS=('CH_Tall_Ranger','CH_Broad_Craftsman','CH_Average_Traveler')
CLIPS=('Idle','Walk','Run','Attack','Death')
SELECTED=('CH_Tall_Ranger',)
APPLY=os.environ.get('RAVEN_CY_IMPORT')=='1'
SAVE=os.environ.get('RAVEN_CY_SAVE')=='1'
LIB=u.EditorAssetLibrary
TOOLS=u.AssetToolsHelpers.get_asset_tools()
EXT=u.AnimPoseExtensions
LOCAL=u.AnimPoseSpaces.LOCAL
WORLD=u.AnimPoseSpaces.WORLD
VERSION='RAVENWOOD_CY_NPC_HANDS_V1'

def require(ok,msg):
    if not ok: raise RuntimeError('RAVEN_CY_MESH_ABORT '+str(msg))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(x):return re.sub(r'[^a-z0-9]+','',str(x).lower())
def pathof(o):return str(o.get_path_name()).split('.')[0] if o else ''
def read(path,kind):
    o=LIB.load_asset(path)
    require(isinstance(o,kind) and pathof(o)==path,('exact object path',path,o))
    return o
def props(obj,values):
    for k,v in values.items():obj.set_editor_property(k,v)
def vec(v,names=('x','y','z')):return tuple(float(getattr(v,k)) for k in names)
def tf(t):return dict(t=vec(t.get_editor_property('translation')),s=vec(t.get_editor_property('scale3d')),
                      q=vec(t.get_editor_property('rotation'),('x','y','z','w')))
def dist(a,b):return math.sqrt(sum((x-y)**2 for x,y in zip(a,b)))
def qdiff(a,b):return min(dist(a,b),dist(a,tuple(-v for v in b)))
def assert_tf(a,b,where,tol_t=.0002,tol_s=.0002,tol_q=.0002):
    require(dist(a['t'],b['t'])<tol_t and dist(a['s'],b['s'])<tol_s and qdiff(a['q'],b['q'])<tol_q,
            ('reference/pose changed',where,a,b))
def mesh_ref(mesh):
    comp=u.SkeletalMeshComponent();comp.set_skeletal_mesh_asset(mesh)
    result={}
    for i in range(comp.get_num_bones()):
        name=str(comp.get_bone_name(i))
        result[name]=dict(index=i,parent=str(comp.get_parent_bone(name)),**tf(comp.get_ref_pose_transform(i)))
    return result
def skel_ref(skeleton):
    pose=EXT.get_reference_pose(skeleton)
    names=[str(n) for n in EXT.get_bone_names(pose)]
    return {n:dict(local=tf(EXT.get_bone_pose(pose,n,LOCAL)),world=tf(EXT.get_bone_pose(pose,n,WORLD))) for n in names}
def slots(mesh):
    result=[]
    for slot in mesh.get_editor_property('materials'):
        mat=slot.get_editor_property('material_interface')
        label=str(slot.get_editor_property('material_slot_name'));imp=str(slot.get_editor_property('imported_material_slot_name'))
        key=norm(imp) or norm(label)
        require(key and mat is not None,('empty slot',mesh.get_name(),key))
        result.append(dict(key=key,label=label,imp=imp,material=mat,path=pathof(mat)))
    require(len(result)==12 and len({r['key'] for r in result})==12,('12 unique material IDs required',mesh.get_name()))
    return result
def bounds(mesh):
    b=mesh.get_imported_bounds();o,e=b.origin,b.box_extent
    return tuple(map(float,(o.x,o.y,o.z,e.x,e.y,e.z)))
def vertex_count(mesh):
    sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    return int(sub.get_num_verts(mesh,0))
def lod_count(mesh):
    return int(u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem).get_lod_count(mesh))
def dirty():
    # Fail closed (no fallback that might accidentally persist a skeleton).
    packs=u.EditorLoadingAndSavingUtils.get_dirty_content_packages()
    require(not u.EditorLoadingAndSavingUtils.get_dirty_map_packages(),'dirty maps; abort')
    return {str(p.get_name()) for p in packs}
def mesh_path(ident):return ROOT+'/'+ident+'/'+ident
def rel_mesh(ident):return 'Content/Ravenwood/Enemies/'+ident+'/'+ident+'.uasset'
def rel_clip(ident,clip):return 'Content/Ravenwood/Enemies/'+ident+'/'+ident+'_'+clip+'.uasset'
def rel_skeleton(ident):return 'Content/Ravenwood/Enemies/'+ident+'/'+ident+'_Skeleton.uasset'
def canonical(k):return Path(k).as_posix().replace('\\','/')
def hash_map(m):return {canonical(k):v.lower() for k,v in m.items()}
def check_disk(hashes,root=PROJECT):
    for relative,expected in hashes.items():
        p=(root/relative).resolve()
        require(p.is_relative_to(root) and p.is_file() and sha(p)==expected,
                ('disk bytes changed, abort unsaved',relative,root))
def clip_signatures(skeleton,ident):
    result={}
    for clip in CLIPS:
        anim=read(ROOT+'/'+ident+'/'+ident+'_'+clip,u.AnimSequence)
        require(anim.get_editor_property('skeleton')==skeleton,(ident,clip,'clip skeleton changed'))
        result[clip]=dict(ref=anim,path=pathof(anim),sec=float(anim.get_play_length()),
                          model=anim.get_editor_property('data_model_interface'),
                          data=anim.get_editor_property('asset_import_data'))
    return result
def pose(anim,mesh,time,mode,retarget,names):
    opts=u.AnimPoseEvaluationOptions()
    props(opts,dict(evaluation_type=getattr(u.AnimDataEvalType,mode),should_retarget=retarget,
          extract_root_motion=False,incorporate_root_motion_into_pose=True,optional_skeletal_mesh=mesh,
          retrieve_additive_as_full_pose=True,evaluate_curves=False))
    result=EXT.get_anim_pose_at_time(anim,time,opts)
    actual=[str(n) for n in EXT.get_bone_names(result)]
    require(set(actual)==set(names),(anim.get_name(),'pose bone set differs',actual,names))
    return {n:dict(local=tf(EXT.get_bone_pose(result,n,LOCAL)),world=tf(EXT.get_bone_pose(result,n,WORLD))) for n in names}
def clip_poses(mesh,clips,names):
    result={}
    for clip,info in clips.items():
        for phase in (0.,.5,1.):
            for label,mode,retarget,optional in (('SOURCE','SOURCE',False,mesh),('COMPRESSED','COMPRESSED',True,mesh),('COMPRESSED_NO_RETARGET','COMPRESSED',False,mesh),('COMPRESSED_NOMESH','COMPRESSED',True,None),('COMPRESSED_NOMESH_NO_RETARGET','COMPRESSED',False,None)):
                result[(clip,phase,label)]=pose(info['ref'],optional,info['sec']*phase,mode,retarget,names)
    return result
def check_same_clip_poses(old,new,ident):
    # Four independent unsaved imports, two of identical old CR FBX and
    # two candidate CY. Every one of 2400 post transforms is identical.
    # Initial retarget compression varied BEFORE import (even old vs old);
    # source/no-retarget exact. Bound this volatile pre-only state by the
    # actual independent old-reimport observed envelope, not arbitrary
    # geometric/animation tolerance. Exact post and cold-runtime required.
    files={'Expanded_Baseline':'3f9dcf0669d4068c6f0bbaf904f32fa8586a6dd0f4b1b4e965942fcd19e5a268','Expanded_Candidate':'1f710438932a45ab2f062319e7c32fea5aee8b66b26c5008463b074403d12a8e','Repeat_Baseline':'4a759d9c696d8e933280e9ef08a11a5f51adaa457941a41b7ae05bb337786863','Repeat_Candidate':'4a759d9c696d8e933280e9ef08a11a5f51adaa457941a41b7ae05bb337786863'}
    keys=lambda r:(r['clip'],r['phase'],r['mode'],r['bone'],r['space'])
    data={}
    for name,h in files.items():
        p=HERE/f'CY_Diagnostic_{name}.json';require(sha(p)==h,('exact diagnostic bytes',name));rows=json.loads(p.read_text(encoding='utf-8'));data[name]={keys(r):r for r in rows};require(len(rows)==len(data[name])==2400,'2400 rows')
    aa=data['Expanded_Baseline'];rm={'COMPRESSED','COMPRESSED_NOMESH'}
    require(all(d.keys()==aa.keys() and all(d[k]['after']==aa[k]['after'] for k in aa) for d in data.values()),'four post transforms not identical')
    require(all(all(d[k]['before']==aa[k]['after'] for k in aa if k[2] not in rm)for d in data.values()),'independent source/nonretarget pre/post changed')
    require(data['Repeat_Baseline']==data['Repeat_Candidate'],'repeat old/candidate not exact')
    require(any(aa[k]['before']!=data['Repeat_Baseline'][k]['before']for k in aa if k[2] in rm),'pre old vs old instability not verified')
    # Observed worst retarget evaluation deltas from BOTH old FBX imports.
    # Complete post transforms remain exactly pinned across all four.
    bounds={}
    for mode in rm:
        for space in ('local','world'):
            rows=[d[k]for d in (aa,data['Repeat_Baseline'])for k in aa if k[2]==mode and k[4]==space]
            bounds[(mode,space)]=tuple(max(r[x]for r in rows)for x in ('dt','ds','dq'))
    require(old.keys()==new.keys(),(ident,'clip pose samples disappeared'));seen=set()
    for key,before in old.items():
        after=new[key];require(before.keys()==after.keys(),(ident,key,'pose names changed'))
        for bone,a in before.items():
            b=after[bone]
            for space in ('local','world'):
                k=(*key,bone,space);seen.add(k);r=aa[k];pa=json.dumps(a[space],sort_keys=True);pb=json.dumps(b[space],sort_keys=True)
                require(pb==json.dumps(r['after'],sort_keys=True),('post pose differs from four exact independent imports',k))
                if key[2] not in rm:require(pa==pb,('source/nonretarget changed',k))
                else:
                    d=(dist(a[space]['t'],b[space]['t']),dist(a[space]['s'],b[space]['s']),qdiff(a[space]['q'],b[space]['q']))
                    require(all(v<=lim+1e-10 for v,lim in zip(d,bounds[(key[2],space)])),('volatile initial retarget exceeds actual old-old observed envelope',k,d,bounds[(key[2],space)]))
    require(seen==set(aa),'all 2400 actual diagnostic transforms required')
    u.log('RAVEN_CY_POSE_COMPARATIVE_EXACT rows=2400 independent four old/candidate post=exact; source/nonretarget unchanged; initial retarget bounded by actual old-old envelope; runtime pose QA required')
require(PROJECT is not None,'could not find project root')
PROJECT=PROJECT.resolve()
require(SELECTED and len(set(SELECTED))==len(SELECTED) and set(SELECTED)<=set(IDS),('wrong target IDs',SELECTED))
require(not SAVE or APPLY,'RAVEN_CY_SAVE requires explicit RAVEN_CY_IMPORT=1')
manifest_path=SRC/'CY_Hands_Manifest.json'
require(manifest_path.is_file(),'missing CR manifest')
manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
require(manifest['version']==VERSION and SELECTED==('CH_Tall_Ranger',),'manifest/target mismatch')
require(manifest['source_sha256']=='73a3074696d91120fc4902768ae31d00268d185a50242759da5e0a29ac4b02e7','unexpected authored CR base')
require(manifest['blend_sha256']=='453ccfa0ce4277ea6be537381b5b3a2ac5b6073c2fa38e73b0a6461ca8ddf6f5' and manifest['fbx_sha256']=='bdd037784c65eb0dc70fb536df2c1ad0679cbce5934ce8464d3d47f4f30d580d','CY V1 exact candidate')
require(sha(SRC/'Pinewatch_Ranger_CY_Hands.blend')==manifest['blend_sha256'] and sha(SRC/'CH_Tall_Ranger.fbx')==manifest['fbx_sha256'],'candidate bytes')
require(manifest['protected_geometry_sha256']==manifest['after_geometry_sha256']=='30320a405ac96c95caef382cc72926649c5a87760c2a6fee836e84e0088f940a','all protected geometry exact')
poseproof=json.loads((SRC/'CY_AcceptedPose_QA.json').read_text(encoding='utf-8'))
require(poseproof['candidateSHA256']==manifest['blend_sha256'] and poseproof['fbxSHA256']==manifest['fbx_sha256'],'pose proof belongs to another geometry')
poseqa=poseproof['clips'];require(set(poseqa)==set(CLIPS) and all(len(v['samples'])==13 and all(x['protected_pose_max_m']==0 and set(x['hands'])=={'L','R'} and all(h['new_other_body_intersections']==0 and h['wrist_min_m']<.004 and h['wrist_max_m']<.035 and h['cuff_overlap_pairs']>0 and h['min_edge_ratio']>.97 and h['max_edge_ratio']<1.03 for h in x['hands'].values()) for x in v['samples'])for v in poseqa.values()),'actual comparative 65 hand poses required')
require(sha(PROJECT/'Game_Assets/09_Male_Enemies/RangerHead_CR/base.obj')==manifest['cc0_source_sha256']=='8e761e6624b8f54536409135d1636da63b32486a90d4897f84e121d144f6fb4c','pinned CC0 source')
require(all(sha(PROJECT/v['source'])==v['sourceSHA256'] for v in poseqa.values()),'accepted pose source changed')
roundtrip=json.loads((SRC/'CY_FBX_Roundtrip.json').read_text(encoding='utf-8'));require(roundtrip['fbxSHA256']==manifest['fbx_sha256'] and roundtrip['bones']==16 and roundtrip['vertices']==9241 and roundtrip['triangles']==18132 and roundtrip['materials']==manifest['materials'] and roundtrip['uvLayers']==1 and roundtrip['allWeightsNormalized'] and roundtrip['baselineDegenerateFaces']==12 and roundtrip['newDegenerateFaces']==0,'round trip contract')
all_hashes=hash_map(manifest['protected_packages_sha256']);require(len(all_hashes)==69,'actual NPC package baseline')
old_hashes={rel_mesh(SELECTED[0]):manifest['live_ranger_sha256']};require(all_hashes[rel_mesh(SELECTED[0])]==old_hashes[rel_mesh(SELECTED[0])],'old mesh hash')
protected={k:v for k,v in all_hashes.items()if k not in old_hashes};material_hashes={k:v for k,v in protected.items() if '/Materials/' in k or '/SharedTextures/' in k}
require(len(material_hashes)==48,'current material/texture package baseline')
require(material_hashes['Content/Ravenwood/Enemies/CH_Tall_Ranger/Materials/M_CH_Tall_Ranger_jacket.uasset']=='98253a91ccbce78e69f02777ed3122464b540cb9d01eb06b84709aaac016d009' and material_hashes['Content/Ravenwood/Enemies/CH_Tall_Ranger/Materials/M_CH_Tall_Ranger_accent.uasset']=='d32c10e831592cd677fdb08f53b4a1d0af0736ac0c4b79d259ede1f750b9ce9b','current CN palette')
manifest['source_blend']=canonical(manifest['source_path']);manifest['source_blend_sha256']=manifest['source_sha256']
manifest['variants']={SELECTED[0]:dict(unaffected_geometry_sha256=manifest['protected_geometry_sha256'],after_unaffected_geometry_sha256=manifest['after_geometry_sha256'],bone_count=16,original_bounds=manifest['original_bounds'],candidate_bounds=manifest['candidate_bounds'],removed_hair_vertices=manifest['removed_vertices'],new_hood_vertices=manifest['new_hand_vertices'],candidate_triangles=manifest['new_triangles'],original_triangles=manifest['old_triangles'],fbx_armature_object='Armature',fbx_relpath='CH_Tall_Ranger.fbx',fbx_sha256=manifest['fbx_sha256'],materials=manifest['materials'])}
clip_paths={rel_clip(i,c) for i in IDS for c in CLIPS}
skel_paths={rel_skeleton(i) for i in IDS}
require(len(clip_paths)==15 and clip_paths<=set(protected) and skel_paths<=set(protected),'missing clip/skeleton baseline hashes')
require(len(material_hashes)==48,'expected exact original material/texture hashes')
require(BACKUP.is_dir(),'missing exact old-mesh backup directory')
check_disk(old_hashes,BACKUP)
check_disk(protected);check_disk(material_hashes)
check_disk({rel_mesh(i):old_hashes[rel_mesh(i)] for i in SELECTED})
# Sequential separate clean launches may already have saved an unselected
# candidate. It is still protected byte-for-byte throughout THIS invocation.
other_meshes={rel_mesh(i):sha(PROJECT/rel_mesh(i)) for i in IDS if i not in SELECTED}
check_disk(other_meshes)
require(sha(PROJECT/manifest['source_blend'])==manifest['source_blend_sha256'],'accepted CR source changed')
allowed={mesh_path(i) for i in SELECTED}
require(not dirty(),'preflight requires no already dirty content packages')
plans=[]
expected_durations=dict(CH_Tall_Ranger=6.,CH_Broad_Craftsman=7.,CH_Average_Traveler=6.5)
for ident in SELECTED:
    record=manifest['variants'][ident]
    require(record['unaffected_geometry_sha256']==record['after_unaffected_geometry_sha256'],
            (ident,'unaffected geometry manifest mismatch'))
    require(record['bone_count']==16 and max(abs(record['original_bounds'][i][k]-record['candidate_bounds'][i][k]) for i in range(2) for k in range(3))<1e-5 and
        record['removed_hair_vertices']==108 and record['new_hood_vertices']==1814 and
        record['candidate_triangles']-record['original_triangles']==3420,(ident,'candidate geometry contract'))
    require(record['fbx_armature_object']==('Armature' if ident==IDS[0] else 'Armature.001' if ident==IDS[1] else 'Armature.002'),
            (ident,'FBX root naming'))
    src=(SRC/record['fbx_relpath']).resolve()
    require(src.is_relative_to(SRC) and src.is_file() and sha(src)==record['fbx_sha256'],(ident,'candidate FBX mismatch'))
    folder=ROOT+'/'+ident
    mesh=read(mesh_path(ident),u.SkeletalMesh)
    skeleton=read(folder+'/'+ident+'_Skeleton',u.Skeleton)
    require(mesh.get_editor_property('skeleton')==skeleton,(ident,'existing mesh skeleton pointer'))
    mref=mesh_ref(mesh);sref=skel_ref(skeleton)
    count=16 if ident==IDS[0] else 17
    expected_top='Root' if ident==IDS[0] else ('Armature_001' if ident==IDS[1] else 'Armature_002')
    require(len(mref)==count and len(sref)==count and set(mref)==set(sref) and list(mref)[0]==expected_top and
            mref[expected_top]['parent']=='None',(ident,'16/17/17 actual hierarchy mismatch',list(mref),list(sref)))
    require(dist(mref[expected_top]['s'],(100.,100.,100.))<1e-4 and dist(mref[expected_top]['t'],(0.,0.,0.))<1e-4,
            (ident,'top source scale not 100',mref[expected_top]))
    root_expected=(100.,100.,100.) if ident==IDS[0] else (1.,1.,1.)
    require(dist(mref['Root']['s'],root_expected)<.0002,(ident,'wrong Root source scale',mref['Root']))
    if ident==IDS[0]:
        require(.90<dist(mref['Pelvis']['t'],(0,0,0))<1.01,('Ranger child meter units',mref['Pelvis']))
    oldslots=slots(mesh)
    require({norm(r['material'].get_name()[2:]) for r in oldslots}=={norm(x) for x in record['materials']} and
            all(r['path'].startswith(folder+'/Materials/') for r in oldslots),(ident,'material semantic set changed'))
    require(all(('Content'+r['path'][len('/Game'):]+'.uasset') in material_hashes for r in oldslots),
            (ident,'material ID not protected', [r['path'] for r in oldslots]))
    oldbounds=bounds(mesh)
    height=oldbounds[5]*2;feet=oldbounds[2]-oldbounds[5]
    expected_height=(record['original_bounds'][1][2]-record['original_bounds'][0][2])*100.
    require(abs(height-expected_height)<.2 and abs(feet)<.10,(ident,'existing bind height/feet differ',height,expected_height,feet))
    oldclips=clip_signatures(skeleton,ident)
    require(abs(oldclips['Idle']['sec']-expected_durations[ident])<.001,(ident,'accepted AY Idle changed',oldclips['Idle']))
    oldposes=clip_poses(mesh,oldclips,list(mref))
    oldphysics=mesh.get_editor_property('physics_asset')
    if oldphysics and pathof(oldphysics).startswith('/Game/'):
        rel='Content'+pathof(oldphysics)[len('/Game'):]+'.uasset'
        require((PROJECT/rel).is_file(),(ident,'actual physics package absent',rel))
        protected[rel]=sha(PROJECT/rel)
    oldverts=vertex_count(mesh);oldlods=lod_count(mesh)
    require(oldverts>0 and oldlods>0,(ident,'existing mesh LODs'))
    olddata=mesh.get_editor_property('asset_import_data')
    require(isinstance(olddata,u.FbxSkeletalMeshImportData) and olddata.get_editor_property('convert_scene_unit') and
            olddata.get_editor_property('convert_scene') and abs(olddata.get_editor_property('import_uniform_scale')-1.)<1e-6 and
            not olddata.get_editor_property('update_skeleton_reference_pose') and not olddata.get_editor_property('use_t0_as_ref_pose'),
            (ident,'expected validated existing legacy importer settings',olddata))
    plans.append(dict(ident=ident,record=record,src=src,folder=folder,mesh=mesh,skeleton=skeleton,mref=mref,sref=sref,
                slots=oldslots,bounds=oldbounds,clips=oldclips,poses=oldposes,physics=oldphysics,verts=oldverts,lods=oldlods))
    u.log(f'RAVEN_CY_MESH_PREFLIGHT {ident} boneCount={count} materialIDs={len(oldslots)} oldHeight={height:.6f} physics={pathof(oldphysics)} idle={oldclips["Idle"]["sec"]:.3f} clipHash=5 exact')
require(not dirty(),'read-only mesh/pose preflight dirtied content, abort')
u.log(f'RAVEN_CY_PREFLIGHT_READY targets={len(plans)} clipDiskHashes=15 skeletonDiskHashes=3 backupMeshes=1 materialDiskHashes=48')
if not APPLY:
    u.log('RAVEN_CY_READ_ONLY_PREFLIGHT_ONLY; no import, no save')
else:
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
    require(u.SystemLibrary.get_console_variable_int_value('Interchange.FeatureFlags.Import.FBX')==0,'legacy FBX unavailable')
    imported=[]
    import_flags=dict(convert_scene=True,convert_scene_unit=True,import_uniform_scale=1.0,
                      update_skeleton_reference_pose=False,use_t0_as_ref_pose=False,import_morph_targets=False)
    for plan in plans:
        ident=plan['ident'];old=plan['mesh'];src=plan['src'];skeleton=plan['skeleton'];folder=plan['folder']
        if ident==IDS[0]:
            # Critical proven fix: UE legacy skeletal reimport takes the actual
            # old mesh's import-data pointer, overriding provided UI settings.
            # Recreate actual legacy data ON the Ranger old mesh only, preserving
            # scale/axis conventions; never touch its animation or skeleton.
            legacy=u.new_object(u.FbxSkeletalMeshImportData,outer=old)
            require(isinstance(legacy,u.FbxSkeletalMeshImportData),'could not create actual Ranger import data')
            props(legacy,import_flags)
            legacy.scripted_add_filename(src.as_posix(),0,'Geometry And Skinning')
            old.set_editor_property('asset_import_data',legacy)
            actual=old.get_editor_property('asset_import_data')
            require(actual==legacy and actual.get_editor_property('convert_scene_unit') and actual.get_editor_property('convert_scene') and
                    abs(actual.get_editor_property('import_uniform_scale')-1.)<1e-6 and
                    not actual.get_editor_property('update_skeleton_reference_pose') and
                    not actual.get_editor_property('use_t0_as_ref_pose'),'Ranger actual legacy flags wrong')
            paths=[Path(str(p)).resolve() for p in actual.extract_filenames()]
            require(paths and paths[0]==src,('Ranger actual source mismatch',paths,src))
            u.log('RAVEN_CY_RANGER_ACTUAL_IMPORT_DATA convert_scene_unit=1 scale=1 ref_update=0')
        ui=u.FbxImportUI()
        props(ui,dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH,
              import_mesh=True,import_as_skeletal=True,import_animations=False,import_materials=False,
              import_textures=False,create_physics_asset=False,skeleton=skeleton))
        props(ui.get_editor_property('skeletal_mesh_import_data'),import_flags)
        task=u.AssetImportTask()
        props(task,dict(filename=src.as_posix(),destination_path=folder,destination_name=ident,
                        automated=True,replace_existing=True,replace_existing_settings=False,save=False,options=ui,factory=u.FbxFactory()))
        TOOLS.import_asset_tasks([task])
        returned={str(p).split('.')[0] for p in task.get_editor_property('imported_object_paths')}
        require(mesh_path(ident) in returned and returned<={mesh_path(ident),pathof(skeleton)},
                (ident,'unexpected factory outputs',returned))
        mesh=read(mesh_path(ident),u.SkeletalMesh)
        require(mesh.get_editor_property('skeleton')==skeleton,(ident,'skeleton pointer changed'))
        require(mesh.get_editor_property('physics_asset')==plan['physics'],(ident,'physics asset rebuilt/changed'))
        postdata=mesh.get_editor_property('asset_import_data')
        require(isinstance(postdata,u.FbxSkeletalMeshImportData) and postdata.get_editor_property('convert_scene_unit') and
                postdata.get_editor_property('convert_scene') and abs(postdata.get_editor_property('import_uniform_scale')-1.)<1e-6 and
                not postdata.get_editor_property('update_skeleton_reference_pose') and not postdata.get_editor_property('use_t0_as_ref_pose'),
                (ident,'post-import legacy units changed'))
        newref=mesh_ref(mesh);newsref=skel_ref(skeleton)
        require(list(newref)==list(plan['mref']) and list(newsref)==list(plan['sref']),
                (ident,'ref skeleton bone order/names changed'))
        for name,a in plan['mref'].items():
            b=newref[name]
            require(a['index']==b['index'] and a['parent']==b['parent'],(ident,'parent/index changed',name))
            assert_tf(a,b,(ident,name,'mesh ref'),.0002,.003 if name=='Root' else .0002,.0002)
        for name,a in plan['sref'].items():
            b=newsref[name]
            assert_tf(a['local'],b['local'],(ident,name,'skeleton local'),.0002,.003,.0002)
            assert_tf(a['world'],b['world'],(ident,name,'skeleton world'),.015,.01,.0002)
        if ident==IDS[0]:
            require(dist(newref['Root']['s'],(100.,100.,100.))<.003,'Ranger Root100 lost')
        # Rebind exact prior material objects by existing importer slot labels,
        # then require the ordered slot-ID sequence to be unchanged too.
        oldslots={r['key']:r for r in plan['slots']}
        arr=list(mesh.get_editor_property('materials'));seen=set()
        require(len(arr)==12,(ident,'material slot count changed'))
        for slot in arr:
            k=norm(slot.get_editor_property('imported_material_slot_name')) or norm(slot.get_editor_property('material_slot_name'))
            require(k in oldslots and k not in seen,(ident,'unexpected imported slot',k))
            seen.add(k);slot.set_editor_property('material_interface',oldslots[k]['material'])
        mesh.set_editor_property('materials',arr)
        postslots=slots(mesh)
        require([(r['key'],r['path']) for r in postslots]==[(r['key'],r['path']) for r in plan['slots']],
                (ident,'ordered 12 material IDs changed'))
        newbounds=bounds(mesh)
        require(max(abs(a-b) for a,b in zip(newbounds,plan['bounds']))<.10,
                (ident,'actual imported bounds changed',plan['bounds'],newbounds))
        newverts=vertex_count(mesh)
        require(plan['verts']!=newverts and plan['verts']+1000<newverts<plan['verts']+4500 and lod_count(mesh)==plan['lods'],
                (ident,'unexpected actual vertex count/LOD change',plan['verts'],newverts))
        newclips=clip_signatures(skeleton,ident)
        for clip,a in plan['clips'].items():
            b=newclips[clip]
            require(a['ref']==b['ref'] and a['path']==b['path'] and abs(a['sec']-b['sec'])<1e-6 and
                    a['model']==b['model'] and a['data']==b['data'],(ident,clip,'clip identity/timing/data changed'))
        check_same_clip_poses(plan['poses'],clip_poses(mesh,newclips,list(newref)),ident)
        LIB.set_metadata_tag(mesh,VERSION,plan['record']['fbx_sha256'])
        imported.append(mesh)
        u.log(f'RAVEN_CY_MESH_VERIFIED {ident} refs={len(newref)} skeletonRefs={len(newsref)} materials=12 clipPoses=30 unchangedClips=5 oldVerts={plan["verts"]} newVerts={newverts} height={newbounds[5]*2:.6f} physicsUnchanged=1')

    # The factory may return a Skeleton alongside the imported mesh, but if ANY
    # Skeleton, animation, material, physics or other package is actually dirtied,
    # abort before saving even one package. Do not mark anything clean artificially.
    after=dirty()
    require(after==allowed,('dirty package scope must equal selected meshes; discard unsaved changes',sorted(after),sorted(allowed)))
    require({pathof(mesh) for mesh in imported}==allowed,'save scope mismatch')
    check_disk(protected);check_disk(material_hashes);check_disk(other_meshes)
    check_disk({rel_mesh(i):old_hashes[rel_mesh(i)] for i in SELECTED})
    check_disk(old_hashes,BACKUP)
    u.log('RAVEN_CY_ALL_VALIDATED_DIRTY_MESHES_ONLY '+str(sorted(allowed))+' clipDiskHashes=15')
    if SAVE:
        # Only after the entire selected batch passed; never save directory,
        # dirty packages globally, skeletons, materials, animation or physics.
        for mesh in imported:
            require(LIB.save_loaded_asset(mesh,False),('mesh save failed; restore from backup if partial',pathof(mesh)))
        require(not dirty(),('unexpected dirty packages remain after target saves',sorted(dirty())))
        check_disk(protected);check_disk(material_hashes);check_disk(other_meshes);check_disk(old_hashes,BACKUP)
        saved={rel_mesh(i):sha(PROJECT/rel_mesh(i)) for i in SELECTED}
        require(all(saved[p]!=old_hashes[p] for p in saved),'saved mesh bytes did not change')
        u.log('RAVEN_CY_SAVE_VERIFIED_MESHES_ONLY '+json.dumps(saved))
    else:u.log('RAVEN_CY_UNSAVED_VALIDATION_PASS; exit/discard this test process')



