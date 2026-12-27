"""Import only a fresh transient DF source and transplant tower LOD0 after exact QA."""
from pathlib import Path
import math, json, runpy
import unreal as u
ROOT=Path(r"G:\Bear_or_man_UE59")
OUT=ROOT/"Saved"/"DF_Lookout_Audit"
SRC=OUT/"SM_Raven_HunterWatchtower.fbx"
BASE=runpy.run_path(str(ROOT/"Game_Assets"/"08_Rare_Landmarks"/"Import_Rare_Landmarks_UE.py"),run_name="df_import_helper")
STATIC,LIB,DEST=BASE["STATIC"],BASE["LIB"],BASE["DEST"]
CHECK,IMPORT=BASE["require"],BASE["import_one"]
NAME="SM_Raven_HunterWatchtower"
DEST_PATH=DEST+"/"+NAME
FOLDER=DEST+"/DF_TempSource"
CAND=FOLDER+"/"+NAME
def pkg(asset):return str(asset.get_path_name()).partition(".")[0] if asset else None
def snapshot(mesh):
    keys=[];mats=[]
    for i,slot in enumerate(mesh.get_editor_property("static_materials")):
        keys.append(str(slot.get_editor_property("imported_material_slot_name")).casefold())
        mats.append(mesh.get_material(i))
    b=mesh.get_bounds()
    bounds=[b.origin.x,b.origin.y,b.origin.z,b.box_extent.x,b.box_extent.y,b.box_extent.z]
    lods=mesh.get_num_lods()
    body=mesh.get_editor_property("body_setup")
    CHECK(body is not None, "Missing collision body metadata")
    trace=str(body.get_editor_property("collision_trace_flag"))
    sections=[]
    for lod in range(lods):
        semantics=[]
        for i in range(mesh.get_num_sections(lod)):
            slot=STATIC.get_lod_material_slot(mesh,lod,i)
            CHECK(0<=slot<len(keys),"Invalid section slot")
            semantics.append(keys[slot])
        sections.append(semantics)
    return dict(keys=keys,materials=[pkg(m) for m in mats],material_objects=mats,bounds=bounds,lods=lods,
        triangles=[mesh.get_num_triangles(lod) for lod in range(lods)],
        uv_channels=[STATIC.get_num_uv_channels(mesh,lod) for lod in range(lods)],
        collision=[STATIC.get_simple_collision_count(mesh),trace],sections=sections)
def printable(s):return {k:v for k,v in s.items() if k!="material_objects"}
def same_bounds(a,b):return all(math.isfinite(x) and math.isfinite(y) and abs(x-y)<=.25 for x,y in zip(a,b))
def main():
    CHECK(STATIC is not None,"Launch editor Python with StaticMeshEditorSubsystem")
    CHECK(SRC.is_file() and SRC.stat().st_size>8192,"Missing source FBX")
    CHECK(not LIB.does_asset_exist(CAND),"Refuse stale source")
    manifest=json.loads((OUT/"DF_UV_Manifest.json").read_text(encoding="utf-8"))
    CHECK(manifest["triangles"]==1104 and manifest["rungs"]==15,"Wrong candidate manifest")
    dst=LIB.load_asset(DEST_PATH)
    CHECK(isinstance(dst,u.StaticMesh),"Missing live tower")
    old=snapshot(dst)
    CHECK(old["triangles"][0]==1104 and old["collision"][0]==0 and "USE_COMPLEX_AS_SIMPLE" not in old["collision"][1],"Unexpected old LOD/collision")
    CHECK(old["bounds"] and len(old["keys"])==len(set(old["keys"])) and all(old["materials"]),"Wrong live slots")
    CHECK("lm_bark" in old["keys"] and "lm_weatheredwood" in old["keys"] and "lm_endgrain" in old["keys"] and "lm_roof" in old["keys"],"Missing semantic slots")
    src,fresh=IMPORT(SRC,FOLDER,NAME,u.StaticMesh,u.FbxFactory(),BASE["options"]())
    CHECK(fresh,"Source isn't fresh")
    if STATIC.get_simple_collision_count(src):
        CHECK(STATIC.remove_collisions(src),"Could not remove temporary source collision")
    ss=snapshot(src)
    CHECK(set(ss["keys"])==set(old["keys"]),"Source slot semantics differ")
    CHECK(ss["triangles"][0]==old["triangles"][0] and same_bounds(ss["bounds"],old["bounds"]),"Candidate geometry bounds or triangle count drift")
    CHECK(ss["uv_channels"][0]==old["uv_channels"][0] and ss["collision"][0]==0,"UV/collision mismatch")
    orig=dict(zip(old["keys"],old["material_objects"]))
    for i,k in enumerate(ss["keys"]):src.set_material(i,orig[k])
    CHECK(all(pkg(src.get_material(i))==pkg(orig[k]) for i,k in enumerate(ss["keys"])),"Binding error")
    # Verify material section ordering before any live mesh modification.
    ss=snapshot(src)
    CHECK(ss["sections"][0]==old["sections"][0],"Source section sequence mismatch")
    CHECK(STATIC.set_lod_from_static_mesh(dst,0,src,0,True)==0,"LOD transplant failed")
    new=snapshot(dst)
    CHECK(same_bounds(new["bounds"],old["bounds"]),"Destination bounds changed")
    for k in ("lods","keys","materials","triangles","uv_channels","collision","sections"):
        CHECK(new[k]==old[k],f"Unexpected destination {k}: {old[k]}->{new[k]}")
    CHECK(LIB.save_loaded_asset(dst,False),"Tower save failed")
    proof=dict(status="PASS",saved_live_packages=[DEST_PATH],temporary_source_saved=False,old=printable(old),candidate=printable(ss),new=printable(new),source_manifest=manifest["fbx_sha256"])
    (OUT/"DF_UE_Receipt.json").write_text(json.dumps(proof,indent=2),encoding="utf-8")
    u.log("RAVENWOOD_DF_TOWER_READY triangles=1104 geometry_bounds_same=1 collisions_same=1 material_paths_same=1 source_saved=0")
try:main()
except Exception as e:
    u.log_error("RAVENWOOD_DF_TOWER_FAILED "+str(e))
    raise
