"""Guarded mesh-only Unreal reimport for the three refined male models.

Requires sibling GeometryV2/manifest.json and matching <id>/<id>.fbx from
Refine_Male_Geometry.py. Run from UE editor Python with rendering.
Before actual use back up exact three original mesh packages in version control.

Preflight: RAVENWOOD_MALE_GEOMETRY_PREFLIGHT_ONLY=1 (no writes)
Actual: imports rig+geometry without any animations, textures, materials,
physics creation or ref-pose update. Rebinds original material references
by each original imported slot label, verifies same skeleton and existing
five animation assets and vertically identical bounds, saves only 3 meshes.
"""
import hashlib
import json
import os
import re
from pathlib import Path
import unreal as u

ROOT="/Game/Ravenwood/Enemies"
HERE=Path(__file__).resolve().parent
SRC=Path(os.environ.get("RAVENWOOD_MALE_GEOMETRY_DIR",str(HERE/"GeometryV2")))
IDS=("CH_Tall_Ranger","CH_Broad_Craftsman","CH_Average_Traveler")
FBX_ROOT_NAMES=dict(zip(IDS,("Armature","Armature.001","Armature.002")))
CLIPS=("Idle","Walk","Run","Attack","Death")
SELECTED=tuple(x.strip() for x in os.environ.get('RAVENWOOD_MALE_GEOMETRY_IDS','CH_Broad_Craftsman,CH_Average_Traveler').split(',') if x.strip())
assert SELECTED and len(set(SELECTED))==len(SELECTED) and set(SELECTED)<=set(IDS),SELECTED
VERSION="RAVENWOOD_MALE_GEOMETRY_V1"
LIB=u.EditorAssetLibrary
TOOLS=u.AssetToolsHelpers.get_asset_tools()
PREFLIGHT_ONLY=os.environ.get("RAVENWOOD_MALE_GEOMETRY_PREFLIGHT_ONLY")=="1"

def require(ok,msg):
    if not ok: raise RuntimeError("RAVENWOOD_MALE_GEOMETRY_UE_CHECK "+str(msg))

def norm(text):
    return re.sub(r"[^a-z0-9]+","",str(text).lower())

def pathof(obj):
    return obj.get_path_name().split(".")[0] if obj else ""

def slots(mesh):
    records=[]
    for slot in mesh.get_editor_property("materials"):
        mat=slot.get_editor_property("material_interface")
        slot_name=str(slot.get_editor_property("material_slot_name"))
        imp_name=str(slot.get_editor_property("imported_material_slot_name"))
        key=norm(imp_name) or norm(slot_name)
        require(key and mat is not None,("empty slot",mesh.get_name(),slot_name,imp_name,pathof(mat)))
        records.append((key,slot_name,imp_name,mat))
    require(len({x[0] for x in records})==len(records),("duplicate slot key",mesh.get_name()))
    return records

def reference_pose(mesh):
    comp=u.SkeletalMeshComponent()
    comp.set_skeletal_mesh_asset(mesh)
    result=[]
    for i in range(comp.get_num_bones()):
        name=str(comp.get_bone_name(i))
        tf=comp.get_ref_pose_transform(i)
        t,q,s=tf.translation,tf.rotation,tf.scale3d
        result.append((name,str(comp.get_parent_bone(name)),(t.x,t.y,t.z),(q.x,q.y,q.z,q.w),(s.x,s.y,s.z)))
    return result

def require_same_reference(before,after,ident):
    require(len(before)==len(after),(ident,'bone count changed',len(before),len(after)))
    for a,b in zip(before,after):
        require(a[:2]==b[:2] and max(abs(x-y) for x,y in zip(a[2],b[2]))<.002
                and min(max(abs(x-y) for x,y in zip(a[3],b[3])),
                        max(abs(x+y) for x,y in zip(a[3],b[3])))<.002
                and max(abs(x-y) for x,y in zip(a[4],b[4]))<.002,
                (ident,'ref pose changed',a,b))



def bounds(mesh):
    b=mesh.get_imported_bounds()
    o,e=b.origin,b.box_extent
    return (float(o.x),float(o.y),float(o.z),float(e.x),float(e.y),float(e.z))

def clips(folder,ident,skeleton):
    records={}
    for suffix in CLIPS:
        path=folder+"/"+ident+"_"+suffix
        anim=LIB.load_asset(path)
        require(isinstance(anim,u.AnimSequence),("missing existing anim",path))
        require(anim.get_editor_property("skeleton")==skeleton,("animation skeleton mismatch",path))
        records[suffix]=(path,anim,float(anim.get_play_length()))
    return records

def vert_count(mesh):
    if hasattr(u,"SkeletalMeshEditorSubsystem"):
        sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
        if sub and hasattr(sub,"get_num_verts"):
            return int(sub.get_num_verts(mesh,0))
    return None

manifest=json.loads((SRC/"manifest.json").read_text(encoding="utf-8"))
require(manifest.get("version")==VERSION,"manifest version")
records={r["id"]:r for r in manifest["variants"]}
require(set(records)==set(IDS),"candidate manifest IDs")

planned=[]
for ident in SELECTED:
    rec=records[ident]
    require(rec.get("fbx_armature_object")==FBX_ROOT_NAMES[ident],("wrong FBX root convention",ident,rec.get("fbx_armature_object")))
    require(rec["candidate_vertices"]>rec["original_vertices"] and rec["candidate_triangles"]>rec["original_triangles"],
            ("no geometry update",ident))
    src=SRC/ident/(ident+".fbx")
    require(src.is_file() and src.stat().st_size>10000,("candidate missing",src))
    require(rec.get("fbx_sha256") and hashlib.sha256(src.read_bytes()).hexdigest()==rec["fbx_sha256"],
            ("candidate SHA mismatch",src))
    folder=ROOT+"/"+ident
    path=folder+"/"+ident
    mesh=LIB.load_asset(path)
    require(isinstance(mesh,u.SkeletalMesh),("old mesh missing",path))
    skeleton=mesh.get_editor_property("skeleton")
    require(isinstance(skeleton,u.Skeleton) and pathof(skeleton)==folder+"/"+ident+"_Skeleton",
            ("wrong old skeleton",path,pathof(skeleton)))
    old_slots=slots(mesh)
    require(len(old_slots)==12,("wrong old material count",path))
    original_mats={norm(label) for label in rec["materials"]}
    require(len(original_mats)==12,("manifest material count",ident))
    # Blender material names and FBX import labels sanitize differently, but
    # actual resolved material references are exactly the original asset names.
    actual_mats={norm(r[3].get_name()[2:]) for r in old_slots}
    require(actual_mats==original_mats,("material set differs",ident,sorted(actual_mats-original_mats),sorted(original_mats-actual_mats)))
    require(all(pathof(r[3]).startswith(folder+"/Materials/") for r in old_slots),
            ("unexpected material path",ident))
    old_physics=mesh.get_editor_property("physics_asset")
    old_anims=clips(folder,ident,skeleton)
    old_bounds=bounds(mesh)
    old_verts=vert_count(mesh)
    planned.append((ident,rec,src,folder,path,mesh,skeleton,old_slots,old_physics,old_anims,old_bounds,old_verts))
    u.log(f"RAVENWOOD_MALE_GEOMETRY_PREFLIGHT {ident} skeleton={pathof(skeleton)} slots={len(old_slots)} oldVerts={old_verts} bounds={old_bounds}")

if PREFLIGHT_ONLY:
    u.log("RAVENWOOD_MALE_GEOMETRY_PREFLIGHT_ONLY_READY")
else:
    # UE5.9 defaults to Interchange FBX despite an explicit FbxFactory.
    # The legacy FBX factory preserves preexisting skeletal mesh/skeleton
    # options and material-slot naming. Change only this process's cvar.
    u.SystemLibrary.execute_console_command(None,"Interchange.FeatureFlags.Import.FBX 0")
    require(u.SystemLibrary.get_console_variable_int_value("Interchange.FeatureFlags.Import.FBX")==0,
            "Legacy FBX importer could not be selected")
    u.log("RAVENWOOD_MALE_GEOMETRY_LEGACY_FBX READY")
    updated=[]
    for ident,rec,src,folder,path,old,skeleton,old_slots,old_physics,old_anims,old_bounds,old_verts in planned:
        # Ranger's existing mesh was imported with Interchange (Root carries scale 100).
        # Other two meshes use legacy FBX (outer Armature_001/002 carries scale 100).
        # Reuse actual original importer per mesh rather than changing unit scale.
        original_ref=reference_pose(old)
        mode=1 if ident=='CH_Tall_Ranger' else 0
        u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX '+str(mode))
        require(u.SystemLibrary.get_console_variable_int_value('Interchange.FeatureFlags.Import.FBX')==mode,(ident,'importer mode'))
        u.log(f'RAVENWOOD_MALE_GEOMETRY_IMPORTER {ident} interchange={mode}')
        ui=u.FbxImportUI()
        for prop,value in {
            "automated_import_should_detect_type":False,
            "mesh_type_to_import":u.FBXImportType.FBXIT_SKELETAL_MESH,
            "import_mesh":True,"import_as_skeletal":True,
            "import_animations":False,"import_materials":False,"import_textures":False,
            "create_physics_asset":False,"skeleton":skeleton,
        }.items():
            ui.set_editor_property(prop,value)
        data=ui.get_editor_property("skeletal_mesh_import_data")
        for prop,value in {
            "convert_scene":True,"convert_scene_unit":True,"import_uniform_scale":1.0,
            "update_skeleton_reference_pose":False,"use_t0_as_ref_pose":False,
            "import_morph_targets":False
        }.items():
            data.set_editor_property(prop,value)
        task=u.AssetImportTask()
        for prop,value in {
            "filename":src.as_posix(),"destination_path":folder,"destination_name":ident,
            "automated":True,"replace_existing":True,"replace_existing_settings":False,
            "save":False,"options":ui,"factory":u.FbxFactory()
        }.items():
            task.set_editor_property(prop,value)
        TOOLS.import_asset_tasks([task])
        imported={str(p).split(".")[0] for p in task.get_editor_property("imported_object_paths")}
        require(path in imported and imported<={path,pathof(skeleton)},
                ("unexpected import outputs",ident,sorted(imported)))
        mesh=LIB.load_asset(path)
        require(isinstance(mesh,u.SkeletalMesh) and mesh.get_editor_property("skeleton")==skeleton,
                ("import changed skeleton",ident,pathof(mesh.get_editor_property("skeleton"))))
        require(mesh.get_editor_property("physics_asset")==old_physics,
                ("import changed physics asset",ident))
        new_slots=list(mesh.get_editor_property("materials"))
        bykey={r[0]:r for r in old_slots}
        seen=set()
        require(len(new_slots)==len(old_slots),("material slot count changed",ident,len(new_slots)))
        for slot in new_slots:
            key=norm(slot.get_editor_property("imported_material_slot_name")) or norm(slot.get_editor_property("material_slot_name"))
            require(key in bykey and key not in seen,("unexpected imported slot",ident,key))
            seen.add(key)
            slot.set_editor_property("material_interface",bykey[key][3])
        require(seen==set(bykey),("missing material slots",ident))
        mesh.set_editor_property("materials",new_slots)
        require({r[0]:pathof(r[3]) for r in slots(mesh)}=={r[0]:pathof(r[3]) for r in old_slots},
                ("material references not restored",ident))
        require_same_reference(original_ref,reference_pose(mesh),ident)
        new_bounds=bounds(mesh)
        h_old=2*old_bounds[5]; h_new=2*new_bounds[5]
        feet_old=old_bounds[2]-old_bounds[5];feet_new=new_bounds[2]-new_bounds[5]
        tolerance=max(.003,.007*h_old)
        require(abs(h_old-h_new)<=tolerance and abs(feet_old-feet_new)<=tolerance,
                ("height or foot floor changed",ident,old_bounds,new_bounds,tolerance))
        new_verts=vert_count(mesh)
        if old_verts is not None and new_verts is not None:
            require(new_verts>old_verts and new_verts<old_verts*4,
                    ("unexpected vertex count",ident,old_verts,new_verts))
        new_anims=clips(folder,ident,skeleton)
        for key,(old_path,old_anim,old_seconds) in old_anims.items():
            npath,nanim,nseconds=new_anims[key]
            require(old_path==npath and old_anim==nanim and abs(old_seconds-nseconds)<1e-6,
                    ("existing animation changed",ident,key))
        LIB.set_metadata_tag(mesh,VERSION,rec["fbx_sha256"])
        updated.append(mesh)
        u.log(f"RAVENWOOD_MALE_GEOMETRY_IMPORT {ident} oldVerts={old_verts} newVerts={new_verts} height={h_old:.3f}->{h_new:.3f} feet={feet_old:.3f}->{feet_new:.3f} anims={len(new_anims)}")
    # Explicitly save meshes ONLY; never save skeletons, anims or materials.
    require(len(updated)==len(SELECTED),"wrong mesh count")
    for mesh in updated:
        require(LIB.save_loaded_asset(mesh,False),("mesh save failed",mesh.get_name()))
    u.log(f"RAVENWOOD_MALE_GEOMETRY_UE_READY meshes={len(updated)}")
