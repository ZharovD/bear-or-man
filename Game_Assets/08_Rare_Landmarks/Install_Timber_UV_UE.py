"""UV-only LOD0 source transplant for the imported Ravenwood cabin and lookout."""
from pathlib import Path
import math
import runpy
import unreal as u

ROOT = Path(__file__).resolve().parent
BASE = runpy.run_path(str(ROOT / "Import_Rare_Landmarks_UE.py"), run_name="ravenwood_timber_uv_import_helper")
DEST, LIB, STATIC = BASE["DEST"], BASE["LIB"], BASE["STATIC"]
IMPORT, CHECK = BASE["import_one"], BASE["require"]
SOURCE = ROOT / "Timber_UV_Variants" / "FBX"
TARGETS = (
    ("SM_Raven_AbandonedCabin", DEST + "/TimberUV_Cabin_Source"),
    ("SM_Raven_HunterWatchtower", DEST + "/TimberUV_Lookout_Source"),
)
LOG_WOOD = DEST + "/Materials/M_Landmark_LogWood"

def package(asset):
    return str(asset.get_path_name()).partition(".")[0] if asset else None

def slots(mesh):
    keys, materials = [], []
    for i, slot in enumerate(mesh.get_editor_property("static_materials")):
        keys.append(str(slot.get_editor_property("imported_material_slot_name")).casefold())
        materials.append(mesh.get_material(i))
    CHECK(keys and len(keys) == len(set(keys)) and "lm_bark" in keys,
          f"{mesh.get_name()}: invalid or ambiguous original FBX semantics {keys}")
    return tuple(keys), tuple(materials)

def bounds(mesh):
    b = mesh.get_bounds()
    o, e = b.origin, b.box_extent
    return (o.x, o.y, o.z, e.x, e.y, e.z)

def same_bounds(first, second, tolerance=0.25):
    return all(math.isfinite(a) and math.isfinite(b) and abs(a - b) <= tolerance
               for a, b in zip(first, second))

def collision_state(mesh):
    body = mesh.get_editor_property("body_setup")
    CHECK(body is not None, f"{mesh.get_name()}: no collision body metadata")
    trace = body.get_editor_property("collision_trace_flag")
    simple = STATIC.get_simple_collision_count(mesh)
    CHECK(simple == 0 and trace != u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE,
          f"{mesh.get_name()}: expected no simple or complex-as-simple collision; found {simple}/{trace}")
    return simple, trace

def section_semantics(mesh, lod, keys):
    result = []
    for section in range(mesh.get_num_sections(lod)):
        slot = STATIC.get_lod_material_slot(mesh, lod, section)
        CHECK(0 <= slot < len(keys), f"{mesh.get_name()}: LOD {lod} section {section} has invalid slot {slot}")
        result.append(keys[slot])
    return tuple(result)

def snapshot(mesh):
    keys, materials = slots(mesh)
    paths = tuple(package(m) for m in materials)
    CHECK(all(paths), f"{mesh.get_name()}: unset destination materials")
    CHECK(paths[keys.index("lm_bark")] == LOG_WOOD,
          f"{mesh.get_name()}: run the validated M_Landmark_LogWood refinement first")
    lods = mesh.get_num_lods()
    CHECK(lods > 0, f"{mesh.get_name()}: missing render geometry")
    return {
        "keys": keys, "materials": materials, "paths": paths, "bounds": bounds(mesh),
        "collision": collision_state(mesh), "lods": lods,
        "triangles": tuple(mesh.get_num_triangles(i) for i in range(lods)),
        "sections": tuple(section_semantics(mesh, i, keys) for i in range(lods)),
        "uv_channels": tuple(STATIC.get_num_uv_channels(mesh, i) for i in range(lods)),
    }

def main():
    CHECK(STATIC is not None, "StaticMeshEditorSubsystem missing: use full editor Python, not -game")
    pending = []
    for name, folder in TARGETS:
        path = DEST + "/" + name
        dst = LIB.load_asset(path)
        CHECK(isinstance(dst, u.StaticMesh), f"Missing destination {path}")
        CHECK(dst.get_editor_property("asset_import_data") is not None, f"{path}: no original import metadata")
        source_path = SOURCE / (name + ".fbx")
        CHECK(source_path.is_file() and source_path.stat().st_size > 8192, f"Missing source {source_path}")
        with source_path.open("rb") as stream:
            CHECK(stream.read(20).startswith(b"Kaydara FBX Binary"), f"Not expected binary FBX: {source_path}")
        CHECK(not LIB.does_asset_exist(folder + "/" + name), f"Refusing stale persisted source {folder}/{name}")
        pending.append((name, folder, dst, source_path, snapshot(dst)))

    ready = []
    for name, folder, dst, source_path, old in pending:
        src, fresh = IMPORT(source_path, folder, name, u.StaticMesh, u.FbxFactory(), BASE["options"]())
        CHECK(fresh, f"{name}: source was not freshly imported")
        if STATIC.get_simple_collision_count(src):
            CHECK(STATIC.remove_collisions(src), f"{name}: could not remove temporary source UCX")
        collision_state(src)
        source_keys, _ = slots(src)
        CHECK(set(source_keys) == set(old["keys"]), f"{name}: source/destination FBX slot mismatch {source_keys}/{old['keys']}")
        CHECK(same_bounds(bounds(src), old["bounds"]), f"{name}: source changed metric bounds/pivot")
        CHECK(src.get_num_triangles(0) == old["triangles"][0], f"{name}: source triangle count changed")
        CHECK(STATIC.get_num_uv_channels(src, 0) == old["uv_channels"][0] > 0,
              f"{name}: source UV channel count differs from LOD0")
        expected_material = dict(zip(old["keys"], old["materials"]))
        for index, key in enumerate(source_keys):
            src.set_material(index, expected_material[key])
        CHECK(all(package(src.get_material(i)) == package(expected_material[key]) for i, key in enumerate(source_keys)),
              f"{name}: source material binding mismatch")
        CHECK(section_semantics(src, 0, source_keys) == old["sections"][0],
              f"{name}: source section order/semantic bindings changed")
        ready.append((name, dst, src, old))

    # Full validation of both live meshes is complete before modifying or saving either.
    # Do NOT save temp sources; copy uses the in-memory StaticMesh only.
    for name, dst, src, old in ready:
        changed = STATIC.set_lod_from_static_mesh(dst, 0, src, 0, True)
        CHECK(changed == 0, f"{name}: LOD0 copy failed with result {changed}")
        new = snapshot(dst)
        CHECK(same_bounds(new["bounds"], old["bounds"]), f"{name}: destination bounds or pivot drift")
        for field in ("lods", "keys", "paths", "collision", "triangles", "sections", "uv_channels"):
            CHECK(new[field] == old[field], f"{name}: destination changed unexpected {field}: {old[field]} -> {new[field]}")
        u.log(f"RAVENWOOD_TIMBER_UV_MESH {name} lod=0 total={new['lods']} triangles={new['triangles'][0]} "
              f"slots={len(new['keys'])} uv_channels={new['uv_channels'][0]} simple_collision=0")

    for name, dst, _, _ in ready:
        CHECK(LIB.save_loaded_asset(dst, False), f"{name}: could not save live mesh; consult external backups")
    u.log("RAVENWOOD_TIMBER_UV_READY destinations_saved=2 temporary_packages_saved=0")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        u.log_error(f"RAVENWOOD_TIMBER_UV_FAILED {exc}")
        raise
