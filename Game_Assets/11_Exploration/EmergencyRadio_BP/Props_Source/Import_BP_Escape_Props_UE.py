"""BP guarded import of ONLY two new escape meshes and one matte vertex-color material.
Run full UE editor Python only after approved Blender export. No old package saved.
"""
import unreal as u
from pathlib import Path
import hashlib,json,os,math
P=Path(__file__).resolve().parent; SRC=Path(os.environ.get('RAVENWOOD_BP_PROP_SOURCE',str(P/'Candidate'))).resolve()
assert SRC.is_relative_to(P) and SRC!=P,SRC
meta=json.loads((SRC/'BP_Escape_Props_Manifest.json').read_text(encoding='utf-8'));portable=json.loads((P/'BP_Props_PortableAudit.json').read_text(encoding='utf-8-sig'))
D='/Game/Ravenwood/ReferenceArt/Escape'; W='/Game/Ravenwood/ReferenceArt/RareLandmarks'; woodpath=W+'/Materials/M_OpenCabin_Planks_Weathered'; surfpath=D+'/M_Escape_WeatheredSurface'; names=('SM_Escape_NoteStake','SM_Escape_RadioStand');targets={D+'/'+n for n in names}|{surfpath}
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;A=u.AssetToolsHelpers.get_asset_tools();S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem);MP=u.MaterialProperty
content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve(); project=content.parent
assert P==project/'Saved'/'BP_ExplorationLoop_Audit'/'Props_Source'
def pkg(a):return a.get_path_name().partition('.')[0] if a else None
def file(p): assert p.startswith('/Game/');return content/(p[6:]+'.uasset')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
PIN={woodpath:'2f457dfec12786942ac2ba520c3891b531d1e9547f49732793a85d8d7bd1d54a',W+'/Textures/T_Landmark_Planks_BaseColor':'1e30cbca07daa7ded5fffcB1c1f4a8f652de3a4f8b7d5b714295fdbd8c61cf9e'.lower(),W+'/Textures/T_Landmark_Planks_NormalDX':'e8357e5232fa0b567960f554af05e25d81e8f915103e7415bbd926c7ead031e2',W+'/Textures/T_Landmark_Planks_Roughness':'e7544e73e096a5c12784060aa4b572486605fcd690ee274cc8f8f2a6781f6f86'}
def guard_old(): assert all(sha(file(p))==h for p,h in PIN.items()),[(p,sha(file(p)),h) for p,h in PIN.items()]
def guard_missing(paths):assert all(not L.does_asset_exist(p) and not file(p).exists() for p in paths),paths
def dirty():return {str(p.get_name()) for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
def dirty_maps():return {str(p.get_name()) for p in u.EditorLoadingAndSavingUtils.get_dirty_map_packages()}
def guard_dirty(expected,phase):
 c,m=dirty(),dirty_maps();assert c==expected and not m,(phase,c,m,expected);u.log(f'RAVENWOOD_BP_PROP_DIRTY phase={phase} content={sorted(c)} maps={sorted(m)}')
guard_old();guard_missing(targets);guard_dirty(set(),'preflight')
assert meta['version']==portable['version']=='RAVENWOOD_BP_ESCAPE_PROPS_V1' and meta['builder_sha256']==portable['builder_sha256']==sha(P/'Build_BP_Escape_Props.py')
records={d['name']:d for d in meta['assets']};proof={d['name']:d for d in portable['assets']};assert set(records)==set(proof)==set(names)
for n in names:
 d=records[n];q=proof[n];assert all(d[k]==v for k,v in q.items()),(n,'portable geometry manifest mismatch')
 assert d['pivot']==[0,0,0] and not d['collision'] and d['materials']==['LM_EscapeWood','LM_EscapeSurface'] and d['front_axis']=='UE +X'
 assert sha(SRC/(n+'.fbx'))==d['fbx_sha256']
assert records[names[0]]['triangles']==372 and records[names[1]]['triangles']==886
wood=L.load_asset(woodpath);assert isinstance(wood,u.MaterialInterface) and wood.get_path_name()==woodpath+'.M_OpenCabin_Planks_Weathered'
assert {pkg(t) for t in E.get_material_used_textures(wood)}==set(PIN)-{woodpath}
assert S is not None
# Original wood graph never changed. Isolated painted case, weathered old paper,
# oxidized fasteners and dark marks use artist-authored linear vertex colors.
surf=A.create_asset('M_Escape_WeatheredSurface',D,u.Material,u.MaterialFactoryNew());assert isinstance(surf,u.Material) and surf.get_path_name()==surfpath+'.M_Escape_WeatheredSurface'
surf.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE);surf.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT);surf.set_editor_property('two_sided',False);surf.set_editor_property('used_with_instanced_static_meshes',True)
def node(t,x,y):n=E.create_material_expression(surf,t,x,y);assert n;return n
def scalar(v,x,y):n=node(u.MaterialExpressionConstant,x,y);n.set_editor_property('r',v);return n
def wire(a,o,b,i):assert E.connect_material_expressions(a,o,b,i),(a,o,b,i)
def prop(n,p,o=''):assert E.connect_material_property(n,o,p),p
v=node(u.MaterialExpressionVertexColor,-880,-400);clamp=node(u.MaterialExpressionClamp,-540,-400);wire(v,'RGB',clamp,'Input');wire(scalar(.018,-870,-120),'',clamp,'Min');wire(scalar(.24,-870,-40),'',clamp,'Max');prop(clamp,MP.MP_BASE_COLOR);prop(scalar(.84,-520,120),MP.MP_ROUGHNESS);prop(scalar(.0,-520,200),MP.MP_METALLIC);prop(scalar(.20,-520,280),MP.MP_SPECULAR)
for p in (MP.MP_EMISSIVE_COLOR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET):assert E.get_material_property_input_node(surf,p) is None
E.recompile_material(surf);assert not list(E.get_material_used_textures(surf));guard_dirty({surfpath},'material_created')
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0');assert u.SystemLibrary.get_console_variable_int_value('Interchange.FeatureFlags.Import.FBX')==0
made=[]; dirty_expected={surfpath}; receipts={}
# Exact actual UE +X ray test against section triangles (no world spawn/trace, no map save).
def ray_x(vertices,indices,y,z):
 hits=[]
 for i in range(0,len(indices),3):
  a,b,c=(vertices[indices[i+j]] for j in range(3));den=(b.y-a.y)*(c.z-a.z)-(b.z-a.z)*(c.y-a.y)
  if abs(den)<1e-8:continue
  w=((y-a.y)*(c.z-a.z)-(z-a.z)*(c.y-a.y))/den;q=((b.y-a.y)*(z-a.z)-(b.z-a.z)*(y-a.y))/den
  if w>=-1e-6 and q>=-1e-6 and w+q<=1+1e-6:hits.append(a.x+w*(b.x-a.x)+q*(c.x-a.x))
 return hits
for n in names:
 package=D+'/'+n;d=records[n];guard_missing({package});guard_dirty(dirty_expected,'before_'+n)
 opts=u.FbxImportUI()
 for k,x in dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH,import_mesh=True,import_materials=False,import_textures=False,import_as_skeletal=False).items():opts.set_editor_property(k,x)
 md=opts.get_editor_property('static_mesh_import_data')
 for k,x in dict(combine_meshes=True,auto_generate_collision=False,convert_scene=True,convert_scene_unit=True,normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,vertex_color_import_option=u.VertexColorImportOption.REPLACE).items():md.set_editor_property(k,x)
 task=u.AssetImportTask()
 for k,x in dict(automated=True,save=False,replace_existing=False,filename=str(SRC/(n+'.fbx')),destination_path=D,destination_name=n,factory=u.FbxFactory(),options=opts).items():task.set_editor_property(k,x)
 A.import_asset_tasks([task]);dirty_expected.add(package);guard_dirty(dirty_expected,'imported_'+n)
 assert {str(x).split('.')[0] for x in task.get_editor_property('imported_object_paths')}=={package}
 mesh=L.load_asset(package);assert isinstance(mesh,u.StaticMesh) and mesh.get_path_name()==package+'.'+n and mesh.get_num_triangles(0)==d['triangles'] and mesh.get_num_sections(0)==2
 assert S.get_lod_count(mesh)==1 and S.get_num_uv_channels(mesh,0)>0 and S.has_vertex_colors(mesh) and S.get_simple_collision_count(mesh)==0
 body=mesh.get_editor_property('body_setup');assert body and body.get_editor_property('collision_trace_flag')!=u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
 actualslots=[str(s.get_editor_property('imported_material_slot_name')) for s in mesh.get_editor_property('static_materials')];assert len(actualslots)==2 and set(actualslots)==set(d['materials']),actualslots
 bind={'LM_EscapeWood':wood,'LM_EscapeSurface':surf}
 for i,k in enumerate(actualslots):mesh.set_material(i,bind[k]);assert mesh.get_material(i)==bind[k]
 for i in range(2):S.enable_section_collision(mesh,False,0,i);assert not S.is_section_collision_enabled(mesh,0,i)
 bound=mesh.get_bounds();actualbounds=[]
 for axis in ('x','y','z'):
  origin=getattr(bound.origin,axis);ext=getattr(bound.box_extent,axis);actualbounds.append([origin-ext,origin+ext])
 # Not sorted XY: actual axis orientation must match authoring +X front and UE Y mirror.
 assert max(abs(a-b) for xa,xb in zip(actualbounds,d['expected_ue_bounds_cm']) for a,b in zip(xa,xb))<.8,(n,actualbounds,d['expected_ue_bounds_cm'])
 x,y,z=d['interaction_ue_cm'];hits=[];actual_verts=[]
 for i in range(2):
  v,ind,norm,uv,tan=u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,0,i);sem=actualslots[S.get_lod_material_slot(mesh,0,i)]
  assert v and ind and len(ind)==d['section_triangles'][sem]*3 and len(uv)==len(v),(n,sem,len(ind))
  actual_verts.extend(v);hits.extend((h,sem) for h in ray_x(v,ind,y,z))
 assert hits;front,sem=max(hits);assert sem==d['interaction_ray_material']=='LM_EscapeSurface' and abs(front-d['interaction_ray_front_hit_ue_x_cm'])<.4 and .3<x-front<5.,(n,front,sem,d)
 # Actual render buffers independently confirm exact origin/bounds and front ray.
 renderbounds=[[min(getattr(v,axis) for v in actual_verts),max(getattr(v,axis) for v in actual_verts)] for axis in ('x','y','z')]
 assert max(abs(a-b) for xa,xb in zip(renderbounds,d['expected_ue_bounds_cm']) for a,b in zip(xa,xb))<.8,(n,renderbounds,d)
 receipts[n]=dict(path=package,triangles=mesh.get_num_triangles(0),sections=2,actual_bounds_cm=actualbounds,render_bounds_cm=renderbounds,interaction_ue_cm=d['interaction_ue_cm'],ray_front_x_cm=front,ray_section=sem,collision=0,vertex_colors=1)
 made.append(mesh);u.log(f'RAVENWOOD_BP_PROP_ACTUAL name={n} triangles={d["triangles"]} sections=2 pivotGround=1 noCollision=1 axisXFront=1 actualRayX={front:.3f} interaction=({x},{y},{z}) bounds={actualbounds}')
guard_old();assert all(not file(p).exists() for p in targets);guard_dirty(targets,'presave')
# All 3 new assets validated before first save. Save only exact targets, never directory/map/all-dirty.
for a in [surf]+made:assert pkg(a) in targets and L.save_loaded_asset(a,False),pkg(a)
guard_dirty(set(),'postsave');guard_old();assert all(file(p).is_file() for p in targets)
receipt=dict(version=meta['version'],source_manifest_sha256=sha(SRC/'BP_Escape_Props_Manifest.json'),protected_hashes=PIN,new_hashes={p:sha(file(p)) for p in sorted(targets)},assets=receipts)
(P/'UE_BP_Prop_Receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8');u.log('RAVENWOOD_BP_PROPS_IMPORTED meshes=2 materials=1 collision=0 exactFrontRay=1 oldPackagesUnchanged=4 savedNewOnly=1')
