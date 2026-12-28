"""Darker bramble surface V2 from actual two-seed near review. Only four isolated DH packages; original mesh unchanged."""
import unreal as u,json,hashlib,shutil
from pathlib import Path
D=Path(__file__).parent;R=next(p for p in D.parents if(p/'Bear_or_man.uproject').is_file());S=D/'CandidateV2';C=R/'Content';L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;A=u.AssetToolsHelpers.get_asset_tools();MP=u.MaterialProperty
receipt=D/'DH_UE_Save_Receipt.json';old=json.loads(receipt.read_text());m=json.loads((S/'DH_Texture_Manifest.json').read_text());base='/Game/Ravenwood/ReferenceArt/BrambleSurface_DH';mpath='/Game/Ravenwood/ForestFloor/Meshes/SM_Understory_Bramble'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();file=lambda p:C/(p[6:]+'.uasset');pkg=lambda a:a.get_path_name().partition('.')[0]if a else None
assert len(old['assets'])==8 and old['slotsReassigned']==11 and old['geometrySHA256']=='e0a3c6db8d9b03c1ed37ec598336c7f98bb433e533f943875c51e82ac1b1fabc'
assert all(sha(file(p))==h for p,h in old['assets'].items()) and sha(file(mpath))==old['meshNew'];assert all(sha(S/n)==h for n,h in m['files'].items()) and m['version']=='DH_BRAMBLE_V2_DARKER' and .018<m['normalXYRMS']<.027
changed={};dirty=set()
def guard():
 assert sha(file(mpath))==old['meshNew'] and all(sha(file(p))==h for p,h in old['protected'].items())
 actual={str(x.get_name())for x in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()};assert actual==dirty and not u.EditorLoadingAndSavingUtils.get_dirty_map_packages(),(actual,dirty)
guard();B=D/'V1PackageBackup';assert not B.exists();B.mkdir()
for p,h in old['assets'].items():
 backup=B/file(p).name;shutil.copyfile(file(p),backup);assert sha(backup)==h
shutil.copyfile(receipt,B/'DH_UE_Save_Receipt_V1.json')
for name,is_normal in [('T_DH_BramblePigment',False),('T_DH_BrambleNormal_GL',True)]:
 path=base+'/'+name;task=u.AssetImportTask()
 for k,v in dict(automated=True,save=False,replace_existing=True,replace_existing_settings=False,filename=str(S/(name+'.png')),destination_path=base,destination_name=name,factory=u.TextureFactory()).items():task.set_editor_property(k,v)
 A.import_asset_tasks([task]);assert {str(x).split('.')[0]for x in task.get_editor_property('imported_object_paths')}=={path}
 tex=L.load_asset(path);assert isinstance(tex,u.Texture2D)
 tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP if is_normal else u.TextureCompressionSettings.TC_MASKS);tex.set_editor_property('srgb',False);tex.set_editor_property('flip_green_channel',is_normal)
 dirty.add(path);changed[path]=tex;guard()
props=(MP.MP_BASE_COLOR,MP.MP_NORMAL,MP.MP_ROUGHNESS,MP.MP_SPECULAR,MP.MP_METALLIC,MP.MP_WORLD_POSITION_OFFSET,MP.MP_SUBSURFACE_COLOR,MP.MP_OPACITY,MP.MP_OPACITY_MASK,MP.MP_EMISSIVE_COLOR,MP.MP_PIXEL_DEPTH_OFFSET)
updates={'M_DH_Bramble_twigs':(.045,.038,.030),'M_DH_Bramble_veins':(.032,.040,.012)}
for row in old['materialDetails']:
 path=row['new'];name=path.rsplit('/',1)[1]
 if name not in updates:continue
 mat=L.load_asset(path);assert isinstance(mat,u.Material);roots={p:E.get_material_property_input_node(mat,p)for p in props};b=roots[MP.MP_BASE_COLOR]
 direct=[v for v in E.get_inputs_for_material_expression(mat,b)if isinstance(v,u.MaterialExpressionConstant3Vector)];assert len(direct)==1
 c=direct[0];prev=c.get_editor_property('constant');expected=row['tintNew'];assert max(abs(a-v)for a,v in zip((prev.r,prev.g,prev.b),expected))<.0001
 wpo=roots[MP.MP_WORLD_POSITION_OFFSET];was=hashlib.sha256(wpo.get_editor_property('code').encode()).hexdigest()if wpo else None;assert was==row['wpoSHA256']
 c.set_editor_property('constant',u.LinearColor(*updates[name],1.0));E.recompile_material(mat);assert all(E.get_material_property_input_node(mat,p)==v for p,v in roots.items());assert (hashlib.sha256(wpo.get_editor_property('code').encode()).hexdigest()if wpo else None)==was
 row['v1Tint']=row['tintNew'];row['tintNew']=updates[name];dirty.add(path);changed[path]=mat;guard()
assert set(changed)=={base+'/'+n for n in ('T_DH_BramblePigment','T_DH_BrambleNormal_GL','M_DH_Bramble_twigs','M_DH_Bramble_veins')};guard();assert all(sha(file(p))==h for p,h in old['assets'].items())
for p,a in changed.items():assert L.save_loaded_asset(a,False) and sha(file(p))!=old['assets'][p],p
dirty.clear();guard();out=dict(old);out['assets']={p:sha(file(p))for p in old['assets']};out['version']='V2_murky_bramble';out['v1AssetSHA256']=old['assets'];out['textureManifestSHA256']=sha(S/'DH_Texture_Manifest.json');out['changedOnly']=sorted(changed);receipt.write_text(json.dumps(out,indent=2));(D/'DH_UE_Save_Receipt_V2.json').write_text(json.dumps(out,indent=2));u.log('RAVEN_DH_V2_SAVE_PASS '+json.dumps(out))