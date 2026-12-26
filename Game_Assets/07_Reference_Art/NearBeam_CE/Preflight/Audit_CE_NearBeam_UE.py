"""Read-only actual UE5.9 flashlight CDO and Light Function domain/API discovery."""
import unreal as u
from pathlib import Path
import hashlib,json
P=Path(__file__).resolve().parent;A=P.parent;C=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve();project=C.parent
assert P==project/'Saved/CE_NearBeamAudit/Preflight'
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def clean():assert not u.EditorLoadingAndSavingUtils.get_dirty_content_packages() and not u.EditorLoadingAndSavingUtils.get_dirty_map_packages()
mfile=A/'CE_AuditManifest.json';m=json.loads(mfile.read_text())
for path,h in m['source_sha256'].items():assert sha(project/path)==h,path
clean()
cls=u.load_class(None,'/Script/Bear_or_man.Flashlight');assert cls
cdo=u.get_default_object(cls);assert cdo
beam=cdo.get_editor_property('beam_light');spill=cdo.get_editor_property('spill_light')
assert isinstance(beam,u.SpotLightComponent)and isinstance(spill,u.PointLightComponent)
def prop(obj,k):
 try:
  v=obj.get_editor_property(k)
  if isinstance(v,(bool,int,float,str))or v is None:return v
  return str(v)
 except Exception as exc:return {'error':repr(exc)}
keys=['intensity','intensity_units','attenuation_radius','inner_cone_angle','outer_cone_angle','light_color','cast_shadows','volumetric_scattering_intensity','source_radius','soft_source_radius','mobility','affects_world','visible','light_function_material','light_function_scale','light_function_fade_distance','disabled_brightness']
props={k:prop(beam,k)for k in keys};spillprops={k:prop(spill,k)for k in ['intensity','intensity_units','attenuation_radius','cast_shadows','visible','light_function_material']}
assert all(not isinstance(props[k],dict)for k in keys),props
assert props['intensity']==350 and props['attenuation_radius']==3200 and props['inner_cone_angle']==5 and props['outer_cone_angle']==31.5 and abs(props['volumetric_scattering_intensity']-1.8)<1e-4 and props['source_radius']==1.5 and props['soft_source_radius']==3 and props['light_function_material'] is None and props['cast_shadows'] and props['affects_world'] and not props['visible']
assert 'CANDELAS' in props['intensity_units'].upper()and 'MOVABLE'in props['mobility'].upper()
assert abs(spillprops['intensity']-1.8)<1e-4 and spillprops['attenuation_radius']==65 and not spillprops['cast_shadows'] and not spillprops['visible'] and spillprops['light_function_material'] is None
domain=getattr(u.MaterialDomain,'MD_LIGHT_FUNCTION',None);assert domain is not None
assert hasattr(u,'MaterialExpressionConstant') and hasattr(u.MaterialProperty,'MP_EMISSIVE_COLOR')and hasattr(u,'MaterialFactoryNew')
methods={k:bool(hasattr(beam,k))for k in ['set_light_function_material','set_light_function_fade_distance','set_light_function_disabled_brightness','set_light_function_scale']}
assert all(methods.values())
cvars={}
for k in ['r.LightFunctionAtlas','r.Deferred.UsesLightFunctionAtlas','r.VolumetricFog.UsesLightFunctionAtlas','r.Lumen.UsesLightFunctionAtlas','r.Shadow.Virtual.Enable']:
 try:cvars[k]=u.SystemLibrary.get_console_variable_int_value(k)
 except Exception as exc:cvars[k]=repr(exc)
clean();forbidden='/Game/Ravenwood/ReferenceArt/NearBeam_CE/M_CE_NearBeamSoft'
assert not u.EditorAssetLibrary.does_asset_exist(forbidden) and not (C/(forbidden[6:]+'.uasset')).exists()
r=dict(version='CE_NEAR_BEAM_READONLY_V1',audit_manifest_sha256=sha(mfile),flashlight_class=cls.get_path_name(),beam_cdo=beam.get_path_name(),spill_cdo=spill.get_path_name(),beam_properties=props,spill_properties=spillprops,domain=str(domain),methods=methods,cvars=cvars,no_packages_dirty_or_saved=True,qualification='Actual native flashlight defaults and reflection only. Runtime local held ownership/registered state/toggle/equip restore must be verified in actual game; no spawned actor.')
(P/'UE_CE_NearBeam_Preflight.json').write_text(json.dumps(r,indent=2),encoding='utf-8')
u.log(f'RAVENWOOD_CE_PREFLIGHT_PASS beam350=1 range3200=1 cones=1 oldFunctionNone=1 domain={domain} methods=4 dirty=0 saved=0 cvars={cvars}')
