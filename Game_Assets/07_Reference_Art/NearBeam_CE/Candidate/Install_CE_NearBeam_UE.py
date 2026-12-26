"""CE isolated Light Function; default read-only. Never changes an existing asset."""
import unreal as u
from pathlib import Path
import hashlib,json,os
P=Path(__file__).resolve().parent;A=P.parent;C=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve();project=C.parent
assert P==project/'Saved/CE_NearBeamAudit/Candidate'
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
M=P/'MaterialManifest.json';m=json.loads(M.read_text())
assert sha(Path(__file__))==m['importer_sha256']
assert sha(A/'Preflight/UE_CE_NearBeam_Preflight.json')==m['actual_cdo_receipt_sha256']
assert sha(A/'CE_AuditManifest.json')==m['audit_manifest_sha256']
assert sha(P/'SourceManifest.json')==m['source_manifest_sha256']
r=json.loads((A/'Preflight/UE_CE_NearBeam_Preflight.json').read_text());s=json.loads((P/'SourceManifest.json').read_text());a=json.loads((A/'CE_AuditManifest.json').read_text())
assert r['no_packages_dirty_or_saved'] and 'MD_LIGHT_FUNCTION' in r['domain'] and all(r['methods'].values()) and r['beam_properties']['light_function_material'] is None
assert r['cvars']=={'r.LightFunctionAtlas':1,'r.Deferred.UsesLightFunctionAtlas':1,'r.VolumetricFog.UsesLightFunctionAtlas':1,'r.Lumen.UsesLightFunctionAtlas':1,'r.Shadow.Virtual.Enable':0}
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;T=s['new_material'];target=C/(T[6:]+'.uasset')
def guard():
 for path,h in a['source_sha256'].items():assert sha(project/path)==h,path
 for name,h in s['old_source_sha256'].items():assert sha(project/'Source/Bear_or_man'/name)==h,name
 for name,h in s['candidate_source_sha256'].items():assert sha(P/name)==h,name
def dirty(expected):
 d={str(x.get_name())for x in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
 assert d==expected and not u.EditorLoadingAndSavingUtils.get_dirty_map_packages(),(d,expected)
guard();dirty(set());assert not target.exists() and not L.does_asset_exist(T)
cls=u.load_class(None,'/Script/Bear_or_man.Flashlight');cdo=u.get_default_object(cls);beam=cdo.get_editor_property('beam_light');spill=cdo.get_editor_property('spill_light')
for k,v in [('intensity',350),('attenuation_radius',3200),('inner_cone_angle',5),('outer_cone_angle',31.5),('light_function_fade_distance',100000),('disabled_brightness',.5)]:
 assert abs(beam.get_editor_property(k)-v)<.001,k
assert beam.get_editor_property('cast_shadows') and not beam.get_editor_property('visible') and beam.get_editor_property('affects_world')
assert abs(beam.get_editor_property('volumetric_scattering_intensity')-1.8)<.001 and beam.get_editor_property('light_function_material') is None
assert spill.get_editor_property('light_function_material') is None and abs(spill.get_editor_property('intensity')-1.8)<.001 and spill.get_editor_property('attenuation_radius')==65
assert all(u.SystemLibrary.get_console_variable_int_value(k)==v for k,v in r['cvars'].items())
assert u.MaterialDomain.MD_LIGHT_FUNCTION is not None
assert hasattr(E,'create_material_expression') and hasattr(E,'connect_material_property') and hasattr(E,'get_material_property_input_node')
assert hasattr(E,'get_num_material_expressions') and hasattr(E,'get_material_used_textures')
pr=dict(manifest_sha256=sha(M),old_source=s['old_source_sha256'],candidate_source=s['candidate_source_sha256'],target=T,domain='MD_LIGHT_FUNCTION',constant=.65,dirty=0,saved=0)
receipt=P/'UE_CE_MaterialPreflight.json'
dirty(set());guard()
if os.environ.get('RAVENWOOD_CE_MATERIAL_APPLY','0')!='1':
 receipt.write_text(json.dumps(pr,indent=2),encoding='utf-8')
 u.log('RAVENWOOD_CE_MATERIAL_PREFLIGHT_PASS scope=1 domain=LightFunction oldBeam=1 dirty=0 saved=0')
else:
 assert receipt.is_file() and json.loads(receipt.read_text())==pr
 mat=u.AssetToolsHelpers.get_asset_tools().create_asset(T.rsplit('/',1)[1],T.rsplit('/',1)[0],u.Material,u.MaterialFactoryNew())
 assert isinstance(mat,u.Material) and mat.get_path_name().partition('.')[0]==T
 dirty({T})
 mat.set_editor_property('material_domain',u.MaterialDomain.MD_LIGHT_FUNCTION)
 node=E.create_material_expression(mat,u.MaterialExpressionConstant,-320,0);assert isinstance(node,u.MaterialExpressionConstant)
 node.set_editor_property('r',.65)
 assert E.connect_material_property(node,'',u.MaterialProperty.MP_EMISSIVE_COLOR)
 E.recompile_material(mat)
 assert mat.get_editor_property('material_domain')==u.MaterialDomain.MD_LIGHT_FUNCTION
 assert E.get_material_property_input_node(mat,u.MaterialProperty.MP_EMISSIVE_COLOR)==node and abs(node.get_editor_property('r')-.65)<1e-6
 assert E.get_num_material_expressions(mat)==1 and not E.get_material_used_textures(mat)
 dirty({T});guard();assert L.save_loaded_asset(mat,False)
 dirty(set());guard();assert target.is_file()
 (P/'UE_CE_MaterialReceipt.json').write_text(json.dumps(dict(**pr,new_asset_sha256=sha(target),nodes=1,texture_count=0,saved_only=1,qualification='Runtime appearance, shader execution and performance still unverified'),indent=2),encoding='utf-8')
 u.log('RAVENWOOD_CE_MATERIAL_APPLIED scope=1 domain=LightFunction constant=.65 nodes=1 textures=0 savedOnly=1')
