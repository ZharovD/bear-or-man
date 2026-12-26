"""Guarded import of TWO original closed nonfunctional decorative game shells.
Reuses exact actual compact BT materials; no new material/texture, no edit of
any existing asset, no actor/gameplay test. Execute only after parent approval.
"""
import unreal as u
from pathlib import Path
import hashlib,json,os
P=Path(__file__).resolve().parent;SRC=Path(os.environ.get('RAVENWOOD_BT_LONG_SOURCE',str(P/'CandidateV2'))).resolve();assert SRC.is_relative_to(P) and SRC!=P
content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve();project=content.parent;assert P==project/'Saved'/'BT_LongArt_Audit'
D='/Game/Ravenwood/ReferenceArt/ViewmodelArt';NAMES=('SM_BT_LongOliveProp_Solid','SM_BT_LongColdProp_Solid');SLOTS=('LM_BT_Graphite','LM_BT_DarkComposite','LM_BT_SatinEdge','LM_BT_DullBadge');MATNAMES=('M_BT_Graphite','M_BT_DarkComposite','M_BT_SatinEdge','M_BT_DullBadge');TARGETS={D+'/'+n for n in NAMES}
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;A=u.AssetToolsHelpers.get_asset_tools();S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def pkg(a):return a.get_path_name().partition('.')[0] if a else None
def file(p):assert p.startswith('/Game/');return content/(p[6:]+'.uasset')
def missing(paths):assert all(not L.does_asset_exist(p) and not file(p).exists() for p in paths),paths
def dirty():return {str(p.get_name()) for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
def dirty_maps():return {str(p.get_name()) for p in u.EditorLoadingAndSavingUtils.get_dirty_map_packages()}
def guard_dirty(expect,phase):
 c,m=dirty(),dirty_maps();assert c==expect and not m,(phase,c,m,expect);u.log(f'RAVENWOOD_BT_LONG_DIRTY phase={phase} content={sorted(c)} maps={sorted(m)}')
m=json.loads((P/'BT_Long_IntegrationManifest_V3.json').read_text(encoding='utf-8'));meta_file=SRC/'BT_Long_ActualSource.json';meta=json.loads(meta_file.read_text(encoding='utf-8'));compact_file=P.parent/'BT_WeaponArt_Audit'/'UE_BT_Prop_Receipt.json';compact=json.loads(compact_file.read_text(encoding='utf-8'))
assert sha(compact_file)==m['compact_actual_receipt_sha256'] and compact['new_hashes']==m['compact_protected_package_sha256'];assert compact['saved_new_only'] and compact['asset']['triangles']==4512 and compact['asset']['sections']==4 and compact['asset']['collision']==0
assert sha(meta_file)==m['actual_long_blender_receipt_sha256'] and meta['builder_sha256']==sha(P/'Build_BT_LongProps_V2.py')==m['script_sha256']
assert meta['version']=='BT_LONG_COSMETIC_ART_V2' and set(meta['assets'])==set(NAMES)
old_heavy=content/'Models/Shotgun/SM_Bearclaw_Prop.uasset'
def guard_old():
 assert sha(old_heavy)==m['old_heavy_prop_sha256']
 for n,h in m['protected_source_sha256'].items():assert sha(project/'Source'/'Bear_or_man'/n)==h,(n,'source changed before long artist import')
 for package,h in m['compact_protected_package_sha256'].items():assert sha(file(package))==h,(package,'compact asset changed')
guard_old();missing(TARGETS);guard_dirty(set(),'preflight');assert S is not None
bind={};texpath=D+'/T_BT_PropWear_RGBA';tex=L.load_asset(texpath);assert isinstance(tex,u.Texture2D) and pkg(tex)==texpath and not tex.get_editor_property('srgb') and tex.get_editor_property('compression_settings')==u.TextureCompressionSettings.TC_MASKS
for slot,n in zip(SLOTS,MATNAMES):
 material=L.load_asset(D+'/'+n);assert isinstance(material,u.Material) and pkg(material)==D+'/'+n and {pkg(a) for a in E.get_material_used_textures(material)}=={texpath};bind[slot]=material
assert set(bind)==set(SLOTS)
for n in NAMES:
 r=meta['assets'][n];assert r['solid_closed_parts'] and r['existing_grip_envelope'] and not r['collision'] and not r['functional_components'] and r['all_edges_manifold'] and r['all_triangles_above_ue_threshold'] and r['min_triangle_cross_sq_cm4']>1.15e-8 and r['uv_layers']==1 and r['vertex_color_attribute']=='Color'
 assert set(r['actual_material_slots'])==set(SLOTS) and len(r['actual_material_slots'])==4 and r['actual_source_triangles']==m['source_triangle_counts'][n]
 assert set(r['files'])=={n+'.blend',n+'.fbx'}
 for f,h in r['files'].items():assert sha(SRC/f)==h
 assert all(abs(r['actual_source_bounds_cm'][k][i]-r['planned_art_bounds'][k][i])<.8 for k in (0,1) for i in range(3))
# Successful compact/BP legacy static FBX workflow; no imported material/texture.
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0');assert u.SystemLibrary.get_console_variable_int_value('Interchange.FeatureFlags.Import.FBX')==0
made=[];created=set();receipts={}
for n in NAMES:
 r=meta['assets'][n];pkgname=D+'/'+n;missing({pkgname});guard_dirty(created,'pre_'+n)
 opts=u.FbxImportUI()
 for k,v in dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH,import_mesh=True,import_materials=False,import_textures=False,import_as_skeletal=False).items():opts.set_editor_property(k,v)
 md=opts.get_editor_property('static_mesh_import_data')
 for k,v in dict(combine_meshes=True,auto_generate_collision=False,convert_scene=True,convert_scene_unit=True,normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,vertex_color_import_option=u.VertexColorImportOption.REPLACE).items():md.set_editor_property(k,v)
 t=u.AssetImportTask()
 for k,v in dict(automated=True,save=False,replace_existing=False,filename=str(SRC/(n+'.fbx')),destination_path=D,destination_name=n,factory=u.FbxFactory(),options=opts).items():t.set_editor_property(k,v)
 A.import_asset_tasks([t]);created.add(pkgname);guard_dirty(created,'imported_'+n);assert {str(x).split('.')[0] for x in t.get_editor_property('imported_object_paths')}=={pkgname}
 mesh=L.load_asset(pkgname)
 is_mesh=isinstance(mesh,u.StaticMesh);actual_path=pkg(mesh)
 if not is_mesh:
  u.log(f'RAVENWOOD_BT_LONG_MESH_DIAG name={n} isStaticMesh=0 actualPath={actual_path} expectedPath={pkgname}');raise AssertionError((n,'not static mesh',actual_path))
 actual_triangles=mesh.get_num_triangles(0);actual_sections=mesh.get_num_sections(0);actual_lods=S.get_lod_count(mesh);actual_uv=S.get_num_uv_channels(mesh,0);actual_colors=bool(S.has_vertex_colors(mesh));actual_collision=S.get_simple_collision_count(mesh)
 actual_slot_names=[str(s.get_editor_property('imported_material_slot_name'))for s in mesh.get_editor_property('static_materials')]
 checks=dict(path=actual_path==pkgname,triangles=actual_triangles==r['actual_source_triangles'],sections=actual_sections==4,lods=actual_lods==1,uv=actual_uv>0,vertex_colors=actual_colors,collision=actual_collision==0)
 u.log(f'RAVENWOOD_BT_LONG_MESH_DIAG name={n} isStaticMesh=1 actualPath={actual_path} expectedPath={pkgname} triangles={actual_triangles} expectedTriangles={r["actual_source_triangles"]} sections={actual_sections} lods={actual_lods} uv={actual_uv} vertexColors={int(actual_colors)} simpleCollision={actual_collision} importedSlots={actual_slot_names} checks={checks}')
 assert all(checks.values()),(n,checks,actual_triangles,actual_sections,actual_lods,actual_uv,actual_colors,actual_collision,actual_slot_names)
 body=mesh.get_editor_property('body_setup');assert body and body.get_editor_property('collision_trace_flag')!=u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
 actualslots=[str(s.get_editor_property('imported_material_slot_name')) for s in mesh.get_editor_property('static_materials')];assert len(actualslots)==4 and set(actualslots)==set(SLOTS),actualslots
 for i,k in enumerate(actualslots):mesh.set_material(i,bind[k]);assert mesh.get_material(i)==bind[k]
 allverts=[];section_triangles={}
 for i in range(4):
  S.enable_section_collision(mesh,False,0,i);assert not S.is_section_collision_enabled(mesh,0,i)
  v,idx,norm,uv,tan=u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,0,i);assert v and idx and len(idx)%3==0 and len(uv)==len(v)
  allverts.extend(v);section_triangles[actualslots[S.get_lod_material_slot(mesh,0,i)]]=len(idx)//3
 assert set(section_triangles)==set(SLOTS) and sum(section_triangles.values())==r['actual_source_triangles']
 expected=r['actual_source_bounds_cm'];ueexpected=[[expected[0][0],expected[1][0]],[-expected[1][1],-expected[0][1]],[expected[0][2],expected[1][2]]]
 bounds=mesh.get_bounds();actualbounds=[]
 for axis in ('x','y','z'):
  origin=getattr(bounds.origin,axis);ext=getattr(bounds.box_extent,axis);actualbounds.append([origin-ext,origin+ext])
 renderbounds=[[min(getattr(v,axis) for v in allverts),max(getattr(v,axis) for v in allverts)]for axis in ('x','y','z')]
 for actual in (actualbounds,renderbounds):assert max(abs(a-b) for xa,xb in zip(actual,ueexpected) for a,b in zip(xa,xb))<.8,(n,actual,ueexpected)
 assert actualbounds[0][1]>abs(actualbounds[0][0]) and actualbounds[2][0]<-abs(actualbounds[2][1])
 receipts[n]=dict(path=pkgname,triangles=mesh.get_num_triangles(0),sections=4,actual_bounds=actualbounds,render_bounds=renderbounds,material_slots=actualslots,section_triangles=section_triangles,collision=0,vertex_colors=1,axis_verified_by_asymmetric_bounds=1);made.append(mesh)
 u.log(f'RAVENWOOD_BT_LONG_ACTUAL name={n} triangles={mesh.get_num_triangles(0)} sections=4 collision=0 vertexColors=1 reuseCompact=1 bounds={actualbounds}')
guard_old();guard_dirty(TARGETS,'presave');assert created==TARGETS and all(not file(p).exists() for p in TARGETS)
for a in made:assert pkg(a) in TARGETS and L.save_loaded_asset(a,False),pkg(a)
guard_dirty(set(),'postsave');guard_old();assert all(file(p).is_file() for p in TARGETS)
receipt=dict(version=m['version'],source_manifest_sha256=sha(P/'BT_Long_IntegrationManifest_V3.json'),source_receipt_sha256=sha(meta_file),compact_receipt_sha256=sha(compact_file),protected_compact_hashes=m['compact_protected_package_sha256'],old_heavy_prop_sha256=sha(old_heavy),new_hashes={p:sha(file(p))for p in sorted(TARGETS)},assets=receipts,saved_new_only=True)
(P/'UE_BT_Long_Receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8');u.log('RAVENWOOD_BT_LONG_IMPORTED meshes=2 materialsCreated=0 texturesCreated=0 compactPackagesUnchanged=6 collision=0 savedNewOnly=1')