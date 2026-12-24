"""Ravenwood: mask dark wetland material by actual mesh-supplied water depth.

Uses one existing animated normal sample, no extra textures, translucency,
reflection capture, collision, or actors. White vertex color remains a valid
deep-water fallback for meshes authored before depth tinting.
"""
import unreal as u

PATH = '/Game/Ravenwood/ForestFloor/Materials/M_Raven_ShallowWater'
TAG = 'RAVENWOOD_WET_DEPTH_TINT_V1'
EDIT = u.MaterialEditingLibrary
P = u.MaterialProperty
mat = u.EditorAssetLibrary.load_asset(PATH)
if not isinstance(mat, u.Material):
    raise RuntimeError(f'Missing expected water material {PATH}')
base = EDIT.get_material_property_input_node(mat, P.MP_BASE_COLOR)
normal = EDIT.get_material_property_input_node(mat, P.MP_NORMAL)
rough = EDIT.get_material_property_input_node(mat, P.MP_ROUGHNESS)
spec = EDIT.get_material_property_input_node(mat, P.MP_SPECULAR)
metal = EDIT.get_material_property_input_node(mat, P.MP_METALLIC)
if not all(isinstance(n, u.MaterialExpressionConstant) for n in (rough, spec, metal)):
    raise RuntimeError('Unexpected PBR scalar inputs; refusing to alter material.')
if not isinstance(normal, u.MaterialExpressionLinearInterpolate):
    raise RuntimeError('Unexpected normal graph; refusing to alter existing ripples.')
if isinstance(base, u.MaterialExpressionCustom) and base.get_editor_property('description') == TAG:
    u.log('RAVENWOOD_WET_DEPTH already installed')
else:
    if not isinstance(base, u.MaterialExpressionLinearInterpolate):
        raise RuntimeError('Unexpected base color; refusing to replace unrelated material.')
    depth = EDIT.create_material_expression(mat, u.MaterialExpressionVertexColor, -710, 530)
    detail = EDIT.create_material_expression(mat, u.MaterialExpressionCustom, -60, 300)
    detail.set_editor_property('description', TAG)
    detail.set_editor_property('output_type', u.CustomMaterialOutputType.CMOT_FLOAT3)
    inputs = []
    for name in ('Depth', 'OldColor', 'Ripple'):
        pin = u.CustomInput()
        pin.set_editor_property('input_name', name)
        inputs.append(pin)
    detail.set_editor_property('inputs', inputs)
    detail.set_editor_property('code', """
        float D = smoothstep(0.025, 0.87, saturate(Depth));
        float Gray = dot(OldColor, float3(0.2126, 0.7152, 0.0722));
        // Mud, moss and submerged leaf litter are visible in shallow water.
        // Keep a dark neutral-cool reflection rather than saturated blue.
        float3 Bottom = lerp(float3(0.027,0.034,0.017),float3(0.0065,0.012,0.011),D);
        float3 Reflection = Gray*float3(0.62,0.76,0.73);
        float RippleTone = saturate(0.88+0.38*Ripple.x+0.23*Ripple.y);
        return (Bottom+Reflection*0.36)*lerp(0.91,1.08,RippleTone);
    """)
    assert EDIT.connect_material_expressions(depth, 'R', detail, 'Depth')
    assert EDIT.connect_material_expressions(base, '', detail, 'OldColor')
    assert EDIT.connect_material_expressions(normal, '', detail, 'Ripple')
    assert EDIT.connect_material_property(detail, '', P.MP_BASE_COLOR)
    # Physically dielectric water; broad subdued ripples, not metallic blue plastic.
    rough.set_editor_property('r', 0.39)
    spec.set_editor_property('r', 0.44)
    metal.set_editor_property('r', 0.0)
    EDIT.recompile_material(mat)
    if EDIT.get_material_property_input_node(mat, P.MP_NORMAL) != normal:
        raise RuntimeError('Existing normal graph changed unexpectedly')
    if not u.EditorAssetLibrary.save_loaded_asset(mat, False):
        raise RuntimeError('Water material save failed')
    u.log('RAVENWOOD_WET_DEPTH installed depth-driven muddy rim, cool dark water, existing ripples')
