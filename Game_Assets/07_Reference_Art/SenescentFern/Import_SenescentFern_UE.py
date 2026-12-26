"""Import isolated original senescent fern geometry and isolated amber atlas material.
Use full Unreal editor (-ExecutePythonScript, no -NullRHI). Source scans immutable.
"""
import unreal as u
from pathlib import Path
import hashlib,json
P=Path(__file__).parent
info=json.loads((P/'SenescentFern_Manifest.json').read_text())
name='SM_Raven_SenescentFern_01'; matname='M_Raven_SenescentFern'; dst='/Game/Ravenwood/ReferenceArt/SenescentFern'
source='/Game/Ravenwood/ScanProps/Materials/M_Scan_Fern'; tx='/Game/Ravenwood/ScanProps/Textures/'
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;A=u.AssetToolsHelpers.get_asset_tools();S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))
def package(a):return a.get_path_name().partition('.')[0] if a else None
def sha(p):assert p.startswith('/Game/');return hashlib.sha256((content/(p[6:]+'.uasset')).read_bytes()).hexdigest()
assert sha(source)=='5c68eb3799e641d1760c2bf79ece5243da90a936ddfa9bf8023b38c443d7fe96'
assert not L.does_asset_exist(dst+'/'+name) and not L.does_asset_exist(dst+'/'+matname)
fbx=P/(name+'.fbx');assert hashlib.sha256(fbx.read_bytes()).hexdigest()==info['fbx_sha256'] and info['triangles']==260
old=L.load_asset(source);oldmesh=L.load_asset('/Game/Ravenwood/ScanProps/Meshes/SM_Scan_Fern_02')
assert isinstance(old,u.Material) and isinstance(oldmesh,u.StaticMesh) and oldmesh.get_material(0)==old
assert oldmesh.get_num_triangles(0)==2384 and S.get_simple_collision_count(oldmesh)==0
MP=u.MaterialProperty
roots=(MP.MP_BASE_COLOR,MP.MP_SUBSURFACE_COLOR,MP.MP_NORMAL,MP.MP_ROUGHNESS,MP.MP_SPECULAR,MP.MP_OPACITY_MASK,MP.MP_WORLD_POSITION_OFFSET)
texturepaths={tx+x for x in ('T_Fern_Alpha','T_Fern_Color','T_Fern_Normal','T_Fern_RoughMask')}
protected={p:sha(p) for p in texturepaths|{source,package(oldmesh)}}
def preflight(m):
 assert isinstance(m,u.Material) and m.get_editor_property('two_sided') and m.get_editor_property('tangent_space_normal')
 assert m.get_editor_property('blend_mode')==u.BlendMode.BLEND_MASKED and m.get_editor_property('shading_model')==u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE
 nodes={p:E.get_material_property_input_node(m,p) for p in roots};assert all(nodes.values()),nodes
 assert isinstance(nodes[MP.MP_BASE_COLOR],u.MaterialExpressionMultiply) and nodes[MP.MP_BASE_COLOR].get_editor_property('desc')=='RW_SurfaceResponse_01'
 assert isinstance(nodes[MP.MP_SUBSURFACE_COLOR],u.MaterialExpressionMultiply)
 assert all(E.get_material_property_input_node(m,p) is None for p in (MP.MP_PIXEL_DEPTH_OFFSET,MP.MP_OPACITY))
 assert {package(t) for t in E.get_material_used_textures(m)}==texturepaths
 assert package(nodes[MP.MP_NORMAL].get_editor_property('texture'))==tx+'T_Fern_Normal'
 assert package(nodes[MP.MP_OPACITY_MASK].get_editor_property('texture'))==tx+'T_Fern_Alpha'
 wpo=nodes[MP.MP_WORLD_POSITION_OFFSET];assert isinstance(wpo,u.MaterialExpressionCustom) and 'RAVENWOOD_WEATHER_WIND_V1' in str(wpo.get_editor_property('code'))
 assert '(Local.z - 2.0) / 60.0' in str(wpo.get_editor_property('code')) and 'Scale = 5.0' in str(wpo.get_editor_property('code'))
 wi=list(E.get_inputs_for_material_expression(m,wpo));assert len(wi)==4 and isinstance(wi[1],u.MaterialExpressionLocalPosition)
 assert wi[1].get_editor_property('local_origin')==u.LocalPositionOrigin.INSTANCE and wi[1].get_editor_property('included_offsets')==u.PositionIncludedOffsets.EXCLUDE_OFFSETS
 return nodes
old_roots=preflight(old)
m=L.duplicate_loaded_asset(old,dst+'/'+matname); assert isinstance(m,u.Material) and package(m)==dst+'/'+matname
before=preflight(m);assert all(before[p]!=old_roots[p] for p in roots)
# Existing living fern base (photo albedo and macro) converted to luminance, then
# dry muted tan. Keep current mask, normal, roughness, specular and anchored wind.
def node(t,x,y):n=E.create_material_expression(m,t,x,y);assert n,t;return n
def scalar(v,x,y):n=node(u.MaterialExpressionConstant,x,y);n.set_editor_property('r',v);return n
def wire(a,o,b,i):assert E.connect_material_expressions(a,o,b,i),(a,o,b,i)
def connect(n,p):assert E.connect_material_property(n,'',p),p
base=before[MP.MP_BASE_COLOR]
desat=node(u.MaterialExpressionDesaturation,1520,-360)
wire(base,E.get_material_property_input_node_output_name(m,MP.MP_BASE_COLOR),desat,'Input');wire(scalar(1.,1320,-140),'',desat,'Fraction')
bronze=node(u.MaterialExpressionConstant3Vector,1530,-90);bronze.set_editor_property('constant',u.LinearColor(.80,.51,.28,1))
dry=node(u.MaterialExpressionMultiply,1780,-350);wire(desat,'',dry,'A');wire(bronze,'',dry,'B');connect(dry,MP.MP_BASE_COLOR)
# Dried fronds transmit less light than live green tissue.
sub=node(u.MaterialExpressionMultiply,1770,100);wire(dry,'',sub,'A');wire(scalar(.13,1540,170),'',sub,'B');connect(sub,MP.MP_SUBSURFACE_COLOR)
E.recompile_material(m)
assert {package(t) for t in E.get_material_used_textures(m)}==texturepaths
for p in roots:
 if p not in (MP.MP_BASE_COLOR,MP.MP_SUBSURFACE_COLOR):assert E.get_material_property_input_node(m,p)==before[p],p
assert E.get_material_property_input_node(m,MP.MP_BASE_COLOR)==dry and E.get_material_property_input_node(m,MP.MP_SUBSURFACE_COLOR)==sub
assert preflight(old)==old_roots and {p:sha(p) for p in protected}==protected
# Legacy FBX import only, no embedded helper/collision/material asset creation.
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
opts=u.FbxImportUI()
for k,v in dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH,import_mesh=True,import_materials=False,import_textures=False,import_as_skeletal=False).items():opts.set_editor_property(k,v)
md=opts.get_editor_property('static_mesh_import_data')
for k,v in dict(combine_meshes=True,auto_generate_collision=False,convert_scene_unit=True,normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS).items():md.set_editor_property(k,v)
t=u.AssetImportTask()
for k,v in dict(automated=True,save=False,replace_existing=False,filename=str(fbx),destination_path=dst,destination_name=name,factory=u.FbxFactory(),options=opts).items():t.set_editor_property(k,v)
A.import_asset_tasks([t]); paths=list(t.get_editor_property('imported_object_paths'));assert len(paths)==1 and str(paths[0]) in (dst+'/'+name,dst+'/'+name+'.'+name),paths
mesh=L.load_asset(dst+'/'+name);assert isinstance(mesh,u.StaticMesh)
assert mesh.get_num_triangles(0)==260 and mesh.get_num_sections(0)==1
assert len(mesh.get_editor_property('static_materials'))==1 and S.get_num_uv_channels(mesh,0)>0
assert S.get_simple_collision_count(mesh)==0
body=mesh.get_editor_property('body_setup');assert body and body.get_editor_property('collision_trace_flag')!=u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
b=mesh.get_bounds();assert 47.<b.box_extent.z*2<49.5 and abs(b.origin.z-b.box_extent.z)<2. and 118.<b.box_extent.x*2<128. and 118.<b.box_extent.y*2<128.,b
# Verify actual render UV range after FBX axis/unit conversion (no reimport existing).
v,ind,norm,uv,tan=u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,0,0)
assert len(ind)==260*3 and v and len(uv)==len(v)
assert all(0<=p.x<=1 and 0<=p.y<=1 for p in uv)
mesh.set_material(0,m);assert mesh.get_material(0)==m
assert L.save_loaded_asset(m,False) and L.save_loaded_asset(mesh,False)
assert {p:sha(p) for p in protected}==protected and oldmesh.get_material(0)==old
u.log(f'RAVENWOOD_SENESCENT_ASSET_READY mesh={package(mesh)} triangles=260 oldTriangles=2384 material={package(m)} maskNormalRoughWindPreserved=1 collision=0 bounds={b} protected={len(protected)}')
