"""Guarded decorative material-only finish. Uses exact existing six-slot actual
UV receipt. No new mesh, no geometry change, no actor or functional test.
Only six isolated new materials and one original generic wood-wear texture.
"""
import unreal as u
from pathlib import Path
import hashlib,json,struct
P=Path(__file__).resolve().parent;SRC=P/'Candidate';content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve();project=content.parent;assert P==project/'Saved'/'BT_HeavyMaterial_Audit'
D='/Game/Ravenwood/ReferenceArt/ViewmodelArt/HeavyFinish';COMMON='/Game/Ravenwood/ReferenceArt/ViewmodelArt';OLD='/Game/Models/Shotgun/SM_Bearclaw_Prop';OLDMAT='/Engine/EngineMaterials/WorldGridMaterial';TEX='T_BT_HeavyWoodWear_RGBA';WEAR=COMMON+'/T_BT_PropWear_RGBA'
SLOTS=('M_CinnamonWood','M_RoastedUmber','M_InkSteel','M_HoneyBronze','M_JadeEnamel','M_SatinSteel');NAMES=('M_BT_Heavy_WarmWood','M_BT_Heavy_DarkWood','M_BT_Heavy_DarkSteel','M_BT_Heavy_OxidizedBronze','M_BT_Heavy_MutedGreen','M_BT_Heavy_SatinGrey');TARGETS={D+'/'+n for n in (TEX,*NAMES)}
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;A=u.AssetToolsHelpers.get_asset_tools();S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem);MP=u.MaterialProperty

def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def pkg(a):return a.get_path_name().partition('.')[0]if a else None
def file(p):assert p.startswith('/Game/');return content/(p[6:]+'.uasset')
def dirty():return {str(p.get_name())for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
def dirty_maps():return {str(p.get_name())for p in u.EditorLoadingAndSavingUtils.get_dirty_map_packages()}
def guard_dirty(expect,phase):c,m=dirty(),dirty_maps();assert c==expect and not m,(phase,c,m,expect);u.log(f'RAVENWOOD_BT_HEAVY_FINISH_DIRTY phase={phase} content={sorted(c)} maps={sorted(m)}')
def body(raw,n):
 a=raw.index(n);start=raw.index(b'{',a);depth=0
 for i in range(start,len(raw)):
  depth+=(raw[i]==123)-(raw[i]==125)
  if depth==0:return raw[a:i+1]
 raise ValueError(n)
m=json.loads((P/'BT_Heavy_FinishManifest.json').read_text(encoding='utf-8'));audit_file=P/'UE_BT_Heavy_ReadOnlyReceipt.json';audit=json.loads(audit_file.read_text());assert sha(audit_file)==m['actual_audit_receipt_sha256']
assert audit['asset']==OLD and audit['asset_sha256']==m['old_mesh_sha256'] and audit['broad_surface_uv0_ready'] and not audit['has_nonwhite_authored_source_vertex_colors_any_lod'] and audit['no_packages_dirty_or_saved']
assert [s['runtime_slot']for s in audit['slots']]==list(SLOTS) and [s['imported_slot']for s in audit['slots']]==list(SLOTS) and all(s['material']==OLDMAT for s in audit['slots'])
assert len(audit['lod0_sections'])==6 and all(s['uv0_valid'] and s['uv0_nondegenerate_ratio']==1.0 and not s['bad_index'] for s in audit['lod0_sections'])
wood_receipt=SRC/'BT_HeavyWoodWear_Source.json';wood=json.loads(wood_receipt.read_text());assert sha(wood_receipt)==m['wood_source_receipt_sha256'] and wood['builder_sha256']==sha(P/'Build_BT_HeavyWoodWear_V2.py')==m['wood_builder_sha256'];pngfile=SRC/(TEX+'.png');assert sha(pngfile)==wood['sha256']==m['wood_png_sha256'];png=pngfile.read_bytes();assert png[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack('>IIBB',png[16:26])==(512,512,8,6)
# Protect actual old mesh and exact shared texture; compact materials may have
# legitimately been retuned independently, so protect their observed hashes
# before/after rather than depending on their color graph or old hashes.
protected={OLD:m['old_mesh_sha256'],WEAR:m['shared_wear_sha256'],COMMON+'/SM_BT_CompactProp_Solid':m['compact_mesh_sha256']}
for n in ('M_BT_Graphite','M_BT_DarkComposite','M_BT_SatinEdge','M_BT_DullBadge'):protected[COMMON+'/'+n]=sha(file(COMMON+'/'+n))
long_file=P.parent/'BT_LongArt_Audit'/'UE_BT_Long_Receipt.json'
if long_file.is_file():
 long=json.loads(long_file.read_text());assert long['saved_new_only'] and set(long['new_hashes'])=={COMMON+'/SM_BT_LongOliveProp_Solid',COMMON+'/SM_BT_LongColdProp_Solid'};protected.update(long['new_hashes'])
def guard_old():
 for n,h in protected.items():assert sha(file(n))==h,(n,'protected package changed')
 for n,h in m['protected_source_sha256'].items():assert sha(project/'Source'/'Bear_or_man'/n)==h,n
 raw=(project/'Source'/'Bear_or_man'/'WeaponTypes.cpp').read_bytes()
 for n,h in m['heavy_exact_visual_function_hashes'].items():assert hashlib.sha256(body(raw,n.encode())).hexdigest()==h,n

guard_old();guard_dirty(set(),'preflight');assert all(not L.does_asset_exist(p) and not file(p).exists()for p in TARGETS);assert S is not None
mesh=L.load_asset(OLD);assert isinstance(mesh,u.StaticMesh) and pkg(mesh)==OLD and S.get_lod_count(mesh)==1 and mesh.get_num_triangles(0)==734 and mesh.get_num_sections(0)==6 and S.get_num_uv_channels(mesh,0)==1 and not S.has_vertex_colors(mesh)
slots=mesh.get_editor_property('static_materials');assert [str(s.get_editor_property('material_slot_name'))for s in slots]==list(SLOTS) and [str(s.get_editor_property('imported_material_slot_name'))for s in slots]==list(SLOTS)
for i in range(6):assert pkg(mesh.get_material(i))==OLDMAT and S.get_lod_material_slot(mesh,0,i)==audit['lod0_sections'][i]['slot_index']
wear=L.load_asset(WEAR);assert isinstance(wear,u.Texture2D) and pkg(wear)==WEAR and not wear.get_editor_property('srgb') and wear.get_editor_property('compression_settings')==u.TextureCompressionSettings.TC_MASKS
made=[];created=set();t=u.AssetImportTask()
for k,v in dict(automated=True,save=False,replace_existing=False,filename=str(pngfile),destination_path=D,destination_name=TEX,factory=u.TextureFactory()).items():t.set_editor_property(k,v)
A.import_asset_tasks([t]);created.add(D+'/'+TEX);guard_dirty(created,'wood_texture_imported');assert {str(x).split('.')[0]for x in t.get_editor_property('imported_object_paths')}=={D+'/'+TEX}
tex=L.load_asset(D+'/'+TEX);assert isinstance(tex,u.Texture2D) and pkg(tex)==D+'/'+TEX;tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS);tex.set_editor_property('srgb',False)
fresh=u.AssetRegistryHelpers.create_asset_data(tex);tag=fresh.get_tag_value('Dimensions');tag=tag[1]if isinstance(tag,tuple)and len(tag)==2 and tag[0]else tag
source_ok=str(tag).strip().lower()=='512x512';srgb_ok=not tex.get_editor_property('srgb');mask_ok=tex.get_editor_property('compression_settings')==u.TextureCompressionSettings.TC_MASKS;u.log(f'RAVENWOOD_BT_HEAVY_TEXTURE_ACTUAL sourceDimensions={tag} sourceOK={int(source_ok)} srgbOK={int(srgb_ok)} maskOK={int(mask_ok)}');assert source_ok and srgb_ok and mask_ok;made.append(tex)
# Real old model has no nonwhite vertex colors; use artists' subdued constant
# pigments with one generic textile/wood/metal wear sample, no old VC reliance.
# Original six broad visual roles, intentionally less yellow, less glossy.
settings=(
 ((.028,.012,.006),0.,.78,.13,True),
 ((.014,.007,.004),0.,.85,.11,True),
 ((.012,.016,.019),.16,.74,.15,False),
 ((.025,.016,.007),.19,.76,.14,False),
 ((.008,.016,.013),.02,.82,.12,False),
 ((.020,.024,.027),.20,.69,.16,False),
)
report={}
for slot,n,(color,metal,rough,spec,iswood) in zip(SLOTS,NAMES,settings):
 material=A.create_asset(n,D,u.Material,u.MaterialFactoryNew());assert isinstance(material,u.Material) and pkg(material)==D+'/'+n;material.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE);material.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT);material.set_editor_property('two_sided',False)
 def node(cls,x,y):obj=E.create_material_expression(material,cls,x,y);assert obj;return obj
 def scalar(v,x,y):obj=node(u.MaterialExpressionConstant,x,y);obj.set_editor_property('r',v);return obj
 def wire(src,o,dst,i):assert E.connect_material_expressions(src,o,dst,i),(n,src,o,dst,i)
 def prop(obj,p):assert E.connect_material_property(obj,'',p)
 pig=node(u.MaterialExpressionConstant3Vector,-800,-400);pig.set_editor_property('constant',u.LinearColor(*color,1.))
 maptex=tex if iswood else wear;ts=node(u.MaterialExpressionTextureSample,-800,-100);ts.set_editor_property('texture',maptex);ts.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_MASKS)
 val=node(u.MaterialExpressionAdd,-570,-200);wire(ts,'G',val,'A');wire(scalar(.16 if iswood else .20,-800,120),'',val,'B')
 base=node(u.MaterialExpressionMultiply,-320,-350);wire(pig,'',base,'A');wire(val,'',base,'B');prop(base,MP.MP_BASE_COLOR)
 rm=node(u.MaterialExpressionMultiply,-570,220);wire(ts,'R',rm,'A');wire(scalar(.16,-800,240),'',rm,'B')
 ra=node(u.MaterialExpressionAdd,-320,180);wire(rm,'',ra,'A');wire(scalar(rough-.09,-570,350),'',ra,'B');prop(ra,MP.MP_ROUGHNESS);prop(scalar(metal,-320,420),MP.MP_METALLIC);prop(scalar(spec,-320,500),MP.MP_SPECULAR)
 for p in (MP.MP_EMISSIVE_COLOR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET):assert E.get_material_property_input_node(material,p) is None
 E.recompile_material(material);assert {pkg(a)for a in E.get_material_used_textures(material)}=={pkg(maptex)} and E.get_material_property_input_node(material,MP.MP_BASE_COLOR)==base
 created.add(D+'/'+n);made.append(material);guard_dirty(created,'material_'+n);report[slot]=dict(path=D+'/'+n,texture=pkg(maptex),color=color,metal=metal,rough=rough,spec=spec)
 u.log(f'RAVENWOOD_BT_HEAVY_FINISH_MATERIAL slot={slot} path={D}/{n} texture={pkg(maptex)} color={color} rough={rough} metal={metal}')
guard_old();guard_dirty(TARGETS,'presave');assert created==TARGETS and all(not file(p).exists()for p in TARGETS)
for a in made:assert pkg(a) in TARGETS and L.save_loaded_asset(a,False),pkg(a)
guard_dirty(set(),'postsave');guard_old();assert all(file(p).is_file()for p in TARGETS)
r=dict(version=m['version'],source_manifest_sha256=sha(P/'BT_Heavy_FinishManifest.json'),actual_audit_receipt_sha256=sha(audit_file),old_mesh_sha256=sha(file(OLD)),protected_old_package_hashes=protected,new_hashes={p:sha(file(p))for p in sorted(TARGETS)},material_mapping=report,meshChanged=False,saved_new_only=True)
(P/'UE_BT_Heavy_FinishReceipt.json').write_text(json.dumps(r,indent=2),encoding='utf-8');u.log('RAVENWOOD_BT_HEAVY_FINISH_APPLIED materials=6 textures=1 meshChanged=0 oldPackagesUnchanged=1 savedNewOnly=7')