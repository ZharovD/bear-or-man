"""Ranger-only legacy FBX reimport with the ACTUAL asset unit data fixed.

Do not change FBX numbers: GeometryV2 and original FBX have identical unit
metadata (100 cm/unit), raw Z extent 2.06, root transforms and bind matrices.
UE5.9 legacy UReimportFbxSkeletalMeshFactory overwrites the task's import-data
object with the mesh's existing UFbxSkeletalMeshImportData; when converting
from Interchange, default bConvertSceneUnit is false. Replace the in-memory
mesh import data explicitly, then import. No config, skeleton or anim saves.

Requires original intact Ranger mesh and the promoted GeometryV2 FBX/manifest.
Run only in clean commandlet with independently backed up mesh package.
Default: test import IN MEMORY, validate all refs/bounds/materials, no save.
Set RAVENWOOD_RANGER_GEOMETRY_SAVE=1 for explicit successful-save variant.
Set RAVENWOOD_RANGER_GEOMETRY_PREFLIGHT_ONLY=1 for read-only inspection.
"""
import hashlib
import json
import math
import os
import re
from pathlib import Path
import unreal as u

IDENT="CH_Tall_Ranger"
ROOT="/Game/Ravenwood/Enemies/"+IDENT
MESH_PATH=ROOT+"/"+IDENT
SKEL_PATH=ROOT+"/"+IDENT+"_Skeleton"
CLIPS=("Idle","Walk","Run","Attack","Death")
VERSION="RAVENWOOD_MALE_GEOMETRY_V1"
LIB=u.EditorAssetLibrary
TOOLS=u.AssetToolsHelpers.get_asset_tools()
PROJ=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
SRC=Path(os.environ.get("RAVENWOOD_RANGER_GEOMETRY_DIR",
       str(PROJ/"Game_Assets"/"09_Male_Enemies"/"Male_Visual"/"GeometryV2"))).resolve()
PREFLIGHT=os.environ.get("RAVENWOOD_RANGER_GEOMETRY_PREFLIGHT_ONLY")=="1"
SAVE=os.environ.get("RAVENWOOD_RANGER_GEOMETRY_SAVE")=="1"
EXT=u.AnimPoseExtensions
LOCAL=u.AnimPoseSpaces.LOCAL
WORLD=u.AnimPoseSpaces.WORLD

def require(ok,msg):
    if not ok: raise RuntimeError("RAVENWOOD_RANGER_LEGACY_UNITS_ABORT "+str(msg))
def norm(x): return re.sub(r"[^a-z0-9]+","",str(x).lower())
def pathof(o): return str(o.get_path_name()).split(".")[0] if o else ""
def read(path,kind):
    o=LIB.load_asset(path)
    require(isinstance(o,kind) and pathof(o)==path,("exact object path",path,o))
    return o
def vec(v,names=("x","y","z")):
    return tuple(float(getattr(v,k)) for k in names)
def tf(t):
    return {"t":vec(t.get_editor_property("translation")),
            "s":vec(t.get_editor_property("scale3d")),
            "q":vec(t.get_editor_property("rotation"),("x","y","z","w"))}
def dist(a,b): return math.sqrt(sum((x-y)**2 for x,y in zip(a,b)))
def qdiff(a,b): return min(dist(a,b),dist(a,tuple(-v for v in b)))
def assert_tf(a,b,where,translation_tol=.00015,scale_tol=.00015,rotation_tol=.00015):
    require(dist(a["t"],b["t"])<translation_tol and
            dist(a["s"],b["s"])<scale_tol and qdiff(a["q"],b["q"])<rotation_tol,
            ("reference transform changed",where,a,b))
def mesh_ref(mesh):
    comp=u.SkeletalMeshComponent()
    comp.set_skeletal_mesh_asset(mesh)
    result={}
    for i in range(comp.get_num_bones()):
        name=str(comp.get_bone_name(i))
        result[name]={"index":i,"parent":str(comp.get_parent_bone(name)),
                      **tf(comp.get_ref_pose_transform(i))}
    require(len(result)==16 and list(result)[0]=="Root" and result["Root"]["parent"]=="None",
            ("wrong Ranger mesh hierarchy",result))
    return result
def skel_ref(skeleton):
    pose=EXT.get_reference_pose(skeleton)
    names=[str(n) for n in EXT.get_bone_names(pose)]
    require(len(names)==16 and "Root" in names and "Head" in names,("wrong Skeleton bones",names))
    return {name:{"local":tf(EXT.get_bone_pose(pose,name,LOCAL)),
                  "world":tf(EXT.get_bone_pose(pose,name,WORLD))} for name in names}
def slots(mesh):
    records={}
    for slot in mesh.get_editor_property("materials"):
        mat=slot.get_editor_property("material_interface")
        imp=str(slot.get_editor_property("imported_material_slot_name"))
        label=str(slot.get_editor_property("material_slot_name"))
        key=norm(imp) or norm(label)
        require(key and mat is not None and key not in records,("bad original material slot",key,imp,label,mat))
        records[key]={"path":pathof(mat),"material":mat,"label":label,"imported":imp}
    require(len(records)==12,("wrong slot count",len(records)))
    return records
def bounds(mesh):
    b=mesh.get_imported_bounds()
    o,e=b.origin,b.box_extent
    return (float(o.x),float(o.y),float(o.z),float(e.x),float(e.y),float(e.z))
def clips(skeleton):
    result={}
    for suffix in CLIPS:
        anim=read(ROOT+"/"+IDENT+"_"+suffix,u.AnimSequence)
        require(anim.get_editor_property("skeleton")==skeleton,("clip skeleton mismatch",suffix))
        result[suffix]=(anim,float(anim.get_play_length()),anim.get_editor_property("data_model_interface"),
                        anim.get_editor_property("asset_import_data"))
    return result
def vertex_count(mesh):
    sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    return int(sub.get_num_verts(mesh,0))
def lod_count(mesh):
    sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    return int(sub.get_lod_count(mesh))
def properties(obj,values):
    for name,value in values.items():
        obj.set_editor_property(name,value)

manifest=json.loads((SRC/"manifest.json").read_text(encoding="utf-8"))
require(manifest.get("version")==VERSION,"candidate manifest version")
records=[v for v in manifest["variants"] if v["id"]==IDENT]
require(len(records)==1,"wrong candidate identity")
record=records[0]
require(record["fbx_armature_object"]=="Armature" and record["bone_count"]==16,"wrong FBX root convention")
require(record["candidate_vertices"]>record["original_vertices"],"not refined geometry")
src=SRC/IDENT/(IDENT+".fbx")
require(src.is_file() and hashlib.sha256(src.read_bytes()).hexdigest()==record["fbx_sha256"],
        ("candidate SHA mismatch",src))

old=read(MESH_PATH,u.SkeletalMesh)
skeleton=read(SKEL_PATH,u.Skeleton)
require(old.get_editor_property("skeleton")==skeleton,"old mesh points to wrong skeleton")
old_physics=old.get_editor_property("physics_asset")
old_slots=slots(old)
require(all(r["path"].startswith(ROOT+"/Materials/") for r in old_slots.values()),"unexpected original material package")
require({norm(r["material"].get_name()[2:]) for r in old_slots.values()}=={norm(x) for x in record["materials"]},
        "candidate material labels differ from live mesh")
old_mesh_ref=mesh_ref(old)
require(dist(old_mesh_ref["Root"]["s"],(100.,100.,100.))<1e-4 and dist(old_mesh_ref["Root"]["t"],(0,0,0))<1e-4,
        ("preflight actual Root ref is not 100",old_mesh_ref["Root"]))
# Children have meter-sized locals under Root scale100 in this preexisting rig.
require(.90<dist(old_mesh_ref["Pelvis"]["t"],(0,0,0))<1.01,("wrong source child reference units",old_mesh_ref["Pelvis"]))
old_skel_ref=skel_ref(skeleton)
old_bounds=bounds(old)
old_height=old_bounds[5]*2
old_feet=old_bounds[2]-old_bounds[5]
require(abs(old_height-206.0)<.1 and abs(old_feet)<.1,("wrong original 206cm height/ground",old_bounds))
old_clips=clips(skeleton)
old_verts=vertex_count(old)
old_lods=lod_count(old)
old_data=old.get_editor_property("asset_import_data")
u.log(f"RAVENWOOD_RANGER_LEGACY_UNITS_PREFLIGHT root={old_mesh_ref['Root']} height={old_height:.6f} feet={old_feet:.6f} old_verts={old_verts} slots={len(old_slots)} clips={len(old_clips)} import_class={old_data.get_class().get_name() if old_data else None} source={src}")

if PREFLIGHT:
    u.log("RAVENWOOD_RANGER_LEGACY_UNITS_PREFLIGHT_READY")
else:
    # Explicitly use the legacy FBX path. This is process-local; no config file.
    u.SystemLibrary.execute_console_command(None,"Interchange.FeatureFlags.Import.FBX 0")
    require(u.SystemLibrary.get_console_variable_int_value("Interchange.FeatureFlags.Import.FBX")==0,
            "legacy FBX feature switch failed")

    import_flags={
        "convert_scene":True,
        "convert_scene_unit":True,
        "import_uniform_scale":1.0,
        "update_skeleton_reference_pose":False,
        "use_t0_as_ref_pose":False,
        "import_morph_targets":False,
    }
    # Crucial: prepare import data ON THE OLD MESH. Fbx reimport code reads this
    # pointer then overwrites the supplied task UI->SkeletalMeshImportData.
    # A default-converted legacy object has convert_scene_unit=False.
    legacy=u.new_object(u.FbxSkeletalMeshImportData,outer=old)
    require(isinstance(legacy,u.FbxSkeletalMeshImportData),"could not construct actual legacy import data")
    properties(legacy,import_flags)
    legacy.scripted_add_filename(src.as_posix(),0,"Geometry And Skinning")
    old.set_editor_property("asset_import_data",legacy)
    actual=old.get_editor_property("asset_import_data")
    require(actual==legacy and isinstance(actual,u.FbxSkeletalMeshImportData),
            ("mesh does not own our legacy import data",actual))
    require(actual.get_editor_property("convert_scene_unit")==True and
            actual.get_editor_property("convert_scene")==True and
            abs(actual.get_editor_property("import_uniform_scale")-1.0)<1e-6 and
            not actual.get_editor_property("update_skeleton_reference_pose") and
            not actual.get_editor_property("use_t0_as_ref_pose"),
            "actual asset conversion / reference flags not applied")
    files=[Path(str(p)).resolve() for p in actual.extract_filenames()]
    require(len(files)>=1 and files[0]==src.resolve(),("wrong actual import path",files,src))
    u.log("RAVENWOOD_RANGER_LEGACY_UNITS_ACTUAL_IMPORT_DATA convert_scene_unit=1 convert_scene=1 scale=1 ref_update=0 source="+str(files[0]))

    ui=u.FbxImportUI()
    properties(ui,{"automated_import_should_detect_type":False,
                   "mesh_type_to_import":u.FBXImportType.FBXIT_SKELETAL_MESH,
                   "import_mesh":True,"import_as_skeletal":True,
                   "import_animations":False,"import_materials":False,"import_textures":False,
                   "create_physics_asset":False,"skeleton":skeleton})
    properties(ui.get_editor_property("skeletal_mesh_import_data"),import_flags)
    task=u.AssetImportTask()
    properties(task,{"filename":src.as_posix(),"destination_path":ROOT,"destination_name":IDENT,
                     "automated":True,"replace_existing":True,"replace_existing_settings":False,
                     "save":False,"options":ui,"factory":u.FbxFactory()})
    TOOLS.import_asset_tasks([task])
    imported={str(p).split(".")[0] for p in task.get_editor_property("imported_object_paths")}
    require(MESH_PATH in imported and imported<={MESH_PATH,SKEL_PATH},("unexpected import assets",sorted(imported)))
    mesh=read(MESH_PATH,u.SkeletalMesh)
    require(mesh.get_editor_property("skeleton")==skeleton,"import changed skeleton pointer")
    require(mesh.get_editor_property("physics_asset")==old_physics,"import changed physics asset")
    post_data=mesh.get_editor_property("asset_import_data")
    require(isinstance(post_data,u.FbxSkeletalMeshImportData) and post_data.get_editor_property("convert_scene_unit"),
            "actual post-import unit flag lost")
    new_mesh_ref=mesh_ref(mesh)
    require(list(new_mesh_ref)==list(old_mesh_ref),"mesh bone order/names changed")
    for name,b in old_mesh_ref.items():
        n=new_mesh_ref[name]
        require(n["index"]==b["index"] and n["parent"]==b["parent"],("mesh parent/index changed",name,b,n))
        assert_tf(b,n,("mesh",name),.00015,.003 if name=="Root" else .00015,.00015)
    require(dist(new_mesh_ref["Root"]["s"],(100.,100.,100.))<.003,"Root scale100 not restored")
    new_skel_ref=skel_ref(skeleton)
    require(list(new_skel_ref)==list(old_skel_ref),"Skeleton exact ref names/order changed")
    for name,b in old_skel_ref.items():
        n=new_skel_ref[name]
        assert_tf(b["local"],n["local"],("skeleton local",name),.0002,.003,.0002)
        assert_tf(b["world"],n["world"],("skeleton world",name),.015,.01,.0002)

    # Restore EXACT materials by original imported slot label. The source rig
    # preserves names; no new material packages may be created by FBX import.
    arr=list(mesh.get_editor_property("materials"))
    require(len(arr)==12,"import changed material slot count")
    seen=set()
    for slot in arr:
        key=norm(slot.get_editor_property("imported_material_slot_name")) or norm(slot.get_editor_property("material_slot_name"))
        require(key in old_slots and key not in seen,("unexpected imported slot",key))
        seen.add(key)
        slot.set_editor_property("material_interface",old_slots[key]["material"])
    mesh.set_editor_property("materials",arr)
    require({k:v["path"] for k,v in slots(mesh).items()}=={k:v["path"] for k,v in old_slots.items()},
            "original material references changed")
    new_bounds=bounds(mesh)
    new_height=new_bounds[5]*2
    new_feet=new_bounds[2]-new_bounds[5]
    require(abs(new_height-old_height)<.10 and abs(new_height-206.0)<.10 and abs(new_feet-old_feet)<.05,
            ("206cm height or floor mismatch",old_bounds,new_bounds))
    new_verts=vertex_count(mesh)
    require(old_verts<new_verts<old_verts*4 and lod_count(mesh)==old_lods,
            ("wrong geometry / LOD count",old_verts,new_verts,old_lods,lod_count(mesh)))
    new_clips=clips(skeleton)
    for name,(anim,seconds,model,ad) in old_clips.items():
        na,ns,nm,nad=new_clips[name]
        require(na==anim and abs(ns-seconds)<1e-6 and nm==model and nad==ad,
                ("existing animation identity/settings/length changed",name))
    u.log(f"RAVENWOOD_RANGER_LEGACY_UNITS_VERIFIED root_scale={new_mesh_ref['Root']['s']} height={new_height:.6f} feet={new_feet:.6f} old_verts={old_verts} new_verts={new_verts} same_mesh_refs=16 same_skeleton_refs=16 material_slots=12 unchanged_clips=5")
    if SAVE:
        # Mark source identity and save only original Ranger mesh package.
        LIB.set_metadata_tag(mesh,VERSION,record["fbx_sha256"])
        require(LIB.save_loaded_asset(mesh,False),"mesh save failed")
    u.log(f"RAVENWOOD_RANGER_LEGACY_UNITS_READY saved={int(SAVE)}")
