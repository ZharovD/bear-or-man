# Generic artistic matte micro-surface attenuation only. Default read-only.
import unreal as u
from pathlib import Path
import hashlib,json,os,struct,shutil
P=Path(__file__).resolve().parent;SRC=P/'Candidate';content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve();project=content.parent;assert P==project/'Saved'/'BZ_PropMicroSurface_Audit'/'V2'; ROOT=P.parent
D='/Game/Ravenwood/ReferenceArt/ViewmodelArt';GRAPHITE=D+'/M_BT_Graphite';WEAR=D+'/T_BT_PropWear_RGBA';TD=D+'/SurfaceBZ';TN='T_BZ_GenericMatteMicro_NormalDX';TEX=TD+'/'+TN;TARGETS={GRAPHITE}
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;A=u.AssetToolsHelpers.get_asset_tools();MP=u.MaterialProperty

def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def pkg(a):return a.get_path_name().partition('.')[0]if a else None
def file(p):assert p.startswith('/Game/');return content/(p[6:]+'.uasset')
def dirty():return {str(p.get_name())for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
def dirty_maps():return {str(p.get_name())for p in u.EditorLoadingAndSavingUtils.get_dirty_map_packages()}
def guard_dirty(expect,phase):c,m=dirty(),dirty_maps();assert c==expect and not m,(phase,c,m,expect);u.log(f'RAVENWOOD_BZ_DIRTY phase={phase} content={sorted(c)} maps={sorted(m)}')
def inputs(mat,node):return list(E.get_inputs_for_material_expression(mat,node))
def close(node,value):return isinstance(node,u.MaterialExpressionConstant) and abs(float(node.get_editor_property('r'))-value)<1e-4

def main():
 mfile=P/'BZ_V2_Manifest.json';m=json.loads(mfile.read_text(encoding='utf-8'))
 apply=os.environ.get('RAVENWOOD_BZ_MICRO_V2_APPLY','0')=='1'
 assert sha(Path(__file__))==m['script_sha256']
 prior=ROOT/'UE_BZ_Micro_Receipt.json';assert sha(prior)==m['v1_receipt_sha256']
 assert sha(ROOT/'BZ_MicroManifest.json')==m['v1_manifest_sha256']
 assert sha(ROOT/'Backups'/'M_BT_Graphite.uasset')==m['original_backup_sha256']
 r=json.loads(prior.read_text());assert r['new_hashes'][GRAPHITE]==m['v1_graphite_sha256'] and r['new_hashes'][TEX]==m['protected_asset_sha256'][TEX]
 protected=m['protected_asset_sha256'];source=m['protected_source_sha256'];old_graphite=m['v1_graphite_sha256']
 def guard_old(include_graphite):
  for n,h in protected.items():assert sha(file(n))==h,(n,'protected package changed')
  if include_graphite:assert sha(file(GRAPHITE))==old_graphite
  for n,h in source.items():assert sha(project/'Source'/'Bear_or_man'/n)==h,(n,'source changed')
 guard_old(True);guard_dirty(set(),'v2_preflight')
 material=L.load_asset(GRAPHITE);wear=L.load_asset(WEAR);tex=L.load_asset(TEX)
 assert isinstance(material,u.Material) and pkg(material)==GRAPHITE and isinstance(wear,u.Texture2D) and pkg(wear)==WEAR and isinstance(tex,u.Texture2D) and pkg(tex)==TEX
 assert material.get_editor_property('blend_mode')==u.BlendMode.BLEND_OPAQUE and material.get_editor_property('shading_model')==u.MaterialShadingModel.MSM_DEFAULT_LIT and material.get_editor_property('tangent_space_normal')
 assert not tex.get_editor_property('srgb') and tex.get_editor_property('compression_settings')==u.TextureCompressionSettings.TC_NORMALMAP and not tex.get_editor_property('flip_green_channel')
 assert {pkg(a)for a in E.get_material_used_textures(material)}=={WEAR,TEX}
 normal=E.get_material_property_input_node(material,MP.MP_NORMAL)
 assert isinstance(normal,u.MaterialExpressionTextureSample) and normal.get_editor_property('texture')==tex and normal.get_editor_property('sampler_type')==u.MaterialSamplerType.SAMPLERTYPE_NORMAL
 base=E.get_material_property_input_node(material,MP.MP_BASE_COLOR);combined=E.get_material_property_input_node(material,MP.MP_ROUGHNESS);rough,cap=inputs(material,combined);metal=E.get_material_property_input_node(material,MP.MP_METALLIC);spec=E.get_material_property_input_node(material,MP.MP_SPECULAR)
 assert isinstance(base,u.MaterialExpressionAdd) and isinstance(rough,u.MaterialExpressionAdd) and close(metal,.14) and close(spec,.14)
 for p in (MP.MP_EMISSIVE_COLOR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET):assert E.get_material_property_input_node(material,p) is None,p
 # Actual accepted pigment graph: no rewiring of old Base/wear/metal/spec.
 pigment,wearnode=inputs(material,base);assert isinstance(pigment,u.MaterialExpressionAdd) and isinstance(wearnode,u.MaterialExpressionMultiply)
 scaled,floor=inputs(material,pigment);assert isinstance(scaled,u.MaterialExpressionMultiply) and isinstance(floor,u.MaterialExpressionConstant3Vector)
 prior_base,gain=inputs(material,scaled);assert isinstance(prior_base,u.MaterialExpressionMultiply) and close(gain,.048)
 floor_color=floor.get_editor_property('constant');assert max(abs(float(getattr(floor_color,k))-v)for k,v in zip(('r','g','b'),(.004,.0045,.004)))<1e-5
 wear_sample,wear_scale=inputs(material,wearnode);assert isinstance(wear_sample,u.MaterialExpressionTextureSample) and wear_sample.get_editor_property('texture')==wear and close(wear_scale,.012)
 roughmul,roughconstant=inputs(material,rough);assert isinstance(roughmul,u.MaterialExpressionMultiply) and close(roughconstant,.64)
 roughsample,roughscale=inputs(material,roughmul);assert roughsample==wear_sample and close(roughscale,.20)
 vcolor,val=inputs(material,prior_base);assert isinstance(vcolor,u.MaterialExpressionVertexColor) and isinstance(val,u.MaterialExpressionAdd);sample,valconst=inputs(material,val);assert sample==wear_sample and close(valconst,.20)
 assert isinstance(combined,u.MaterialExpressionAdd) and isinstance(cap,u.MaterialExpressionClamp)
 amp,lo,hi=inputs(material,cap);assert isinstance(amp,u.MaterialExpressionMultiply) and close(lo,0.) and close(hi,.025)
 dot,ampconstant=inputs(material,amp);assert isinstance(dot,u.MaterialExpressionDotProduct) and close(ampconstant,.40)
 masks=inputs(material,dot);assert len(masks) in (1,2) and all(z==masks[0]for z in masks)
 mask=masks[0];assert isinstance(mask,u.MaterialExpressionComponentMask) and inputs(material,mask)==[normal]
 assert all(bool(mask.get_editor_property(k))==v for k,v in dict(r=True,g=True,b=False,a=False).items())
 guard_dirty(set(),'v2_verified_readonly');guard_old(True)
 preflight=P/'UE_BZ_V2_Preflight.json';pr=dict(version=m['version'],manifest_sha256=sha(mfile),old_graphite_sha256=old_graphite,protected_asset_sha256=protected,normal_strength=.30,original_graph_verified=True,roughness_verified=True,dirty=0,saved=0)
 if not apply:
  preflight.write_text(json.dumps(pr,indent=2),encoding='utf-8');u.log('RAVENWOOD_BZ_V2_PREFLIGHT_PASS priorNormalDirect=1 pigmentWearRoughnessVerified=1 dirty=0 saved=0');return
 assert preflight.is_file() and json.loads(preflight.read_text())==pr,'Matching actual read-only preflight required'
 backup=P/'Backups';backup.mkdir(exist_ok=True);dst=backup/'M_BT_Graphite_V1.uasset'
 if not dst.exists():shutil.copy2(file(GRAPHITE),dst)
 assert sha(dst)==old_graphite
 def node(cls,x,y):obj=E.create_material_expression(material,cls,x,y);assert obj;return obj
 def wire(src,o,dst,i):assert E.connect_material_expressions(src,o,dst,i),(src,o,dst,i)
 # Lerp neutral to prior sample, then normalize tangent vector; retain prior
 # roughness chain exactly, including its reference to the original sample.
 neutral=node(u.MaterialExpressionConstant3Vector,-900,1220);neutral.set_editor_property('constant',u.LinearColor(0,0,1,1))
 strength=node(u.MaterialExpressionConstant,-900,1390);strength.set_editor_property('r',.30)
 lerp=node(u.MaterialExpressionLinearInterpolate,-650,1150)
 wire(neutral,'',lerp,'A');wire(normal,'RGB',lerp,'B');wire(strength,'',lerp,'Alpha')
 norm=node(u.MaterialExpressionNormalize,-420,1150);wire(lerp,'',norm,'')
 assert E.connect_material_property(norm,'',MP.MP_NORMAL)
 E.recompile_material(material)
 assert E.get_material_property_input_node(material,MP.MP_NORMAL)==norm and inputs(material,norm)==[lerp] and inputs(material,lerp)==[neutral,normal,strength] and close(strength,.30)
 color=neutral.get_editor_property('constant');assert max(abs(float(getattr(color,k))-v)for k,v in zip(('r','g','b'),(0,0,1)))<1e-6
 assert E.get_material_property_input_node(material,MP.MP_BASE_COLOR)==base and E.get_material_property_input_node(material,MP.MP_ROUGHNESS)==combined and E.get_material_property_input_node(material,MP.MP_METALLIC)==metal and E.get_material_property_input_node(material,MP.MP_SPECULAR)==spec
 assert inputs(material,combined)==[rough,cap] and inputs(material,rough)==[roughmul,roughconstant] and inputs(material,cap)==[amp,lo,hi] and inputs(material,amp)==[dot,ampconstant] and inputs(material,dot)==masks and inputs(material,mask)==[normal]
 assert inputs(material,base)==[pigment,wearnode] and inputs(material,pigment)==[scaled,floor] and inputs(material,scaled)==[prior_base,gain] and inputs(material,wearnode)==[wear_sample,wear_scale] and close(gain,.048) and close(wear_scale,.012) and close(roughconstant,.64) and close(roughscale,.20) and close(ampconstant,.40) and close(hi,.025) and close(metal,.14) and close(spec,.14)
 assert {pkg(a)for a in E.get_material_used_textures(material)}=={WEAR,TEX}
 guard_dirty({GRAPHITE},'v2_presave');guard_old(True)
 assert L.save_loaded_asset(material,False);guard_dirty(set(),'v2_postsave');guard_old(False)
 new=sha(file(GRAPHITE));assert new!=old_graphite
 (P/'UE_BZ_V2_Receipt.json').write_text(json.dumps(dict(**pr,new_graphite_sha256=new,backup_v1_sha256=sha(dst),original_backup_sha256=m['original_backup_sha256'],saved_only_one=True),indent=2),encoding='utf-8')
 u.log('RAVENWOOD_BZ_V2_APPLIED material=1 normalStrength=.30 normalized=1 roughnessUnchanged=1 pigmentWearUnchanged=1 textureChanged=0 savedOnly=1')
main()
