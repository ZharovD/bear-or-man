"""Add distance LODs to the seven scanned rocks and fallen trunk.

Full UE editor Python only. No reimport, no change to LOD0, material or
complex-as-simple collision (LOD0). Masked fern cards are untouched.
"""
import unreal as u

ROOT='/Game/Ravenwood/ScanProps/Meshes/'
LIB=u.EditorAssetLibrary
MESH=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
assert MESH is not None, 'Full editor required'
NAMES={'SM_Scan_Fallen_01':15999,'SM_Scan_MossRock_01':5399,
       'SM_Scan_MossRock_02':5399,'SM_Scan_MossRock_03':5000,
       'SM_Scan_MossRock_04':5399,'SM_Scan_MossRock_05':5399,
       'SM_Scan_MossRock_06':5400}
COLLISION=u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE

def signature(m):
    b=m.get_bounds()
    return (b.origin.x,b.origin.y,b.origin.z,b.box_extent.x,b.box_extent.y,b.box_extent.z)

def material_key(m):
    return [(str(s.get_editor_property('material_slot_name')),s.get_editor_property('material_interface').get_path_name()) for s in m.get_editor_property('static_materials')]

def valid_collision(m):
    body=m.get_editor_property('body_setup')
    return body and body.get_editor_property('collision_trace_flag')==COLLISION and m.get_editor_property('lod_for_collision')==0

plans=[]
for name,triangles in NAMES.items():
    m=LIB.load_asset(ROOT+name)
    assert isinstance(m,u.StaticMesh) and m.get_num_triangles(0)==triangles, name
    assert valid_collision(m),(name,'unexpected collision')
    assert len(m.get_editor_property('static_materials'))==1,name
    assert m.get_num_lods() in (1,4),(name,'unexpected existing LODs')
    plans.append((name,m,triangles,signature(m),material_key(m)))

for name,m,triangles,bounds,slots in plans:
    if m.get_num_lods()==1:
        opts=u.StaticMeshReductionOptions()
        opts.set_editor_property('auto_compute_lod_screen_size',False)
        fractions=(1.0,0.56,0.25,0.09) if name=='SM_Scan_Fallen_01' else ((1.0,0.65,0.34,0.15) if name=='SM_Scan_MossRock_04' else (1.0,0.50,0.20,0.07))
        lods=[]
        for frac,screen in zip(fractions,(1.0,0.23,0.085,0.028)):
            lod=u.StaticMeshReductionSettings()
            lod.set_editor_property('percent_triangles',frac)
            lod.set_editor_property('screen_size',screen)
            lods.append(lod)
        opts.set_editor_property('reduction_settings',lods)
        assert MESH.set_lods(m,opts)==4,(name,'LOD generation failed')
    assert m.get_num_lods()==4 and m.get_num_triangles(0)==triangles,name
    reduced=[m.get_num_triangles(i) for i in range(4)]
    assert all(0<b<a for a,b in zip(reduced,reduced[1:])),(name,reduced)
    assert max(abs(a-b) for a,b in zip(bounds,signature(m)))<0.5,(name,'bounds changed',bounds,signature(m))
    assert material_key(m)==slots,(name,'materials changed')
    assert valid_collision(m),(name,'collision changed')
    u.log(f'RAVENWOOD_SCAN_LOD {name} triangles={reduced} screens={MESH.get_lod_screen_sizes(m)} collisionLOD=0')

for _,m,_,_,_ in plans:
    assert LIB.save_loaded_asset(m,False),m.get_name()
u.log('RAVENWOOD_SCAN_LOD_COMPLETE meshes=7 original collision retained')
