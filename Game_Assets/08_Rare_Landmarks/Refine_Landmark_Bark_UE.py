"""Opt-in narrow material correction for the already imported Ravenwood landmarks."""
from pathlib import Path
import runpy
import unreal as u

ROOT = Path(__file__).resolve().parent
BASE = runpy.run_path(str(ROOT / "Import_Rare_Landmarks_UE.py"), run_name="ravenwood_landmark_import_helper")
DEST, TEX_DEST, MAT_DEST = BASE["DEST"], BASE["TEX_DEST"], BASE["MAT_DEST"]
LIB, EDIT, TOOLS = BASE["LIB"], BASE["EDIT"], BASE["TOOLS"]
IMPORT, CHECK, SET = BASE["import_one"], BASE["require"], BASE["set_props"]
DIRTY = BASE["DIRTY"]
ROUGH_SRC = ROOT / "Textures" / "Rough_Wood"
DIFFUSE = u.MaterialSamplerType.SAMPLERTYPE_COLOR
NORMAL = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
MASK = u.MaterialSamplerType.SAMPLERTYPE_MASKS
TEX_SPECS = {
    "diff": ("rough_wood_diff_2k.jpg", "T_Landmark_LogWood_BaseColor", u.TextureCompressionSettings.TC_DEFAULT, True),
    "normal": ("rough_wood_nor_dx_2k.jpg", "T_Landmark_LogWood_NormalDX", u.TextureCompressionSettings.TC_NORMALMAP, False),
    "rough": ("rough_wood_rough_2k.jpg", "T_Landmark_LogWood_Roughness", u.TextureCompressionSettings.TC_MASKS, False),
}
LOG = MAT_DEST + "/M_Landmark_LogWood"
OLD = "/Game/Ravenwood/Materials/M_Bark_Deadwood"

def package(asset):
    return str(asset.get_path_name()).partition(".")[0] if asset else None

def snapshot(name):
    mesh = LIB.load_asset(DEST + "/" + name)
    CHECK(isinstance(mesh, u.StaticMesh), f"Missing existing landmark {name}")
    slots = list(mesh.get_editor_property("static_materials"))
    keys = [str(slot.get_editor_property("imported_material_slot_name")).casefold() for slot in slots]
    CHECK(keys.count("lm_bark") == 1, f"{name}: ambiguous/missing original LM_Bark: {keys}")
    bark = keys.index("lm_bark")
    original = mesh.get_material(bark)
    CHECK(package(original) in (OLD, LOG), f"{name}: unknown current bark {package(original)}; no overwrite")
    entries = [package(mesh.get_material(i)) for i in range(len(slots))]
    b = mesh.get_bounds()
    bounds = (b.origin.x, b.origin.y, b.origin.z, b.box_extent.x, b.box_extent.y, b.box_extent.z)
    return mesh, bark, original, entries, bounds

def make_log_material(textures):
    if LIB.does_asset_exist(LOG):
        prior = LIB.load_asset(LOG)
        CHECK(isinstance(prior, u.Material), f"Existing {LOG} not Material")
        used = {package(t) for t in EDIT.get_material_used_textures(prior)}
        CHECK({package(t) for t in textures.values()} <= used, f"Existing {LOG} rough wood texture graph mismatch")
        return prior
    mat = TOOLS.create_asset("M_Landmark_LogWood", MAT_DEST, u.Material, u.MaterialFactoryNew())
    CHECK(isinstance(mat, u.Material), f"Could not create {LOG}")
    DIRTY.append(mat)
    def node(cls, x, y):
        return EDIT.create_material_expression(mat, cls, x, y)
    def wire(a, m, b, slot):
        CHECK(EDIT.connect_material_expressions(a, m, b, slot), f"Material wire failed: {m}->{slot}")
    def output(expr, label, prop):
        CHECK(EDIT.connect_material_property(expr, label, prop), f"Material output {prop} failed")
    def scalar(value, x, y):
        expr = node(u.MaterialExpressionConstant, x, y)
        SET(expr, r=value)
        return expr
    def sample(key, typ, y):
        expr = node(u.MaterialExpressionTextureSample, -530, y)
        SET(expr, texture=textures[key], sampler_type=typ)
        wire(uv, "", expr, "Coordinates")
        return expr

    # FBX U advances one tile per ~1.6 m of a timber's length, V runs around its section.
    # A gentle reduction gives ~2 m longitudinal grain, without world projection or moss streaks.
    uv = node(u.MaterialExpressionTextureCoordinate, -770, -290)
    SET(uv, u_tiling=0.80, v_tiling=0.93)
    diff = sample("diff", DIFFUSE, -350)
    normal = sample("normal", NORMAL, -30)
    rough = sample("rough", MASK, 250)
    color = node(u.MaterialExpressionConstant3Vector, -550, -540)
    SET(color, constant=u.LinearColor(0.55, 0.49, 0.42, 1.0))
    tint = node(u.MaterialExpressionMultiply, -195, -345)
    wire(diff, "RGB", tint, "A")
    wire(color, "", tint, "B")

    rough_mul = node(u.MaterialExpressionMultiply, -350, 240)
    rough_add = node(u.MaterialExpressionAdd, -140, 240)
    wire(rough, "R", rough_mul, "A")
    wire(scalar(0.33, -520, 465), "", rough_mul, "B")
    wire(rough_mul, "", rough_add, "A")
    wire(scalar(0.63, -330, 465), "", rough_add, "B")
    output(tint, "", u.MaterialProperty.MP_BASE_COLOR)
    output(normal, "RGB", u.MaterialProperty.MP_NORMAL)
    output(rough_add, "", u.MaterialProperty.MP_ROUGHNESS)
    output(scalar(0.0, -180, -10), "", u.MaterialProperty.MP_METALLIC)
    output(scalar(0.23, -180, 90), "", u.MaterialProperty.MP_SPECULAR)
    # No explicit recompile: this commandlet runs with NullRHI; the renderer compiles on use.
    return mat

def main():
    for filename, _, _, _ in TEX_SPECS.values():
        src = ROUGH_SRC / filename
        if not src.is_file() or src.stat().st_size <= 8192:
            u.log_warning(f"RAVENWOOD_LANDMARK_BARK_PARTIAL_SOURCE {src}; existing bark left untouched")
            return
        with src.open("rb") as stream:
            CHECK(stream.read(3) == bytes.fromhex("ff d8 ff"), f"Not JPEG: {src}")
    names = ("SM_Raven_AbandonedCabin", "SM_Raven_HunterWatchtower")
    originals = [snapshot(name) for name in names]  # Verify both before any writes.
    tex = {}
    for key, (filename, name, compression, srgb) in TEX_SPECS.items():
        t, fresh = IMPORT(ROUGH_SRC / filename, TEX_DEST, name, u.Texture2D, u.TextureFactory())
        if fresh:
            SET(t, compression_settings=compression, srgb=srgb)
            if key == "normal":
                SET(t, flip_green_channel=False)
        CHECK(t.get_editor_property("compression_settings") == compression and t.get_editor_property("srgb") == srgb,
              f"{name}: existing texture compression/sRGB mismatch")
        if key == "normal":
            CHECK(not t.get_editor_property("flip_green_channel"), f"{name}: DirectX green must not be flipped")
        tex[key] = t
    mat = make_log_material(tex)
    for obj in DIRTY:
        CHECK(LIB.save_loaded_asset(obj, False), f"Could not save {obj.get_path_name()}")

    changed = []
    try:
        for i, (mesh, idx, old, materials, bounds) in enumerate(originals):
            if package(old) == LOG:
                continue
            mesh.set_material(idx, mat)
            changed.append((mesh, idx, old))
            _, actual_idx, actual, actual_materials, actual_bounds = snapshot(names[i])
            expected = materials[:]
            expected[idx] = LOG
            CHECK(idx == actual_idx and package(actual) == LOG and actual_materials == expected and actual_bounds == bounds,
                  f"{names[i]}: binding or geometry unexpectedly changed")
        for mesh, _, _ in changed:
            CHECK(LIB.save_loaded_asset(mesh, False), f"Could not save {mesh.get_path_name()}")
    except Exception:
        for mesh, idx, old in changed:
            mesh.set_material(idx, old)
            if not LIB.save_loaded_asset(mesh, False):
                u.log_error(f"RAVENWOOD_LANDMARK_BARK_ROLLBACK_SAVE_FAILED {mesh.get_path_name()}")
        raise
    u.log(f"RAVENWOOD_LANDMARK_BARK_READY new_assets={len(DIRTY)} mesh_bindings={len(changed)}")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        u.log_error(f"RAVENWOOD_LANDMARK_BARK_FAILED {exc}")
        raise
