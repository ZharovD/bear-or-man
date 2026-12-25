"""Revise only the four shrub membrane materials, retaining existing UV/layout, normals
and roughness. Run UE5.9 Python commandlet; no new material samples or geometry."""
import unreal as u

ROOT='/Game/Ravenwood/ForestFloor'
L=u.EditorAssetLibrary
E=u.MaterialEditingLibrary
P=u.MaterialProperty
allowed={ROOT+'/Meshes/'+name for name in ('SM_Understory_Hazel','SM_Understory_Bramble','SM_Understory_Broadleaf')}
old_tone='return Membrane * float3(0.72,0.65,0.79);'
new_tone="""// Membrane pigment varies continuously by existing leaf ID and position.
        // Fine mottles fade with distance; avoid the checkerboard of hard cells.
        float Age = smoothstep(0.16,0.90,Variation);
        float Patch = 0.5+0.5*sin(T*19.0+LeafUV.x*13.0+Seed*2.7+1.9*sin(T*7.0-LeafUV.x*5.0));
        float Margin = Close*smoothstep(0.69,1.0,X)*smoothstep(0.51,0.95,Patch);
        float3 Pigment = lerp(float3(0.48,0.43,0.54),float3(0.63,0.57,0.66),Age);
        float3 Weathered = lerp(Pigment,Pigment*float3(1.05,0.90,0.72),Margin*0.40);
        return Membrane * Weathered * (1.0 + Close*(Patch-0.5)*0.13);"""
pending=[]
for suffix in ('autumn','forest','lime','shade'):
    path=ROOT+'/Materials/M_Floor_Leaf_'+suffix
    m=L.load_asset(path)
    assert isinstance(m,u.Material),path
    refs={str(x) for x in L.find_package_referencers_for_asset(path,False)}
    assert refs and refs<=allowed,(path,refs)
    props={p:E.get_material_property_input_node(m,p) for p in (P.MP_BASE_COLOR,P.MP_NORMAL,P.MP_ROUGHNESS,P.MP_SPECULAR,P.MP_SUBSURFACE_COLOR,P.MP_OPACITY_MASK)}
    base=props[P.MP_BASE_COLOR]
    assert isinstance(base,u.MaterialExpressionCustom) and base.get_editor_property('description')=='RAVENWOOD_SHRUB_LEAF_DETAIL_V1',path
    assert props[P.MP_NORMAL].get_editor_property('description')=='RAVENWOOD_SHRUB_VEIN_NORMAL_V1',path
    assert m.get_editor_property('two_sided'),path
    code=base.get_editor_property('code')
    assert code.count(old_tone)==1,(path,code)
    pending.append((m,props,code))
    u.log(f'RAVENWOOD_AK_PRE {suffix} refs={refs}')
for m,props,code in pending:
    base=props[P.MP_BASE_COLOR]
    base.set_editor_property('code',code.replace(old_tone,new_tone))
    E.recompile_material(m)
    for p,node in props.items():
        assert E.get_material_property_input_node(m,p)==node,(m.get_name(),p)
for m,*_ in pending:
    assert L.save_loaded_asset(m,False),m.get_name()
    u.log(f'RAVENWOOD_AK_POST {m.get_name()}')
u.log('RAVENWOOD_AK_COMPLETE materials=4')
