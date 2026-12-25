"""Refine the four fern scans' shared material; no geometry or samples added."""
import unreal as u
L=u.EditorAssetLibrary
E=u.MaterialEditingLibrary
P=u.MaterialProperty
root='/Game/Ravenwood/ScanProps'
path=root+'/Materials/M_Scan_Fern'
m=L.load_asset(path)
assert isinstance(m,u.Material)
refs={str(x) for x in L.find_package_referencers_for_asset(path,False)}
allowed={root+'/Meshes/SM_Scan_Fern_%02d'%i for i in range(1,5)}
assert refs and refs<=allowed,refs
assert m.get_editor_property('two_sided') and m.get_editor_property('tangent_space_normal')
assert m.get_editor_property('blend_mode')==u.BlendMode.BLEND_MASKED
assert m.get_editor_property('shading_model')==u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE
base=E.get_material_property_input_node(m,P.MP_BASE_COLOR)
sub=E.get_material_property_input_node(m,P.MP_SUBSURFACE_COLOR)
rough=E.get_material_property_input_node(m,P.MP_ROUGHNESS)
spec=E.get_material_property_input_node(m,P.MP_SPECULAR)
normal=E.get_material_property_input_node(m,P.MP_NORMAL)
mask=E.get_material_property_input_node(m,P.MP_OPACITY_MASK)
assert isinstance(base,u.MaterialExpressionMultiply) and base.get_editor_property('desc')=='RW_SurfaceResponse_01'
assert isinstance(sub,u.MaterialExpressionMultiply) and isinstance(rough,u.MaterialExpressionClamp)
assert isinstance(spec,u.MaterialExpressionConstant) and abs(spec.get_editor_property('r')-.19)<.001
assert isinstance(normal,u.MaterialExpressionTextureSample) and isinstance(mask,u.MaterialExpressionTextureSample)
def inputs(node): return list(E.get_inputs_for_material_expression(m,node))
def close(a,b): return abs(a-b)<.001
def matching(items,typ,cond):
    found=[n for n in items if isinstance(n,typ) and cond(n)]
    assert len(found)==1,found
    return found[0]
old_color=matching(inputs(base),u.MaterialExpressionMultiply,lambda n: n in inputs(sub))
def original_tint(n):
    c=n.get_editor_property('constant');return close(c.r,.64) and close(c.g,.74) and close(c.b,.56)
tint=matching(inputs(old_color),u.MaterialExpressionConstant3Vector,original_tint)
trans=matching(inputs(sub),u.MaterialExpressionConstant,lambda n:close(n.get_editor_property('r'),.33))
minimum=matching(inputs(rough),u.MaterialExpressionConstant,lambda n:close(n.get_editor_property('r'),.72))
maximum=matching(inputs(rough),u.MaterialExpressionConstant,lambda n:close(n.get_editor_property('r'),.96))
u.log(f'RAVENWOOD_FERN_PRE refs={refs} tint=(.64,.74,.56) trans=.33 rough=.72..96 spec=.19')
# Preserve textured albedo, mask and scan normals. Soften over-bright green,
# lower thin leaf transmission slightly; avoid a shiny spotlight hotspot.
tint.set_editor_property('constant',u.LinearColor(.56,.60,.49,1))
trans.set_editor_property('r',.25)
minimum.set_editor_property('r',.79)
E.recompile_material(m)
for prop,expected in [(P.MP_BASE_COLOR,base),(P.MP_SUBSURFACE_COLOR,sub),(P.MP_ROUGHNESS,rough),(P.MP_SPECULAR,spec),(P.MP_NORMAL,normal),(P.MP_OPACITY_MASK,mask)]:
    assert E.get_material_property_input_node(m,prop)==expected,prop
assert L.save_loaded_asset(m,False)
u.log('RAVENWOOD_FERN_POST tint=(.56,.60,.49) trans=.25 rough=.79..96 spec=.19; original graph and maps retained')
