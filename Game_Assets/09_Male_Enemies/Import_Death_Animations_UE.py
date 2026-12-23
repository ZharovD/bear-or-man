import unreal as u
from pathlib import Path
src=Path(r'G:\Bear_or_man_UE59\Game_Assets\09_Male_Enemies')
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
for id in ('CH_Tall_Ranger','CH_Broad_Craftsman','CH_Average_Traveler'):
    dest='/Game/Ravenwood/Enemies/'+id
    mesh=lib.load_asset(dest+'/'+id)
    assert isinstance(mesh,u.SkeletalMesh),id
    skel=mesh.get_editor_property('skeleton')
    opts=u.FbxImportUI()
    for k,v in dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION,import_mesh=False,import_as_skeletal=True,import_animations=True,import_materials=False,import_textures=False,skeleton=skel).items():opts.set_editor_property(k,v)
    d=opts.get_editor_property('anim_sequence_import_data')
    for k,v in dict(convert_scene=True,convert_scene_unit=True,import_uniform_scale=1.0,animation_length=u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME).items():d.set_editor_property(k,v)
    name=id+'_Death';t=u.AssetImportTask()
    for k,v in dict(filename=str(src/id/(name+'.fbx')),destination_path=dest,destination_name=name,automated=True,replace_existing=True,save=True,options=opts,factory=u.FbxFactory()).items():t.set_editor_property(k,v)
    tools.import_asset_tasks([t])
    anim=next((lib.load_asset(p) for p in t.get_editor_property('imported_object_paths') if isinstance(lib.load_asset(p),u.AnimSequence)),None)
    assert anim,(id,t.get_editor_property('imported_object_paths'))
    if anim.get_name()!=name:
        assert lib.rename_asset(anim.get_path_name().split('.')[0],dest+'/'+name)
        anim=lib.load_asset(dest+'/'+name)
    assert anim.get_play_length()>1.0
    lib.save_loaded_asset(anim,False)
    u.log(f'RAVEN_DEATH_IMPORT {id} {anim.get_play_length()} {anim.get_path_name()}')
u.log('RAVEN_DEATH_IMPORT_PASS')

