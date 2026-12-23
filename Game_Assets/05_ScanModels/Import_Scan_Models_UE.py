import unreal as u,json
from pathlib import Path
src=Path(r'G:\Bear_or_man_UE59\Game_Assets\05_ScanModels')
data=json.loads((src/'Scan_Props_Manifest.json').read_text(encoding='utf-8'))
assert len(data)==11
base='/Game/Ravenwood/ScanProps'
lib=u.EditorAssetLibrary
asset=u.AssetToolsHelpers.get_asset_tools()
ed=u.MaterialEditingLibrary
def imp(f,path,key,factory=None,opts=None):
    k=path+'/'+key
    if lib.does_asset_exist(k): return lib.load_asset(k)
    t=u.AssetImportTask()
    for a,v in dict(automated=True,save=True,replace_existing=False,filename=f.as_posix(),destination_path=path,destination_name=key).items():
        t.set_editor_property(a,v)
    if factory: t.set_editor_property('factory',factory)
    if opts: t.set_editor_property('options',opts)
    asset.import_asset_tasks([t])
    return lib.load_asset(k)
def tex(m,fn,name,y,mode):
    t=imp(fn,base+'/Textures',name,u.TextureFactory())
    assert isinstance(t,u.Texture2D),fn
    if mode=='normal':
        t.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property('srgb',False)
        t.set_editor_property('flip_green_channel',True)
    if mode=='mask':
        t.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property('srgb',False)
    assert lib.save_loaded_asset(t,False)
    n=ed.create_material_expression(m,u.MaterialExpressionTextureSample,-900,y)
    n.set_editor_property('texture',t)
    n.set_editor_property('sampler_type',{'normal':u.MaterialSamplerType.SAMPLERTYPE_NORMAL,'mask':u.MaterialSamplerType.SAMPLERTYPE_MASKS,'rgb':u.MaterialSamplerType.SAMPLERTYPE_COLOR}[mode])
    return n
def node(m,t,x,y): return ed.create_material_expression(m,t,x,y)
def wire(a,o,b,i): assert ed.connect_material_expressions(a,o,b,i)
def prop(n,p,o=''): assert ed.connect_material_property(n,o,p),p
def scalar(m,k,x,y):
    n=node(m,u.MaterialExpressionConstant,x,y);n.set_editor_property('r',k);return n
palette={}
for key,asset_id,tint in [('Fallen','dead_tree_trunk_02',(.78,.76,.68)),('Fern','fern_02',(.64,.74,.56)),('MossRock','rock_moss_set_01',(.78,.78,.70))]:
    name='M_Scan_'+key
    path=base+'/Materials'
    m=lib.load_asset(path+'/'+name) if lib.does_asset_exist(path+'/'+name) else asset.create_asset(name,path,u.Material,u.MaterialFactoryNew())
    ed.delete_all_material_expressions(m)
    m.set_editor_property('used_with_instanced_static_meshes',True)
    m.set_editor_property('two_sided',key=='Fern')
    if key=='Fern':
        m.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED)
        m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    files=src/asset_id/'textures'
    c=tex(m,files/(asset_id+'_diff_1k.jpg'),'T_'+key+'_Color',-490,'rgb')
    n=tex(m,files/(asset_id+'_nor_gl_1k.jpg'),'T_'+key+'_Normal',-90,'normal')
    roughfile=files/(asset_id+('_rough_1k.jpg' if key=='MossRock' else '_arm_1k.jpg'))
    r=tex(m,roughfile,'T_'+key+'_RoughMask',310,'mask')
    hue=node(m,u.MaterialExpressionConstant3Vector,-590,-300);hue.set_editor_property('constant',u.LinearColor(*tint,1))
    color=node(m,u.MaterialExpressionMultiply,-320,-480);wire(c,'RGB',color,'A');wire(hue,'',color,'B')
    prop(color,u.MaterialProperty.MP_BASE_COLOR)
    prop(n,u.MaterialProperty.MP_NORMAL,'RGB')
    prop(r,u.MaterialProperty.MP_ROUGHNESS,'R' if key=='MossRock' else 'G')
    prop(scalar(m,.19,-240,90),u.MaterialProperty.MP_SPECULAR)
    if key=='Fern':
        mask=tex(m,next(files.glob('fern_mask.*')),'T_Fern_Alpha',680,'mask')
        prop(mask,u.MaterialProperty.MP_OPACITY_MASK,'R')
        sub=node(m,u.MaterialExpressionMultiply,-280,390);wire(color,'',sub,'A');wire(scalar(m,.33,-520,430),'',sub,'B')
        prop(sub,u.MaterialProperty.MP_SUBSURFACE_COLOR)
    assert lib.save_loaded_asset(m,False)
    palette[asset_id]=m
for entry in data:
    name=entry['name']; opts=u.FbxImportUI()
    for k,v in dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH,import_mesh=True,import_materials=False,import_textures=False,import_as_skeletal=False).items():
        opts.set_editor_property(k,v)
    opts.get_editor_property('static_mesh_import_data').set_editor_property('combine_meshes',True)
    opts.get_editor_property('static_mesh_import_data').set_editor_property('auto_generate_collision',False)
    opts.get_editor_property('static_mesh_import_data').set_editor_property('convert_scene_unit',True)
    mesh=imp(src/'UE_FBX'/(name+'.fbx'),base+'/Meshes',name,u.FbxFactory(),opts)
    assert isinstance(mesh,u.StaticMesh),name
    assert len(mesh.get_editor_property('static_materials'))==1,name
    mesh.set_material(0,palette[entry['asset']])
    if not name.startswith('SM_Scan_Fern_'):
        body=mesh.get_editor_property('body_setup')
        assert body
        body.set_editor_property('collision_trace_flag',u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    assert lib.save_loaded_asset(mesh,False)
    u.log(f'RAVENWOOD_PROP_MESH {name} tris={entry["tris"]} bounds={mesh.get_bounds().box_extent}')
u.log('RAVENWOOD_SCAN_PROPS_IMPORTED')

