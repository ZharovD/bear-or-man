# Duplicate AL material; add one local-space lower-trunk pigment factor. Default read-only.
import unreal as u
from pathlib import Path
import hashlib,json,os
P=Path(__file__).resolve().parent;A=P.parent;C=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve();project=C.parent
assert P==project/'Saved/CB_DampTrunk_Audit/CandidateV2'
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;MP=u.MaterialProperty
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def pkg(a):return a.get_path_name().partition('.')[0]if a else None
def file(a):return C/(a[6:]+'.uasset')
def guard_dirty(expected):
 d={str(x.get_name())for x in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()};assert d==expected and not u.EditorLoadingAndSavingUtils.get_dirty_map_packages(),(d,expected)
mfile=P/'CB_CandidateManifest.json';m=json.loads(mfile.read_text())
assert sha(Path(__file__))==m['importer_sha256'] and sha(A/'UE_CB_ReadOnlyReceipt.json')==m['receipt_sha256'] and sha(A/'CB_ReadOnlyManifest.json')==m['original_manifest_sha256']
discovery=A/'Discovery/UE_CB_PositionDiscovery.json';assert sha(discovery)==m['position_discovery_sha256'];dr=json.loads(discovery.read_text());assert dr['explicit_instance_local_position_ready'] and dr['no_packages_dirty_or_saved']
r=json.loads((A/'UE_CB_ReadOnlyReceipt.json').read_text());assert not r['scope_ready'] and [x['path']for x in r['trees']if x['target']and x['geometry_ready']]==m['targets']and len(m['targets'])==2
T=m['target_material'];OLD='/Game/Ravenwood/Materials/M_Bark_Spruce';protected=m['protected_asset_sha256']
def guard():
 for a,h in protected.items():assert sha(file(a))==h,a
 for n,h in m['original_sources_sha256'].items():assert sha(project/'Source/Bear_or_man'/n)==h,n
 for n,h in m['candidate_sources_sha256'].items():assert sha(P/n)==h,n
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
 assert str(macro.get_editor_property('code'))==r['graph']['macro_code']
 one(inputs(mat,macro),u.MaterialExpressionConstant,lambda n:abs(n.get_editor_property('r')-365.)<.01)
 assert {pkg(x)for x in E.get_material_used_textures(mat)}==set(r['graph']['textures_sha256'])
 for prop,node in props.items():assert (str(node.get_class().get_name())if node else None)==r['graph']['properties'][str(prop)]
 assert mat.get_editor_property('tangent_space_normal') and mat.get_editor_property('used_with_instanced_static_meshes')
 return props,base,macro
guard();guard_dirty(set());assert not file(T).exists() and not L.does_asset_exist(T)
old=L.load_asset(OLD);assert isinstance(old,u.Material) and pkg(old)==OLD
audit(old)
assert hasattr(u,'MaterialExpressionLocalPosition') and hasattr(u,'MaterialExpressionCustom')
assert hasattr(u.LocalPositionOrigin,'INSTANCE') and hasattr(u.PositionIncludedOffsets,'EXCLUDE_OFFSETS')
cdo=u.get_default_object(u.MaterialExpressionLocalPosition);assert cdo.get_editor_property('local_origin')==u.LocalPositionOrigin.INSTANCE
assert str(cdo.get_editor_property('included_offsets'))==dr['types']['MaterialExpressionLocalPosition']['defaults']['included_offsets']
for path in m['targets']:
 mesh=L.load_asset(path);assert isinstance(mesh,u.StaticMesh) and pkg(mesh)==path and pkg(mesh.get_material(0))==OLD and len(mesh.get_editor_property('static_materials'))==2
guard_dirty(set());guard()
pre=P/'UE_CB_CandidatePreflight.json';pr=dict(version=m['version'],manifest_sha256=sha(mfile),receipt_sha256=m['receipt_sha256'],targets=m['targets'],protected_assets=protected,explicit_instance_local_position=True,position_discovery_sha256=sha(discovery),dirty=0,saved=0)
if os.environ.get('RAVENWOOD_CB_DAMP_TRUNK_V2_APPLY','0')!='1':
 pre.write_text(json.dumps(pr,indent=2),encoding='utf-8');u.log('RAVENWOOD_CB_V2_PREFLIGHT_PASS scope=2 explicitInstanceLocal=1 dirty=0 saved=0')
else:
 assert pre.is_file()and json.loads(pre.read_text())==pr
 mat=L.duplicate_asset(OLD,T);assert isinstance(mat,u.Material)and pkg(mat)==T;guard_dirty({T})
 props,base,macro=audit(mat)
 def node(cls,x,y):
  o=E.create_material_expression(mat,cls,x,y);assert o;return o
 def wire(src,o,dst,i):assert E.connect_material_expressions(src,o,dst,i),(src,o,dst,i)
 local=node(u.MaterialExpressionLocalPosition,-700,1100)
 local.set_editor_property('local_origin',u.LocalPositionOrigin.INSTANCE)
 local.set_editor_property('included_offsets',u.PositionIncludedOffsets.EXCLUDE_OFFSETS)
 assert local.get_editor_property('local_origin')==u.LocalPositionOrigin.INSTANCE and local.get_editor_property('included_offsets')==u.PositionIncludedOffsets.EXCLUDE_OFFSETS
 custom=node(u.MaterialExpressionCustom,-230,960)
 custom.set_editor_property('description','CB lower standing bark damp moss; local Z cutoff 160cm')
 custom.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
 pins=[]
 for name in ('Base','Place','Macro'):
  pin=u.CustomInput();pin.set_editor_property('input_name',name);pins.append(pin)
 custom.set_editor_property('inputs',pins)
 code='float z=Place.z; if(z>=160.0)return Base; float a=sin(Place.x*.047+Place.y*.031+z*.015); float b=sin(Place.y*.067-Place.x*.024+z*.032+a*.59); float edge=clamp(96.+25.*a+18.*b+17.*(Macro-.5),45.,147.); float mask=(1.-smoothstep(edge-37.,edge,z))*(.62+.38*smoothstep(-.65,.65,a+b*.43)); return Base*lerp(float3(1.,1.,1.),float3(.43,.64,.44),saturate(mask));'
 custom.set_editor_property('code',code)
 wire(base,E.get_material_property_input_node_output_name(mat,MP.MP_BASE_COLOR),custom,'Base');wire(local,'XYZ',custom,'Place');wire(macro,'',custom,'Macro')
 assert E.connect_material_property(custom,'',MP.MP_BASE_COLOR)
 E.recompile_material(mat)
 assert E.get_material_property_input_node(mat,MP.MP_BASE_COLOR)==custom and inputs(mat,custom)==[base,local,macro] and local.get_editor_property('local_origin')==u.LocalPositionOrigin.INSTANCE and local.get_editor_property('included_offsets')==u.PositionIncludedOffsets.EXCLUDE_OFFSETS
 for prop,value in props.items():
  if prop!=MP.MP_BASE_COLOR:assert E.get_material_property_input_node(mat,prop)==value,prop
 assert {pkg(x)for x in E.get_material_used_textures(mat)}==set(r['graph']['textures_sha256'])
 guard_dirty({T});guard();assert L.save_loaded_asset(mat,False)
 guard_dirty(set());guard();assert file(T).is_file()
 (P/'UE_CB_CandidateReceipt.json').write_text(json.dumps(dict(**pr,new_material=T,new_material_sha256=sha(file(T)),pbr_scans_unchanged=True,local_z_cutoff_cm=160,saved_only_one=True),indent=2),encoding='utf-8')
 u.log('RAVENWOOD_CB_V2_MATERIAL_APPLIED scope=2 explicitInstanceLocal=1 material=1 scannedPBRUnchanged=1 localZCutoff=160 savedOnly=1')
