"""Import only the explorable cabin mesh; bind existing verified landmark materials."""
from pathlib import Path
import math, hashlib, runpy, unreal as u
HERE=Path(__file__).resolve().parent
PROJECT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
BASE=runpy.run_path(str(PROJECT/"Game_Assets/08_Rare_Landmarks/Import_Rare_Landmarks_UE.py"),run_name="ravenwood_open_cabin_helper")
DEST,LIB,STATIC=BASE["DEST"],BASE["LIB"],BASE["STATIC"]
require=BASE["require"]
NAME="SM_Raven_AbandonedCabin_Open"
OLD=LIB.load_asset(DEST+"/SM_Raven_AbandonedCabin")
FBX=HERE/"FBX"/(NAME+".fbx")
assert isinstance(OLD,u.StaticMesh) and FBX.is_file()
assert hashlib.sha256(FBX.read_bytes()).hexdigest().upper()=="24A3B4ACD5677E4787D8C8E4D2689093721F9C909B50E960DE29DEDA8228E8D0"
assert hashlib.sha256((PROJECT/"Content/Ravenwood/ReferenceArt/RareLandmarks/SM_Raven_AbandonedCabin.uasset").read_bytes()).hexdigest().upper()=="84D6754FB3897CEB152EAC11736CCEF5A974E3F02769BFE43B20005D3E72F6D1"
require(not LIB.does_asset_exist(DEST+"/"+NAME),"Refusing overwrite of candidate cabin")
def slots(mesh):
    return [str(s.get_editor_property("imported_material_slot_name")).casefold() for s in mesh.get_editor_property("static_materials")]
keys=slots(OLD)
require(len(keys)==6 and len(set(keys))==6,"Unexpected original cabin material semantics")
M={k:OLD.get_material(i) for i,k in enumerate(keys)}
require(all(M.values()),"Original missing material")
u.SystemLibrary.execute_console_command(None,"Interchange.FeatureFlags.Import.FBX 0")
mesh,fresh=BASE["import_one"](FBX,DEST,NAME,u.StaticMesh,u.FbxFactory(),BASE["options"]())
require(fresh,"Not fresh import")
new=slots(mesh)
require(set(new)==set(keys) and len(new)==len(keys),"Material semantic mismatch")
for i,k in enumerate(new): mesh.set_material(i,M[k])
require(all(mesh.get_material(i)==M[k] for i,k in enumerate(new)),"Material slot failed")
require(mesh.get_num_triangles(0)==6552,"Unexpected render triangle count")
require(STATIC.get_num_uv_channels(mesh,0)>0,"Missing UV")
require(STATIC.get_simple_collision_count(mesh)==0,"Runtime owns the simple collision boxes")
body=mesh.get_editor_property("body_setup")
require(body and body.get_editor_property("collision_trace_flag")!=u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE,"Unexpected complex collision")
def bounds(m):
    b=m.get_bounds()
    return [b.origin.x,b.origin.y,b.origin.z,b.box_extent.x,b.box_extent.y,b.box_extent.z]
old_b,new_b=bounds(OLD),bounds(mesh)
require(all(math.isfinite(b) for b in new_b) and all(abs(x-y)<5 for x,y in zip(old_b,new_b)),"Cabin pivot/dimensions drift "+str((old_b,new_b)))
require(LIB.save_loaded_asset(mesh,False),"Save failed")
u.log("RAVENWOOD_OPEN_CABIN_ASSET_READY triangles=6552 slots=6 simpleCollision=0 bounds="+str(new_b))
