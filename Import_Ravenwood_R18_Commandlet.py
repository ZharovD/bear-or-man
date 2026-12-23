import unreal as u
from pathlib import Path
import math
base = Path(r'C:\Users\user\Documents\Ravenwood_Trees_20261215')
dest = '/Game/Ravenwood'
lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
meshes = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
matlib = u.MaterialEditingLibrary
def imp(file, sub, opts=None, factory=None):
    target = f'{dest}/{sub}'
    existing = lib.load_asset(f'{target}/{file.stem}') if lib.does_asset_exist(f'{target}/{file.stem}') else None
    if existing:
        return existing
    t = u.AssetImportTask()
    for k,v in dict(filename=file.as_posix(),destination_path=target,destination_name=file.stem,automated=True,replace_existing=False,save=True).items():
        t.set_editor_property(k,v)
    if opts: t.set_editor_property('options',opts)
    if factory: t.set_editor_property('factory',factory)
    tools.import_asset_tasks([t])
    return lib.load_asset(f'{target}/{file.stem}')
tex = {}
for src in sorted((base/'Textures').glob('*.png')):
    t = imp(src,'Textures',factory=u.TextureFactory())
    assert isinstance(t,u.Texture2D), src
    if src.stem.endswith('_Normal'):
        t.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property('srgb',False)
        t.set_editor_property('flip_green_channel',True)
    if src.stem.endswith('_RGBA'):
        t.set_editor_property('compression_no_alpha',False)
        t.set_editor_property('srgb',True)
    lib.save_loaded_asset(t,False)
    tex[src.stem]=t
mats={}
def make_material(name,color_tex,normal_tex=None,foliage=False):
    path=f'{dest}/Materials'
    m=lib.load_asset(f'{path}/{name}') if lib.does_asset_exist(f'{path}/{name}') else tools.create_asset(name,path,u.Material,u.MaterialFactoryNew())
    matlib.delete_all_material_expressions(m)
    m.set_editor_property('two_sided',foliage)
    m.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED if foliage else u.BlendMode.BLEND_OPAQUE)
    def sample(texname,y,normal=False):
        n=matlib.create_material_expression(m,u.MaterialExpressionTextureSample,-440,y)
        n.set_editor_property('texture',tex[texname])
        n.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_NORMAL if normal else u.MaterialSamplerType.SAMPLERTYPE_COLOR)
        return n
    c=sample(color_tex,-100)
    assert matlib.connect_material_property(c,'RGB',u.MaterialProperty.MP_BASE_COLOR)
    if foliage:
        assert matlib.connect_material_property(c,'A',u.MaterialProperty.MP_OPACITY_MASK)
    if normal_tex:
        assert matlib.connect_material_property(sample(normal_tex,330,True),'RGB',u.MaterialProperty.MP_NORMAL)
    r=matlib.create_material_expression(m,u.MaterialExpressionConstant,-320,190)
    r.set_editor_property('r',0.84 if foliage else 0.88)
    assert matlib.connect_material_property(r,'',u.MaterialProperty.MP_ROUGHNESS)
    lib.save_loaded_asset(m,False)
    mats[name]=m
for k in ('Pine','Spruce','Deadwood'):
    make_material('M_Bark_'+k,f'T_{k}_Bark_BaseColor',f'T_{k}_Bark_Normal')
for k in ('Pine','Spruce','Fir'):
    make_material('M_Needles_'+k,f'T_{k}_Needles_RGBA',foliage=True)
for src in sorted((base/'FBX').glob('*.fbx')):
    opts=u.FbxImportUI()
    for k,v in dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH,import_mesh=True,import_materials=False,import_textures=False,import_as_skeletal=False).items():
        opts.set_editor_property(k,v)
    d=opts.get_editor_property('static_mesh_import_data')
    for k,v in dict(combine_meshes=True,auto_generate_collision=False,generate_lightmap_u_vs=False,convert_scene=True,convert_scene_unit=True).items():
        if k not in ('generate_lightmap_u_vs',): d.set_editor_property(k,v)
    mesh=imp(src,'Meshes',opts,u.FbxFactory())
    assert isinstance(mesh,u.StaticMesh),src
    lod=base/'LOD1'/(src.stem+'_LOD1.fbx')
    if mesh.get_num_lods()<2:
        try:
            if meshes: meshes.import_lod(mesh,1,lod.as_posix())
        except Exception as e: u.log_warning(f'RAVENWOOD LOD {src.stem}: {e}')
    slots=mesh.get_editor_property('static_materials')
    needles='Pine' if 'Pine' in src.stem else ('Fir' if 'Fir' in src.stem else 'Spruce')
    bark='Deadwood' if 'Snag' in src.stem else ('Pine' if 'Pine' in src.stem else 'Spruce')
    assert len(slots)==(1 if 'Snag' in src.stem else 2), (src,len(slots))
    for ix,slot in enumerate(slots):
        tag=str(slot.get_editor_property('imported_material_slot_name')).lower()
        is_needles='needle' in tag or ('bark' not in tag and ix==1)
        mesh.set_material(ix,mats['M_Needles_'+needles if is_needles else 'M_Bark_'+bark])
    bounds=mesh.get_bounds()
    assert 1800 < bounds.box_extent.z*2 < 5000,(src,bounds)
    assert abs(bounds.origin.z-bounds.box_extent.z)<60,(src,bounds)
    lib.save_loaded_asset(mesh,False)
    u.log(f'RAVENWOOD MESH {src.stem} height={bounds.box_extent.z*2:.1f} lods={mesh.get_num_lods()} slots={len(slots)}')
u.log('RAVENWOOD IMPORT COMPLETE')

import json
from pathlib import Path
if not (Path(r'G:\Bear_or_man_UE59')/'R18_Materials.json').exists():
    raise RuntimeError('R18 export not ready')
r18 = Path(r'G:\Bear_or_man_UE59')
opts=u.FbxImportUI()
for k,v in dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH,import_mesh=True,import_materials=False,import_textures=False,import_as_skeletal=False).items():
    opts.set_editor_property(k,v)
d=opts.get_editor_property('static_mesh_import_data')
for k,v in dict(combine_meshes=True,auto_generate_collision=False,convert_scene=True,convert_scene_unit=True).items():
    d.set_editor_property(k,v)
flash=imp(r18/'SM_R18_Flashlight.fbx','Props',opts,u.FbxFactory())
assert isinstance(flash,u.StaticMesh)
r18_defs={x['name']:x for x in json.loads((r18/'R18_Materials.json').read_text(encoding='utf-8'))}
r18_mats={}
for ix,slot in enumerate(flash.get_editor_property('static_materials')):
    k=str(slot.get_editor_property('imported_material_slot_name'))
    if k not in r18_defs: k=str(slot.get_editor_property('material_slot_name'))
    s=r18_defs.get(k)
    assert s,(k,list(r18_defs))
    path=f'{dest}/Materials'
    m=lib.load_asset(f'{path}/{k}') if lib.does_asset_exist(f'{path}/{k}') else tools.create_asset(k,path,u.Material,u.MaterialFactoryNew())
    matlib.delete_all_material_expressions(m)
    c=matlib.create_material_expression(m,u.MaterialExpressionConstant3Vector,-440,-70)
    color=s['color']
    if 'Optical glass' in s['label']:
        color=[0.060,0.095,0.115,1.0]
    c.set_editor_property('constant',u.LinearColor(*color))
    assert matlib.connect_material_property(c,'',u.MaterialProperty.MP_BASE_COLOR)
    for h,v,pin in [(90,s['metal'],u.MaterialProperty.MP_METALLIC),(230,s['rough'],u.MaterialProperty.MP_ROUGHNESS)]:
        n=matlib.create_material_expression(m,u.MaterialExpressionConstant,-320,h)
        n.set_editor_property('r',v)
        assert matlib.connect_material_property(n,'',pin)
    lib.save_loaded_asset(m,False)
    flash.set_material(ix,m)
bounds=flash.get_bounds()
u.log(f'RAVENWOOD FLASHLIGHT bounds={bounds.box_extent} origin={bounds.origin} slots={len(flash.get_editor_property("static_materials"))}')
assert 6 < max(bounds.box_extent.x,bounds.box_extent.y) < 14, bounds
assert bounds.box_extent.z < 5, bounds
lib.save_loaded_asset(flash,False)
u.log('RAVENWOOD R18 COMPLETE')

lib.make_directory('/Game/Ravenwood/Maps')
map_path='/Game/Ravenwood/Maps/DeepForest'
levels=u.get_editor_subsystem(u.LevelEditorSubsystem)
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
if not lib.does_asset_exist(map_path):
    if levels:
        assert levels.new_level(map_path)
    else:
        world=u.EditorLoadingAndSavingUtils.new_blank_map(False)
        assert world
        assert u.EditorLoadingAndSavingUtils.save_map(world,map_path)
    if actors is None:
        u.log('RAVENWOOD MAP COMPLETE')
        raise SystemExit(0)
    for a in list(actors.get_all_level_actors()):
        if isinstance(a,(u.Light,u.SkyLight,u.SkyAtmosphere,u.ExponentialHeightFog,u.VolumetricCloud)):
            actors.destroy_actor(a)
    start=actors.spawn_actor_from_class(u.PlayerStart,u.Vector(0,0,110),u.Rotator())
    assert start
    assert levels.save_current_level()
u.log('RAVENWOOD MAP COMPLETE')

