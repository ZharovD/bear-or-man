"""Original DampRoots duplicate for one existing near litter PMC; vertex color only. Default read-only."""
import unreal as u
from pathlib import Path
import hashlib,json,os
P=Path(__file__).resolve().parent;A=P.parent;C=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve();project=C.parent
assert P==project/'Saved/BR_ForestPolish_Audit/ColorV2'
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;MP=u.MaterialProperty
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def pkg(a):return a.get_path_name().partition('.')[0]if a else None
def file(a):return C/(a[6:]+'.uasset')
def guard_dirty(expected):
 d={str(x.get_name())for x in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()};assert d==expected and not u.EditorLoadingAndSavingUtils.get_dirty_map_packages(),(d,expected)
mfile=P/'ColorMaterialManifest.json';m=json.loads(mfile.read_text())
assert sha(Path(__file__))==m['importer_sha256'] and sha(P/'SourceManifest.json')==m['source_manifest_sha256'] and sha(A/'ColorAudit/UE_BR_DampRoots_ColorReceipt.json')==m['actual_audit_receipt_sha256']
r=json.loads((A/'ColorAudit/UE_BR_DampRoots_ColorReceipt.json').read_text());OLD=r['material'];T=m['new_material'];protected=m['protected_assets_sha256']
assert not r['reachable_vertex_color']and not r['reachable_function_calls']and len(r['nodes'])==21 and len(r['textures_sha256'])==3 and len(r['shared_refs'])==4
def guard():
 for a,h in protected.items():assert sha(file(a))==h,a
 assert sha(project/'Source/Bear_or_man/ForestGenerator.cpp')==m['v1_source_sha256'] and sha(project/'Source/Bear_or_man/BearOrManCharacter.cpp')==m['v1_character_sha256'] and sha(P/'ForestGenerator.cpp')==m['v2_candidate_sha256']
def inputs(mat,node):return list(E.get_inputs_for_material_expression(mat,node))
def audit(mat):
 props={name:E.get_material_property_input_node(mat,getattr(MP,name))for name in r['props']}
 actual={};seen=set()
 def visit(n):
  if not n:return None
  name=n.get_path_name();seen.add(name)
  info=dict(class_name=str(n.get_class().get_name()),desc=str(n.get_editor_property('desc')))
  assert not isinstance(n,u.MaterialExpressionVertexColor) and not isinstance(n,u.MaterialExpressionMaterialFunctionCall)
  if isinstance(n,u.MaterialExpressionConstant):info['value']=float(n.get_editor_property('r'))
  if isinstance(n,u.MaterialExpressionConstant3Vector):
   v=n.get_editor_property('constant');info['color']=[float(v.r),float(v.g),float(v.b)]
  if isinstance(n,u.MaterialExpressionTextureSample):info['texture']=pkg(n.get_editor_property('texture'))
  if isinstance(n,u.MaterialExpressionCustom):info['code']=str(n.get_editor_property('code'));info['description']=str(n.get_editor_property('description'))
  info['inputs']=[visit(x)for x in inputs(mat,n)];return info
 def expected(name):
  if name is None:return None
  info=r['nodes'][name].copy();info['inputs']=[expected(x)for x in info['inputs']];return info
 for k,n in props.items():assert visit(n)==expected(r['props'][k]),k
 assert len(seen)==21
 assert {pkg(x)for x in E.get_material_used_textures(mat)}==set(r['textures_sha256'])
 for name in ('tangent_space_normal','used_with_instanced_static_meshes','two_sided'):assert bool(mat.get_editor_property(name))==r[name],name
 return props
guard();guard_dirty(set());assert not file(T).exists() and not L.does_asset_exist(T)
old=L.load_asset(OLD);assert isinstance(old,u.Material) and pkg(old)==OLD
audit(old)
assert sorted(str(x)for x in L.find_package_referencers_for_asset(OLD,False))==r['shared_refs']
assert hasattr(u,'MaterialExpressionVertexColor')
guard_dirty(set());guard()
pre=P/'UE_BR_ColorPreflight.json';pr=dict(version=m['version'],manifest_sha256=sha(mfile),old_graph_nodes=21,old_vertex_color=0,old_texture_count=3,protected_assets=protected,dirty=0,saved=0)
if os.environ.get('RAVENWOOD_BR_COLOR_V2_APPLY','0')!='1':
 pre.write_text(json.dumps(pr,indent=2),encoding='utf-8');u.log('RAVENWOOD_BR_COLOR_PREFLIGHT_PASS oldGraph=21 oldVertexColor=0 textures=3 dirty=0 saved=0')
else:
 assert pre.is_file()and json.loads(pre.read_text())==pr
 mat=L.duplicate_asset(OLD,T);assert isinstance(mat,u.Material)and pkg(mat)==T;guard_dirty({T})
 props=audit(mat);base=props['MP_BASE_COLOR']
 vertex=E.create_material_expression(mat,u.MaterialExpressionVertexColor,1050,600)
 multiply=E.create_material_expression(mat,u.MaterialExpressionMultiply,1350,600)
 assert vertex and multiply
 multiply.set_editor_property('desc','BR isolated near-litter vertex color; white original exact neutral')
 assert E.connect_material_expressions(base,E.get_material_property_input_node_output_name(mat,MP.MP_BASE_COLOR),multiply,'A')
 assert E.connect_material_expressions(vertex,'RGB',multiply,'B')
 assert E.connect_material_property(multiply,'',MP.MP_BASE_COLOR);E.recompile_material(mat)
 assert E.get_material_property_input_node(mat,MP.MP_BASE_COLOR)==multiply and inputs(mat,multiply)==[base,vertex]
 for prop,value in props.items():
  if prop!='MP_BASE_COLOR':assert E.get_material_property_input_node(mat,getattr(MP,prop))==value,prop
 assert {pkg(x)for x in E.get_material_used_textures(mat)}==set(r['textures_sha256'])
 guard_dirty({T});guard();assert L.save_loaded_asset(mat,False)
 guard_dirty(set());guard();assert file(T).is_file()
 (P/'UE_BR_ColorMaterialReceipt.json').write_text(json.dumps(dict(**pr,new_material=T,new_material_sha256=sha(file(T)),pbr_scans_unchanged=True,old_graph_unchanged=True,white_rgb_neutral=True,saved_only_one=True),indent=2),encoding='utf-8')
 u.log('RAVENWOOD_BR_COLOR_MATERIAL_APPLIED material=1 vertexRGB=1 whiteNeutral=1 scannedPBRUnchanged=1 oldDampRootsUnchanged=1 savedOnly=1')
