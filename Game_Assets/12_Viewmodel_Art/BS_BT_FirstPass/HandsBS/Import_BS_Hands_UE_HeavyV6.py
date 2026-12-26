"""Guarded new BS artistic hand render mesh/material import. No changes to existing assets.
Default read-only preflight; RAVENWOOD_BS_HANDS_APPLY=1 executes new-only saves.
An optional Flashlight-only pilot can be followed by a new append of the other three,
but only with exact preceding receipt and protected asset hashes.
"""
from pathlib import Path
import math, json, os, hashlib
import unreal as u
P=Path(__file__).resolve().parent
SRC=Path(os.environ.get('RAVENWOOD_BS_HANDS_SOURCE',str(P/'Candidate'))).resolve()
assert SRC.is_relative_to(P) and SRC!=P
content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve(); project=content.parent
assert P==project/'Saved'/'BS_Hands_Audit'
D='/Game/Ravenwood/ReferenceArt/HandsBS'; T='/Game/Ravenwood/Enemies/SharedTextures/'
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;A=u.AssetToolsHelpers.get_asset_tools();S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem);MP=u.MaterialProperty
def sha(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()
def pkg(a):return a.get_path_name().partition('.')[0] if a else None
def file(p): assert p.startswith('/Game/');return content/(p[6:]+'.uasset')
PIN={
T+'T_RavenHumanV1_Canvas_NormalDX':'f18783fbec7ff8b7cc0c3ee9d8895ff0fef161d246dffff5165acda109582ed6',
T+'T_RavenHumanV1_Canvas_Surface':'8562d27c0d892309f980764162e475835d64ed0c6374c7a8ff85d4383ae012e8',
T+'T_RavenHumanV1_Skin_NormalDX':'a3f0aa0e132ef4ef3ee383701af850339d556a093b148b1be222a65499ae2a74',
T+'T_RavenHumanV1_Skin_Surface':'a4d574b0ae33c223aeb1ab6408e1cd74d8e43715cc2bf520e9d868044c80b6b8',
'/Game/Ravenwood/Props/SM_R18_Flashlight':'be538043b19eb624dec8a65737416c4ec5df43b3887d777ff5f0510160301b34'}
SLOTS={'LM_BS_HandSkin':'M_BS_HandSkin','LM_BS_HandNail':'M_BS_HandNail','LM_BS_HandCloth':'M_BS_HandCloth'}
MATS={D+'/'+n for n in SLOTS.values()}
POSES={'Flashlight','Pistol','Long','Heavy'}; all_meshes={D+'/SM_BS_Hands_'+p for p in POSES}
receiptpath=P/'UE_BS_Hands_Receipt.json'
prior={}
assert os.environ.get('RAVENWOOD_BS_HANDS_APPEND')=='1', 'HeavyV6 append only'
if os.environ.get('RAVENWOOD_BS_HANDS_APPEND')=='1':
    assert receiptpath.is_file()
    prior=json.loads(receiptpath.read_text(encoding='utf-8'));assert prior['version']=='RAVENWOOD_BS_HANDS_V1'
    assert prior['protected_hashes']==PIN and MATS.issubset(prior['new_hashes'])
    assert set(prior['new_hashes'])==MATS|{D+'/SM_BS_Hands_'+p for p in prior['poses']}
    prior_poses=set(prior['poses'])
    assert prior_poses=={'Flashlight','Pistol','Long'},prior_poses
    pilot_hashes={
        D+'/M_BS_HandCloth':'0242c9f079a3d3207d2c2f38f391a2f9bc536c744b2a826f83b7a926099f145f',
        D+'/M_BS_HandNail':'19fe66ca752a22a79e57d1930ce34c6408e3e5c91b452a8d4f65c3841dc1d20d',
        D+'/M_BS_HandSkin':'36e18a304ee9eb6678edf61b822b50b1518a9c38a4e0bd5e387e18281f25d28f',
        D+'/SM_BS_Hands_Flashlight':'5efadda9b926d293d1873f40d4bec44c1c9bc9bbc7b23172495879f2502d8d4f',
        D+'/SM_BS_Hands_Pistol':'dd2aef4a4c3b7f04d3219a212cc0230ee4c51541d40974c4c76a0995e8492009',
        D+'/SM_BS_Hands_Long':'91b23e65878a3605fac1a9699e124f99dd423c699706fd310e87f4446898f846'}
    assert all(prior['new_hashes'].get(k)==v for k,v in pilot_hashes.items()),'actual imported pilot changed'
    manifest_by_pose=prior.get('source_manifest_by_pose',{'Flashlight':prior['source_manifest_sha256']})
    manifest_files=prior.get('source_manifest_files',{'Flashlight':'CandidateFlashlight/BS_Hands_Manifest.json'})
    assert set(manifest_by_pose)==set(manifest_files)==prior_poses
    assert manifest_by_pose['Pistol']=='cec27a4e95cd58749b34a72c741ab5b014c7b0fed6bfbdbf2ff0f1720a39edc6'
    assert manifest_by_pose['Long']=='31f79bf9aa9c85c132801e4fd575a5257c2705274f521c10b1299dd476944919'
    assert manifest_by_pose['Flashlight']==sha(P/'CandidateFlashlight'/'BS_Hands_Manifest.json')=='24af814eefa899870662c8fc0714be7cca4219e9a1b4d2254ace47ab76187d78'
    for k in prior_poses:
        mf=(P/manifest_files[k]).resolve();assert mf.is_relative_to(P) and sha(mf)==manifest_by_pose[k]
        source=json.loads(mf.read_text(encoding='utf-8'));assert any(a['pose']==k for a in source['assets'])
        if k!='Flashlight':assert source['builder_sha256']=='da00c4a66dc8abb016925910f44e8f6cac75b1086eae3b5065156f9ec8a0e0ca'
    flashsrc=json.loads((P/'CandidateFlashlight'/'BS_Hands_Manifest.json').read_text(encoding='utf-8'))
    assert flashsrc['builder_sha256']=='6d5a2add31e19aef623907fdfee9bb4249d78faa94fc6ff502f2cec6302dd62b'
elif receiptpath.exists():raise RuntimeError('Existing receipt: no overwrites')
guardpins=PIN|prior.get('new_hashes',{})
def guard_old():assert all(file(p).is_file() and sha(file(p))==h for p,h in guardpins.items()),'Protected originals changed'
def dirty():return {str(p.get_name()) for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
def dirty_maps():return {str(p.get_name()) for p in u.EditorLoadingAndSavingUtils.get_dirty_map_packages()}
def guard_dirty(expected,phase):
    c,m=dirty(),dirty_maps();assert c==expected and not m,(phase,c,m,expected);u.log(f'RAVENWOOD_BS_HANDS_DIRTY phase={phase} content={sorted(c)} maps={sorted(m)}')
def guard_missing(ps):assert all(not L.does_asset_exist(p) and not file(p).exists() for p in ps),ps
guard_old();guard_dirty(set(),'preflight')
meta=json.loads((SRC/'BS_Hands_Manifest.json').read_text(encoding='utf-8'))
assert meta['version']=='RAVENWOOD_BS_HANDS_V1' and meta['builder_sha256']==sha(P/'Build_BS_Hands_HeavyV6.py')=='1863ad1ff04387ed46deeea6920325f9a19ec15a3386e6c319d6bf21ffbc139b'
assert meta['blend_sha256']==sha(SRC/'Ravenwood_BS_Hands.blend')
records={d['pose']:d for d in meta['assets']};poses=set(records)
assert poses and poses<=POSES and all(d['name']=='SM_BS_Hands_'+p for p,d in records.items())
assert prior and poses=={'Heavy'} and not (poses&prior_poses),poses
targets={D+'/'+d['name'] for d in records.values()}|(set() if prior else MATS)
guard_missing(targets)
for p,d in records.items():
    assert sha(SRC/(d['name']+'.fbx'))==d['fbx_sha256']
    assert 4000<=d['triangles']<15000 and sum(d['section_triangles'].values())==d['triangles'] and set(d['section_triangles'])==set(SLOTS)
    assert len(d['hand_checks'])==(1 if p=='Flashlight' else 2) and all(c['skin_connected_components']==1 and len(c['nails'])==5 for c in d['hand_checks'])
    for hand in d['hand_checks']:
        q=hand['skin_cleanup'];assert q['main_surface_unchanged'] and q['retained_vertices']==hand['skin_vertices']==q['before_components'][0]
        assert q['retained_faces']*3==q['closed_edges']*2 and len(q['removed'])<=2 and q['before_components'][1:]==[3]*len(q['removed'])
        for r in q['removed']:
            assert r['vertices']==3 and 0<=r['faces']<=2 and 2<=r['unique_edges']<=3 and r['edges']<=6
            assert r['max_face_area_cm2']<.08 and r['total_area_cm2']<.16 and r['diameter_cm']<.40 and r['zero_volume_cm3']<1e-8
            assert len(r['coordinates_cm'])==3 and r['kind'] in {'loose_wire','open_or_degenerate_triangle','coplanar_duplicate_triangles'}
        for nail in hand['nails']:
            assert nail['exposed']>=14 and nail['embedded']>=10 and nail['range_cm'][1]<.22
            q=nail.get('actual_dorsal_seating')
            if q:
                assert nail['exposed']>=42 and nail['embedded']>=42 and q['radial_pairs']==49 and q['min_normal_alignment']>=.42 and abs(q['anatomical_angle_deg'])<=60 and q['max_neighbor_shift_cm']<.17
                assert max(abs(v) for v in q['shift_cm'])<.34
    assert d['two_hand_skin_intersection_pairs']<120
assert S is not None
tex={}
for kind in ('Skin','Canvas'):
    for key in ('NormalDX','Surface'):
        path=T+'T_RavenHumanV1_'+kind+'_'+key;t=L.load_asset(path)
        assert isinstance(t,u.Texture2D) and pkg(t)==path and not t.get_editor_property('srgb')
        assert t.get_editor_property('compression_settings')==(u.TextureCompressionSettings.TC_NORMALMAP if key=='NormalDX' else u.TextureCompressionSettings.TC_MASKS)
        tex[kind,key]=t
u.log('RAVENWOOD_BS_HANDS_PREFLIGHT poses='+str(sorted(poses))+' exactProtected='+str(len(guardpins))+' newTargets='+str(len(targets)))
if os.environ.get('RAVENWOOD_BS_HANDS_APPLY')!='1':
    u.log('RAVENWOOD_BS_HANDS_READ_ONLY_READY');raise SystemExit(0)

def node(mat,cls,x,y):n=E.create_material_expression(mat,cls,x,y);assert n;return n
def scalar(mat,v,x,y):n=node(mat,u.MaterialExpressionConstant,x,y);n.set_editor_property('r',v);return n
def vector(mat,v,x,y):n=node(mat,u.MaterialExpressionConstant3Vector,x,y);n.set_editor_property('constant',u.LinearColor(*v,1.));return n
def wire(a,o,b,i):assert E.connect_material_expressions(a,o,b,i),(a,o,b,i)
def prop(n,mat,p,o=''):assert E.connect_material_property(n,o,p),p
def custom(mat,description,code,inputs,x,y,output=u.CustomMaterialOutputType.CMOT_FLOAT3):
    n=node(mat,u.MaterialExpressionCustom,x,y);n.set_editor_property('description',description);n.set_editor_property('code',code);n.set_editor_property('output_type',output)
    pins=[]
    for name in inputs:
        pin=u.CustomInput();pin.set_editor_property('input_name',name);pins.append(pin)
    n.set_editor_property('inputs',pins)
    return n
def make_material(name,base,rough,spec,kind=None,scale=1.0,normal_strength=.5):
    m=A.create_asset(name,D,u.Material,u.MaterialFactoryNew());assert isinstance(m,u.Material) and m.get_path_name()==D+'/'+name+'.'+name
    m.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE);m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT);m.set_editor_property('two_sided',False);m.set_editor_property('tangent_space_normal',True)
    basec=vector(m,base,-920,-300)
    if kind:
        uv=node(m,u.MaterialExpressionTextureCoordinate,-1050,250);uv.set_editor_property('u_tiling',scale);uv.set_editor_property('v_tiling',scale)
        sur=node(m,u.MaterialExpressionTextureSample,-795,0);sur.set_editor_property('texture',tex[kind,'Surface']);sur.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_MASKS)
        nor=node(m,u.MaterialExpressionTextureSample,-795,350);nor.set_editor_property('texture',tex[kind,'NormalDX']);nor.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        wire(uv,'',sur,'Coordinates');wire(uv,'',nor,'Coordinates')
        mod=custom(m,'BS subtle pigment','return Pigment * (0.82 + 0.30 * saturate(Tone));',('Pigment','Tone'),-350,-220)
        wire(basec,'RGB',mod,'Pigment');wire(sur,'R',mod,'Tone');prop(mod,m,MP.MP_BASE_COLOR)
        r=custom(m,'BS matte range','return lerp('+str(rough[0])+','+str(rough[1])+',saturate(RoughTex));',('RoughTex',),-350,100,u.CustomMaterialOutputType.CMOT_FLOAT1)
        wire(sur,'G',r,'RoughTex');prop(r,m,MP.MP_ROUGHNESS)
        n=custom(m,'BS moderated detail normal','return normalize(float3(DetailNormal.xy * '+str(normal_strength)+', DetailNormal.z));',('DetailNormal',),-350,380)
        wire(nor,'RGB',n,'DetailNormal');prop(n,m,MP.MP_NORMAL)
    else:
        prop(basec,m,MP.MP_BASE_COLOR);prop(scalar(m,rough,-350,80),m,MP.MP_ROUGHNESS)
    prop(scalar(m,spec,-350,180),m,MP.MP_SPECULAR);prop(scalar(m,0.,-350,270),m,MP.MP_METALLIC)
    for p in (MP.MP_EMISSIVE_COLOR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_PIXEL_DEPTH_OFFSET,MP.MP_OPACITY_MASK):assert E.get_material_property_input_node(m,p) is None
    E.recompile_material(m)
    expected={pkg(tex[kind,k]) for k in ('Surface','NormalDX')} if kind else set()
    assert {pkg(x) for x in E.get_material_used_textures(m)}==expected
    return m
dirty_expected=set(); made=[]
if prior:
    materials={slot:L.load_asset(D+'/'+name) for slot,name in SLOTS.items()}
    for slot,m in materials.items():assert isinstance(m,u.Material) and pkg(m)==D+'/'+SLOTS[slot]
else:
    materials={}
    for slot,base,rough,spec,kind,scale,ns in (
        ('LM_BS_HandSkin',(.30,.155,.112),(.66,.83),.17,'Skin',2.4,.36),
        ('LM_BS_HandNail',(.34,.181,.151),.59,.18,None,1.,.0),
        ('LM_BS_HandCloth',(.035,.050,.042),(.86,.95),.12,'Canvas',3.3,.55)):
        m=make_material(SLOTS[slot],base,rough,spec,kind,scale,ns);materials[slot]=m;made.append(m);dirty_expected.add(pkg(m));guard_dirty(dirty_expected,'material_'+slot)

u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0');assert u.SystemLibrary.get_console_variable_int_value('Interchange.FeatureFlags.Import.FBX')==0
actual={}
for p,d in records.items():
    n=d['name'];package=D+'/'+n;guard_missing({package});guard_dirty(dirty_expected,'before_'+n)
    opts=u.FbxImportUI()
    for k,x in dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH,import_mesh=True,import_materials=False,import_textures=False,import_as_skeletal=False).items():opts.set_editor_property(k,x)
    md=opts.get_editor_property('static_mesh_import_data')
    for k,x in dict(combine_meshes=True,auto_generate_collision=False,convert_scene=True,convert_scene_unit=True,normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS).items():md.set_editor_property(k,x)
    task=u.AssetImportTask()
    for k,x in dict(automated=True,save=False,replace_existing=False,filename=str(SRC/(n+'.fbx')),destination_path=D,destination_name=n,factory=u.FbxFactory(),options=opts).items():task.set_editor_property(k,x)
    A.import_asset_tasks([task]);dirty_expected.add(package);guard_dirty(dirty_expected,'imported_'+n)
    assert {str(x).split('.')[0] for x in task.get_editor_property('imported_object_paths')}=={package}
    mesh=L.load_asset(package);assert isinstance(mesh,u.StaticMesh) and mesh.get_path_name()==package+'.'+n
    mesh.set_editor_property('allow_cpu_access',True);assert mesh.get_editor_property('allow_cpu_access')
    ns=mesh.get_editor_property('nanite_settings')
    if ns.get_editor_property('enabled'):
        ns.set_editor_property('enabled',False);mesh.set_editor_property('nanite_settings',ns)
    assert not mesh.get_editor_property('nanite_settings').get_editor_property('enabled')
    assert mesh.get_num_triangles(0)==d['triangles'] and mesh.get_num_sections(0)==3
    assert S.get_lod_count(mesh)==1 and S.get_num_uv_channels(mesh,0)>0 and S.get_simple_collision_count(mesh)==0
    body=mesh.get_editor_property('body_setup');assert body and body.get_editor_property('collision_trace_flag')!=u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
    names=[str(s.get_editor_property('imported_material_slot_name')) for s in mesh.get_editor_property('static_materials')]
    assert len(names)==3 and set(names)==set(SLOTS),(n,names)
    for i,k in enumerate(names):mesh.set_material(i,materials[k]);assert mesh.get_material(i)==materials[k]
    pts=[];counts={}
    for i in range(3):
        S.enable_section_collision(mesh,False,0,i);assert not S.is_section_collision_enabled(mesh,0,i)
        v,ind,norm,uv,tan=u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,0,i)
        semantic=names[S.get_lod_material_slot(mesh,0,i)]
        assert v and ind and len(ind)==d['section_triangles'][semantic]*3 and len(v)==len(norm)==len(uv)==len(tan)
        vals=[(x.x,x.y,x.z) for x in v];pts+=vals;counts[semantic]=len(ind)//3
        assert min(math.sqrt(q.x*q.x+q.y*q.y+q.z*q.z) for q in norm)>.90
        # Absolute signed coordinates, not sorted extents or guessed mirror.
        for q in d['semantic_samples_cm'][semantic]:
            assert min(sum((a-b)**2 for a,b in zip(q,t)) for t in vals)<.06**2,(n,semantic,q,'signed render sample mismatch')
    bounds=[[min(q[j] for q in pts),max(q[j] for q in pts)] for j in range(3)]
    assert max(abs(a-b) for xa,xb in zip(bounds,d['expected_ue_bounds_cm']) for a,b in zip(xa,xb))<.08,(n,bounds,d['expected_ue_bounds_cm'])
    actual[p]=dict(path=package,triangles=mesh.get_num_triangles(0),sections=counts,actual_bounds_cm=bounds,CPUAccess=1,collision=0,signed_render_samples_verified=True)
    made.append(mesh);u.log(f'RAVENWOOD_BS_HANDS_IMPORTED pose={p} triangles={mesh.get_num_triangles(0)} sections=3 CPUAccess=1 noCollision=1 signedSamples=1')
guard_old();assert all(not file(p).exists() for p in targets);guard_dirty(targets,'presave')
assert {pkg(a) for a in made}==targets
for a in made:assert L.save_loaded_asset(a,False),pkg(a)
guard_dirty(set(),'postsave');guard_old();assert all(file(p).is_file() for p in targets)
newhash=prior.get('new_hashes',{})|{p:sha(file(p)) for p in sorted(targets)}
current_manifest=sha(SRC/'BS_Hands_Manifest.json');current_relative=(SRC/'BS_Hands_Manifest.json').relative_to(P).as_posix()
receipt=dict(version=meta['version'],source_manifest_sha256=current_manifest,
    source_manifest_by_pose=manifest_by_pose|{p:current_manifest for p in poses},
    source_manifest_files=manifest_files|{p:current_relative for p in poses},
    protected_hashes=PIN,new_hashes=newhash,poses=sorted(poses|prior_poses),assets=prior.get('assets',{})|actual)
receiptpath.write_text(json.dumps(receipt,indent=2),encoding='utf-8');u.log('RAVENWOOD_BS_HANDS_IMPORT_COMPLETE exactNewOnly=1 protectedUnchanged=1 meshes='+str(len(actual)))
