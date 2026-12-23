"""Install the validated Blender pine/spruce near meshes without replacing the other forest assets."""
from pathlib import Path
import unreal as u

ROOT = '/Game/Ravenwood/ReferenceArt'
BASE = Path(r'G:\Bear_or_man_UE59\Game_Assets\07_Reference_Art\Canopy_Branch_Study\FBX')
TOOLS = u.AssetToolsHelpers.get_asset_tools()
LIB = u.EditorAssetLibrary
MESH = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
DATA = [('SM_Raven_Pine_01_Canopy', 'Pine'), ('SM_Shade_Spruce_01_Canopy', 'Spruce')]

def import_source(stem):
    folder = ROOT + '/CanopyBranchSources'
    name = stem + '_BranchStudy'
    if LIB.does_asset_exist(folder + '/' + name):
        return LIB.load_asset(folder + '/' + name)
    task = u.AssetImportTask()
    for k,v in dict(automated=True, replace_existing=False, save=False, filename=str(BASE / (name+'.fbx')),
                    destination_path=folder, destination_name=name, factory=u.FbxFactory()).items():
        task.set_editor_property(k,v)
    opt = u.FbxImportUI()
    for k,v in dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH,
                    import_mesh=True,import_materials=False,import_textures=False,import_as_skeletal=False).items():
        opt.set_editor_property(k,v)
    policy=opt.get_editor_property('static_mesh_import_data')
    for k,v in dict(combine_meshes=True,auto_generate_collision=False,convert_scene_unit=True).items():
        policy.set_editor_property(k,v)
    task.set_editor_property('options',opt)
    TOOLS.import_asset_tasks([task])
    paths=list(task.get_editor_property('imported_object_paths'))
    return LIB.load_asset(folder+'/'+name) or (LIB.load_asset(paths[0]) if paths else None)

check = []
for stem,species in DATA:
    dst = LIB.load_asset(ROOT + '/CanopiesLOD/' + stem)
    src = import_source(stem)
    assert isinstance(dst,u.StaticMesh) and isinstance(src,u.StaticMesh), stem
    assert dst.get_num_lods() >= 4, stem
    old = dst.get_bounds(); new = src.get_bounds()
    assert abs(old.origin.z - old.box_extent.z) < 70 and abs(new.origin.z - new.box_extent.z) < 70, stem
    assert .94 < new.box_extent.z / old.box_extent.z < 1.07, (stem,old,new)
    source_slots=list(src.get_editor_property('static_materials'))
    old_slots=list(dst.get_editor_property('static_materials'))
    assert len(source_slots) == len(old_slots) == 2, stem
    stable={x.get_editor_property('material_interface').get_name(): x.get_editor_property('material_interface') for x in old_slots}
    assert ('M_Bark_'+species) in stable and ('M_Needles_'+species) in stable, (stem,stable)
    seen=set()
    for i,slot in enumerate(source_slots):
        name=str(slot.get_editor_property('imported_material_slot_name') or slot.get_editor_property('material_slot_name')).lower()
        kind='M_Bark_' if 'bark' in name else 'M_Needles_' if 'needle' in name else ''
        assert kind and kind not in seen,(stem,name)
        src.set_material(i,stable[kind+species]); seen.add(kind)
    assert LIB.save_loaded_asset(src,False), stem
    check.append((stem,dst,src,dst.get_num_lods()))

for stem,dst,src,lods in check:
    if dst.get_editor_property('asset_import_data') is None:
        raise RuntimeError('No import metadata for '+stem)
    slot_count=len(dst.get_editor_property('static_materials'))
    changed=MESH.set_lod_from_static_mesh(dst,0,src,0,True)
    assert changed==0 and dst.get_num_lods()==lods, (stem, changed, lods, dst.get_num_lods())
    assert len(dst.get_editor_property('static_materials'))==slot_count, stem
    assert LIB.save_loaded_asset(dst,False),stem
    u.log(f'RAVENWOOD_BRANCH_LOD0_READY {stem} totalLODs={lods}')
