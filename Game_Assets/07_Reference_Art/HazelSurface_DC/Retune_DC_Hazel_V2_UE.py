"""Refine only the six DC V1 candidate packages after actual near-frame visual review."""
import unreal as u,json,hashlib,shutil
from pathlib import Path
D=Path(__file__).parent;R=next(p for p in D.parents if(p/'Bear_or_man.uproject').is_file());S=D/'CandidateV2';C=R/'Content';L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;A=u.AssetToolsHelpers.get_asset_tools();MP=u.MaterialProperty
old=json.loads((D/'DC_UE_Save_Receipt.json').read_text());m=json.loads((S/'DC_Texture_Manifest.json').read_text());base='/Game/Ravenwood/ReferenceArt/HazelSurface_DC';mpath='/Game/Ravenwood/ForestFloor/Meshes/SM_Understory_Hazel'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();file=lambda p:C/(p[6:]+'.uasset');pkg=lambda a:a.get_path_name().partition('.')[0]if a else None
assert all(sha(file(p))==h for p,h in old['assets'].items()) and sha(file(mpath))==old['meshNew'];assert all(sha(S/n)==h for n,h in m['files'].items()) and m['version']=='DC_HAZEL_V2_DARKER' and .02<m['normalXYRMS']<.03
dirty=set();def_guard=lambda:None
def guard():
 assert sha(file(mpath))==old['meshNew'] and all(sha(file(p))==h for p,h in old['protected'].items())
 actual={str(x.get_name())for x in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()};assert actual==dirty and not u.EditorLoadingAndSavingUtils.get_dirty_map_packages(),(actual,dirty)
guard();B=D/'V1PackageBackup';assert not B.exists();B.mkdir()
for p,h in old['assets'].items():backup=B/file(p).name;shutil.copyfile(file(p),backup);assert sha(backup)==h
shutil.copyfile(D/'DC_UE_Save_Receipt.json',B/'DC_UE_Save_Receipt_V1.json')
changed={}
for name,is_normal in [('T_DC_HazelPigment',False),('T_DC_HazelNormal_GL',True)]:
 path=base+'/'+name;task=u.AssetImportTask()
 for k,v in dict(automated=True,save=False,replace_existing=True,replace_existing_settings=False,filename=str(S/(name+'.png')),destination_path=base,destination_name=name,factory=u.TextureFactory()).items():task.set_editor_property(k,v)
 A.import_asset_tasks([task]);assert {str(x).split('.')[0]for x in task.get_editor_property('imported_object_paths')}=={path}
 tex=L.load_asset(path);assert isinstance(tex,u.Texture2D)
 tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP if is_normal else u.TextureCompressionSettings.TC_MASKS);tex.set_editor_property('srgb',False);tex.set_editor_property('flip_green_channel',is_normal)
 dirty.add(path);changed[path]=tex;guard()
props=(MP.MP_BASE_COLOR,MP.MP_NORMAL,MP.MP_ROUGHNESS,MP.MP_SPECULAR,MP.MP_METALLIC,MP.MP_WORLD_POSITION_OFFSET,MP.MP_SUBSURFACE_COLOR,MP.MP_OPACITY,MP.MP_OPACITY_MASK,MP.MP_EMISSIVE_COLOR,MP.MP_PIXEL_DEPTH_OFFSET)
for row in old['materialDetails']:
 path=row['new'];mat=L.load_asset(path);assert isinstance(mat,u.Material)
 roots={p:E.get_material_property_input_node(mat,p)for p in props};node=roots[MP.MP_BASE_COLOR];wpo=roots[MP.MP_WORLD_POSITION_OFFSET];assert node.get_editor_property('description')=='DC_HAZEL_PIGMENT_NO_BANDS' and hashlib.sha256(wpo.get_editor_property('code').encode()).hexdigest()==row['wpoSHA256']
 code=node.get_editor_property('code');assert code.count('float3(0.413,0.381,0.373)')==1
 node.set_editor_property('code',code.replace('float3(0.413,0.381,0.373)','float3(0.327,0.280,0.302)'))
 E.recompile_material(mat);assert all(E.get_material_property_input_node(mat,p)==v for p,v in roots.items());assert hashlib.sha256(wpo.get_editor_property('code').encode()).hexdigest()==row['wpoSHA256'];dirty.add(path);changed[path]=mat;guard()
assert set(changed)==set(old['assets']);guard();assert all(sha(file(p))==h for p,h in old['assets'].items())
for p,a in changed.items():assert L.save_loaded_asset(a,False) and sha(file(p))!=old['assets'][p],p
dirty.clear();guard();out=dict(old);out['assets']={p:sha(file(p))for p in changed};out['version']='V2_murky_hazel';out['v1AssetSHA256']=old['assets'];out['textureManifestSHA256']=sha(S/'DC_Texture_Manifest.json');(D/'DC_UE_Save_Receipt_V2.json').write_text(json.dumps(out,indent=2));u.log('RAVEN_DC_V2_SAVE_PASS '+json.dumps(out))
