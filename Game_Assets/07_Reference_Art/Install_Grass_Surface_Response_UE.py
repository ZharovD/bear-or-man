"""Reduce harsh flashlight glare and overly bright blade colour while keeping geometry and wind."""
import unreal as u
ROOT = '/Game/Ravenwood/ForestFloor/Materials'
EDIT = u.MaterialEditingLibrary
P = u.MaterialProperty
pending = []
for name in ('M_Raven_GrassFresh', 'M_Raven_GrassDry'):
    mat = u.EditorAssetLibrary.load_asset(f'{ROOT}/{name}')
    assert isinstance(mat,u.Material), name
    base = EDIT.get_material_property_input_node(mat,P.MP_BASE_COLOR)
    wind = EDIT.get_material_property_input_node(mat,P.MP_WORLD_POSITION_OFFSET)
    normal = EDIT.get_material_property_input_node(mat,P.MP_NORMAL)
    sub = EDIT.get_material_property_input_node(mat,P.MP_SUBSURFACE_COLOR)
    rough = EDIT.get_material_property_input_node(mat,P.MP_ROUGHNESS)
    spec = EDIT.get_material_property_input_node(mat,P.MP_SPECULAR)
    assert mat.get_editor_property('two_sided') and mat.get_editor_property('tangent_space_normal'), name
    assert isinstance(base,u.MaterialExpressionCustom) and base.get_editor_property('description')=='RAVENWOOD_GRASS_LEAF_DETAIL_V1', name
    assert isinstance(wind,u.MaterialExpressionCustom) and wind.get_editor_property('description')=='RAVENWOOD_WIND_BODY_V2', name
    assert isinstance(normal,u.MaterialExpressionCustom) and normal.get_editor_property('description')=='RAVENWOOD_GRASS_FOLDED_NORMAL_V1', name
    assert isinstance(sub,u.MaterialExpressionMultiply) and isinstance(rough,u.MaterialExpressionConstant), name
    sub_inputs=list(EDIT.get_inputs_for_material_expression(mat,sub))
    scalars=[i for i in sub_inputs if isinstance(i,u.MaterialExpressionConstant)]
    assert len(scalars)==1, (name,sub_inputs)
    strength=scalars[0]
    old_rough=rough.get_editor_property('r')
    old_sub=strength.get_editor_property('r')
    old_spec=spec.get_editor_property('r') if isinstance(spec,u.MaterialExpressionConstant) else None
    u.log(f'RAVENWOOD_GRASS_SURFACE_PRE {name} rough={old_rough} subsurface={old_sub} spec={old_spec}')
    pristine=abs(old_rough-.73)<.001 and abs(old_sub-.41)<.001 and spec is None
    interim=abs(old_rough-.87)<.001 and abs(old_sub-.28)<.001 and old_spec is not None and abs(old_spec-.26)<.001
    assert pristine or interim, (name, old_rough, old_sub, spec)
    pending.append((mat,base,wind,normal,sub,rough,strength,spec))

for mat,base,wind,normal,sub,rough,strength,spec in pending:
    # Grassy leaves are diffuse, not waxy plastic; keep some dielectric reflection
    # and transmission, but soften the saturated flashlight close-up.
    rough.set_editor_property('r',.87)
    strength.set_editor_property('r',.28)
    if spec is None:
        spec=EDIT.create_material_expression(mat,u.MaterialExpressionConstant,-180,385)
    spec.set_editor_property('r',.26)
    assert EDIT.connect_material_property(spec,'',P.MP_SPECULAR)
    # Same UV detail node, lower reflected leaf albedo and a less electric green.
    # Keep longitudinal rib/edge and warm tip variation from the prior stage.
    code=base.get_editor_property('code')
    previous='return lerp(Leaf, Leaf * float3(1.09, 0.97, 0.78), Tip * 0.28);'
    assert code.count(previous)==1, mat.get_name()
    base.set_editor_property('code',code.replace(previous,"""
float RootShade = lerp(0.72, 0.87, smoothstep(0.04, 0.62, H));
float3 SoftLeaf = Leaf * RootShade * float3(0.96, 0.88, 1.05);
return lerp(SoftLeaf, SoftLeaf * float3(1.14, 0.93, 0.71), Tip * 0.34);
"""))
    EDIT.recompile_material(mat)
    assert EDIT.get_material_property_input_node(mat,P.MP_BASE_COLOR)==base
    assert EDIT.get_material_property_input_node(mat,P.MP_WORLD_POSITION_OFFSET)==wind
    assert EDIT.get_material_property_input_node(mat,P.MP_NORMAL)==normal
    assert EDIT.get_material_property_input_node(mat,P.MP_SUBSURFACE_COLOR)==sub
    assert EDIT.get_material_property_input_node(mat,P.MP_SPECULAR)==spec
    u.log(f'RAVENWOOD_GRASS_SURFACE_POST {mat.get_name()} rough=.87 subsurface=.28 spec=.26, base detail softened, WPO/normal retained')
for mat,*_ in pending:
    assert u.EditorAssetLibrary.save_loaded_asset(mat,False), mat.get_name()
