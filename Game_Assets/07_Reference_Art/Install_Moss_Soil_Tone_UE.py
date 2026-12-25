"""Preserve the six scanned substrate maps; differentiate damp moss from dead litter.

One existing material only. No added texture fetches, changes to collision, or
changes to lighting/gameplay. The existing base and normal/roughness graphs remain.
"""
import unreal as u

PATH = '/Game/Ravenwood/ReferenceArt/Ground/M_Raven_WetForestSoil'
TAG = 'RAVENWOOD_MOSS_SOIL_TONE_V1'
E = u.MaterialEditingLibrary
P = u.MaterialProperty
mat = u.EditorAssetLibrary.load_asset(PATH)
assert isinstance(mat, u.Material), PATH
base = E.get_material_property_input_node(mat, P.MP_BASE_COLOR)
normal = E.get_material_property_input_node(mat, P.MP_NORMAL)
rough = E.get_material_property_input_node(mat, P.MP_ROUGHNESS)
assert base and isinstance(normal, u.MaterialExpressionLinearInterpolate) and rough
if isinstance(base, u.MaterialExpressionCustom) and base.get_editor_property('description') == TAG:
    u.log('RAVENWOOD_MOSS_SOIL already installed')
else:
    assert isinstance(base, (u.MaterialExpressionLinearInterpolate, u.MaterialExpressionMultiply)), base.get_class().get_name()
    old_out = E.get_material_property_input_node_output_name(mat, P.MP_BASE_COLOR)
    custom = E.create_material_expression(mat, u.MaterialExpressionCustom, 1480, -350)
    custom.set_editor_property('description', TAG)
    custom.set_editor_property('output_type', u.CustomMaterialOutputType.CMOT_FLOAT3)
    pin = u.CustomInput()
    pin.set_editor_property('input_name', 'ScannedColor')
    custom.set_editor_property('inputs', [pin])
    custom.set_editor_property('code', """
        float3 B=max(ScannedColor,0.0);
        // Green-red contrast is normalized by luminance, so dark needles do
        // not become neon green and orange/brown dead leaves retain their hue.
        float Greenness=(B.g-B.r)/max(B.g+B.r,0.035);
        float Moss=smoothstep(-0.025,0.16,Greenness);
        // Broad neutral dampening controls pale dry-looking substrate; moss
        // remains a muted, deeper green, not a flat or uniform green overlay.
        float3 LitterTone=float3(0.86,0.85,0.82);
        float3 MossTone=float3(0.67,0.91,0.75);
        return B*lerp(LitterTone,MossTone,Moss);
    """)
    assert E.connect_material_expressions(base,old_out,custom,'ScannedColor')
    assert E.connect_material_property(custom,'',P.MP_BASE_COLOR)
    E.recompile_material(mat)
    assert E.get_material_property_input_node(mat,P.MP_NORMAL)==normal
    assert E.get_material_property_input_node(mat,P.MP_ROUGHNESS)==rough
    assert u.EditorAssetLibrary.save_loaded_asset(mat,False)
    u.log('RAVENWOOD_MOSS_SOIL installed: original maps, UV, normal and roughness preserved')
