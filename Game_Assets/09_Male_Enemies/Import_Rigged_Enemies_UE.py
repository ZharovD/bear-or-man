import unreal as u,json,re,math,os
from pathlib import Path
src=Path(r'G:\Bear_or_man_UE59\Game_Assets\09_Male_Enemies')
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
matlib=u.MaterialEditingLibrary
# Legacy full NPC rebuild. Existing meshes/clips/materials are a working
# integrated project now; this importer deletes and replaces material graphs.
# Use targeted animation, geometry, material and root repair scripts instead.
# Full replacement is intentionally allowed after making a verified backup and
# consciously opting in; it is NOT a normal update workflow.
NPC_IDS=('CH_Tall_Ranger','CH_Broad_Craftsman','CH_Average_Traveler')
existing=[ident for ident in NPC_IDS if lib.does_asset_exist('/Game/Ravenwood/Enemies/'+ident+'/'+ident)]
if existing and os.environ.get('RAVENWOOD_ALLOW_FULL_NPC_REIMPORT')!='1':
    raise RuntimeError('Existing NPC assets detected; full reimport would reset verified materials and clips. Read AGENTS.md and DEEPSEEK_START_HERE.md, use the targeted import scripts, or intentionally set RAVENWOOD_ALLOW_FULL_NPC_REIMPORT=1 after backup.')
def props(obj,kw):
    for k,v in kw.items(): obj.set_editor_property(k,v)
def task(file,dest,name,opts):
    t=u.AssetImportTask()
    props(t,dict(filename=str(file),destination_path=dest,destination_name=name,automated=True,replace_existing=True,save=True,options=opts,factory=u.FbxFactory()))
    tools.import_asset_tasks([t])
    return [lib.load_asset(p) for p in t.get_editor_property('imported_object_paths')]
def colmat(name,color,dest):
    clean=re.sub(r'[^A-Za-z0-9_]+','_',name)
    path=dest+'/M_'+clean
    m=lib.load_asset(path) if lib.does_asset_exist(path) else tools.create_asset('M_'+clean,dest,u.Material,u.MaterialFactoryNew())
    matlib.delete_all_material_expressions(m)
    col=matlib.create_material_expression(m,u.MaterialExpressionConstant3Vector,-250,0)
    col.set_editor_property('constant',u.LinearColor(*color))
    matlib.connect_material_property(col,'RGB',u.MaterialProperty.MP_BASE_COLOR)
    r=matlib.create_material_expression(m,u.MaterialExpressionConstant,-250,200);r.set_editor_property('r',.83)
    matlib.connect_material_property(r,'',u.MaterialProperty.MP_ROUGHNESS)
    m.set_editor_property('used_with_skeletal_mesh',True);lib.save_loaded_asset(m,False)
    return m
for id in ('CH_Tall_Ranger','CH_Broad_Craftsman','CH_Average_Traveler'):
    folder=src/id;dest='/Game/Ravenwood/Enemies/'+id
    opts=u.FbxImportUI()
    props(opts,dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH,import_mesh=True,import_as_skeletal=True,import_animations=False,import_materials=False,import_textures=False,create_physics_asset=False))
    props(opts.get_editor_property('skeletal_mesh_import_data'),dict(convert_scene=True,convert_scene_unit=True,import_uniform_scale=1.0))
    assets=task(folder/(id+'.fbx'),dest,id,opts)
    mesh=next((x for x in assets if isinstance(x,u.SkeletalMesh)),None)
    assert mesh,id
    skel=mesh.get_editor_property('skeleton')
    assert skel,id
    lib.save_loaded_asset(skel,False)
    # Assign matte colors from the original artist's Blender palette.
    colors=json.loads((folder/'Materials.json').read_text())
    norm=lambda s:re.sub('[^a-z0-9]','',s.lower())
    mapping={norm(k):(k,v) for k,v in colors.items()}
    materials=mesh.get_editor_property('materials')
    for slot in materials:
        tag=str(slot.get_editor_property('material_slot_name'));normtag=norm(tag)
        match=mapping.get(normtag)
        if not match:
            candidates=[kv for k,kv in mapping.items() if k in normtag or normtag in k]
            match=candidates[0] if candidates else (tag,[.09,.075,.064,1])
        slot.set_editor_property('material_interface',colmat(*match,dest+'/Materials'))
    mesh.set_editor_property('materials',materials);lib.save_loaded_asset(mesh,False)
    u.log(f'RAVEN_HUMAN_MESH {id} {mesh.get_path_name()} slots={len(materials)} skeleton={skel.get_path_name()}')
    for clip in ('Idle','Walk','Run','Attack'):
        name=id+'_'+clip
        opts=u.FbxImportUI()
        props(opts,dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION,import_mesh=False,import_as_skeletal=True,import_animations=True,import_materials=False,import_textures=False,skeleton=skel))
        d=opts.get_editor_property('anim_sequence_import_data')
        props(d,dict(convert_scene=True,convert_scene_unit=True,import_uniform_scale=1.0,animation_length=u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME))
        assets=task(folder/(name+'.fbx'),dest,name,opts)
        anim=next((a for a in assets if isinstance(a,u.AnimSequence)),None)
        assert anim,(id,clip,assets)
        if anim.get_name()!=name:
            assert lib.rename_asset(anim.get_path_name().split('.')[0],dest+'/'+name)
            anim=lib.load_asset(dest+'/'+name)
        u.log(f'RAVEN_HUMAN_ANIM {name} {anim.get_path_name()} length={anim.get_play_length()}')
        assert anim.get_play_length()>.45, name
        lib.save_loaded_asset(anim,False)
u.log('RAVEN_HUMAN_ASSET_IMPORT_PASS')

