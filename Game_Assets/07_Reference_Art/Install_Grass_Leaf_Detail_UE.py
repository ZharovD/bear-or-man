"""Add subtle UV-based leaf membrane detail to the existing grass PBR material.

No new textures, mesh triangles, shadow pass, collision or actors. Preserve the
rooted wind/player-contact WPO and the existing subsurface graph. Run with UE
Editor Python; the script refuses unexpected material inputs before editing.
"""
import unreal as u

ROOT = '/Game/Ravenwood/ForestFloor/Materials'
TAG = 'RAVENWOOD_GRASS_LEAF_DETAIL_V1'
WPO_TAG = 'RAVENWOOD_WIND_BODY_V2'
EDIT = u.MaterialEditingLibrary
P = u.MaterialProperty
CODE = """
float H = saturate(BladeUV.y);
float U = saturate(BladeUV.x);
// Fine longitudinal blade structure rather than a completely flat green sheet.
float Midrib = 1.0 - smoothstep(0.012, 0.065, abs(U - 0.5));
float Parallel = 1.0 - smoothstep(0.03, 0.13, abs(frac(U * 4.0) - 0.5));
float Edge = smoothstep(0.30, 0.50, abs(U - 0.5));
float Tip = smoothstep(0.66, 1.0, H);
float Tone = 0.94 + 0.14 * Midrib + 0.055 * Parallel - 0.10 * Edge;
float3 Leaf = BaseColor * Tone;
return lerp(Leaf, Leaf * float3(1.09, 0.97, 0.78), Tip * 0.28);
"""

pending = []
for name in ('M_Raven_GrassFresh', 'M_Raven_GrassDry'):
    mat = u.EditorAssetLibrary.load_asset(f'{ROOT}/{name}')
    if not isinstance(mat, u.Material):
        raise RuntimeError(f'Missing expected material {name}')
    wpo = EDIT.get_material_property_input_node(mat, P.MP_WORLD_POSITION_OFFSET)
    if not isinstance(wpo, u.MaterialExpressionCustom) or wpo.get_editor_property('description') != WPO_TAG:
        raise RuntimeError(f'{name}: unexpected WPO, no changes')
    base = EDIT.get_material_property_input_node(mat, P.MP_BASE_COLOR)
    if isinstance(base, u.MaterialExpressionCustom) and base.get_editor_property('description') == TAG:
        u.log(f'RAVENWOOD_LEAF_DETAIL {name}: already installed')
        continue
    if not isinstance(base, u.MaterialExpressionMultiply):
        raise RuntimeError(f'{name}: unexpected base color {base}, no changes')
    if not EDIT.get_material_property_input_node(mat, P.MP_SUBSURFACE_COLOR):
        raise RuntimeError(f'{name}: missing subsurface graph, no changes')
    pending.append((mat, base))

for mat, base in pending:
    uv = EDIT.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -640, -450)
    detail = EDIT.create_material_expression(mat, u.MaterialExpressionCustom, -100, -430)
    detail.set_editor_property('description', TAG)
    detail.set_editor_property('output_type', u.CustomMaterialOutputType.CMOT_FLOAT3)
    inputs = []
    for name in ('BaseColor', 'BladeUV'):
        pin = u.CustomInput()
        pin.set_editor_property('input_name', name)
        inputs.append(pin)
    detail.set_editor_property('inputs', inputs)
    detail.set_editor_property('code', CODE)
    if not EDIT.connect_material_expressions(base, '', detail, 'BaseColor'):
        raise RuntimeError(f'{mat.get_name()}: failed to connect original color')
    if not EDIT.connect_material_expressions(uv, '', detail, 'BladeUV'):
        raise RuntimeError(f'{mat.get_name()}: failed to connect blade UV')
    if not EDIT.connect_material_property(detail, '', P.MP_BASE_COLOR):
        raise RuntimeError(f'{mat.get_name()}: failed to connect detailed color')
    EDIT.recompile_material(mat)

for mat, base in pending:
    new_base = EDIT.get_material_property_input_node(mat, P.MP_BASE_COLOR)
    wind = EDIT.get_material_property_input_node(mat, P.MP_WORLD_POSITION_OFFSET)
    if not isinstance(new_base, u.MaterialExpressionCustom) or new_base.get_editor_property('description') != TAG:
        raise RuntimeError(f'{mat.get_name()}: wrong base color after wiring')
    if wind.get_editor_property('description') != WPO_TAG:
        raise RuntimeError(f'{mat.get_name()}: rooted wind changed unexpectedly')
    if not u.EditorAssetLibrary.save_loaded_asset(mat, False):
        raise RuntimeError(f'{mat.get_name()}: save failed')
    u.log(f'RAVENWOOD_LEAF_DETAIL {mat.get_name()}: midrib, fine veins and warm tips; WPO preserved')
