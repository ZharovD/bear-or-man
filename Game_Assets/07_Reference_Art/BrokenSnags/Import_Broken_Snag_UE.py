"""Import one original alternative snag without touching old assets or materials.
Use full editor with renderer as in prior mushroom import:
 UnrealEditor-Cmd.exe <project> -ExecutePythonScript=<script> -unattended -nop4 -nosplash
Set RAVENWOOD_SNAG_SOURCE to the Blender candidate folder, default beside script/Candidate.
"""
import hashlib, json, os
from pathlib import Path
import unreal as u
src=Path(os.environ.get('RAVENWOOD_SNAG_SOURCE',str(Path(__file__).parent/'Candidate')))
d=json.loads((src/'manifest.json').read_text(encoding='utf-8'))
name='SM_Dead_Snag_Broken_01'
assert d['name']==name and d['pivot']==[0,0,0] and not d['collision']
assert d['max_lower_radius_m']<.32 and d['triangles']<2400
path=src/(name+'.fbx')
assert path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==d['sha256']
base='/Game/Ravenwood/ReferenceArt/DeadSnags'
target=base+'/'+name
lib=u.EditorAssetLibrary
assert not lib.does_asset_exist(target),'Target already exists; inspect before retry.'
old=lib.load_asset('/Game/Ravenwood/Meshes/SM_Dead_Snag_01')
assert old and d['triangles']<=old.get_num_triangles(0),('Cannot increase triangle cost',d['triangles'],old.get_num_triangles(0))
mats={
    'M_Bark_Deadwood':lib.load_asset('/Game/Ravenwood/Materials/M_Bark_Deadwood'),
    'M_Floor_SplitWood':lib.load_asset('/Game/Ravenwood/ForestFloor/Materials/M_Floor_SplitWood'),
}
assert all(mats.values()) and set(mats)==set(d['material_slots'])
# Force actual legacy importer and explicit unit conversion.
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
assert u.SystemLibrary.get_console_variable_int_value('Interchange.FeatureFlags.Import.FBX')==0
sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
assert sm is not None
opt=u.FbxImportUI()
for k,x in dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH,
                import_mesh=True,import_materials=False,import_textures=False,import_as_skeletal=False).items():opt.set_editor_property(k,x)
data=opt.get_editor_property('static_mesh_import_data')
for k,x in dict(combine_meshes=True,auto_generate_collision=False,convert_scene=True,convert_scene_unit=True).items():data.set_editor_property(k,x)
task=u.AssetImportTask()
for k,x in dict(automated=True,save=False,replace_existing=False,filename=path.as_posix(),
                destination_path=base,destination_name=name,factory=u.FbxFactory(),options=opt).items():task.set_editor_property(k,x)
u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
assert {str(x).split('.')[0] for x in task.get_editor_property('imported_object_paths')}=={target}
mesh=lib.load_asset(target)
assert isinstance(mesh,u.StaticMesh)
assert mesh.get_num_triangles(0)==d['triangles'],(mesh.get_num_triangles(0),d['triangles'])
assert sm.get_lod_count(mesh)==1
assert mesh.get_num_sections(0)==2
slots=mesh.get_editor_property('static_materials')
actual=[str(x.get_editor_property('imported_material_slot_name')) for x in slots]
assert len(slots)==2 and set(actual)==set(mats),(actual,slots)
for i,n in enumerate(actual):mesh.set_material(i,mats[n])
for i in range(2):
    sm.enable_section_collision(mesh,False,0,i)
    assert not sm.is_section_collision_enabled(mesh,0,i)
assert sm.get_simple_collision_count(mesh)==0
bound=mesh.get_bounds()
lo,hi=d['bounds_m']
expected=[(hi[i]-lo[i])*50 for i in range(3)]
actual=[bound.box_extent.x,bound.box_extent.y,bound.box_extent.z]
assert all(abs(x-y)<2 for x,y in zip(sorted(actual[:2]),sorted(expected[:2]))) and abs(actual[2]-expected[2])<2,(expected,actual)
assert abs(bound.origin.z-bound.box_extent.z-lo[2]*100)<1.0,('pivot must stay at ground',bound)
# Reuse shared bark and splitwood unchanged; never recompile them here.
for i,n in enumerate([str(x.get_editor_property('imported_material_slot_name')) for x in slots]):
    assert mesh.get_material(i)==mats[n]
assert lib.save_loaded_asset(mesh,False)
u.log(f'RAVENWOOD_BROKEN_SNAG_IMPORTED new={mesh.get_num_triangles(0)} legacy={old.get_num_triangles(0)} slots=2 collision=0 extent={bound.box_extent} origin={bound.origin}')
