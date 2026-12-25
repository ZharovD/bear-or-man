"""Broader muted bark variation for spruce/fir: reuse existing macro graph,
three scanned bark maps and shader cost. Run UE5.9 Python commandlet."""
import unreal as u
L=u.EditorAssetLibrary
E=u.MaterialEditingLibrary
P=u.MaterialProperty
ROOT='/Game/Ravenwood'
path=ROOT+'/Materials/M_Bark_Spruce'
m=L.load_asset(path)
assert isinstance(m,u.Material),path
refs={str(x) for x in L.find_package_referencers_for_asset(path,False)}
allowed={ROOT+'/'+folder+'/'+name for folder,names in (
    ('Meshes',('SM_Shade_Fir_01','SM_Shade_Spruce_01','SM_Shade_Spruce_02','SM_Dead_Snag_01','SM_Raven_Pine_01','SM_Raven_Pine_02')),
    ('ReferenceArt/Canopies',('SM_Shade_Fir_01_Canopy','SM_Shade_Spruce_01_Canopy','SM_Shade_Spruce_02_Canopy','SM_Raven_Pine_01_Canopy','SM_Raven_Pine_02_Canopy')),
    ('ReferenceArt/CanopiesLOD',('SM_Shade_Fir_01_Canopy','SM_Shade_Spruce_01_Canopy','SM_Shade_Spruce_02_Canopy','SM_Raven_Pine_01_Canopy','SM_Raven_Pine_02_Canopy')),
    ('ReferenceArt/CanopyAsymmetricSources',('SM_Shade_Spruce_02_Canopy_Drooping','SM_Shade_Spruce_01_Canopy_BranchStudy','SM_Raven_Pine_01_Canopy_BranchStudy')),
    ('ReferenceArt/CanopyBranchSources',('SM_Shade_Spruce_01_Canopy_BranchStudy','SM_Raven_Pine_01_Canopy_BranchStudy')),
    ('ForestFloor/Meshes',('SM_Fallen_Spruce_Rootplate','SM_Fallen_Pine_Splintered','SM_Fallen_Deadwood_Forks','SM_Terrain_Ditch_ErodedCurve','SM_Terrain_Ditch_Washout','SM_Terrain_Pit_RootHollow','SM_Terrain_Pit_SlumpedBank')),
) for name in names}
u.log(f'RAVENWOOD_AL_REFS {sorted(refs)}')
assert refs and refs<=allowed,refs-allowed
props={p:E.get_material_property_input_node(m,p) for p in (P.MP_BASE_COLOR,P.MP_NORMAL,P.MP_ROUGHNESS,P.MP_SPECULAR)}
base=props[P.MP_BASE_COLOR]
assert isinstance(base,u.MaterialExpressionMultiply) and base.get_editor_property('desc')=='RW_SurfaceResponse_01',base
def get_inputs(node): return list(E.get_inputs_for_material_expression(m,node))
def one(nodes,cls,predicate=lambda v:True):
    matches=[n for n in nodes if isinstance(n,cls) and predicate(n)]
    assert len(matches)==1,matches
    return matches[0]
def close_color(node,c):
    v=node.get_editor_property('constant')
    return max(abs(v.r-c[0]),abs(v.g-c[1]),abs(v.b-c[2]))<.001
tint=one(get_inputs(base),u.MaterialExpressionLinearInterpolate)
parts=get_inputs(tint)
dark=one(parts,u.MaterialExpressionConstant3Vector,lambda n:close_color(n,(.74,.79,.74)))
warm=one(parts,u.MaterialExpressionConstant3Vector,lambda n:close_color(n,(1.10,1.07,1.00)))
macro=one(parts,u.MaterialExpressionCustom,lambda n:n.get_editor_property('description')=='Broad broken substrate variation')
span=one(get_inputs(macro),u.MaterialExpressionConstant,lambda n:abs(n.get_editor_property('r')-205.0)<.01)
u.log('RAVENWOOD_AL_PRE macroSpan=205 dark=(.74,.79,.74) warm=(1.10,1.07,1.00)')
dark.set_editor_property('constant',u.LinearColor(.55,.65,.59,1))
warm.set_editor_property('constant',u.LinearColor(.95,.83,.72,1))
span.set_editor_property('r',365.0)
E.recompile_material(m)
for p,node in props.items():
    assert E.get_material_property_input_node(m,p)==node,p
assert L.save_loaded_asset(m,False)
u.log('RAVENWOOD_AL_COMPLETE macroSpan=365 dark=(.55,.65,.59) warm=(.95,.83,.72); original expression graph and scanned maps unchanged')
