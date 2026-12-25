"""Import original mushroom props into an isolated UE5.9 asset folder.
Run in UnrealEditor-Cmd <project> -ExecutePythonScript=<this file> -unattended -nop4 -nosplash (renderer enabled; no -NullRHI).
RAVENWOOD_MUSHROOM_SOURCE can point to the source directory; the default is beside this script.
Existing assets are never blindly replaced. Validation occurs before saving newly imported meshes.
"""
import hashlib,json,os
from pathlib import Path
import unreal as u

src=Path(os.environ.get('RAVENWOOD_MUSHROOM_SOURCE',str(Path(__file__).parent/'Candidate')))
data=json.loads((src/'manifest.json').read_text(encoding='utf-8'))
base='/Game/Ravenwood/Mushrooms'
matdir=base+'/Materials'; meshdir=base+'/Meshes'
lib=u.EditorAssetLibrary; tools=u.AssetToolsHelpers.get_asset_tools(); ed=u.MaterialEditingLibrary
names={'SM_Mushroom_BoleteCluster','SM_Mushroom_HoneyCluster','SM_Mushroom_FunnelCluster','SM_Mushroom_BracketShelf'}
assert data['version']=='RAVENWOOD_WOODLAND_FUNGI_V1'
assert set(v['name'] for v in data['variants'])==names and len(data['variants'])==4
palette=data['material_palette']; assert len(palette)==12
mesh_files=[]
for v in data['variants']:
    f=src/v['fbx']; assert f.name==v['name']+'.fbx' and f.is_file()
    assert hashlib.sha256(f.read_bytes()).hexdigest()==v['sha256'],f
    assert len(v['materials'])==3 and set(v['materials'])<=set(palette)
    assert v['collision'] is False
    mesh_files.append((v,f))
for name in palette:
    assert not lib.does_asset_exist(matdir+'/'+name),'Asset exists: inspect or use targeted reimport, not this new-import script: '+name
for v,f in mesh_files:
    assert not lib.does_asset_exist(meshdir+'/'+v['name']),'Mesh exists: inspect before retry: '+v['name']
# UE5.9 legacy FBX consistently preserves imported material slot names and explicit unit settings.
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
assert u.SystemLibrary.get_console_variable_int_value('Interchange.FeatureFlags.Import.FBX')==0,'Legacy FBX importer could not be selected'
sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
assert sm is not None,'Missing StaticMeshEditorSubsystem'
for api in ('has_vertex_colors','get_lod_count','get_simple_collision_count','enable_section_collision','is_section_collision_enabled'):
    assert callable(getattr(sm,api,None)),'Missing UE5.9 static-mesh validation API: '+api
materials={}
for name,p in palette.items():
    m=tools.create_asset(name,matdir,u.Material,u.MaterialFactoryNew()); assert m,name
    m.set_editor_property('used_with_instanced_static_meshes',True)
    m.set_editor_property('two_sided',False)
    color=ed.create_material_expression(m,u.MaterialExpressionConstant3Vector,-550,-140)
    color.set_editor_property('constant',u.LinearColor(*p['linear_rgba']))
    vertex=ed.create_material_expression(m,u.MaterialExpressionVertexColor,-550,100)
    multiply=ed.create_material_expression(m,u.MaterialExpressionMultiply,-260,-100)
    assert ed.connect_material_expressions(color,'',multiply,'A')
    assert ed.connect_material_expressions(vertex,'RGB',multiply,'B')
    assert ed.connect_material_property(multiply,'',u.MaterialProperty.MP_BASE_COLOR)
    rough=ed.create_material_expression(m,u.MaterialExpressionConstant,-260,50)
    rough.set_editor_property('r',p['roughness']); assert ed.connect_material_property(rough,'',u.MaterialProperty.MP_ROUGHNESS)
    spec=ed.create_material_expression(m,u.MaterialExpressionConstant,-260,180)
    spec.set_editor_property('r',0.22); assert ed.connect_material_property(spec,'',u.MaterialProperty.MP_SPECULAR)
    ed.recompile_material(m); materials[name]=m
meshes=[]
for v,f in mesh_files:
    o=u.FbxImportUI()
    for k,val in dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH,import_mesh=True,import_materials=False,import_textures=False,import_as_skeletal=False).items(): o.set_editor_property(k,val)
    d=o.get_editor_property('static_mesh_import_data')
    for k,val in dict(combine_meshes=True,auto_generate_collision=False,convert_scene=True,convert_scene_unit=True,vertex_color_import_option=u.VertexColorImportOption.REPLACE).items(): d.set_editor_property(k,val)
    t=u.AssetImportTask()
    for k,val in dict(automated=True,save=False,replace_existing=False,filename=f.as_posix(),destination_path=meshdir,destination_name=v['name'],factory=u.FbxFactory(),options=o).items():t.set_editor_property(k,val)
    tools.import_asset_tasks([t])
    expected_path=meshdir+'/'+v['name']
    imported={str(x).split('.')[0] for x in t.get_editor_property('imported_object_paths')}
    assert imported=={expected_path},(v['name'],'unexpected import outputs',sorted(imported))
    mesh=lib.load_asset(expected_path)
    assert isinstance(mesh,u.StaticMesh) and mesh.get_path_name().split('.')[0]==expected_path,v['name']
    assert sm.has_vertex_colors(mesh),(v['name'],'missing or all-white RavenwoodTint')
    assert sm.get_lod_count(mesh)==1,(v['name'],'unexpected LOD count')
    triangle_count=mesh.get_num_triangles(0)
    assert triangle_count==v['triangles'],(v['name'],'triangle count mismatch',triangle_count,v['triangles'])
    sections=mesh.get_num_sections(0)
    assert sections==3,(v['name'],'unexpected section count',sections)
    assert sm.get_simple_collision_count(mesh)==0,(v['name'],'generated simple collision')
    slots=mesh.get_editor_property('static_materials'); actual=[str(s.get_editor_property('imported_material_slot_name')) for s in slots]
    assert len(slots)==3 and set(actual)==set(v['materials']),(v['name'],actual)
    for i,name in enumerate(actual):mesh.set_material(i,materials[name])
    b=mesh.get_bounds(); ext=b.box_extent; lo,hi=v['bounds_m']; expected=[(hi[i]-lo[i])*50 for i in range(3)]
    # FBX axis conventions can swap X/Y, but Z must preserve actual scale.
    a=sorted([ext.x,ext.y]); e=sorted(expected[:2]); assert all(abs(q-r)<2 for q,r in zip(a,e)) and abs(ext.z-expected[2])<2,(v['name'],ext,expected)
    assert all(1.0<x<18 for x in (ext.x,ext.y,ext.z)),(v['name'],ext)
    # Ground-cluster stems must seat at the original soil pivot, not at
    # a recentered bounding box. The wood shelf has its own wall mount.
    if v['placement_mode']=='Ground':
        low_z=b.origin.z-ext.z
        assert abs(low_z-lo[2]*100)<0.5,(v['name'],'ground origin mismatch',low_z,lo[2]*100)
        assert abs(low_z+0.3)<0.5,(v['name'],'unexpected stem ground pivot',low_z)
    else:
        assert v['placement_mode']=='WoodShelf',(v['name'],'unknown placement mode')
        # Legacy FBX can swap horizontal axes or reverse the source +X.
        # Record the actual projected axis and sign so a future wood mount
        # can orient to it explicitly; never treat this asset as soil scatter.
        es=[float(ext.x),float(ext.y)]; os=[float(b.origin.x),float(b.origin.y)]
        axis=min(range(2),key=lambda ax:abs(es[ax]-expected[0]))
        assert abs(es[axis]-expected[0])<2,(v['name'],'bracket width conversion',es,expected)
        low_axis=os[axis]-es[axis]; high_axis=os[axis]+es[axis]
        sign='+' if os[axis]>0 else '-'
        mounting_edge=low_axis if sign=='+' else high_axis
        expected_mount=lo[0]*100 if sign=='+' else -lo[0]*100
        assert abs(mounting_edge-expected_mount)<0.75,(v['name'],'mounting plane mismatch',mounting_edge,expected_mount)
        u.log(f'RAVENWOOD_MUSHROOM_BRACKET_ORIENTATION projects={sign}{("X","Y")[axis]} mounting_edge_cm={mounting_edge:.3f} bounds_cm=[{low_axis:.3f},{high_axis:.3f}]')
    # No collision in generated static-mesh sections, even if a future
    # component's default profile is changed. Runtime HISM is also no-collision.
    for j in range(sections):
        sm.enable_section_collision(mesh,False,0,j)
        assert not sm.is_section_collision_enabled(mesh,0,j),(v['name'],'section collision still enabled',j)
    assert sm.get_simple_collision_count(mesh)==0,(v['name'],'unexpected collision after section setup')
    # Material assignments must be the exact new palette assets (not an
    # importer-generated default or mismatched slot).
    assert all(mesh.get_material(i)==materials[name] for i,name in enumerate(actual)),(v['name'],'material assignment mismatch')
    meshes.append(mesh)
    u.log(f'RAVENWOOD_MUSHROOM_MESH {v["name"]} bounds={b.box_extent} origin={b.origin} slots={actual} triangles={triangle_count} sections={sections} lods=1 vertexColors=1 collision=0')
for m in materials.values(): assert lib.save_loaded_asset(m,False),m
for mesh in meshes: assert lib.save_loaded_asset(mesh,False),mesh
u.log('RAVENWOOD_MUSHROOM_IMPORT_READY meshes=4 materials=12')
