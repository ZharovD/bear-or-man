"""Read-only actual DampRoots material graph and dependencies; no packages modified."""
import unreal as u
from pathlib import Path
import hashlib,json
P=Path(__file__).resolve().parent;C=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve();project=C.parent
assert P==project/'Saved/BR_ForestPolish_Audit/ColorAudit'
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;MP=u.MaterialProperty
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def pkg(a):return a.get_path_name().partition('.')[0]if a else None
def file(a):return C/(a[6:]+'.uasset')
def clean():assert not u.EditorLoadingAndSavingUtils.get_dirty_content_packages() and not u.EditorLoadingAndSavingUtils.get_dirty_map_packages()
OLD='/Game/Ravenwood/ForestFloor/Materials/M_Raven_DampRoots';oldsha='4f712c7c4b4decc887d35ff136e2071241182a8bcf4a0f56c29f782cc5da8c45'
assert sha(file(OLD))==oldsha
source=project/'Source/Bear_or_man/ForestGenerator.cpp';assert sha(source)=='4d2c4df8593571fb02b56a42ce5d2bd8c87a881c220ef107b33d7a84b71bb4cd'
clean();m=L.load_asset(OLD);assert isinstance(m,u.Material) and pkg(m)==OLD
seen={};vertex_color=[]
def visit(n):
 if not n:return None
 ident=n.get_path_name()
 if ident in seen:return ident
 k=n.get_class().get_name();info=dict(class_name=k,desc=str(n.get_editor_property('desc')));seen[ident]=info
 if isinstance(n,u.MaterialExpressionVertexColor):vertex_color.append(ident)
 if isinstance(n,u.MaterialExpressionConstant):info['value']=float(n.get_editor_property('r'))
 if isinstance(n,u.MaterialExpressionConstant3Vector):
  v=n.get_editor_property('constant');info['color']=[float(v.r),float(v.g),float(v.b)]
 if isinstance(n,u.MaterialExpressionTextureSample):info['texture']=pkg(n.get_editor_property('texture'))
 if isinstance(n,u.MaterialExpressionCustom):info['code']=str(n.get_editor_property('code'));info['description']=str(n.get_editor_property('description'))
 if isinstance(n,u.MaterialExpressionMaterialFunctionCall):info['function']=pkg(n.get_editor_property('material_function'))
 info['inputs']=[visit(x)for x in E.get_inputs_for_material_expression(m,n)];return ident
props={}
for name in ('MP_BASE_COLOR','MP_NORMAL','MP_ROUGHNESS','MP_SPECULAR','MP_METALLIC','MP_WORLD_POSITION_OFFSET','MP_EMISSIVE_COLOR','MP_PIXEL_DEPTH_OFFSET','MP_OPACITY_MASK'):
 prop=getattr(MP,name);node=E.get_material_property_input_node(m,prop);props[name]=visit(node)
textures={pkg(x):sha(file(pkg(x)))for x in E.get_material_used_textures(m)if pkg(x).startswith('/Game/')}
refs=sorted(str(x)for x in L.find_package_referencers_for_asset(OLD,False));refs_hash={a:sha(file(a))for a in refs if a.startswith('/Game/')and file(a).is_file()}
clean();assert sha(file(OLD))==oldsha and all(sha(file(a))==h for a,h in {**textures,**refs_hash}.items())
r=dict(version='BR_DAMPROOTS_COLOR_READONLY_V1',material=OLD,material_sha256=oldsha,source_sha256=sha(source),props=props,nodes=seen,reachable_vertex_color=vertex_color,reachable_function_calls=[x for x,v in seen.items()if 'function' in v],textures_sha256=textures,shared_refs=refs,shared_ref_hashes=refs_hash,tangent_space_normal=bool(m.get_editor_property('tangent_space_normal')),used_with_instanced_static_meshes=bool(m.get_editor_property('used_with_instanced_static_meshes')),two_sided=bool(m.get_editor_property('two_sided')),no_packages_dirty_or_saved=True)
(P/'UE_BR_DampRoots_ColorReceipt.json').write_text(json.dumps(r,indent=2),encoding='utf-8')
u.log(f'RAVENWOOD_BR_COLOR_AUDIT_PASS nodes={len(seen)} reachableVertexColor={len(vertex_color)} functions={len(r["reachable_function_calls"])} textures={len(textures)} sharedRefs={len(refs)} dirty=0 saved=0')
