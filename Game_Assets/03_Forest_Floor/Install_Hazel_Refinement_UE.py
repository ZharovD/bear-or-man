"""Install the refined hazel, preserving its original asset path, bounds and distance LODs.
Run in full UE editor Python. No other meshes or materials are modified.
"""
import unreal as u
from pathlib import Path
import re, json

P='/Game/Ravenwood/ForestFloor/Meshes/SM_Understory_Hazel'
FILE=Path(__file__).resolve().parent/'Hazel_Refinement'/'SM_Understory_Hazel_Refined.fbx'
LIB=u.EditorAssetLibrary
MESH=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
mesh=LIB.load_asset(P)
assert isinstance(mesh,u.StaticMesh) and FILE.is_file()
assert MESH is not None
old_tris=[mesh.get_num_triangles(i) for i in range(mesh.get_num_lods())]
old_screens=list(MESH.get_lod_screen_sizes(mesh))
assert old_tris==[24555,12769,5156,1842],old_tris
def bounds(m):
    b=m.get_bounds()
    return (b.origin.x,b.origin.y,b.origin.z,b.box_extent.x,b.box_extent.y,b.box_extent.z)
old_bounds=bounds(mesh)
def slots(m):
    return [(str(s.get_editor_property('material_slot_name')),s.get_editor_property('material_interface')) for s in m.get_editor_property('static_materials')]
old_slots=dict(slots(mesh))
assert all(old_slots.values())
def canon(s):return re.sub(r'[^A-Za-z0-9_]', '_', s)
canonical={}
for k,m in old_slots.items():
    c=canon(k)
    if c in canonical: assert canonical[c].get_path_name()==m.get_path_name(),(k,c)
    canonical[c]=m
old_paths={m.get_path_name() for m in old_slots.values()}
assert len(old_paths)==6,(old_slots,old_paths)
u.log(f'RAVENWOOD_HAZEL_PRE tris={old_tris} screens={old_screens} bounds={old_bounds} slots={list(old_slots)}')
assert MESH.import_lod(mesh,0,str(FILE))==0
new_slots=slots(mesh)
for i,(k,m) in enumerate(new_slots):
    material=old_slots.get(k) or canonical.get(canon(k))
    assert material is not None,(k,list(old_slots))
    mesh.set_material(i,material)
assert {m.get_path_name() for _,m in slots(mesh)}==old_paths
new_count=mesh.get_num_triangles(0)
assert new_count==23770,new_count
assert max(abs(a-b) for a,b in zip(old_bounds,bounds(mesh)))<1.0,(old_bounds,bounds(mesh))
opts=u.StaticMeshReductionOptions()
opts.set_editor_property('auto_compute_lod_screen_size',False)
levels=[]
for fraction,screen in ((1.0,old_screens[0]),(.52,old_screens[1]),(.21,old_screens[2]),(.075,old_screens[3])):
    level=u.StaticMeshReductionSettings()
    level.set_editor_property('percent_triangles',fraction)
    level.set_editor_property('screen_size',screen)
    levels.append(level)
opts.set_editor_property('reduction_settings',levels)
assert MESH.set_lods(mesh,opts)==4
after=[mesh.get_num_triangles(i) for i in range(4)]
screens=list(MESH.get_lod_screen_sizes(mesh))
if len(screens)==len(old_screens) and any(abs(a-b)>=.0001 for a,b in zip(screens,old_screens)):
    MESH.set_lod_screen_sizes(mesh,old_screens);screens=list(MESH.get_lod_screen_sizes(mesh))
assert len(screens)==len(old_screens) and all(abs(a-b)<.0001 for a,b in zip(screens,old_screens)),screens
assert after[0]==new_count and all(0<b<a for a,b in zip(after,after[1:])) and all(n<=o for n,o in zip(after,old_tris)),after
assert {m.get_path_name() for _,m in slots(mesh)}==old_paths
assert max(abs(a-b) for a,b in zip(old_bounds,bounds(mesh)))<1.0,(old_bounds,bounds(mesh))
assert LIB.save_loaded_asset(mesh,False)
u.log(f'RAVENWOOD_HAZEL_INSTALL_COMPLETE tris={after} screens={screens} bounds={bounds(mesh)} slots={list(dict(slots(mesh)))}')

