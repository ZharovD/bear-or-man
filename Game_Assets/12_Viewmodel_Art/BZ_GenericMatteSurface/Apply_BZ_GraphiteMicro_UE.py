"""One generic artistic micro-surface texture + graphite material only.
Default mode is actual read-only preflight. Explicit RAVENWOOD_BZ_MICRO_APPLY=1
and a successful matching preflight are required for changes. No geometry,
lighting, gameplay or other asset changes. No actor/functional tests.
"""
import unreal as u
from pathlib import Path
import hashlib,json,os,struct,shutil
P=Path(__file__).resolve().parent;SRC=P/'Candidate';content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve();project=content.parent;assert P==project/'Saved'/'BZ_PropMicroSurface_Audit'
D='/Game/Ravenwood/ReferenceArt/ViewmodelArt';GRAPHITE=D+'/M_BT_Graphite';WEAR=D+'/T_BT_PropWear_RGBA';TD=D+'/SurfaceBZ';TN='T_BZ_GenericMatteMicro_NormalDX';TEX=TD+'/'+TN;TARGETS={GRAPHITE,TEX}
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
 mfile=P/'BZ_MicroManifest.json';m=json.loads(mfile.read_text(encoding='utf-8'));apply=os.environ.get('RAVENWOOD_BZ_MICRO_APPLY','0')=='1'
 rfile=SRC/'BZ_MicroSourceReceipt.json';r=json.loads(rfile.read_text(encoding='utf-8'));pngfile=SRC/(TN+'.png');assert sha(rfile)==m['source_receipt_sha256'] and sha(pngfile)==r['png_sha256']==m['png_sha256'] and sha(P/'Build_BZ_GenericMatteMicro.py')==r['builder_sha256']==m['builder_sha256'];assert r['version']=='BZ_GENERIC_MATTE_MICRO_V1' and r['original_generic_surface_only'] and r['periodic_wrapped_gradients'] and r['size']==[512,512] and .07<r['normal_xy_rms']<.09 and r['normal_xy_max']<.22 and r['roughness_delta_max']<.025
 png=pngfile.read_bytes();assert png[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack('>IIBB',png[16:26])==(512,512,8,6)
 for rel,h in m['protected_receipts_sha256'].items():assert sha(project/'Saved'/rel)==h,rel
 for n,h in m['protected_source_sha256'].items():assert sha(project/'Source'/'Bear_or_man'/n)==h,n
 # Independent hand art may add/change its source under parent authorization.
 # Capture current source at this invocation and ensure this script never edits it.
 handsource={n:sha(project/'Source'/'Bear_or_man'/n)for n in ('RavenHands.cpp','RavenHands.h','Flashlight.cpp','Flashlight.h')}
 protected=m['protected_asset_sha256'].copy();old_graphite=protected.pop(GRAPHITE);assert old_graphite==m['old_graphite_sha256']
 # Additional accepted hand visuals may exist later; preserve all actual current
 # hand packages without requiring preflight to overwrite a parallel art step.
 handsdir=content/'Ravenwood/ReferenceArt/HandsBS'
 for p in handsdir.rglob('*.uasset'):
  path='/Game/'+p.relative_to(content).as_posix().removesuffix('.uasset');protected.setdefault(path,hashlib.sha256(p.read_bytes()).hexdigest())
 def guard_old(include_graphite):
  for n,h in protected.items():assert sha(file(n))==h,(n,'protected package changed')
  if include_graphite:assert sha(file(GRAPHITE))==old_graphite
  for n,h in {**m['protected_source_sha256'],**handsource}.items():assert sha(project/'Source'/'Bear_or_man'/n)==h,(n,'source changed')
 guard_old(True);guard_dirty(set(),'preflight');assert not L.does_asset_exist(TEX) and not file(TEX).exists()
 material=L.load_asset(GRAPHITE);wear=L.load_asset(WEAR);assert isinstance(material,u.Material) and pkg(material)==GRAPHITE and isinstance(wear,u.Texture2D) and pkg(wear)==WEAR
 assert not wear.get_editor_property('srgb') and wear.get_editor_property('compression_settings')==u.TextureCompressionSettings.TC_MASKS
 assert material.get_editor_property('blend_mode')==u.BlendMode.BLEND_OPAQUE and material.get_editor_property('shading_model')==u.MaterialShadingModel.MSM_DEFAULT_LIT and material.get_editor_property('tangent_space_normal')
 assert {pkg(a)for a in E.get_material_used_textures(material)}=={WEAR}
 base=E.get_material_property_input_node(material,MP.MP_BASE_COLOR);rough=E.get_material_property_input_node(material,MP.MP_ROUGHNESS);metal=E.get_material_property_input_node(material,MP.MP_METALLIC);spec=E.get_material_property_input_node(material,MP.MP_SPECULAR)
 assert isinstance(base,u.MaterialExpressionAdd) and isinstance(rough,u.MaterialExpressionAdd) and close(metal,.14) and close(spec,.14)
 for p in (MP.MP_NORMAL,MP.MP_EMISSIVE_COLOR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET):assert E.get_material_property_input_node(material,p) is None,p
 # Actual accepted pigment graph: no rewiring of old Base/wear/metal/spec.
 pigment,wearnode=inputs(material,base);assert isinstance(pigment,u.MaterialExpressionAdd) and isinstance(wearnode,u.MaterialExpressionMultiply)
 scaled,floor=inputs(material,pigment);assert isinstance(scaled,u.MaterialExpressionMultiply) and isinstance(floor,u.MaterialExpressionConstant3Vector)
 prior_base,gain=inputs(material,scaled);assert isinstance(prior_base,u.MaterialExpressionMultiply) and close(gain,.048)
 floor_color=floor.get_editor_property('constant');assert max(abs(float(getattr(floor_color,k))-v)for k,v in zip(('r','g','b'),(.004,.0045,.004)))<1e-5
 wear_sample,wear_scale=inputs(material,wearnode);assert isinstance(wear_sample,u.MaterialExpressionTextureSample) and wear_sample.get_editor_property('texture')==wear and close(wear_scale,.012)
 roughmul,roughconstant=inputs(material,rough);assert isinstance(roughmul,u.MaterialExpressionMultiply) and close(roughconstant,.64)
 roughsample,roughscale=inputs(material,roughmul);assert roughsample==wear_sample and close(roughscale,.20)
 vcolor,val=inputs(material,prior_base);assert isinstance(vcolor,u.MaterialExpressionVertexColor) and isinstance(val,u.MaterialExpressionAdd);sample,valconst=inputs(material,val);assert sample==wear_sample and close(valconst,.20)
 old_graph=dict(base_gain=.048,dark_floor=[.004,.0045,.004],wear_scale=.012,rough_constant=.64,rough_wear_scale=.20,metal=.14,spec=.14,normal_unconnected=True,old_texture=WEAR)
 guard_dirty(set(),'verified_read_only');guard_old(True)
 preflight=P/'UE_BZ_Micro_Preflight.json';pr=dict(version=m['version'],manifest_sha256=sha(mfile),source_receipt_sha256=sha(rfile),old_graphite_sha256=old_graphite,old_graph=old_graph,protected_assets_at_preflight=protected,ready=True,no_packages_dirty_or_saved=True)
 if not apply:
  preflight.write_text(json.dumps(pr,indent=2),encoding='utf-8');u.log(f'RAVENWOOD_BZ_PREFLIGHT_PASS oldGraphite={old_graphite} normalUnconnected=1 pigmentVerified=1 wearVerified=1 roughnessVerified=1 dirty=0 saved=0 protected={len(protected)}');return
 assert preflight.is_file(),'Run read-only preflight first';previous=json.loads(preflight.read_text());assert previous==pr,'Read-only preflight changed; run it again before any edits'
 # Reversible backup of exact graphite package only, before live modifications.
 backup=P/'Backups';backup.mkdir(exist_ok=True);dst=backup/file(GRAPHITE).name
 if not dst.exists():shutil.copy2(file(GRAPHITE),dst)
 assert sha(dst)==old_graphite
 # New isolated original map, actual source size and normal settings verified.
 t=u.AssetImportTask()
 for k,v in dict(automated=True,save=False,replace_existing=False,filename=str(pngfile),destination_path=TD,destination_name=TN,factory=u.TextureFactory()).items():t.set_editor_property(k,v)
 A.import_asset_tasks([t]);guard_dirty({TEX},'texture_imported');assert {str(x).split('.')[0]for x in t.get_editor_property('imported_object_paths')}=={TEX}
 tex=L.load_asset(TEX);assert isinstance(tex,u.Texture2D) and pkg(tex)==TEX
 tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP);tex.set_editor_property('srgb',False);tex.set_editor_property('flip_green_channel',False)
 ad=u.AssetRegistryHelpers.create_asset_data(tex);tag=ad.get_tag_value('Dimensions');tag=tag[1]if isinstance(tag,tuple)and len(tag)==2 and tag[0]else tag
 size_ok=str(tag).strip().lower()=='512x512';srgb_ok=not tex.get_editor_property('srgb');normal_ok=tex.get_editor_property('compression_settings')==u.TextureCompressionSettings.TC_NORMALMAP;flip_ok=not tex.get_editor_property('flip_green_channel')
 u.log(f'RAVENWOOD_BZ_TEXTURE_ACTUAL sourceDimensions={tag} sizeOK={int(size_ok)} srgbOK={int(srgb_ok)} normalMapOK={int(normal_ok)} greenFlipOff={int(flip_ok)}');assert size_ok and srgb_ok and normal_ok and flip_ok
 def node(cls,x,y):obj=E.create_material_expression(material,cls,x,y);assert obj;return obj
 def scalar(v,x,y):obj=node(u.MaterialExpressionConstant,x,y);obj.set_editor_property('r',v);return obj
 def wire(src,o,dst,i):assert E.connect_material_expressions(src,o,dst,i),(src,o,dst,i)
 normal=node(u.MaterialExpressionTextureSample,-900,720);normal.set_editor_property('texture',tex);normal.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
 assert E.connect_material_property(normal,'RGB',MP.MP_NORMAL)
 # Fine positive roughness variation from squared normal XY slope only. The
 # original roughness graph is retained as-is, with no changed constant.
 mask=node(u.MaterialExpressionComponentMask,-650,720)
 for k,b in dict(r=True,g=True,b=False,a=False).items():mask.set_editor_property(k,b)
 wire(normal,'RGB',mask,'Input');dot=node(u.MaterialExpressionDotProduct,-440,720);wire(mask,'',dot,'A');wire(mask,'',dot,'B')
 amp=node(u.MaterialExpressionMultiply,-230,720);ampconstant=scalar(.40,-440,930);wire(dot,'',amp,'A');wire(ampconstant,'',amp,'B')
 cap=node(u.MaterialExpressionClamp,-30,720);wire(amp,'',cap,'Input');lo=scalar(0.,-230,940);hi=scalar(.025,-230,1040);wire(lo,'',cap,'Min');wire(hi,'',cap,'Max')
 combined=node(u.MaterialExpressionAdd,180,720);wire(rough,'',combined,'A');wire(cap,'',combined,'B');assert E.connect_material_property(combined,'',MP.MP_ROUGHNESS)
 E.recompile_material(material)
 # Prove old dark pigment/wear/color/metal/spec remain connected to exact prior
 # nodes and constants; only normal/main roughness connections changed.
 assert E.get_material_property_input_node(material,MP.MP_BASE_COLOR)==base and E.get_material_property_input_node(material,MP.MP_METALLIC)==metal and E.get_material_property_input_node(material,MP.MP_SPECULAR)==spec and E.get_material_property_input_node(material,MP.MP_NORMAL)==normal and E.get_material_property_input_node(material,MP.MP_ROUGHNESS)==combined
 assert inputs(material,combined)==[rough,cap] and inputs(material,rough)==[roughmul,roughconstant] and close(roughconstant,.64) and close(roughscale,.20) and close(metal,.14) and close(spec,.14) and close(gain,.048) and close(wear_scale,.012) and close(ampconstant,.40) and close(hi,.025)
 assert inputs(material,base)==[pigment,wearnode] and inputs(material,pigment)==[scaled,floor] and inputs(material,scaled)==[prior_base,gain] and inputs(material,wearnode)==[wear_sample,wear_scale]
 assert {pkg(a)for a in E.get_material_used_textures(material)}=={WEAR,TEX}
 for p in (MP.MP_EMISSIVE_COLOR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET):assert E.get_material_property_input_node(material,p) is None
 guard_dirty(TARGETS,'presave');guard_old(True);assert not file(TEX).exists();assert L.save_loaded_asset(tex,False);assert L.save_loaded_asset(material,False);guard_dirty(set(),'postsave');guard_old(False)
 assert sha(file(GRAPHITE))!=old_graphite and file(TEX).is_file();receipt=dict(version=m['version'],manifest_sha256=sha(mfile),preflight_sha256=sha(preflight),old_graphite_sha256=old_graphite,new_hashes={p:sha(file(p))for p in sorted(TARGETS)},protected_asset_sha256=protected,old_graph=old_graph,normal_scale='source restrained normal direct',roughness_delta_formula='clamp(0.40*dot(N.xy,N.xy),0,0.025)',base_pigment_wear_metal_spec_unchanged=True,backup_verified=True,saved_only_two=True)
 (P/'UE_BZ_Micro_Receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8');u.log('RAVENWOOD_BZ_MICRO_APPLIED texture=1 material=1 oldPigmentWearUnchanged=1 meshChanged=0 globalLightChanged=0 savedOnly=2')
main()