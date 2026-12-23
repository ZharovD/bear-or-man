"""Opt-in editor/commandlet import for the two Ravenwood landmarks (UE 5.9)."""
from pathlib import Path
import math
import unreal as u

ROOT = Path(__file__).resolve().parent
DEST = "/Game/Ravenwood/ReferenceArt/RareLandmarks"
TEX_DEST = DEST + "/Textures"
MAT_DEST = DEST + "/Materials"
TEX_SRC = ROOT / "Textures" / "Weathered_Planks"
LIB = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
EDIT = u.MaterialEditingLibrary
DIRTY = []
STATIC = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)

TEX_SPECS = {
    "diff": ("weathered_planks_diff_2k.jpg", "T_Landmark_Planks_BaseColor", u.TextureCompressionSettings.TC_DEFAULT, True),
    "normal": ("weathered_planks_nor_dx_2k.jpg", "T_Landmark_Planks_NormalDX", u.TextureCompressionSettings.TC_NORMALMAP, False),
    "rough": ("weathered_planks_rough_2k.jpg", "T_Landmark_Planks_Roughness", u.TextureCompressionSettings.TC_MASKS, False),
}
COMMON = {"LM_Bark", "LM_WeatheredWood", "LM_EndGrain", "LM_Roof"}
GEOMETRY = {
    "SM_Raven_AbandonedCabin": ((695.1, 584.1, 472.7), COMMON | {"LM_Moss", "LM_Void"}, set(), 6096),
    "SM_Raven_HunterWatchtower": ((337.8, 462.1, 820.6), COMMON, {"LM_Moss", "LM_Void"}, 1104),
}
EXISTING_MATERIALS = {
    "LM_Bark": "/Game/Ravenwood/Materials/M_Bark_Deadwood",
    "LM_EndGrain": "/Game/Ravenwood/ForestFloor/Materials/M_Floor_SplitWood",
    "LM_Moss": "/Game/Ravenwood/ForestFloor/Materials/M_Floor_Moss",
    # Existing untextured dark nonmetal is used only for the recessed shadow card.
    "LM_Void": "/Game/Ravenwood/Materials/M_R18_02",
}

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def set_props(obj, **values):
    for name, value in values.items():
        obj.set_editor_property(name, value)

def import_one(src, folder, name, cls, factory, options=None):
    target = folder + "/" + name
    if LIB.does_asset_exist(target):
        result = LIB.load_asset(target)
        require(isinstance(result, cls), f"{target}: existing asset is not {cls.__name__}")
        return result, False
    task = u.AssetImportTask()
    set_props(task, automated=True, save=False, replace_existing=False, filename=str(src),
              destination_path=folder, destination_name=name, factory=factory)
    if options:
        set_props(task, options=options)
    TOOLS.import_asset_tasks([task])
    paths = list(task.get_editor_property("imported_object_paths"))
    expected = target + "." + name
    require(len(paths) == 1 and str(paths[0]) in (target, expected),
            f"{src.name}: expected only {expected}; Unreal returned {paths}")
    result = LIB.load_asset(target)
    require(isinstance(result, cls), f"{target}: imported asset not {cls.__name__}")
    DIRTY.append(result)
    return result, True

def preflight():
    require(STATIC is not None, "StaticMeshEditorSubsystem not available; run an editor commandlet, not -game")
    for filename, _, _, _ in TEX_SPECS.values():
        src = TEX_SRC / filename
        require(src.is_file() and src.stat().st_size > 8192, f"Missing/invalid source texture: {src}")
        with src.open("rb") as stream:
            require(stream.read(3) == bytes.fromhex("ff d8 ff"), f"Not JPEG: {src}")
    for name in GEOMETRY:
        fbx = ROOT / "FBX" / (name + ".fbx")
        require(fbx.is_file() and fbx.stat().st_size > 8192, f"Missing/invalid FBX: {fbx}")
        with fbx.open("rb") as stream:
            require(stream.read(20).startswith(b"Kaydara FBX Binary"), f"Not expected binary FBX: {fbx}")
    existing = {}
    for slot, path in EXISTING_MATERIALS.items():
        asset = LIB.load_asset(path)
        require(isinstance(asset, u.MaterialInterface), f"{slot}: missing material {path}")
        existing[slot] = asset
    return existing

def import_textures():
    results = {}
    for key, (filename, name, compression, srgb) in TEX_SPECS.items():
        tex, fresh = import_one(TEX_SRC / filename, TEX_DEST, name, u.Texture2D, u.TextureFactory())
        if fresh:
            set_props(tex, compression_settings=compression, srgb=srgb)
            if key == "normal":
                set_props(tex, flip_green_channel=False)  # Source is already DirectX.
        require(tex.get_editor_property("compression_settings") == compression and tex.get_editor_property("srgb") == srgb,
                f"{name}: compression / sRGB mismatch; refusing to overwrite an existing texture")
        if key == "normal":
            require(not tex.get_editor_property("flip_green_channel"), f"{name}: DirectX green must not be flipped")
        results[key] = tex
    return results

def material(name, textures, tint):
    path = MAT_DEST + "/" + name
    if LIB.does_asset_exist(path):
        old = LIB.load_asset(path)
        require(isinstance(old, u.Material), f"{path}: existing asset not Material")
        used = {str(tex.get_path_name()) for tex in EDIT.get_material_used_textures(old)}
        wanted = {str(tex.get_path_name()) for tex in textures.values()}
        require(wanted <= used, f"{path}: existing material doesn't depend on all three landmark textures")
        return old
    mat = TOOLS.create_asset(name, MAT_DEST, u.Material, u.MaterialFactoryNew())
    require(isinstance(mat, u.Material), f"Could not create {path}")
    DIRTY.append(mat)
    def node(cls, x, y):
        return EDIT.create_material_expression(mat, cls, x, y)
    def link(a, out, b, slot):
        require(EDIT.connect_material_expressions(a, out, b, slot), f"{name}: connect {out} to {slot}")
    def output(expr, label, prop):
        require(EDIT.connect_material_property(expr, label, prop), f"{name}: connect {prop}")
    def sample(key, typ, y):
        expr = node(u.MaterialExpressionTextureSample, -550, y)
        set_props(expr, texture=textures[key], sampler_type=typ)
        return expr
    diffuse = sample("diff", u.MaterialSamplerType.SAMPLERTYPE_COLOR, -350)
    normal = sample("normal", u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 0)
    rough = sample("rough", u.MaterialSamplerType.SAMPLERTYPE_MASKS, 250)
    color = node(u.MaterialExpressionConstant3Vector, -540, -500)
    set_props(color, constant=u.LinearColor(*tint, 1.0))
    mul = node(u.MaterialExpressionMultiply, -245, -350)
    link(diffuse, "RGB", mul, "A")
    link(color, "", mul, "B")
    metal = node(u.MaterialExpressionConstant, -250, 80)
    set_props(metal, r=0.0)
    output(mul, "", u.MaterialProperty.MP_BASE_COLOR)
    output(normal, "RGB", u.MaterialProperty.MP_NORMAL)
    output(rough, "R", u.MaterialProperty.MP_ROUGHNESS)
    output(metal, "", u.MaterialProperty.MP_METALLIC)
    # Deferred under NullRHI; the first real offscreen render compiles the saved graph.
    return mat

def options():
    opt = u.FbxImportUI()
    set_props(opt, automated_import_should_detect_type=False,
              mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH, import_mesh=True,
              import_materials=False, import_textures=False, import_as_skeletal=False)
    mesh_data = opt.get_editor_property("static_mesh_import_data")
    set_props(mesh_data, auto_generate_collision=False, combine_meshes=True, convert_scene_unit=True,
              normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    return opt

def mesh_check_and_bind(name, info, materials):
    expected_dims, required_slots, optional_slots, triangles = info
    mesh, fresh = import_one(ROOT / "FBX" / (name + ".fbx"), DEST, name, u.StaticMesh, u.FbxFactory(), options())
    b = mesh.get_bounds()
    e, c = b.box_extent, b.origin
    actual = (2 * e.x, 2 * e.y, 2 * e.z)
    require(all(math.isfinite(x) and abs(x - goal) <= max(9.0, goal * 0.045)
                for x, goal in zip(actual, expected_dims)),
            f"{name}: expected axis-aligned x/y/z cm {expected_dims}; imported {actual}")
    require(abs(c.z - e.z) <= 14.0 and abs(c.x) < 70.0 and abs(c.y) < 130.0,
            f"{name}: center/ground pivot mismatch: center={c} half={e}")
    require(mesh.get_num_lods() >= 1, f"{name}: no mesh LODs")
    require(STATIC.get_num_uv_channels(mesh, 0) >= 1, f"{name}: missing source UVs")
    if hasattr(mesh, "get_num_triangles"):
        count = mesh.get_num_triangles(0)
        require(triangles * 0.92 <= count <= triangles * 1.03,
                f"{name}: extra helpers/no actual geometry; expected ~{triangles} triangles, got {count}")
    slots = list(mesh.get_editor_property("static_materials"))
    actual_slots = {str(slot.get_editor_property("imported_material_slot_name")).casefold(): i
                    for i, slot in enumerate(slots)}
    required = {key.casefold() for key in required_slots}
    allowed = required | {key.casefold() for key in optional_slots}
    require(len(actual_slots) == len(slots) and required <= set(actual_slots) <= allowed,
            f"{name}: FBX material slots missing/unknown/duplicate: {sorted(actual_slots)}; required={sorted(required)}")
    mats = {key.casefold(): asset for key, asset in materials.items()}
    for key, index in actual_slots.items():
        expected = mats[key]
        if fresh:
            mesh.set_material(index, expected)
        current = mesh.get_material(index)
        require(current and current.get_path_name() == expected.get_path_name(),
                f"{name}: {key} isn't bound to {expected.get_path_name()}")
    # Collision is intentionally supplied by C++ placement, not these render meshes.
    # UE can discover manually embedded UCX even when auto-generate is disabled.
    if fresh and STATIC.get_simple_collision_count(mesh) > 0:
        require(STATIC.remove_collisions(mesh), f"{name}: could not remove embedded UCX geometry")
    require(STATIC.get_simple_collision_count(mesh) == 0, f"{name}: expected visual-only zero simple collisions")
    body = mesh.get_editor_property("body_setup")
    require(body is not None, f"{name}: missing body setup")
    require(body.get_editor_property("collision_trace_flag") != u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE,
            f"{name}: unexpected complex-as-simple render collision")
    u.log(f"RAVENWOOD_LANDMARK_MESH {name} dimensions_cm={actual} min_z={c.z-e.z:.2f} slots={sorted(actual_slots)} collision=0")
    return mesh

def main():
    mats = preflight()
    tex = import_textures()
    mats["LM_WeatheredWood"] = material("M_Landmark_WeatheredWood", tex, (0.88, 0.87, 0.83))
    mats["LM_Roof"] = material("M_Landmark_Roof", tex, (0.67, 0.68, 0.64))
    for name, info in GEOMETRY.items():
        mesh_check_and_bind(name, info, mats)
    # No import calls auto-save; save only once both assets pass all checks.
    for obj in DIRTY:
        require(LIB.save_loaded_asset(obj, False), f"Could not save {obj.get_path_name()}")
    u.log(f"RAVENWOOD_LANDMARK_IMPORT_READY saved={len(DIRTY)} meshes=2")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        u.log_error(f"RAVENWOOD_LANDMARK_IMPORT_FAILED {exc}")
        raise
