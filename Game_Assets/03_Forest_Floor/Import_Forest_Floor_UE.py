import unreal as u
import re
from pathlib import Path
src=Path(r'G:\Bear_or_man_UE59\Game_Assets\03_Forest_Floor\FBX')
root='/Game/Ravenwood/ForestFloor'
lib=u.EditorAssetLibrary
asset=u.AssetToolsHelpers.get_asset_tools()
ed=u.MaterialEditingLibrary
palette={}
def load(path): return lib.load_asset(path)
def material(key,color,rough=.85,base=None,normal=None,two=False):
    p=root+'/Materials'
    m=load(p+'/'+key) if lib.does_asset_exist(p+'/'+key) else asset.create_asset(key,p,u.Material,u.MaterialFactoryNew())
    ed.delete_all_material_expressions(m)
    m.set_editor_property('two_sided',two)
    m.set_editor_property('used_with_instanced_static_meshes',True)
    c=ed.create_material_expression(m,u.MaterialExpressionConstant3Vector,-480,-40)
    c.set_editor_property('constant',u.LinearColor(*color,1))
    output=c
    def ts(file,y,normal=False):
        cmd=ed.create_material_expression(m,u.MaterialExpressionTextureSample,-480,y)
        tex=load('/Game/StarterContent/Textures/'+file)
        assert tex,file
        cmd.set_editor_property('texture',tex)
        cmd.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_NORMAL if normal else u.MaterialSamplerType.SAMPLERTYPE_COLOR)
        return cmd
    if base:
        t=ts(base,-320)
        mul=ed.create_material_expression(m,u.MaterialExpressionMultiply,-130,-140)
        assert ed.connect_material_expressions(c,'',mul,'A')
        assert ed.connect_material_expressions(t,'RGB',mul,'B')
        output=mul
    assert ed.connect_material_property(output,'',u.MaterialProperty.MP_BASE_COLOR)
    if normal:
        n=ts(normal,220,True)
        assert ed.connect_material_property(n,'RGB',u.MaterialProperty.MP_NORMAL)
    k=ed.create_material_expression(m,u.MaterialExpressionConstant,-155,160)
    k.set_editor_property('r',rough)
    assert ed.connect_material_property(k,'',u.MaterialProperty.MP_ROUGHNESS)
    assert lib.save_loaded_asset(m,False)
    palette[key]=m
material('M_Floor_DampSoil',(.155,.105,.065),.94,'T_Ground_Gravel_D','T_Ground_Gravel_N')
material('M_Floor_ClayBank',(.41,.225,.115),.90,'T_Rock_Sandstone_D','T_Rock_Sandstone_N')
material('M_Floor_Moss',(.41,.57,.29),.94,'T_ground_Moss_D','T_Ground_Moss_N')
material('M_Floor_Humus',(.81,.90,.70),.94,'T_ground_Moss_D','T_Ground_Moss_N')
material('M_Floor_SplitWood',(.56,.37,.22),.89,'T_Wood_Pine_D','T_Wood_Pine_N')
material('M_Floor_Shale',(.44,.48,.43),.91,'T_Rock_Slate_D','T_Rock_Slate_N')
material('M_Floor_Litter',(.118,.042,.012),.92,two=True)
for k,c in dict(lime=(.074,.146,.027),forest=(.048,.101,.023),shade=(.025,.060,.015),autumn=(.122,.067,.017),veins=(.081,.103,.025)).items():
    material('M_Floor_Leaf_'+k,c,.67,two=True)
palette['bark_spruce']=load('/Game/Ravenwood/Materials/M_Bark_Spruce')
palette['bark_deadwood']=load('/Game/Ravenwood/Materials/M_Bark_Deadwood')
palette['bark_pine']=load('/Game/Ravenwood/Materials/M_Bark_Pine')
def pick(slot):
    t=re.sub('[^a-z0-9]+','_',slot.lower())
    aliases={'bark_spruce':'bark_spruce','bark_deadwood':'bark_deadwood','bark_pine':'bark_pine',
        'damp_exposed_loam':'M_Floor_DampSoil','ochre_roots':'M_Floor_ClayBank',
        'forest_humus':'M_Floor_Humus','mixed_emerald':'M_Floor_Moss','torn_fibrous':'M_Floor_SplitWood',
        'grey_shale':'M_Floor_Shale','copper_dead_leaves':'M_Floor_Litter',
        'lime_tips':'M_Floor_Leaf_lime','forest_green':'M_Floor_Leaf_forest',
        'shade_green':'M_Floor_Leaf_shade','autumn_bronze':'M_Floor_Leaf_autumn','soft_veins':'M_Floor_Leaf_veins'}
    for part,key in aliases.items():
        if part in t:
            return palette[key]
    raise ValueError(f'Unexpected slot {slot} ({t})')
for file in sorted(src.glob('SM_*.fbx')):
    path=root+'/Meshes'
    target=path+'/'+file.stem
    mesh=load(target) if lib.does_asset_exist(target) else None
    if not mesh:
        task=u.AssetImportTask()
        opts=u.FbxImportUI()
        for k,v in dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH,import_mesh=True,import_materials=False,import_textures=False,import_as_skeletal=False).items():
            opts.set_editor_property(k,v)
        d=opts.get_editor_property('static_mesh_import_data')
        for k,v in dict(combine_meshes=True,auto_generate_collision=False,convert_scene=True,convert_scene_unit=True).items():
            d.set_editor_property(k,v)
        for k,v in dict(automated=True,save=True,replace_existing=False,filename=file.as_posix(),destination_path=path,destination_name=file.stem,factory=u.FbxFactory(),options=opts).items():
            task.set_editor_property(k,v)
        asset.import_asset_tasks([task])
        mesh=load(target)
    assert isinstance(mesh,u.StaticMesh),file
    slots=mesh.get_editor_property('static_materials')
    for ix,m in enumerate(slots):
        tag=str(m.get_editor_property('imported_material_slot_name'))
        mat=pick(tag)
        assert mat,tag
        mesh.set_material(ix,mat)
    b=mesh.get_bounds()
    if 'Terrain' in file.stem or 'Fallen' in file.stem:
        body=mesh.get_editor_property('body_setup')
        assert body is not None,mesh
        flag=u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
        body.set_editor_property('collision_trace_flag',flag)
        assert body.get_editor_property('collision_trace_flag')==flag
    assert lib.save_loaded_asset(mesh,False),target
    u.log(f'FLOOR_MESH {file.stem} slots={len(slots)} bounds={b.box_extent} origin={b.origin}')
u.log('FLOOR_IMPORT_COMPLETE')

