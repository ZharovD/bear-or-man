"""Two-sided grass foliage: folded tangent-space normals without back-face blackout.
Preserve existing base colour, subsurface and vertex wind/contact expressions.
"""
import unreal as u
ROOT = '/Game/Ravenwood/ForestFloor/Materials'
TAG = 'RAVENWOOD_GRASS_FOLDED_NORMAL_V1'
EDIT = u.MaterialEditingLibrary
P = u.MaterialProperty
pending = []
for name in ('M_Raven_GrassFresh', 'M_Raven_GrassDry'):
    mat = u.EditorAssetLibrary.load_asset(f'{ROOT}/{name}')
    if not isinstance(mat,u.Material):
        raise RuntimeError(f'Missing {name}')
    if not mat.get_editor_property('two_sided') or not mat.get_editor_property('tangent_space_normal'):
        raise RuntimeError(f'{name}: unexpected normal space/two-sided settings')
    base = EDIT.get_material_property_input_node(mat,P.MP_BASE_COLOR)
    wpo = EDIT.get_material_property_input_node(mat,P.MP_WORLD_POSITION_OFFSET)
    sub = EDIT.get_material_property_input_node(mat,P.MP_SUBSURFACE_COLOR)
    old = EDIT.get_material_property_input_node(mat,P.MP_NORMAL)
    if not isinstance(base,u.MaterialExpressionCustom) or base.get_editor_property('description') != 'RAVENWOOD_GRASS_LEAF_DETAIL_V1':
        raise RuntimeError(f'{name}: unexpected base')
    if not isinstance(wpo,u.MaterialExpressionCustom) or wpo.get_editor_property('description') != 'RAVENWOOD_WIND_BODY_V2' or sub is None:
        raise RuntimeError(f'{name}: unexpected grass WPO/subsurface')
    if isinstance(old,u.MaterialExpressionCustom) and old.get_editor_property('description') == TAG:
        u.log(f'RAVENWOOD_GRASS_NORMAL {name}: already installed')
        continue
    if old is not None:
        raise RuntimeError(f'{name}: existing normal expression {old}, no changes')
    pending.append((mat,base,wpo,sub))
for mat,base,wpo,sub in pending:
    uv = EDIT.create_material_expression(mat,u.MaterialExpressionTextureCoordinate,-780,-120)
    sign = EDIT.create_material_expression(mat,u.MaterialExpressionTwoSidedSign,-780,30)
    node = EDIT.create_material_expression(mat,u.MaterialExpressionCustom,-350,-120)
    node.set_editor_property('description',TAG)
    node.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
    pins=[]
    for name in ('BladeUV','FaceSign'):
        pin=u.CustomInput(); pin.set_editor_property('input_name',name); pins.append(pin)
    node.set_editor_property('inputs',pins)
    node.set_editor_property('code',"""
// Same upward vertex normal on both sides; a small transverse fold catches moonlight.
float U = saturate(BladeUV.x);
float H = saturate(BladeUV.y);
float Fold = (2.0 * U - 1.0) * (0.18 + 0.14 * H);
return normalize(float3(Fold, 0.0, 1.0)) * FaceSign;
""")
    assert EDIT.connect_material_expressions(uv,'',node,'BladeUV')
    assert EDIT.connect_material_expressions(sign,'',node,'FaceSign')
    assert EDIT.connect_material_property(node,'',P.MP_NORMAL)
    EDIT.recompile_material(mat)
    assert EDIT.get_material_property_input_node(mat,P.MP_NORMAL).get_editor_property('description') == TAG
    assert EDIT.get_material_property_input_node(mat,P.MP_BASE_COLOR) == base
    assert EDIT.get_material_property_input_node(mat,P.MP_WORLD_POSITION_OFFSET) == wpo
    assert EDIT.get_material_property_input_node(mat,P.MP_SUBSURFACE_COLOR) == sub
for mat,base,wpo,sub in pending:
    if not u.EditorAssetLibrary.save_loaded_asset(mat,False):
        raise RuntimeError(f'{mat.get_name()} save failed')
    u.log(f'RAVENWOOD_GRASS_NORMAL {mat.get_name()}: folded tangent-space normal, wind/color/subsurface preserved')
