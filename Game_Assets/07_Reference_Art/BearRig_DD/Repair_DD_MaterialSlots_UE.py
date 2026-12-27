"""Repair saved isolated DD material bindings AFTER LOD generation; verify actual persisted mesh references."""
import unreal as u,json,hashlib,shutil
from pathlib import Path
D=Path(__file__).parent;R=next(p for p in D.parents if(p/'Bear_or_man.uproject').is_file());C=R/'Content';L=u.EditorAssetLibrary;SM=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem);assert SM
q=json.loads((D/'DD_UE_Save_Receipt.json').read_text());base='/Game/Ravenwood/ReferenceArt/BearRig_DD';mpath=base+'/SK_Bear_DD';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();file=lambda p:C/(p[6:]+'.uasset');pkg=lambda a:a.get_path_name().partition('.')[0]if a else None
assert all(sha(file(p))==h for p,h in {**q['assets'],**q['pins']}.items())
mesh=L.load_asset(mpath);assert isinstance(mesh,u.SkeletalMesh) and mesh.get_editor_property('physics_asset')is None
def dirty():return {str(p.get_name())for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
def guard(expected):assert dirty()==expected and not u.EditorLoadingAndSavingUtils.get_dirty_map_packages() and all(sha(file(p))==h for p,h in {**q['assets'],**q['pins']}.items()if p!=mpath)
guard(set());before=[(x.num_triangles,x.num_vertices,x.screen_size,x.num_sections)for x in SM.list_lo_ds(mesh)];assert [x[0]for x in before]==q['lodTriangles']
orig=L.load_asset('/Game/Ravenwood/ReferenceArt/BearVisual_DB/SM_BrownBear_DB');mapping={str(s.get_editor_property('material_slot_name')):base+'/'+s.get_editor_property('material_interface').get_name().replace('M_DB_','M_DD_')for s in orig.get_editor_property('static_materials')};assert len(mapping)==8
slots=mesh.get_editor_property('materials');assert len(slots)==8
old={str(s.get_editor_property('material_slot_name')):pkg(s.get_editor_property('material_interface'))for s in slots};u.log('RAVEN_DD_SAVED_MAT_PRE '+json.dumps(old));assert set(old)==set(mapping)
B=D/'BeforeMaterialRepair';assert not B.exists();B.mkdir();shutil.copyfile(file(mpath),B/file(mpath).name);assert sha(B/file(mpath).name)==q['assets'][mpath]
for n,path in mapping.items():
 mat=L.load_asset(path);assert isinstance(mat,u.Material) and mat.get_editor_property('used_with_skeletal_mesh')
 values=SM.get_material_slot_properties(mesh,n);u.log('RAVEN_DD_SLOT_PROPS '+n+' '+str(values));key=next(k for k in values if str(k).lower().replace('_','')=='materialinterface');assert key
 # Native editor setter performs the actual material property edit, not an array-copy mutation.
 SM.set_material_slot_properties(mesh,n,{key:"Material'"+mat.get_path_name()+"'"})
 actual={str(s.get_editor_property('material_slot_name')):pkg(s.get_editor_property('material_interface'))for s in mesh.get_editor_property('materials')};assert actual[n]==path,(n,actual[n],path);guard({mpath})
actual={str(s.get_editor_property('material_slot_name')):pkg(s.get_editor_property('material_interface'))for s in mesh.get_editor_property('materials')};assert actual==mapping
after=[(x.num_triangles,x.num_vertices,x.screen_size,x.num_sections)for x in SM.list_lo_ds(mesh)];assert before==after and mesh.get_editor_property('physics_asset')is None
guard({mpath});assert L.save_loaded_asset(mesh,False);guard(set());assert sha(file(mpath))!=q['assets'][mpath]
q['assets'][mpath]=sha(file(mpath));q['actualMaterialSlots']=actual;q['materialBindingRepairedAfterLOD']=True;(D/'DD_UE_Save_Receipt_Repaired.json').write_text(json.dumps(q,indent=2));u.log('RAVEN_DD_MATERIAL_REPAIR_PASS '+json.dumps(actual))
