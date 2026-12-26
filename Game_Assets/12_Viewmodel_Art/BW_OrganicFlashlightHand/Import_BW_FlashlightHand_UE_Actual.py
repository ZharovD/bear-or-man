"""BW isolated new artistic flashlight hand only. No overwrite of accepted BS.
Default read-only manifest/source preflight. RAVENWOOD_BW_HAND_APPLY=1 saves one new mesh.
"""
from pathlib import Path
import math, json, os, hashlib,collections
import unreal as u
P=Path(__file__).resolve().parent;SRC=Path(os.environ.get('RAVENWOOD_BW_HAND_SOURCE',str(P/'Candidate'))).resolve()
assert SRC.is_relative_to(P) and SRC!=P
content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve();project=content.parent
assert P==project/'Saved'/'BW_FlashlightHand_Audit'
D='/Game/Ravenwood/ReferenceArt/HandsBS/';T='/Game/Ravenwood/Enemies/SharedTextures/'
TARGET=D+'SM_BW_Hands_FlashlightOrganic'; OLD=D+'SM_BS_Hands_Flashlight'
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;A=u.AssetToolsHelpers.get_asset_tools();S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
def sha(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()
def pkg(a):return a.get_path_name().partition('.')[0] if a else None
def file(p): assert p.startswith('/Game/');return content/(p[6:]+'.uasset')
PIN={
D+'M_BS_HandCloth':'0242c9f079a3d3207d2c2f38f391a2f9bc536c744b2a826f83b7a926099f145f',
D+'M_BS_HandNail':'e55ae86e168f0959ae2f52d473edef334932db8657c2fe170410b3fabc1c6c7a',
D+'M_BS_HandSkin':'8c43f754fde1ab2037822c8593eeed3b1d7f75336a49bffb0c5d8ec9a6a40f12',
OLD:'5efadda9b926d293d1873f40d4bec44c1c9bc9bbc7b23172495879f2502d8d4f',
D+'SM_BS_Hands_Heavy':'2a4306b094e5ae6b5c534374dc8170dec3bf0f660d60a62ec8d334b9b787f3ee',
D+'SM_BS_Hands_Long':'91b23e65878a3605fac1a9699e124f99dd423c699706fd310e87f4446898f846',
D+'SM_BS_Hands_Pistol':'dd2aef4a4c3b7f04d3219a212cc0230ee4c51541d40974c4c76a0995e8492009',
D+'Detail/T_BU_HandSkin_NormalDX':'ec943b21655cf3a549f6ea7256230ba47d28f7fff62220f680606a9b98545a6e',
D+'Detail/T_BU_HandSkin_Surface':'b62d1098cd21f7283fa3677ec49aa4e7eb79b8c37d7f1a5eccfd65385629ad32',
T+'T_RavenHumanV1_Canvas_NormalDX':'f18783fbec7ff8b7cc0c3ee9d8895ff0fef161d246dffff5165acda109582ed6',
T+'T_RavenHumanV1_Canvas_Surface':'8562d27c0d892309f980764162e475835d64ed0c6374c7a8ff85d4383ae012e8',
T+'T_RavenHumanV1_Skin_NormalDX':'a3f0aa0e132ef4ef3ee383701af850339d556a093b148b1be222a65499ae2a74',
T+'T_RavenHumanV1_Skin_Surface':'a4d574b0ae33c223aeb1ab6408e1cd74d8e43715cc2bf520e9d868044c80b6b8',
'/Game/Ravenwood/Props/SM_R18_Flashlight':'be538043b19eb624dec8a65737416c4ec5df43b3887d777ff5f0510160301b34'}
SLOTS={'LM_BS_HandSkin':D+'M_BS_HandSkin','LM_BS_HandNail':D+'M_BS_HandNail','LM_BS_HandCloth':D+'M_BS_HandCloth'}
def guard_old():assert all(file(p).is_file() and sha(file(p))==h for p,h in PIN.items()),'Protected originals changed'
def dirty():return {str(p.get_name()) for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
def dirty_maps():return {str(p.get_name()) for p in u.EditorLoadingAndSavingUtils.get_dirty_map_packages()}
def guard_dirty(expected,phase):
    c,m=dirty(),dirty_maps();assert c==expected and not m,(phase,c,m,expected);u.log(f'RAVENWOOD_BW_DIRTY phase={phase} content={sorted(c)} maps={sorted(m)}')
guard_old();guard_dirty(set(),'preflight');assert not L.does_asset_exist(TARGET) and not file(TARGET).exists()
bu=P.parent/'BU_HandsDetail_Audit'/'AppliedReceipt.json';assert sha(bu)=='97fd6df90be04b8fd2415d837709935abc653fe8d5c1e60ff0fb004da74e2104'
receipt=json.loads(bu.read_text());assert receipt['old_hashes']|receipt['new_hashes']==PIN
assert sha(SRC/'BW_FlashlightHand_Manifest.json')=='1a6cf3a5e8e4a96d23e366fb0bb10bea340e28333fd503f2b958aa859ef118b5'
m=json.loads((SRC/'BW_FlashlightHand_Manifest.json').read_text(encoding='utf-8'))
assert m['version']=='RAVENWOOD_BW_FLASHLIGHT_ORGANIC_V1' and m['name']=='SM_BW_Hands_FlashlightOrganic'
assert m['builder_sha256']==sha(P/'Build_BW_FlashlightHand.py')=='5c11502a82902528bafda399ecb659fba90cd75dab4b62eb0e652557cd60c2f8'
assert m['fbx_sha256']==sha(SRC/(m['name']+'.fbx'))=='d4e33bf918f8d1a132e3a6da9483e12f5edb1fececac46c27318e934585378fb' and m['blend_sha256']==sha(SRC/'Ravenwood_BW_OrganicFlashlightHand.blend')=='0a8b55b8e3489282871f3d06bcbc298fce957e6f09213eea33e2ffccddfa2749'
assert all(sha(P.parent/k)==v for k,v in m['original_pins'].items())
assert m['exact_old_cloth_uv_and_faces'] and m['old_bs_fallback']=='SM_BS_Hands_Flashlight' and m['section_triangles']['LM_BS_HandCloth']==668
assert m['triangles']==9228 and m['section_triangles']=={'LM_BS_HandSkin':7600,'LM_BS_HandNail':960,'LM_BS_HandCloth':668}
assert m['skin_topology']=={'components':1,'vertices':3802,'faces':7600,'closed_edges':11400}
assert len(m['nail_checks'])==5 and all(c['exposed']==49 and c['embedded']==49 and c['range_cm'][1]<.035 and c['range_cm'][0]>-.07 and c['normal_alignment_min']>.84 for c in m['nail_checks'])
assert max(abs(a-b) for xa,xb in zip(m['expected_ue_bounds_cm'],m['old_bs_bounds_cm']) for a,b in zip(xa,xb))<.45
assert S is not None
materials={slot:L.load_asset(p) for slot,p in SLOTS.items()}
assert all(isinstance(a,u.Material) and pkg(a)==SLOTS[slot] for slot,a in materials.items())
assert {pkg(t) for t in E.get_material_used_textures(materials['LM_BS_HandSkin'])}=={D+'Detail/T_BU_HandSkin_Surface',D+'Detail/T_BU_HandSkin_NormalDX'}
def cloth_signature(mesh):
    names=[str(s.get_editor_property('imported_material_slot_name')) for s in mesh.get_editor_property('static_materials')]
    ids=[i for i in range(mesh.get_num_sections(0)) if names[S.get_lod_material_slot(mesh,0,i)]=='LM_BS_HandCloth'];assert len(ids)==1
    v,ind,norm,uv,tan=u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,0,ids[0]);assert len(ind)==668*3 and len(v)==len(uv)
    def q(i):p=v[i];t=uv[i];return tuple(round(x,4) for x in (p.x,p.y,p.z,t.x,t.y))
    return collections.Counter(tuple(sorted(q(ind[j+k]) for k in range(3))) for j in range(0,len(ind),3))
old=L.load_asset(OLD);assert isinstance(old,u.StaticMesh) and old.get_editor_property('allow_cpu_access')
oldcloth=cloth_signature(old)
u.log('RAVENWOOD_BW_PREFLIGHT source=1 old_cloth_render=668 exactProtected=14 newTargetOnly=1')
if os.environ.get('RAVENWOOD_BW_HAND_APPLY')=='1':
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0');assert u.SystemLibrary.get_console_variable_int_value('Interchange.FeatureFlags.Import.FBX')==0
    opts=u.FbxImportUI()
    for k,x in dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH,import_mesh=True,import_materials=False,import_textures=False,import_as_skeletal=False).items():opts.set_editor_property(k,x)
    md=opts.get_editor_property('static_mesh_import_data')
    for k,x in dict(combine_meshes=True,auto_generate_collision=False,convert_scene=True,convert_scene_unit=True,normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS).items():md.set_editor_property(k,x)
    task=u.AssetImportTask()
    for k,x in dict(automated=True,save=False,replace_existing=False,filename=str(SRC/(m['name']+'.fbx')),destination_path=D.rstrip('/'),destination_name=m['name'],factory=u.FbxFactory(),options=opts).items():task.set_editor_property(k,x)
    A.import_asset_tasks([task]);guard_dirty({TARGET},'imported')
    assert {str(x).split('.')[0] for x in task.get_editor_property('imported_object_paths')}=={TARGET}
    mesh=L.load_asset(TARGET);assert isinstance(mesh,u.StaticMesh) and mesh.get_path_name()==TARGET+'.'+m['name']
    mesh.set_editor_property('allow_cpu_access',True);assert mesh.get_editor_property('allow_cpu_access')
    ns=mesh.get_editor_property('nanite_settings')
    if ns.get_editor_property('enabled'):ns.set_editor_property('enabled',False);mesh.set_editor_property('nanite_settings',ns)
    assert not mesh.get_editor_property('nanite_settings').get_editor_property('enabled')
    assert mesh.get_num_triangles(0)==m['triangles'] and mesh.get_num_sections(0)==3
    assert S.get_lod_count(mesh)==1 and S.get_num_uv_channels(mesh,0)>0 and S.get_simple_collision_count(mesh)==0
    body=mesh.get_editor_property('body_setup');assert body and body.get_editor_property('collision_trace_flag')!=u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
    names=[str(s.get_editor_property('imported_material_slot_name')) for s in mesh.get_editor_property('static_materials')];assert len(names)==3 and set(names)==set(SLOTS)
    for i,k in enumerate(names):mesh.set_material(i,materials[k]);assert mesh.get_material(i)==materials[k]
    pts=[];counts={}
    for i in range(3):
        S.enable_section_collision(mesh,False,0,i);assert not S.is_section_collision_enabled(mesh,0,i)
        v,ind,norm,uv,tan=u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,0,i);semantic=names[S.get_lod_material_slot(mesh,0,i)]
        assert v and ind and len(ind)==m['section_triangles'][semantic]*3 and len(v)==len(norm)==len(uv)==len(tan)
        vals=[(x.x,x.y,x.z) for x in v];pts+=vals;counts[semantic]=len(ind)//3
        assert min(math.sqrt(q.x*q.x+q.y*q.y+q.z*q.z) for q in norm)>.90
        for q in m['semantic_samples_cm'][semantic]:
            assert min(sum((a-b)**2 for a,b in zip(q,t)) for t in vals)<.06**2,(semantic,q,'signed sample mismatch')
    bounds=[[min(q[j] for q in pts),max(q[j] for q in pts)] for j in range(3)]
    assert max(abs(a-b) for xa,xb in zip(bounds,m['expected_ue_bounds_cm']) for a,b in zip(xa,xb))<.08
    assert cloth_signature(mesh)==oldcloth,'actual accepted sleeve positions/UV changed'
    guard_old();assert not file(TARGET).exists();guard_dirty({TARGET},'presave')
    assert L.save_loaded_asset(mesh,False);guard_dirty(set(),'postsave');guard_old()
    rec=dict(version=m['version'],source_manifest_sha256=sha(SRC/'BW_FlashlightHand_Manifest.json'),protected_hashes=PIN,new_hashes={TARGET:sha(file(TARGET))},asset=dict(path=TARGET,triangles=mesh.get_num_triangles(0),sections=counts,actual_bounds_cm=bounds,CPUAccess=1,collision=0,signed_render_samples_verified=True,old_cloth_actual_uv_and_triangles_identical=True))
    (P/'UE_BW_FlashlightHand_Receipt.json').write_text(json.dumps(rec,indent=2));u.log('RAVENWOOD_BW_IMPORTED newOnly=1 exactOldCloth=1 protected14=1 noCollision=1 signedSamples=1')
else:u.log('RAVENWOOD_BW_READ_ONLY_READY')
