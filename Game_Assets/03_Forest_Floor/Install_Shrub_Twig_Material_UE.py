"""Give the three understory shrubs a distinct young-twig bark material.
Only the existing pine-bark slot is reassigned; leaf, geometry, LODs, bounds,
and the shared tree material remain untouched. Reuses existing CC0 scan maps.
Run with full UE editor Python; StaticMeshEditorSubsystem is unavailable in commandlets.
"""
import unreal as u
L=u.EditorAssetLibrary
E=u.MaterialEditingLibrary
P=u.MaterialProperty
T=u.AssetToolsHelpers.get_asset_tools()
M=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
R='/Game/Ravenwood/ForestFloor'
OUT=R+'/Materials/M_Floor_ShrubTwigs'
OLD='/Game/Ravenwood/Materials/M_Bark_Pine.M_Bark_Pine'
DATA={'SM_Understory_Hazel':[23770,12360,4991,1783],
      'SM_Understory_Bramble':[52157,27122,10953,3912],
      'SM_Understory_Broadleaf':[19642,10214,4124,1473]}
assert not L.does_asset_exist(OUT),'Expected new twig material'
def slots(m):
    return [(str(s.get_editor_property('material_slot_name')),s.get_editor_property('material_interface').get_path_name()) for s in m.get_editor_property('static_materials')]
def bounds(m):
    b=m.get_bounds()
    return tuple(getattr(b.origin,a) for a in ('x','y','z'))+tuple(getattr(b.box_extent,a) for a in ('x','y','z'))
pending=[]
for name,expected in DATA.items():
    mesh=L.load_asset(R+'/Meshes/'+name)
    assert isinstance(mesh,u.StaticMesh)
    old=slots(mesh)
    ids=[i for i,(_,path) in enumerate(old) if path==OLD]
    assert ids==[0] and len(old)==11,(name,old)
    tris=[mesh.get_num_triangles(i) for i in range(mesh.get_num_lods())]
    assert tris==expected,(name,tris)
    screens=list(M.get_lod_screen_sizes(mesh))
    pending.append((mesh,old,ids[0],tris,screens,bounds(mesh)))
    u.log(f'RAVENWOOD_TWIG_PRE {name} tris={tris} screens={screens} slot={ids[0]}')
base=L.load_asset('/Game/Ravenwood/PhotoscanTextures/T_Scan_tree_bark_03_diffuse')
normal=L.load_asset('/Game/Ravenwood/PhotoscanTextures/T_Scan_tree_bark_03_nor_dx')
assert isinstance(base,u.Texture2D) and isinstance(normal,u.Texture2D)
m=T.create_asset('M_Floor_ShrubTwigs',R+'/Materials',u.Material,u.MaterialFactoryNew())
assert isinstance(m,u.Material)
m.set_editor_property('used_with_instanced_static_meshes',True)
m.set_editor_property('two_sided',False)
def n(typ,x,y): return E.create_material_expression(m,typ,x,y)
def wire(a,o,b,i): assert E.connect_material_expressions(a,o,b,i),(a,b,i)
def prop(a,o,p): assert E.connect_material_property(a,o,p),p
def scalar(value,x,y):
    a=n(u.MaterialExpressionConstant,x,y);a.set_editor_property('r',value);return a
def vector(value,x,y):
    a=n(u.MaterialExpressionConstant3Vector,x,y);a.set_editor_property('constant',u.LinearColor(*value,1.0));return a
# Young living twigs: muted grey-brown, not the pale bark of a mature pine.
uv=n(u.MaterialExpressionTextureCoordinate,-1000,0)
uv.set_editor_property('u_tiling',2.0)
uv.set_editor_property('v_tiling',4.0)
b=n(u.MaterialExpressionTextureSample,-760,-220)
b.set_editor_property('texture',base)
b.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_COLOR)
wire(uv,'',b,'UVs')
mul=n(u.MaterialExpressionMultiply,-340,-220)
wire(b,'RGB',mul,'A')
wire(vector((0.12,0.10,0.08),-730,-50),'',mul,'B')
prop(mul,'',P.MP_BASE_COLOR)
# Fine surface relief; mix towards a flat tangent normal to avoid scaled
# mature-tree fissures on small twigs. No extra sample versus the source scan.
ts=n(u.MaterialExpressionTextureSample,-760,240)
ts.set_editor_property('texture',normal)
ts.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
wire(uv,'',ts,'UVs')
mix=n(u.MaterialExpressionLinearInterpolate,-340,240)
wire(vector((0.0,0.0,1.0),-730,460),'',mix,'A')
wire(ts,'RGB',mix,'B')
wire(scalar(.28,-730,570),'',mix,'Alpha')
prop(mix,'',P.MP_NORMAL)
prop(scalar(.89,-320,400),'',P.MP_ROUGHNESS)
prop(scalar(.18,-320,500),'',P.MP_SPECULAR)
E.recompile_material(m)
assert E.get_material_property_input_node(m,P.MP_BASE_COLOR)==mul
assert E.get_material_property_input_node(m,P.MP_NORMAL)==mix
assert L.save_loaded_asset(m,False)
for mesh,old,idx,tris,screens,b in pending:
    mesh.set_material(idx,m)
    after=slots(mesh)
    assert len(after)==len(old) and after[idx][0]==old[idx][0] and after[idx][1]==m.get_path_name()
    assert all(after[i]==old[i] for i in range(len(old)) if i!=idx)
    assert [mesh.get_num_triangles(i) for i in range(mesh.get_num_lods())]==tris
    assert list(M.get_lod_screen_sizes(mesh))==screens
    assert bounds(mesh)==b
    assert L.save_loaded_asset(mesh,False),mesh.get_name()
    u.log(f'RAVENWOOD_TWIG_POST {mesh.get_name()} tris={tris} screens={screens} slot={idx} {after[idx]}')
u.log('RAVENWOOD_TWIG_INSTALL_COMPLETE')