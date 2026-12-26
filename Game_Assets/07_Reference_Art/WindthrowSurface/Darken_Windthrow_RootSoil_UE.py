"""One material-only correction after Capture9 AW, no asset creation.
Apply only isolated existing RootSoil color multiplier after exact graph preflight.
Retain world-normal, roughness, opacity, collision and lighting.
"""
import unreal as u
ed=u.MaterialEditingLibrary
lib=u.EditorAssetLibrary
TARGET='/Game/Ravenwood/ReferenceArt/DeadSnags/M_Raven_Windthrow_RootSoil'
TEX='/Game/Ravenwood/PhotoscanTextures/T_Scan_forest_leaves_02_diffuse'
FUNC='/Engine/Functions/Engine_MaterialFunctions01/Texturing/WorldAlignedTexture'
OLD=(.68,.64,.56,1.)
NEW=(.16,.19,.22,1.)
m=lib.load_asset(TARGET)
assert isinstance(m,u.Material) and m.get_path_name()==TARGET+'.'+TARGET.rsplit('/',1)[1],m
assert m.get_editor_property('blend_mode')==u.BlendMode.BLEND_OPAQUE
assert not m.get_editor_property('tangent_space_normal')
MP=u.MaterialProperty
roots={p:ed.get_material_property_input_node(m,p) for p in (MP.MP_BASE_COLOR,MP.MP_NORMAL,MP.MP_ROUGHNESS,MP.MP_SPECULAR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET)}
base=roots[MP.MP_BASE_COLOR]
assert isinstance(base,u.MaterialExpressionMultiply),base
assert isinstance(roots[MP.MP_NORMAL],u.MaterialExpressionMaterialFunctionCall)
assert roots[MP.MP_NORMAL].get_editor_property('material_function').get_name()=='WorldAlignedNormal'
assert isinstance(roots[MP.MP_ROUGHNESS],u.MaterialExpressionAdd)
assert all(roots[p] is None for p in (MP.MP_WORLD_POSITION_OFFSET,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET))
def inputs(n):return list(ed.get_inputs_for_material_expression(m,n))
def pins(n):return list(ed.get_material_expression_input_names(n))
def outputs(n):return list(ed.get_input_node_output_names_for_material_expression(n))
def ident(n):return n.get_path_name() if n else None
bi=inputs(base)
assert len(bi)==2 and pins(base)==['A','B'],(bi,pins(base))
color,tint=bi
assert isinstance(color,u.MaterialExpressionMaterialFunctionCall) and isinstance(tint,u.MaterialExpressionConstant3Vector),(color,tint)
assert ident(color.get_editor_property('material_function'))==FUNC+'.WorldAlignedTexture'
assert outputs(base)[0]=='XYZ Texture',outputs(base)
ci=inputs(color); cp=pins(color)
assert len(ci)==len(cp) and cp.count('TextureObject')==1,(ci,cp)
texnode=ci[cp.index('TextureObject')]
assert isinstance(texnode,u.MaterialExpressionTextureObject)
assert ident(texnode.get_editor_property('texture'))==TEX+'.T_Scan_forest_leaves_02_diffuse'
def rgba(v):return (v.r,v.g,v.b,v.a)
def near(a,b):return all(abs(x-y)<1e-5 for x,y in zip(a,b))
assert near(rgba(tint.get_editor_property('constant')),OLD),rgba(tint.get_editor_property('constant'))
nodes=list(ed.get_material_expressions(m)); assert nodes and tint in nodes
users=[ident(n) for n in nodes if tint in inputs(n)]
assert users==[ident(base)],users
assert all(roots[p]!=tint for p in roots),roots
# Preserve graph connectivity, root property connections and every node identity.
def snapshot():
    nlist=list(ed.get_material_expressions(m))
    return {ident(n):(tuple(ident(x) for x in inputs(n)),tuple(outputs(n))) for n in nlist}, {str(p):ident(ed.get_material_property_input_node(m,p)) for p in roots}
before=snapshot()
u.log(f'RAVENWOOD_WINDTHROW_TINT_PREFLIGHT material={TARGET} tintNode={ident(tint)} old={rgba(tint.get_editor_property("constant"))} source={ident(texnode.get_editor_property("texture"))}')
tint.set_editor_property('constant',u.LinearColor(*NEW))
assert near(rgba(tint.get_editor_property('constant')),NEW)
assert snapshot()==before,'Unexpected graph change; refuse save'
ed.recompile_material(m)
assert snapshot()==before,'Unexpected graph change after compile; refuse save'
assert lib.save_loaded_asset(m,False),TARGET
u.log(f'RAVENWOOD_WINDTHROW_TINT_READY material={TARGET} old={OLD} new={NEW} graphUnchanged=1 normalUnchanged=1 roughnessUnchanged=1')
