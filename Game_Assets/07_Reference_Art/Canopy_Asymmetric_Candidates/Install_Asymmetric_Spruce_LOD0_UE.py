"""Install the asymmetric Blender spruce near mesh; keep the other trees and the original four LOD reduction levels."""
from pathlib import Path
import unreal as u

ROOT = '/Game/Ravenwood/ReferenceArt'
BASE = Path(__file__).resolve().parent / 'FBX'
TOOLS = u.AssetToolsHelpers.get_asset_tools()
LIB = u.EditorAssetLibrary
MESH = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
DATA = [('SM_Shade_Spruce_01_Canopy', 'Spruce')]

def import_source(stem):
    folder = ROOT + '/CanopyAsymmetricSources'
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
    assert dst.get_num_lods() == 4, stem
    old_tris = [dst.get_num_triangles(i) for i in range(4)]
    old_screens = list(MESH.get_lod_screen_sizes(dst))
    src_tris = src.get_num_triangles(0)
    u.log(f'RAVENWOOD_SPRUCE_PRE old={old_tris} screen={old_screens} candidate={src_tris}')
    assert src_tris <= old_tris[0] and src_tris > old_tris[1], (stem,old_tris,src_tris)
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
    assert max(new.box_extent.x,new.box_extent.y) < 1.25*max(old.box_extent.x,old.box_extent.y), (stem,old,new)
    assert LIB.save_loaded_asset(src,False), stem
    check.append((stem,dst,src,dst.get_num_lods(),old_tris,old_screens,src_tris))

for stem,dst,src,lods,old_tris,old_screens,src_tris in check:
    if dst.get_editor_property('asset_import_data') is None:
        raise RuntimeError('No import metadata for '+stem)
    slot_count=len(dst.get_editor_property('static_materials'))
    changed=MESH.set_lod_from_static_mesh(dst,0,src,0,True)
    assert changed==0 and dst.get_num_lods()==lods, (stem, changed, lods, dst.get_num_lods())
    assert len(dst.get_editor_property('static_materials'))==slot_count, stem
    after = [dst.get_num_triangles(i) for i in range(4)]
    screens = list(MESH.get_lod_screen_sizes(dst))
    # Unreal regenerates its automatic reduction LODs from the new near mesh.
    # Accept only cheaper LODs with the same reduction ratios (no old/new crown pop).
    assert after[0] == src_tris and all(0<b<a for a,b in zip(after,after[1:])), (stem,old_tris,after)
    assert all(n<=o for n,o in zip(after,old_tris)), (stem,old_tris,after)
    assert all(abs(n/after[0]-o/old_tris[0])<0.015 for n,o in zip(after,old_tris)), (stem,old_tris,after)
    u.log(f'RAVENWOOD_SPRUCE_AUTO_SCREENS {screens}')
    if len(screens)==len(old_screens) and any(abs(a-b)>=0.0001 for a,b in zip(screens,old_screens)):
        assert hasattr(MESH,'set_lod_screen_sizes'), 'Cannot preserve old LOD thresholds'
        MESH.set_lod_screen_sizes(dst,old_screens)
        screens=list(MESH.get_lod_screen_sizes(dst))
    assert all(abs(a-b)<0.0001 for a,b in zip(screens,old_screens)) and len(screens)==len(old_screens), (stem,old_screens,screens)
    u.log(f'RAVENWOOD_SPRUCE_POST new={after} screen={screens}')
    assert LIB.save_loaded_asset(dst,False),stem
    u.log(f'RAVENWOOD_BRANCH_LOD0_READY {stem} totalLODs={lods}')
