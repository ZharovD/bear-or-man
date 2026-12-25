"""Soften exclusively the three understory shrubs' four membrane materials.
Keep the UV-local detail and original geometry; use subtle near-field vein normal.
No shared bark/fern materials, foliage density, lighting or flashlight changes.
"""
import unreal as u
ROOT='/Game/Ravenwood/ForestFloor'
LIB=u.EditorAssetLibrary
EDIT=u.MaterialEditingLibrary
P=u.MaterialProperty
TAG='RAVENWOOD_SHRUB_VEIN_NORMAL_V1'
allowed={ROOT+'/Meshes/'+x for x in ('SM_Understory_Hazel','SM_Understory_Bramble','SM_Understory_Broadleaf')}
pending=[]
for suffix in ('autumn','forest','lime','shade'):
    name='M_Floor_Leaf_'+suffix
    path=ROOT+'/Materials/'+name
    material=LIB.load_asset(path)
    assert isinstance(material,u.Material),path
    refs={str(x) for x in LIB.find_package_referencers_for_asset(path,False)}
    assert refs<=allowed,(path,refs)
    base=EDIT.get_material_property_input_node(material,P.MP_BASE_COLOR)
    rough=EDIT.get_material_property_input_node(material,P.MP_ROUGHNESS)
    spec=EDIT.get_material_property_input_node(material,P.MP_SPECULAR)
    normal=EDIT.get_material_property_input_node(material,P.MP_NORMAL)
    assert material.get_editor_property('two_sided') and material.get_editor_property('tangent_space_normal'),name
    assert isinstance(base,u.MaterialExpressionCustom) and base.get_editor_property('description')=='RAVENWOOD_SHRUB_LEAF_DETAIL_V1',name
    assert isinstance(rough,u.MaterialExpressionClamp) and isinstance(spec,u.MaterialExpressionConstant),name
    rough_parts=list(EDIT.get_inputs_for_material_expression(material,rough))
    constants=[n for n in rough_parts if isinstance(n,u.MaterialExpressionConstant)]
    minimum=[n for n in constants if abs(n.get_editor_property('r')-.72)<.001]
    assert len(minimum)==1 and abs(spec.get_editor_property('r')-.31)<.001,(name,rough_parts)
    rough_min=minimum[0]
    assert normal is None,(name,normal)
    code=base.get_editor_property('code')
    assert code.count('return lerp(Base*float3(0.90,0.91,0.90),Leaf,Close);')==1,name
    u.log(f'RAVENWOOD_SHRUB_SURFACE_PRE {name} refs={refs} shading={material.get_editor_property("shading_model")} rough min=.72 spec=.31')
    pending.append((material,base,rough,rough_min,spec,code))
for material,base,rough,rough_min,spec,code in pending:
    # Leaves without a heavy wax layer: lower dielectric highlight, modestly
    # reduced/warmer green diffuse reflectance, preserve distance variation.
    rough_min.set_editor_property('r',.81)
    spec.set_editor_property('r',.20)
    base.set_editor_property('code',code.replace('return lerp(Base*float3(0.90,0.91,0.90),Leaf,Close);',"""
        float3 Membrane = lerp(Base*float3(0.90,0.91,0.90),Leaf,Close);
        return Membrane * float3(0.72,0.65,0.79);
    """))
    # Very subtle shallow relief across the midrib and angled lateral veins.
    # Fade normal perturbation at distance to avoid sparkling/small pixel cost.
    uv=EDIT.create_material_expression(material,u.MaterialExpressionTextureCoordinate,-690,-120)
    depth=EDIT.create_material_expression(material,u.MaterialExpressionPixelDepth,-690,0)
    node=EDIT.create_material_expression(material,u.MaterialExpressionCustom,-300,-120)
    node.set_editor_property('description',TAG)
    node.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
    pins=[]
    for name in ('LeafUV','Distance'):
        pin=u.CustomInput();pin.set_editor_property('input_name',name);pins.append(pin)
    node.set_editor_property('inputs',pins)
    node.set_editor_property('code',"""
        float T = saturate((frac(LeafUV.y)-0.012)/0.976);
        float X = saturate(abs(LeafUV.x-0.5)*2.0);
        float S = sign(LeafUV.x-0.5);
        float Close = 1.0-smoothstep(350.0,850.0,Distance);
        float Var = frac(floor(LeafUV.y)*0.618034+0.121);
        float Phase = frac((T-X*(0.16+0.07*Var))*7.0+0.15)-0.5;
        float Rib = S * (1.0-smoothstep(0.012,0.090,X));
        float Vein = sin(Phase*6.2831853)*(1.0-smoothstep(0.65,1.0,X));
        float Fade = smoothstep(0.03,0.13,T)*(1.0-smoothstep(0.82,1.0,T));
        return normalize(float3(Close*Fade*(0.09*Rib+0.025*S*Vein),Close*Fade*0.055*Vein,1.0));
    """)
    assert EDIT.connect_material_expressions(uv,'',node,'LeafUV')
    assert EDIT.connect_material_expressions(depth,'',node,'Distance')
    assert EDIT.connect_material_property(node,'',P.MP_NORMAL)
    EDIT.recompile_material(material)
    assert EDIT.get_material_property_input_node(material,P.MP_BASE_COLOR)==base
    assert EDIT.get_material_property_input_node(material,P.MP_NORMAL)==node
    assert EDIT.get_material_property_input_node(material,P.MP_ROUGHNESS)==rough
    assert EDIT.get_material_property_input_node(material,P.MP_SPECULAR)==spec
for m,*_ in pending:
    assert LIB.save_loaded_asset(m,False),m.get_name()
    u.log(f'RAVENWOOD_SHRUB_SURFACE_POST {m.get_name()} rough=.81 spec=.20; muted reflective leaf, near vein relief')
