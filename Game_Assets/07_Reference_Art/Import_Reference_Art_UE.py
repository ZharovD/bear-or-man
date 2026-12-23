
import json
from pathlib import Path
import unreal as u
root=Path(r'G:\Bear_or_man_UE59\Game_Assets\07_Reference_Art')
ref='/Game/Ravenwood/ReferenceArt'
asset=u.AssetToolsHelpers.get_asset_tools()
lib=u.EditorAssetLibrary
ed=u.MaterialEditingLibrary
def imp(file,dst,name,factory=None,options=None):
 key=dst+'/'+name
 if lib.does_asset_exist(key): return lib.load_asset(key)
 t=u.AssetImportTask()
 values=dict(automated=True,save=True,replace_existing=False,filename=str(file),destination_path=dst,destination_name=name)
 if factory is not None: values['factory']=factory
 if options is not None: values['options']=options
 for k,v in values.items(): t.set_editor_property(k,v)
 asset.import_asset_tasks([t])
 paths=list(t.get_editor_property('imported_object_paths'))
 x=lib.load_asset(key) or (lib.load_asset(paths[0]) if paths else None)
 assert x,(file,paths)
 return x

for entry in json.loads((root/'Canopies.json').read_text(encoding='utf-8')):
 name=entry['variant']
 old=lib.load_asset('/Game/Ravenwood/Meshes/'+entry['original'])
 assert isinstance(old,u.StaticMesh),entry
 opt=u.FbxImportUI()
 for k,v in dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH,import_mesh=True,import_materials=False,import_textures=False,import_as_skeletal=False).items(): opt.set_editor_property(k,v)
 s=opt.get_editor_property('static_mesh_import_data')
 s.set_editor_property('combine_meshes',True)
 s.set_editor_property('auto_generate_collision',False)
 s.set_editor_property('convert_scene_unit',True)
 s.set_editor_property('static_mesh_lod_group',u.Name('LargeProp'))
 mesh=imp(root/'FBX'/(name+'.fbx'),ref+'/CanopiesLOD',name,u.FbxFactory(),opt)
 assert isinstance(mesh,u.StaticMesh),name
 src=list(old.get_editor_property('static_materials'))
 dst=list(mesh.get_editor_property('static_materials'))
 assert len(src)==len(dst)==2,(name,len(src),len(dst))
 new_names=[]
 for i,slot in enumerate(dst):
  slotname=str(slot.get_editor_property('imported_material_slot_name')).lower()
  mat_kind=1 if 'needle' in slotname or 'foliage' in slotname or 'twig' in slotname else 0 if 'bark' in slotname else i
  mat=src[mat_kind].get_editor_property('material_interface')
  assert mat,name
  mesh.set_material(i,mat)
  new_names.append(mat.get_name())
 assert len(set(new_names))==2,(name,new_names)
 extent=mesh.get_bounds().box_extent
 prior=old.get_bounds().box_extent
 assert 0.90 < extent.z / prior.z < 1.15,(name,extent,prior)
 assert mesh.get_num_lods()>=4,(name,mesh.get_num_lods())
 u.log(f'RAVENWOOD_CANOPY_LODS {name} total={mesh.get_num_lods()} group=LargeProp')
 assert lib.save_loaded_asset(mesh,False),name
 u.log(f'RAVENWOOD_CANOPY_IMPORT {name} slots={new_names} extent_z={extent.z}')

for f in sorted((root/'Audio').glob('*.wav')):
 audio=imp(f,ref+'/Audio',f.stem,u.SoundFactory())
 assert isinstance(audio,u.SoundWave),f.name
 assert audio.get_name()==f.stem, f.name
 assert lib.save_loaded_asset(audio,False)
 u.log('RAVENWOOD_SFX_IMPORT '+f.stem)

tex={}
for file in sorted((root/'Ground').glob('*.jpg')):
 name='T_Ref_'+file.stem
 t=imp(file,ref+'/Ground',name,u.TextureFactory())
 assert isinstance(t,u.Texture2D),name
 suffix=file.stem.removeprefix('brown_mud_leaves_01_')
 if suffix=='nor_dx':
  t.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP)
  t.set_editor_property('srgb',False)
  t.set_editor_property('flip_green_channel',False)
 elif suffix=='rough':
  t.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS)
  t.set_editor_property('srgb',False)
 tex[suffix]=t
 assert lib.save_loaded_asset(t,False),name
assert set(tex)=={'diffuse','nor_dx','rough'},tex.keys()
old='/Game/Ravenwood/PhotoscanTextures/T_Scan_forest_leaves_02_'
matpath=ref+'/Ground/M_Raven_WetForestSoil'
m=lib.load_asset(matpath) or asset.create_asset('M_Raven_WetForestSoil',ref+'/Ground',u.Material,u.MaterialFactoryNew())
assert m
ed.delete_all_material_expressions(m)
def node(kind,x,y): return ed.create_material_expression(m,kind,x,y)
def wire(a,o,b,i): assert ed.connect_material_expressions(a,o,b,i),i
def prop(a,o,p): assert ed.connect_material_property(a,o,p),p
def vector(v,x,y):
 a=node(u.MaterialExpressionConstant3Vector,x,y);a.set_editor_property('constant',u.LinearColor(*v,1.0));return a
def number(v,x,y):
 a=node(u.MaterialExpressionConstant,x,y);a.set_editor_property('r',v);return a
def mul(a,o,b,p,x,y):
 z=node(u.MaterialExpressionMultiply,x,y);wire(a,o,z,'A');wire(b,p,z,'B');return z
def mix(a,o,b,p,x,y):
 z=node(u.MaterialExpressionLinearInterpolate,x,y);wire(a,o,z,'A');wire(b,p,z,'B');wire(blend,'R',z,'Alpha');return z
def uv(v,x,y):
 a=node(u.MaterialExpressionTextureCoordinate,x,y);a.set_editor_property('u_tiling',v);a.set_editor_property('v_tiling',v);return a
def sample(t,typ,uv_,x,y):
 a=node(u.MaterialExpressionTextureSample,x,y);a.set_editor_property('texture',t);a.set_editor_property('sampler_type',typ);wire(uv_,'',a,'Coordinates');return a
base_uv=uv(2.24,-1760,-600)
mud_uv=uv(3.35,-1760,-230)
blend=node(u.MaterialExpressionVertexColor,-910,-960)
COL=u.MaterialSamplerType.SAMPLERTYPE_COLOR; NOR=u.MaterialSamplerType.SAMPLERTYPE_NORMAL; MASK=u.MaterialSamplerType.SAMPLERTYPE_MASKS
leaf=sample(lib.load_asset(old+'diffuse'),COL,base_uv,-1500,-920)
mud=sample(tex['diffuse'],COL,mud_uv,-1500,-610)
leaf_tint=mul(leaf,'RGB',vector((.59,.66,.58),-1460,-740),'',-1150,-920)
mud_tint=mul(mud,'RGB',vector((.62,.65,.63),-1460,-440),'',-1150,-610)
prop(mix(leaf_tint,'',mud_tint,'',-650,-620),'',u.MaterialProperty.MP_BASE_COLOR)
leaf_n=sample(lib.load_asset(old+'nor_dx'),NOR,base_uv,-1500,-220)
mud_n=sample(tex['nor_dx'],NOR,mud_uv,-1500,30)
norm=mix(leaf_n,'RGB',mud_n,'RGB',-650,-170)
prop(norm,'',u.MaterialProperty.MP_NORMAL)
leaf_r=sample(lib.load_asset(old+'rough'),MASK,base_uv,-1450,300)
mud_r=sample(tex['rough'],MASK,mud_uv,-1450,505)
rough=mix(leaf_r,'R',mud_r,'R',-650,355)
scale=mul(rough,'',number(.36,-650,530),'',-390,360)
bias=node(u.MaterialExpressionAdd,-170,350);wire(scale,'',bias,'A');wire(number(.47,-402,558),'',bias,'B')
prop(bias,'',u.MaterialProperty.MP_ROUGHNESS)
prop(number(.23,-175,540),'',u.MaterialProperty.MP_SPECULAR)

assert lib.save_loaded_asset(m,False)
u.log('RAVENWOOD_REFERENCE_ART_READY')
