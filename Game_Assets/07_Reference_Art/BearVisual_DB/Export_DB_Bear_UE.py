"""Read-only export of user-provided original bear art for visual refinement. No game changes."""
import json,hashlib
from pathlib import Path
import unreal as u
D=Path(__file__).resolve().parent;ROOT=next(p for p in D.parents if (p/'Bear_or_man.uproject').is_file());path='/Game/Models/Bear/SM_BrownBear';file=ROOT/'Content/Models/Bear/SM_BrownBear.uasset';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(file)=='2b8d9ce1919e389193ea8e5725f35f00cf0ea5a8ab8d191864a210f6da8ed33a' and not (D/'DB_Bear_Original.fbx').exists() and not (D/'DB_Bear_Original.json').exists();lib=u.EditorAssetLibrary;mesh=lib.load_asset(path);assert isinstance(mesh,u.StaticMesh) and mesh.get_path_name()==path+'.SM_BrownBear';sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem);assert sm
assert not u.EditorLoadingAndSavingUtils.get_dirty_content_packages() and not u.EditorLoadingAndSavingUtils.get_dirty_map_packages()
b=mesh.get_bounds();slots=[]
for i,s in enumerate(mesh.get_editor_property('static_materials')):
 mat=s.get_editor_property('material_interface');slots.append(dict(index=i,label=str(s.get_editor_property('material_slot_name')),imported=str(s.get_editor_property('imported_material_slot_name')),material=mat.get_path_name()if mat else None))
sections=[]
for i in range(mesh.get_num_sections(0)):
 v,idx,n,uv,tan=u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,0,i);assert v and idx and len(idx)%3==0
 sections.append(dict(section=i,slot=sm.get_lod_material_slot(mesh,0,i),positions=[(p.x,p.y,p.z)for p in v],triangles=list(idx),normals=[(p.x,p.y,p.z)for p in n],uv0=[(p.x,p.y)for p in uv],collision=sm.is_section_collision_enabled(mesh,0,i)))
report=dict(assetSHA256=sha(file),origin=(b.origin.x,b.origin.y,b.origin.z),extent=(b.box_extent.x,b.box_extent.y,b.box_extent.z),lods=[mesh.get_num_triangles(i)for i in range(mesh.get_num_lods())],screens=list(sm.get_lod_screen_sizes(mesh)),simpleCollision=sm.get_simple_collision_count(mesh),sections=sections,slots=slots)
# Export the original visual mesh separately; never save or overwrite original UAsset.
opt=u.FbxExportOption()
for key,value in [('ascii',False),('level_of_detail',False),('collision',False)]:
 try:opt.set_editor_property(key,value)
 except Exception:pass
exporter=u.StaticMeshExporterFBX();task=u.AssetExportTask()
for key,value in dict(object=mesh,filename=str(D/'DB_Bear_Original.fbx'),automated=True,prompt=False,replace_identical=False,exporter=exporter,options=opt).items():task.set_editor_property(key,value)
assert u.Exporter.run_asset_export_task(task) and (D/'DB_Bear_Original.fbx').stat().st_size>1000
assert sha(file)==report['assetSHA256'] and not u.EditorLoadingAndSavingUtils.get_dirty_content_packages() and not u.EditorLoadingAndSavingUtils.get_dirty_map_packages();report['fbxSHA256']=sha(D/'DB_Bear_Original.fbx');(D/'DB_Bear_Original.json').write_text(json.dumps(report,indent=2));u.log(f'RAVEN_DB_ORIGINAL_EXPORT_PASS triangles={report["lods"]} origin={report["origin"]} extent={report["extent"]} slots={slots} collision={report["simpleCollision"]} fbx={report["fbxSHA256"]}')
