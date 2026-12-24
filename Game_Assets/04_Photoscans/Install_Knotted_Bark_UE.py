"""Install second pine species' CC0 knotted bark, preserving tree geometry and LODs.

Run from UE editor Python with rendering enabled. Existing primary pine and spruce
materials remain unchanged. The new material has the same 3 PBR texture samples.
"""
from pathlib import Path
import unreal as u

ROOT = '/Game/Ravenwood'
SRC = Path(__file__).parent / 'Knotted_Pine_Bark'
LIB = u.EditorAssetLibrary
ED = u.MaterialEditingLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
P = u.MaterialProperty
MAT_PATH = ROOT + '/Materials/M_Bark_Knotted_Pine'
TAG = 'RAVEN_KNOTTED_PINE_BARK_V1'

meshes = []
for path in (
    ROOT + '/Meshes/SM_Raven_Pine_02',
    ROOT + '/ReferenceArt/CanopiesLOD/SM_Raven_Pine_02_Canopy',
):
    mesh = LIB.load_asset(path)
    if not isinstance(mesh, u.StaticMesh):
        raise RuntimeError(f'No static mesh: {path}')
    slots = list(mesh.get_editor_property('static_materials'))
    candidates = []
    for i, slot in enumerate(slots):
        material = slot.get_editor_property('material_interface')
        label = str(slot.get_editor_property('imported_material_slot_name')).lower()
        name = material.get_name().lower() if material else ''
        if 'bark' in label or 'bark' in name:
            candidates.append(i)
    if len(candidates) != 1:
        raise RuntimeError(f'Expected one bark slot: {path}, got {candidates}')
    meshes.append((mesh, candidates[0], mesh.get_num_lods()))

textures = {}
for key, suffix in (('Color', 'diff'), ('Normal', 'nor_dx'), ('Roughness', 'rough')):
    source = SRC / f'knotted_pine_bark_{suffix}_2k.jpg'
    if not source.is_file():
        raise FileNotFoundError(source)
    name = f'T_KnottedPine_{key}'
    folder = ROOT + '/PhotoscanTextures'
    path = folder + '/' + name
    texture = LIB.load_asset(path) if LIB.does_asset_exist(path) else None
    if not texture:
        task = u.AssetImportTask()
        for prop, val in {
            'automated': True,
            'replace_existing': False,
            'save': True,
            'filename': source.as_posix(),
            'destination_path': folder,
            'destination_name': name,
            'factory': u.TextureFactory(),
        }.items():
            task.set_editor_property(prop, val)
        TOOLS.import_asset_tasks([task])
        texture = LIB.load_asset(path)
    if not isinstance(texture, u.Texture2D):
        raise RuntimeError(f'Texture missing: {path}')
    if key == 'Normal':
        texture.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_NORMALMAP)
        texture.set_editor_property('srgb', False)
        texture.set_editor_property('flip_green_channel', False)
    elif key == 'Roughness':
        texture.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_MASKS)
        texture.set_editor_property('srgb', False)
    else:
        texture.set_editor_property('srgb', True)
    if not LIB.save_loaded_asset(texture, False):
        raise RuntimeError(f'Cannot save {path}')
    textures[key] = texture

mat = LIB.load_asset(MAT_PATH) if LIB.does_asset_exist(MAT_PATH) else None
if mat:
    base = ED.get_material_property_input_node(mat, P.MP_BASE_COLOR)
    if not isinstance(mat, u.Material) or not base or base.get_editor_property('desc') != TAG:
        raise RuntimeError('Existing unexpected material: do not overwrite')
else:
    mat = TOOLS.create_asset('M_Bark_Knotted_Pine', ROOT + '/Materials', u.Material, u.MaterialFactoryNew())
    if not isinstance(mat, u.Material):
        raise RuntimeError('Could not create bark material')
    mat.set_editor_property('used_with_instanced_static_meshes', True)
    mat.set_editor_property('two_sided', False)

    def node(cls, x, y):
        return ED.create_material_expression(mat, cls, x, y)

    def wire(src, out, dst, inp):
        if not ED.connect_material_expressions(src, out, dst, inp):
            raise RuntimeError(f'Wire {src.get_name()} to {inp} failed')

    def prop(src, out, target):
        if not ED.connect_material_property(src, out, target):
            raise RuntimeError(f'Connect material {target} failed')

    def constant(v, x, y):
        n = node(u.MaterialExpressionConstant, x, y)
        n.set_editor_property('r', v)
        return n

    def color(v, x, y):
        n = node(u.MaterialExpressionConstant3Vector, x, y)
        n.set_editor_property('constant', u.LinearColor(*v, 1.0))
        return n

    uv = node(u.MaterialExpressionTextureCoordinate, -950, -250)
    uv.set_editor_property('u_tiling', 1.18)
    uv.set_editor_property('v_tiling', 1.28)

    def sample(key, typ, y):
        n = node(u.MaterialExpressionTextureSample, -690, y)
        n.set_editor_property('texture', textures[key])
        n.set_editor_property('sampler_type', typ)
        wire(uv, '', n, 'Coordinates')
        return n

    albedo = sample('Color', u.MaterialSamplerType.SAMPLERTYPE_COLOR, -500)
    normal = sample('Normal', u.MaterialSamplerType.SAMPLERTYPE_NORMAL, -120)
    rough = sample('Roughness', u.MaterialSamplerType.SAMPLERTYPE_MASKS, 250)

    # Natural variation between individual instanced trunks, no extra texture reads.
    rand = node(u.MaterialExpressionPerInstanceRandom, -700, -780)
    tint = node(u.MaterialExpressionLinearInterpolate, -390, -670)
    wire(color((0.71, 0.79, 0.73), -700, -960), '', tint, 'A')
    wire(color((0.94, 0.87, 0.76), -700, -1130), '', tint, 'B')
    wire(rand, '', tint, 'Alpha')
    shaded = node(u.MaterialExpressionMultiply, -110, -450)
    wire(albedo, 'RGB', shaded, 'A')
    wire(tint, '', shaded, 'B')
    shaded.set_editor_property('desc', TAG)
    prop(shaded, '', P.MP_BASE_COLOR)
    prop(normal, 'RGB', P.MP_NORMAL)
    scaled = node(u.MaterialExpressionMultiply, -360, 250)
    wire(rough, 'R', scaled, 'A')
    wire(constant(0.52, -600, 440), '', scaled, 'B')
    biased = node(u.MaterialExpressionAdd, -120, 250)
    wire(scaled, '', biased, 'A')
    wire(constant(0.44, -360, 440), '', biased, 'B')
    prop(biased, '', P.MP_ROUGHNESS)
    prop(constant(0.18, -120, 500), '', P.MP_SPECULAR)
    ED.recompile_material(mat)
    if not LIB.save_loaded_asset(mat, False):
        raise RuntimeError('Could not save knotted bark material')

for mesh, slot, before_lods in meshes:
    mesh.set_material(slot, mat)
    if mesh.get_num_lods() != before_lods:
        raise RuntimeError('Mesh LODs unexpectedly changed')
    if not LIB.save_loaded_asset(mesh, False):
        raise RuntimeError(f'Cannot save {mesh.get_name()}')
    u.log(f'RAVENWOOD_KNOTTED_BARK {mesh.get_name()} slot={slot} lods={before_lods} material={mat.get_name()}')

u.log('RAVENWOOD_KNOTTED_BARK_READY')
