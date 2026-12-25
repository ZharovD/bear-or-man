"""Refine scanned mossy rock response in damp forest, preserving all three maps."""
import unreal as u
L=u.EditorAssetLibrary
E=u.MaterialEditingLibrary
P=u.MaterialProperty
root='/Game/Ravenwood/ScanProps'
path=root+'/Materials/M_Scan_MossRock'
m=L.load_asset(path)
assert isinstance(m,u.Material),path
refs={str(x) for x in L.find_package_referencers_for_asset(path,False)}
allowed={root+'/Meshes/SM_Scan_MossRock_%02d'%i for i in range(1,7)}
assert refs==allowed,refs
assert not m.get_editor_property('two_sided')
base=E.get_material_property_input_node(m,P.MP_BASE_COLOR)
normal=E.get_material_property_input_node(m,P.MP_NORMAL)
rough=E.get_material_property_input_node(m,P.MP_ROUGHNESS)
spec=E.get_material_property_input_node(m,P.MP_SPECULAR)
assert isinstance(base,u.MaterialExpressionMultiply) and isinstance(normal,u.MaterialExpressionTextureSample)
assert isinstance(rough,u.MaterialExpressionTextureSample) and isinstance(spec,u.MaterialExpressionConstant)
assert abs(spec.get_editor_property('r')-.19)<.001
nodes=list(E.get_inputs_for_material_expression(m,base))
tint=[n for n in nodes if isinstance(n,u.MaterialExpressionConstant3Vector)]
color=[n for n in nodes if isinstance(n,u.MaterialExpressionTextureSample)]
assert len(tint)==1 and len(color)==1,nodes
c=tint[0].get_editor_property('constant')
assert abs(c.r-.78)<.001 and abs(c.g-.78)<.001 and abs(c.b-.70)<.001,c
assert color[0].get_editor_property('texture').get_name()=='T_MossRock_Color'
assert normal.get_editor_property('texture').get_name()=='T_MossRock_Normal'
assert rough.get_editor_property('texture').get_name()=='T_MossRock_RoughMask'
u.log(f'RAVENWOOD_MOSSROCK_PRE refs={refs} tint=(.78,.78,.70) spec=.19; original scan textures verified')
old_out=E.get_material_property_input_node_output_name(m,P.MP_BASE_COLOR)
node=E.create_material_expression(m,u.MaterialExpressionCustom,800,-380)
node.set_editor_property('description','RAVENWOOD_MOSSROCK_DAMP_TONE_V1')
node.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
pin=u.CustomInput();pin.set_editor_property('input_name','Scan');node.set_editor_property('inputs',[pin])
# Preserve the actual texture: restrained neutral dampening of bare mineral;
# slightly deeper/more muted green where the scan already carries moss.
# No world-space patterns and no extra texture reads.
node.set_editor_property('code',"""
    float3 B=max(Scan,0.0);
    float Green=(B.g-B.r)/max(B.g+B.r,0.035);
    float Yellow=(B.g-B.b)/max(B.g+B.b,0.035);
    float Moss=smoothstep(-0.23,-0.025,Green)*smoothstep(0.06,0.30,Yellow);
    return B*lerp(float3(0.78,0.81,0.82),float3(0.60,0.76,0.64),Moss);
""")
assert E.connect_material_expressions(base,old_out,node,'Scan')
assert E.connect_material_property(node,'',P.MP_BASE_COLOR)
E.recompile_material(m)
assert E.get_material_property_input_node(m,P.MP_BASE_COLOR)==node
for prop,expected in [(P.MP_NORMAL,normal),(P.MP_ROUGHNESS,rough),(P.MP_SPECULAR,spec)]:
    assert E.get_material_property_input_node(m,prop)==expected,prop
assert L.save_loaded_asset(m,False)
u.log('RAVENWOOD_MOSSROCK_POST preserved albedo/roughness/normal and spec; restrained damp tone derived from existing albedo')
