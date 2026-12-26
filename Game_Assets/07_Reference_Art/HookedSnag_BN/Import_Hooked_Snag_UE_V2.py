"""Import one original alternative snag without touching old assets or materials.
Use full editor with renderer as in prior mushroom import:
 UnrealEditor-Cmd.exe <project> -ExecutePythonScript=<script> -unattended -nop4 -nosplash
Set RAVENWOOD_HOOK_SNAG_SOURCE to the Blender candidate folder, default beside script/Candidate.
"""
import hashlib, json, os
from pathlib import Path
import unreal as u
src=Path(os.environ.get('RAVENWOOD_HOOK_SNAG_SOURCE',str(Path(__file__).parent/'Candidate')))
d=json.loads((src/'manifest.json').read_text(encoding='utf-8'))
name='SM_Dead_Snag_Hook_01'
assert d['name']==name and d['pivot']==[0,0,0] and not d['collision']
assert d['max_lower_radius_m']<.32 and d['triangles']==1032 and d['variant_of']=='SM_Dead_Snag_Broken_01'
path=src/(name+'.fbx')
assert path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==d['sha256']
base='/Game/Ravenwood/ReferenceArt/DeadSnags'
target=base+'/'+name
lib=u.EditorAssetLibrary
assert not lib.does_asset_exist(target),'Target already exists; inspect before retry.'
content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))
PIN={'/Game/Ravenwood/ReferenceArt/DeadSnags/SM_Dead_Snag_Broken_01':'2cd47c0ea43bdbc0322d606c00f7ba7b5e7c8522bcbd14511135b3f7fd84f1fb','/Game/Ravenwood/Meshes/SM_Dead_Snag_01':'58ff6364cd6c0a529add832dd7cf3905e061a9c8e6f0bb993686b5e8ab0dcadd','/Game/Ravenwood/Materials/M_Bark_Deadwood':'35d3be8190f39adbf64aff6820386a5daDEEDADA36ADF508A236A8E1693ADC62'.lower(),'/Game/Ravenwood/ForestFloor/Materials/M_Floor_SplitWood':'3d68f159ffe4daae7571b9231f5f8f452d54f253023d5e21757d311d2861b6d8'}
def file(p): assert p.startswith('/Game/'); return content/(p[6:]+'.uasset')
def sha(f): return hashlib.sha256(f.read_bytes()).hexdigest()
# UE5.9 FileHelpers.h UEditorLoadingAndSavingUtils exposes both BlueprintCallable
# out-array functions. Existing BB/BE importers prove content package Python API.
def dirty_content(): return {str(p.get_name()) for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
def dirty_maps(): return {str(p.get_name()) for p in u.EditorLoadingAndSavingUtils.get_dirty_map_packages()}
def guard_dirty(expected,phase):
    actual=dirty_content(); maps=dirty_maps()
    assert actual==expected and not maps,(phase,actual,expected,maps)
    u.log(f'RAVENWOOD_HOOK_SNAG_DIRTY phase={phase} content={sorted(actual)} maps={sorted(maps)}')
assert not file(target).exists(),file(target)
guard_dirty(set(),'preflight')
assert all(sha(file(p))==h for p,h in PIN.items()),[(p,sha(file(p)),h) for p,h in PIN.items()]
old=lib.load_asset('/Game/Ravenwood/ReferenceArt/DeadSnags/SM_Dead_Snag_Broken_01')
assert isinstance(old,u.StaticMesh) and old.get_num_triangles(0)==1620 and old.get_num_sections(0)==2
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
guard_dirty(set(),'preimport')
u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
guard_dirty({target},'postimport')
assert {str(x).split('.')[0] for x in task.get_editor_property('imported_object_paths')}=={target}
mesh=lib.load_asset(target)
assert isinstance(mesh,u.StaticMesh) and mesh.get_path_name()==target+'.'+name,mesh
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
# Actual UE render buffers, not just authoring bounds: same lower stem position set.
def lower_positions(m):
    out=set()
    for i in range(m.get_num_sections(0)):
        v,ind,norm,uv,tan=u.ProceduralMeshLibrary.get_section_from_static_mesh(m,0,i)
        assert v and ind and len(ind)%3==0
        for q in v:
            if q.z<520.0: out.add((round(q.x,1),round(q.y,1),round(q.z,1)))
    return out
old_lower=lower_positions(old); new_lower=lower_positions(mesh)
assert old_lower==new_lower and len(old_lower)>100,(len(old_lower),len(new_lower),list(old_lower-new_lower)[:10],list(new_lower-old_lower)[:10])
ob=old.get_bounds(); nb=mesh.get_bounds()
for axis in ('x','y','z'):
    ol=getattr(ob.origin,axis)-getattr(ob.box_extent,axis); oh=getattr(ob.origin,axis)+getattr(ob.box_extent,axis)
    nl=getattr(nb.origin,axis)-getattr(nb.box_extent,axis); nh=getattr(nb.origin,axis)+getattr(nb.box_extent,axis)
    assert nl>=ol-1.0 and nh<=oh+1.0,(axis,ol,oh,nl,nh)
assert sm.get_simple_collision_count(old)==0 and all(not sm.is_section_collision_enabled(old,0,i) for i in range(2))
assert all(sha(file(p))==h for p,h in PIN.items())
assert not file(target).exists(),'Importer saved despite save=False'
guard_dirty({target},'presave')
assert lib.save_loaded_asset(mesh,False)
assert file(target).is_file()
guard_dirty(set(),'postsave')
assert all(sha(file(p))==h for p,h in PIN.items())
u.log(f'RAVENWOOD_HOOK_SNAG_ACTUAL geometryBelow520cmEqual={len(new_lower)} oldSHA={PIN[old.get_path_name().partition(".")[0]]} newSHA={sha(file(target))} oldBoundsEnvelope=1')
u.log(f'RAVENWOOD_HOOK_SNAG_IMPORTED new={mesh.get_num_triangles(0)} legacy={old.get_num_triangles(0)} slots=2 collision=0 extent={bound.box_extent} origin={bound.origin}')
