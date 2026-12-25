"""Depth-faded submerged sediment on existing opaque shallow water.

One additional sample of the already installed muddy-leaf photoscan; no new
textures, render targets, planar reflection, transparency, mesh or collision.
"""
import unreal as u
PATH='/Game/Ravenwood/ForestFloor/Materials/M_Raven_ShallowWater'
TAG='RAVENWOOD_WET_SHORE_SEDIMENT_V1'
E=u.MaterialEditingLibrary
P=u.MaterialProperty
m=u.EditorAssetLibrary.load_asset(PATH)
assert isinstance(m,u.Material), PATH
base=E.get_material_property_input_node(m,P.MP_BASE_COLOR)
normal=E.get_material_property_input_node(m,P.MP_NORMAL)
rough=E.get_material_property_input_node(m,P.MP_ROUGHNESS)
spec=E.get_material_property_input_node(m,P.MP_SPECULAR)
metal=E.get_material_property_input_node(m,P.MP_METALLIC)
assert isinstance(base,u.MaterialExpressionCustom) and base.get_editor_property('description')=='RAVENWOOD_WET_DEPTH_TINT_V1'
assert isinstance(normal,u.MaterialExpressionLinearInterpolate)
assert all(isinstance(n,u.MaterialExpressionConstant) for n in (rough,spec,metal))
assert abs(rough.get_editor_property('r')-.39)<.001 and abs(spec.get_editor_property('r')-.44)<.001 and abs(metal.get_editor_property('r'))<.001
nodes=list(E.get_inputs_for_material_expression(m,base))
depth=[n for n in nodes if isinstance(n,u.MaterialExpressionVertexColor)]
assert len(depth)==1, nodes
tex=u.EditorAssetLibrary.load_asset('/Game/Ravenwood/ReferenceArt/Ground/T_Ref_brown_mud_leaves_01_diffuse')
assert isinstance(tex,u.Texture2D)
# Water UVs are projected from XY in centimetres / 440; use the existing soil map.
uv=E.create_material_expression(m,u.MaterialExpressionTextureCoordinate,-1000,690)
uv.set_editor_property('u_tiling',2.8)
uv.set_editor_property('v_tiling',2.8)
texture=E.create_material_expression(m,u.MaterialExpressionTextureSample,-790,690)
texture.set_editor_property('texture',tex)
texture.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_COLOR)
assert E.connect_material_expressions(uv,'',texture,'Coordinates')
node=E.create_material_expression(m,u.MaterialExpressionCustom,240,350)
node.set_editor_property('description',TAG)
node.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
pins=[]
for name in ('Depth','OldSurface','Sediment','Ripple'):
    pin=u.CustomInput(); pin.set_editor_property('input_name',name); pins.append(pin)
node.set_editor_property('inputs',pins)
node.set_editor_property('code',"""
float D=saturate(Depth);
// Muddy leaf pattern fades out with water depth. In the deepest part retain
// the existing cold reflection approximation, not an apparent solid floor.
float Shallow=1.0-smoothstep(0.035,0.59,D);
float3 S=max(Sediment,0.0)*float3(0.32,0.35,0.25);
float3 Water=OldSurface*float3(0.94,1.00,0.92);
float RippleContrast=clamp(1.0+0.38*Ripple.x-0.28*Ripple.y,0.79,1.21);
return lerp(Water*RippleContrast,S+Water*0.36,Shallow*0.80);
""")
assert E.connect_material_expressions(depth[0],'R',node,'Depth')
assert E.connect_material_expressions(base,'',node,'OldSurface')
assert E.connect_material_expressions(texture,'RGB',node,'Sediment')
assert E.connect_material_expressions(normal,'',node,'Ripple')
assert E.connect_material_property(node,'',P.MP_BASE_COLOR)
rough.set_editor_property('r',.34)
E.recompile_material(m)
assert E.get_material_property_input_node(m,P.MP_NORMAL)==normal
assert E.get_material_property_input_node(m,P.MP_SPECULAR)==spec
assert E.get_material_property_input_node(m,P.MP_METALLIC)==metal
assert E.get_material_property_input_node(m,P.MP_BASE_COLOR)==node
assert u.EditorAssetLibrary.save_loaded_asset(m,False)
u.log('RAVENWOOD_WET_SEDIMENT installed shore texture depth fade, original animated normal and dielectric spec retained')
