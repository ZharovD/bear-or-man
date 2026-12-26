"""BZ isolated new artistic Heavy-designated hands only. Preserve accepted BS/BW/BX/BY/BU.
Default read-only manifest/source preflight. RAVENWOOD_BZ_HAND_APPLY=1 saves one new mesh.
No held-object geometry, gameplay, animation, physics, functionality or other pose change.
"""
from pathlib import Path
import math, json, os, hashlib,collections
import unreal as u
P=Path(__file__).resolve().parent;SRC=Path(os.environ.get('RAVENWOOD_BZ_HAND_SOURCE',str(P/'Candidate'))).resolve()
assert SRC.is_relative_to(P) and SRC!=P
content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve();project=content.parent
assert P==project/'Saved'/'BZ_HeavyHandArt_Audit'
D='/Game/Ravenwood/ReferenceArt/HandsBS/';T='/Game/Ravenwood/Enemies/SharedTextures/'
TARGET=D+'SM_BZ_Hands_HeavyOrganic'; OLD=D+'SM_BS_Hands_Heavy'; BW=D+'SM_BW_Hands_FlashlightOrganic'; BX=D+'SM_BX_Hands_LongOrganic'; BY=D+'SM_BY_Hands_PistolOrganic'
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;A=u.AssetToolsHelpers.get_asset_tools();S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
def sha(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()
def pkg(a):return a.get_path_name().partition('.')[0] if a else None
def file(p): assert p.startswith('/Game/');return content/(p[6:]+'.uasset')
PIN={
D+'M_BS_HandCloth':'0242c9f079a3d3207d2c2f38f391a2f9bc536c744b2a826f83b7a926099f145f',
D+'M_BS_HandNail':'e55ae86e168f0959ae2f52d473edef334932db8657c2fe170410b3fabc1c6c7a',
D+'M_BS_HandSkin':'8c43f754fde1ab2037822c8593eeed3b1d7f75336a49bffb0c5d8ec9a6a40f12',
D+'SM_BS_Hands_Flashlight':'5efadda9b926d293d1873f40d4bec44c1c9bc9bbc7b23172495879f2502d8d4f',
BW:'892a9a63af2a3bcc8cfd5f61d4b0a1c254b68b877987e0f7c3ff2c3d60dc0740',
BX:'69276e2947edf9f654d89fde4ef19e38af0d295c09cc04d2452c092a9261aaf6',
BY:'07360731b325b893f73927ac5419c44c43f63da52a47d6963334723fd583cb2d',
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
    c,m=dirty(),dirty_maps();assert c==expected and not m,(phase,c,m,expected);u.log(f'RAVENWOOD_BZ_DIRTY phase={phase} content={sorted(c)} maps={sorted(m)}')
guard_old();guard_dirty(set(),'preflight');assert not L.does_asset_exist(TARGET) and not file(TARGET).exists()
bu=P.parent/'BU_HandsDetail_Audit'/'AppliedReceipt.json';assert sha(bu)=='97fd6df90be04b8fd2415d837709935abc653fe8d5c1e60ff0fb004da74e2104'
receipt=json.loads(bu.read_text())
assert receipt['old_hashes']|receipt['new_hashes']=={p:h for p,h in PIN.items() if p not in {BW,BX,BY}}
bw=P.parent/'BW_FlashlightHand_Audit'/'UE_BW_FlashlightHand_Receipt.json';assert sha(bw)=='7befbe28c05c1d36c6c51566361d921bbb2330f7e372ac23dc7cd39160f43370'
br=json.loads(bw.read_text());assert br['protected_hashes']|br['new_hashes']=={p:h for p,h in PIN.items() if p not in {BX,BY}} and br['asset']['path']==BW and br['asset']['old_cloth_actual_uv_and_triangles_identical']
bx=P.parent/'BX_LongHandArt_Audit'/'UE_BX_LongHandArt_Receipt.json';assert sha(bx)=='66dda6b173b7df5541c9b0d4571032aef665f7603c4be96a5035aab57d1af4e5'
xr=json.loads(bx.read_text());assert xr['protected_hashes']|xr['new_hashes']=={p:h for p,h in PIN.items() if p!=BY} and xr['asset']['path']==BX and xr['asset']['old_cloth_actual_uv_and_triangles_identical'] and xr['asset']['actual_skin_components']==2
by=P.parent/'BY_PistolHandArt_Audit'/'UE_BY_PistolHandArt_Receipt.json';assert sha(by)=='020cfe87bf1b69758e27f381991bb5813613a92592547693c907c083c5c16a43'
yr=json.loads(by.read_text());assert yr['protected_hashes']|yr['new_hashes']==PIN and yr['asset']['path']==BY and yr['asset']['old_cloth_actual_uv_and_triangles_identical'] and yr['asset']['actual_skin_components']==2
assert sha(SRC/'BZ_HeavyHandArt_Manifest.json')=='19658895acccc7cabae5dd5c00cbdb6735cac509b794000b9c58339df3991c42'
m=json.loads((SRC/'BZ_HeavyHandArt_Manifest.json').read_text(encoding='utf-8'))
assert m['version']=='RAVENWOOD_BZ_HEAVY_HAND_ART_V1' and m['name']=='SM_BZ_Hands_HeavyOrganic'
assert m['builder_sha256']==sha(P/'Build_BZ_HeavyHandArt.py')=='723c27b100eef5387b47032c122add306366f6499903e69b79162d89fa89e3a2'
assert m['fbx_sha256']==sha(SRC/(m['name']+'.fbx'))=='fe17a571221cc0fd0888933bf55f95023d939c110cfe0d57d4ff11894a1b20dc' and m['blend_sha256']==sha(SRC/'Ravenwood_BZ_HeavyOrganicHands.blend')=='81831a61c77d72cdb10788eb28d3656ee0109db3fe639c3f8171be924c72afa3'
assert all(sha(P.parent/k)==v for k,v in m['original_pins'].items())
assert m['exact_old_cloth_uv_and_faces'] and m['exact_original_digit_paths'] and m['old_bs_fallback']=='SM_BS_Hands_Heavy' and m['two_hand_skin_intersection_pairs']==0 and m['old_actual_skin_intersection_pairs']==0 and max(m['individual_max_delta_cm'])<.152
assert m['triangles']==14256 and m['section_triangles']=={'LM_BS_HandSkin':11000,'LM_BS_HandNail':1920,'LM_BS_HandCloth':1336}
assert len(m['hand_checks'])==2
for i,h in enumerate(m['hand_checks']):
    assert h['skin_topology']=={'components':1,'vertices':[2748,2752][i],'faces':5500,'closed_edges':8250}
    assert h['skin_cleanup']=={'before_components':[[2748],[2752]][i],'removed':[],'retained_vertices':[2748,2752][i],'retained_faces':5500,'closed_edges':8250,'main_surface_unchanged':True}
    assert len(h['nails'])==5 and all(c['exposed']==49 and c['embedded']==49 and c['range_cm'][1]<.035 and c['range_cm'][0]>-.07 and c['normal_alignment_min']>.74 and c['max_neighbor_shift_cm']<.13 for c in h['nails'])
assert all(c['orientation']=='nominal' and c['anatomical_angle_deg']==0 for h in m['hand_checks'] for c in h['nails'])
assert max(abs(a-b) for xa,xb in zip(m['expected_ue_bounds_cm'],m['old_bs_bounds_cm']) for a,b in zip(xa,xb))<.45
assert S is not None
materials={slot:L.load_asset(p) for slot,p in SLOTS.items()}
assert all(isinstance(a,u.Material) and pkg(a)==SLOTS[slot] for slot,a in materials.items())
assert {pkg(t) for t in E.get_material_used_textures(materials['LM_BS_HandSkin'])}=={D+'Detail/T_BU_HandSkin_Surface',D+'Detail/T_BU_HandSkin_NormalDX'}
def cloth_signature(mesh):
    names=[str(s.get_editor_property('imported_material_slot_name')) for s in mesh.get_editor_property('static_materials')]
    ids=[i for i in range(mesh.get_num_sections(0)) if names[S.get_lod_material_slot(mesh,0,i)]=='LM_BS_HandCloth'];assert len(ids)==1
    v,ind,norm,uv,tan=u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,0,ids[0]);assert len(ind)==1336*3 and len(v)==len(uv)
    def q(i):p=v[i];t=uv[i];return tuple(round(x,4) for x in (p.x,p.y,p.z,t.x,t.y))
    return collections.Counter(tuple(sorted(q(ind[j+k]) for k in range(3))) for j in range(0,len(ind),3))
def skin_components(mesh):
    names=[str(s.get_editor_property('imported_material_slot_name')) for s in mesh.get_editor_property('static_materials')]
    ids=[i for i in range(mesh.get_num_sections(0)) if names[S.get_lod_material_slot(mesh,0,i)]=='LM_BS_HandSkin'];assert len(ids)==1
    v,ind,*_=u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,0,ids[0])
    # Actual imported render UV seam splits are welded by signed position
    # only for this read-only connected-component/bounds verification.
    pts=[tuple(round(a,4) for a in (q.x,q.y,q.z)) for q in v];adj=collections.defaultdict(set)
    for j in range(0,len(ind),3):
        q=[pts[ind[j+k]] for k in range(3)]
        for a,b in zip(q,q[1:]+q[:1]):adj[a].add(b);adj[b].add(a)
    seen=set();parts=[]
    for a in adj:
        if a in seen:continue
        queue=[a];seen.add(a);part={a}
        while queue:
            b=queue.pop()
            for c in adj[b]:
                if c not in seen:seen.add(c);queue.append(c);part.add(c)
        parts.append(part)
    assert len(parts)==2,(mesh.get_name(),'actual two independent skin components',[len(p) for p in parts])
    return [[[min(q[i] for q in p),max(q[i] for q in p)] for i in range(3)] for p in parts]
def match_bounds(actual,expected,tol):
    def delta(a,b):return max(abs(x-y) for ra,rb in zip(a,b) for x,y in zip(ra,rb))
    d0=[delta(actual[i],expected[i]) for i in range(2)];d1=[delta(actual[1-i],expected[i]) for i in range(2)]
    if sum(d1)<sum(d0):actual=list(reversed(actual));d0=d1
    assert max(d0)<tol,(actual,expected,d0);return actual
old=L.load_asset(OLD);assert isinstance(old,u.StaticMesh) and old.get_editor_property('allow_cpu_access')
oldcloth=cloth_signature(old);oldskin=match_bounds(skin_components(old),m['old_individual_skin_bounds_cm'],.08)
u.log('RAVENWOOD_BZ_PREFLIGHT source=1 old_cloth_render=1336 exactOldSkinComponents=2 exactProtected=17 newTargetOnly=1')
if os.environ.get('RAVENWOOD_BZ_HAND_APPLY')=='1':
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
    assert cloth_signature(mesh)==oldcloth,'actual accepted sleeves positions/UV changed'
    newskin=match_bounds(skin_components(mesh),[h['bounds_cm'] for h in m['hand_checks']],.08)
    individual_delta=[max(abs(a-b) for xa,xb in zip(oldskin[i],newskin[i]) for a,b in zip(xa,xb)) for i in range(2)]
    assert max(individual_delta)<.45 and max(abs(a-b) for a,b in zip(individual_delta,m['individual_max_delta_cm']))<.10,(oldskin,newskin,individual_delta)
    guard_old();assert not file(TARGET).exists();guard_dirty({TARGET},'presave')
    assert L.save_loaded_asset(mesh,False);guard_dirty(set(),'postsave');guard_old()
    rec=dict(version=m['version'],source_manifest_sha256=sha(SRC/'BZ_HeavyHandArt_Manifest.json'),protected_hashes=PIN,new_hashes={TARGET:sha(file(TARGET))},asset=dict(path=TARGET,triangles=mesh.get_num_triangles(0),sections=counts,actual_bounds_cm=bounds,CPUAccess=1,collision=0,signed_render_samples_verified=True,old_cloth_actual_uv_and_triangles_identical=True,actual_skin_components=2,individual_actual_bounds_cm=newskin,individual_actual_delta_cm=individual_delta))
    (P/'UE_BZ_HeavyHandArt_Receipt.json').write_text(json.dumps(rec,indent=2));u.log('RAVENWOOD_BZ_IMPORTED newOnly=1 exactOldSleeves=1 exactTwoSkinShells=1 protected17=1 noCollision=1 signedSamples=1')
else:u.log('RAVENWOOD_BZ_READ_ONLY_READY')
