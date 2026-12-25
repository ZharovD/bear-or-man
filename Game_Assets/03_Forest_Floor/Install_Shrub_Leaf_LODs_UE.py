"""Install leaf-local UVs and distance LODs on only the three shrubs.
Run via full Unreal Editor Python (-ExecutePythonScript), not NullRHI commandlet.
Remap_Shrub_Leaf_UV.py produces the audited FBX files beforehand.
"""
import unreal as u
from pathlib import Path
import math
import re
import os

ROOT = '/Game/Ravenwood/ForestFloor'
BASE = Path(os.environ.get('RAVENWOOD_PROJECT',r'G:\Bear_or_man_UE59'))/'Game_Assets'/'03_Forest_Floor'/'FBX'
LIB = u.EditorAssetLibrary
MESH = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
EDIT = u.MaterialEditingLibrary
P = u.MaterialProperty
assert MESH is not None, 'Full Unreal Editor required for static mesh LODs'
NAMES = {'SM_Understory_Hazel':24555,'SM_Understory_Bramble':52157,'SM_Understory_Broadleaf':19642}
TAG = 'RAVENWOOD_SHRUB_LEAF_DETAIL_V1'

def slots(mesh):
    return [(str(s.get_editor_property('material_slot_name')),s.get_editor_property('material_interface'))
            for s in mesh.get_editor_property('static_materials')]

def signature(mesh):
    b = mesh.get_bounds()
    return (b.origin.x,b.origin.y,b.origin.z,b.box_extent.x,b.box_extent.y,b.box_extent.z)

def material_key(m):
    return m.get_path_name() if m else None

# Preflight all original assets and exclusively shared leaf materials before editing.
plans = []
for name,triangles in NAMES.items():
    mesh = LIB.load_asset(ROOT+'/Meshes/'+name)
    assert isinstance(mesh,u.StaticMesh) and mesh.get_num_triangles(0)==triangles, (name,mesh)
    assert (BASE/(name+'.fbx')).is_file(),name
    old_slots=dict(slots(mesh))
    assert len(old_slots)==6 and all(old_slots.values()), (name,old_slots)
    plans.append((name,mesh,triangles,old_slots,signature(mesh)))

materials = []
for suffix in ('autumn','forest','lime','shade'):
    m = LIB.load_asset(ROOT+'/Materials/M_Floor_Leaf_'+suffix)
    assert isinstance(m,u.Material), suffix
    refs = set(str(x) for x in LIB.find_package_referencers_for_asset(ROOT+'/Materials/M_Floor_Leaf_'+suffix,False))
    assert refs <= {ROOT+'/Meshes/'+name for name in NAMES}, (suffix,refs)
    old = EDIT.get_material_property_input_node(m,P.MP_BASE_COLOR)
    assert isinstance(old,(u.MaterialExpressionMultiply,u.MaterialExpressionCustom)), (suffix,old)
    materials.append((m,old))

ready = []
for name,mesh,triangles,old_slots,old_bounds in plans:
    index = MESH.import_lod(mesh,0,str(BASE/(name+'.fbx')))
    assert index == 0, (name,index)
    new_slots = slots(mesh)
    # Interchange sanitizes FBX slot names containing spaces/pipes, appending
    # matching aliases. Bind every alias to the original material, not WorldGrid.
    canonical = {re.sub(r'[^A-Za-z0-9_]', '_', k): k for k in old_slots}
    def original_slot(k):
        return k if k in old_slots else canonical.get(k)
    assert {original_slot(k) for k,_ in new_slots} == set(old_slots), (name,new_slots)
    for i,(k,m) in enumerate(new_slots):
        mesh.set_material(i,old_slots[original_slot(k)])
    assert mesh.get_num_triangles(0)==triangles, (name,mesh.get_num_triangles(0))
    assert max(abs(a-b) for a,b in zip(old_bounds,signature(mesh)))<1.0, (name,old_bounds,signature(mesh))
    opts = u.StaticMeshReductionOptions()
    opts.set_editor_property('auto_compute_lod_screen_size',False)
    levels = []
    for fraction,screen in ((1.0,1.0),(0.52,0.27),(0.21,0.108),(0.075,0.042)):
        level = u.StaticMeshReductionSettings()
        level.set_editor_property('percent_triangles',fraction)
        level.set_editor_property('screen_size',screen)
        levels.append(level)
    opts.set_editor_property('reduction_settings',levels)
    assert MESH.set_lods(mesh,opts)==4,(name,'LOD generation failed')
    assert mesh.get_num_lods()==4 and mesh.get_num_triangles(0)==triangles, name
    reduced = [mesh.get_num_triangles(i) for i in range(4)]
    assert all(0<b<a for a,b in zip(reduced,reduced[1:])),(name,reduced)
    assert all(original_slot(k) and material_key(m)==material_key(old_slots[original_slot(k)]) for k,m in slots(mesh)),name
    ready.append(mesh)
    u.log(f'RAVENWOOD_SHRUB_LOD {name} triangles={reduced} screens={MESH.get_lod_screen_sizes(mesh)}')

for mat,old in materials:
    if isinstance(old,u.MaterialExpressionCustom) and old.get_editor_property('description')==TAG:
        continue
    base_output=EDIT.get_material_property_input_node_output_name(mat,P.MP_BASE_COLOR)
    uv=EDIT.create_material_expression(mat,u.MaterialExpressionTextureCoordinate,-100,-700)
    pixel_depth=EDIT.create_material_expression(mat,u.MaterialExpressionPixelDepth,-100,-550)
    detail=EDIT.create_material_expression(mat,u.MaterialExpressionCustom,240,-430)
    detail.set_editor_property('description',TAG)
    detail.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
    pins=[]
    for name in ('Base','LeafUV','Distance'):
        pin=u.CustomInput()
        pin.set_editor_property('input_name',name)
        pins.append(pin)
    detail.set_editor_property('inputs',pins)
    detail.set_editor_property('code',"""
        float T = saturate((frac(LeafUV.y)-0.012)/0.976);
        float X = saturate(abs(LeafUV.x-0.5)*2.0);
        float Seed = floor(LeafUV.y);
        float Variation = frac(Seed * 0.618034 + 0.121);
        float Long = 1.0-smoothstep(0.012,0.060,X);
        float S = T-X*(0.16+0.07*Variation);
        float Branch = 1.0-smoothstep(0.025,0.15,abs(frac(S*7.0+0.15)-0.5));
        float Veins = Long*0.19 + Branch*0.095*(1.0-smoothstep(0.76,1.0,X));
        float Edge = smoothstep(0.82,1.0,X);
        float Tips = smoothstep(0.68,1.0,T);
        float Speckle=frac((floor(T*18.0)*3.11+floor(LeafUV.x*12.0)*7.17+Seed)*0.327);
        float Grain=(Speckle-0.5)*0.10;
        float Close=1.0-smoothstep(450.0,1250.0,Distance);
        float3 Leaf = Base*(0.84+0.24*Variation+Close*(Veins-0.10*Edge+Grain));
        Leaf=lerp(Leaf,Leaf*float3(1.13,0.94,0.69),Close*Tips*(0.18+0.20*Variation));
        return lerp(Base*float3(0.90,0.91,0.90),Leaf,Close);
    """)
    assert EDIT.connect_material_expressions(old,base_output,detail,'Base')
    assert EDIT.connect_material_expressions(uv,'',detail,'LeafUV')
    assert EDIT.connect_material_expressions(pixel_depth,'',detail,'Distance')
    assert EDIT.connect_material_property(detail,'',P.MP_BASE_COLOR)
    spec=EDIT.get_material_property_input_node(mat,P.MP_SPECULAR)
    if not spec:
        spec=EDIT.create_material_expression(mat,u.MaterialExpressionConstant,180,180)
        assert EDIT.connect_material_property(spec,'',P.MP_SPECULAR)
    assert isinstance(spec,u.MaterialExpressionConstant),mat.get_name()
    spec.set_editor_property('r',0.31)
    EDIT.recompile_material(mat)

for m in ready:
    assert LIB.save_loaded_asset(m,False),m.get_name()
for m,_ in materials:
    assert LIB.save_loaded_asset(m,False),m.get_name()
u.log('RAVENWOOD_SHRUB_INSTALL_COMPLETE meshes=3 leafMaterials=4')
