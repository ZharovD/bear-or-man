"""Original AL material duplicate and weathered bark pigment only; default read-only."""
import unreal as u
from pathlib import Path
import hashlib,json,os
P=Path(__file__).resolve().parent;A=P.parent;C=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve();project=C.parent
assert P==project/'Saved/CD_DeadfallSurface_Audit/Candidate'
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem);MP=u.MaterialProperty
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def pkg(a):return a.get_path_name().partition('.')[0]if a else None
def file(a):return C/(a[6:]+'.uasset')
def guard_dirty(expected):
 d={str(x.get_name())for x in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()};assert d==expected and not u.EditorLoadingAndSavingUtils.get_dirty_map_packages(),(d,expected)
mfile=P/'CD_CandidateManifest.json';m=json.loads(mfile.read_text())
assert sha(Path(__file__))==m['importer_sha256'] and sha(A/'UE_CD_AssetReceipt.json')==m['asset_receipt_sha256'] and sha(A/'CD_ReplayManifest.json')==m['replay_manifest_sha256'] and sha(A/'CD_Replay_On.png')==m['replay_on_sha256'] and sha(project/'Saved/Logs/Ravenwood_CD_Replay_271828_20261226.log')==m['replay_log_sha256']
r=json.loads((A/'UE_CD_AssetReceipt.json').read_text());OLD=m['old_material'];T=m['new_material'];protected=m['protected_assets_sha256']
def guard():
 for a,h in protected.items():assert sha(file(a))==h,a
 assert sha(project/'Source/Bear_or_man/ForestGenerator.cpp')==m['old_diagnostic_cpp_sha256'] and sha(P/'ForestGenerator.cpp')==m['candidate_cpp_sha256']
def inputs(mat,node):return list(E.get_inputs_for_material_expression(mat,node))
def one(nodes,cls,predicate=lambda v:True):
 a=[v for v in nodes if isinstance(v,cls)and predicate(v)];assert len(a)==1,a;return a[0]
def color(n,c):
 v=n.get_editor_property('constant');return max(abs(getattr(v,k)-x)for k,x in zip(('r','g','b'),c))<.001
def audit(mat):
 props={p:E.get_material_property_input_node(mat,p)for p in (MP.MP_BASE_COLOR,MP.MP_NORMAL,MP.MP_ROUGHNESS,MP.MP_SPECULAR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_EMISSIVE_COLOR,MP.MP_PIXEL_DEPTH_OFFSET)}
 base=props[MP.MP_BASE_COLOR];assert isinstance(base,u.MaterialExpressionMultiply) and base.get_editor_property('desc')=='RW_SurfaceResponse_01'
 tint=one(inputs(mat,base),u.MaterialExpressionLinearInterpolate);parts=inputs(mat,tint)
 one(parts,u.MaterialExpressionConstant3Vector,lambda n:color(n,(.55,.65,.59)));one(parts,u.MaterialExpressionConstant3Vector,lambda n:color(n,(.95,.83,.72)))
 macro=one(parts,u.MaterialExpressionCustom,lambda n:n.get_editor_property('description')=='Broad broken substrate variation')
 assert str(macro.get_editor_property('code'))==m['al_macro_code']
 one(inputs(mat,macro),u.MaterialExpressionConstant,lambda n:abs(n.get_editor_property('r')-365.)<.01)
 assert {pkg(x)for x in E.get_material_used_textures(mat)}==set(r['materials'][OLD]['texture_paths'])
 for prop,node in props.items():
  expected=r['materials'][OLD]['properties'].get(str(prop))
  assert (str(node.get_class().get_name())if node else None)==expected
 assert mat.get_editor_property('tangent_space_normal') and mat.get_editor_property('used_with_instanced_static_meshes')
 return props,base
guard();guard_dirty(set());assert not file(T).exists() and not L.does_asset_exist(T)
old=L.load_asset(OLD);assert isinstance(old,u.Material) and pkg(old)==OLD
audit(old)
mesh=L.load_asset(m['target_mesh']);assert isinstance(mesh,u.StaticMesh) and pkg(mesh)==m['target_mesh'] and mesh.get_num_lods()==1 and mesh.get_num_triangles(0)==4047 and mesh.get_num_sections(0)==4
assert str(mesh.get_editor_property('body_setup').get_editor_property('collision_trace_flag'))=='<CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE: 3>'
assert all(pkg(mesh.get_material(x['index']))==x['material'] for x in m['target_slots']) and len(mesh.get_editor_property('static_materials'))==4
assert [S.get_lod_material_slot(mesh,0,i)for i in range(4)]==[0,1,2,3]
guard_dirty(set());guard()
pre=P/'UE_CD_CandidatePreflight.json';pr=dict(version=m['version'],manifest_sha256=sha(mfile),target_mesh=m['target_mesh'],target_slot=0,target_triangles=4047,protected_assets=protected,old_AL_graph_verified=True,dirty=0,saved=0)
if os.environ.get('RAVENWOOD_CD_DARK_DEADFALL_APPLY','0')!='1':
 pre.write_text(json.dumps(pr,indent=2),encoding='utf-8');u.log('RAVENWOOD_CD_MATERIAL_PREFLIGHT_PASS scope=1 slot=0 triangles=4047 oldAL=1 dirty=0 saved=0')
else:
 assert pre.is_file()and json.loads(pre.read_text())==pr
 mat=L.duplicate_asset(OLD,T);assert isinstance(mat,u.Material)and pkg(mat)==T;guard_dirty({T})
 props,base=audit(mat)
 custom=E.create_material_expression(mat,u.MaterialExpressionCustom,-30,1050);assert custom
 custom.set_editor_property('description','CD muted weathered lower fallen bark pigment')
 custom.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
 pin=u.CustomInput();pin.set_editor_property('input_name','Base');custom.set_editor_property('inputs',[pin])
 code='float l=dot(Base,float3(.2126,.7152,.0722)); return lerp(float3(l,l,l),Base,.72)*float3(.65,.63,.61);'
 custom.set_editor_property('code',code)
 assert E.connect_material_expressions(base,E.get_material_property_input_node_output_name(mat,MP.MP_BASE_COLOR),custom,'Base')
 assert E.connect_material_property(custom,'',MP.MP_BASE_COLOR);E.recompile_material(mat)
 assert E.get_material_property_input_node(mat,MP.MP_BASE_COLOR)==custom and inputs(mat,custom)==[base]
 for prop,value in props.items():
  if prop!=MP.MP_BASE_COLOR:assert E.get_material_property_input_node(mat,prop)==value,prop
 assert {pkg(x)for x in E.get_material_used_textures(mat)}==set(r['materials'][OLD]['texture_paths']) and str(custom.get_editor_property('code'))==code
 guard_dirty({T});guard();assert L.save_loaded_asset(mat,False)
 guard_dirty(set());guard();assert file(T).is_file()
 (P/'UE_CD_CandidateReceipt.json').write_text(json.dumps(dict(**pr,new_material=T,new_material_sha256=sha(file(T)),pbr_scans_unchanged=True,AL_macro_preserved=True,pigment_only=True,saturation=.72,tint=[.65,.63,.61],saved_only_one=True),indent=2),encoding='utf-8')
 u.log('RAVENWOOD_CD_MATERIAL_APPLIED scope=1 slot=0 material=1 scannedPBRUnchanged=1 oldALUnchanged=1 savedOnly=1')
