"""Guarded import of one fictional, nonfunctional decorative compact exterior.
Reuse exact accepted pigment materials; no new material/texture, no edits to
any existing asset, no actor/gameplay test. Execute only after parent approval.
"""
import unreal as u
from pathlib import Path
import hashlib,json,os
P=Path(__file__).resolve().parent;SRC=Path(os.environ.get('RAVENWOOD_BV_SOURCE',str(P/'Candidate'))).resolve();assert SRC.is_relative_to(P) and SRC!=P
content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve();project=content.parent;assert P==project/'Saved'/'BV_PropDetail_Audit'
D='/Game/Ravenwood/ReferenceArt/ViewmodelArt';NAME='SM_BV_CompactProp_Solid';TARGET=D+'/'+NAME;SLOTS=('LM_BT_Graphite','LM_BT_DarkComposite','LM_BT_SatinEdge','LM_BT_DullBadge');MATNAMES=('M_BT_Graphite','M_BT_DarkComposite','M_BT_SatinEdge','M_BT_DullBadge');TEX=D+'/T_BT_PropWear_RGBA'
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;A=u.AssetToolsHelpers.get_asset_tools();S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def pkg(a):return a.get_path_name().partition('.')[0]if a else None
def file(p):assert p.startswith('/Game/');return content/(p[6:]+'.uasset')
def dirty():return {str(p.get_name())for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
def dirty_maps():return {str(p.get_name())for p in u.EditorLoadingAndSavingUtils.get_dirty_map_packages()}
def guard_dirty(expect,phase):c,m=dirty(),dirty_maps();assert c==expect and not m,(phase,c,m,expect);u.log(f'RAVENWOOD_BV_ART_DIRTY phase={phase} content={sorted(c)} maps={sorted(m)}')
m=json.loads((P/'BV_IntegrationManifest.json').read_text(encoding='utf-8'));meta_file=SRC/'BV_ActualSource.json';r=json.loads(meta_file.read_text());assert sha(meta_file)==m['actual_source_receipt_sha256'] and r['builder_sha256']==sha(P/'Build_BV_CompactDetail.py')==m['script_sha256']
assert r['version']=='BV_COMPACT_EXTERNAL_SCULPT_V1' and r['asset']==NAME and r['unchanged_old_parts']==21 and r['replaced_broad_solids']==3 and r['new_closed_rear_ornaments']==3 and r['original_grip_envelope'] and not r['collision'] and not r['functional_components']
assert r['all_edges_manifold'] and r['all_triangles_above_ue_threshold'] and r['min_triangle_cross_sq_cm4']>1.15e-8 and r['uv_layers']==1 and r['vertex_color_attribute']=='Color' and set(r['actual_material_slots'])==set(SLOTS) and len(r['actual_material_slots'])==4 and r['actual_source_triangles']==m['source_triangle_count']
assert set(r['files'])=={NAME+'.blend',NAME+'.fbx'}
for n,h in r['files'].items():assert sha(SRC/n)==h
# Pin the accepted actual receipts and every old visual package, including hands.
for rel,h in m['protected_receipts_sha256'].items():assert sha(project/'Saved'/rel)==h,rel

def guard_old():
 for n,h in m['protected_asset_sha256'].items():assert sha(file(n))==h,(n,'protected asset changed')
 for n,h in m['protected_source_sha256'].items():assert sha(project/'Source'/'Bear_or_man'/n)==h,(n,'source changed')
guard_old();assert not L.does_asset_exist(TARGET) and not file(TARGET).exists();guard_dirty(set(),'preflight');assert S is not None
tex=L.load_asset(TEX);assert isinstance(tex,u.Texture2D) and pkg(tex)==TEX and not tex.get_editor_property('srgb') and tex.get_editor_property('compression_settings')==u.TextureCompressionSettings.TC_MASKS
bind={}
for slot,n in zip(SLOTS,MATNAMES):
 material=L.load_asset(D+'/'+n);assert isinstance(material,u.Material) and pkg(material)==D+'/'+n and {pkg(a)for a in E.get_material_used_textures(material)}=={TEX};bind[slot]=material
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0');assert u.SystemLibrary.get_console_variable_int_value('Interchange.FeatureFlags.Import.FBX')==0
opts=u.FbxImportUI()
for k,v in dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH,import_mesh=True,import_materials=False,import_textures=False,import_as_skeletal=False).items():opts.set_editor_property(k,v)
md=opts.get_editor_property('static_mesh_import_data')
for k,v in dict(combine_meshes=True,auto_generate_collision=False,convert_scene=True,convert_scene_unit=True,normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,vertex_color_import_option=u.VertexColorImportOption.REPLACE).items():md.set_editor_property(k,v)
t=u.AssetImportTask()
for k,v in dict(automated=True,save=False,replace_existing=False,filename=str(SRC/(NAME+'.fbx')),destination_path=D,destination_name=NAME,factory=u.FbxFactory(),options=opts).items():t.set_editor_property(k,v)
A.import_asset_tasks([t]);guard_dirty({TARGET},'imported');assert {str(x).split('.')[0]for x in t.get_editor_property('imported_object_paths')}=={TARGET}
mesh=L.load_asset(TARGET);assert isinstance(mesh,u.StaticMesh) and pkg(mesh)==TARGET
triangles=mesh.get_num_triangles(0);sections=mesh.get_num_sections(0);lods=S.get_lod_count(mesh);uv=S.get_num_uv_channels(mesh,0);colors=bool(S.has_vertex_colors(mesh));collision=S.get_simple_collision_count(mesh)
u.log(f'RAVENWOOD_BV_MESH_DIAG path={pkg(mesh)} triangles={triangles} expectedTriangles={r["actual_source_triangles"]} sections={sections} lods={lods} uv={uv} vertexColors={int(colors)} simpleCollision={collision}')
assert triangles==r['actual_source_triangles'] and sections==4 and lods==1 and uv>0 and colors and collision==0
body=mesh.get_editor_property('body_setup');assert body and body.get_editor_property('collision_trace_flag')!=u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
actualslots=[str(s.get_editor_property('imported_material_slot_name'))for s in mesh.get_editor_property('static_materials')];assert len(actualslots)==4 and set(actualslots)==set(SLOTS),actualslots
for i,k in enumerate(actualslots):mesh.set_material(i,bind[k]);assert mesh.get_material(i)==bind[k]
allverts=[];section_triangles={}
for i in range(4):
 S.enable_section_collision(mesh,False,0,i);assert not S.is_section_collision_enabled(mesh,0,i)
 v,idx,norm,uv0,tan=u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,0,i);assert v and idx and len(idx)%3==0 and len(uv0)==len(v)
 allverts.extend(v);section_triangles[actualslots[S.get_lod_material_slot(mesh,0,i)]]=len(idx)//3
assert set(section_triangles)==set(SLOTS) and sum(section_triangles.values())==r['actual_source_triangles']
expected=r['actual_source_bounds_cm'];ueexpected=[[expected[0][0],expected[1][0]],[-expected[1][1],-expected[0][1]],[expected[0][2],expected[1][2]]]
bounds=mesh.get_bounds();actualbounds=[]
for axis in ('x','y','z'):
 origin=getattr(bounds.origin,axis);ext=getattr(bounds.box_extent,axis);actualbounds.append([origin-ext,origin+ext])
renderbounds=[[min(getattr(v,axis)for v in allverts),max(getattr(v,axis)for v in allverts)]for axis in ('x','y','z')]
for actual in (actualbounds,renderbounds):assert max(abs(a-b)for xa,xb in zip(actual,ueexpected)for a,b in zip(xa,xb))<.8,(actual,ueexpected)
assert actualbounds[0][1]>abs(actualbounds[0][0]) and actualbounds[2][0]<-abs(actualbounds[2][1])
# Compare artistic virtual bounds to accepted existing exterior; no new shape
# outside its prior displayed envelope beyond FBX numerical tolerance.
oldreceipt=json.loads((P.parent/'BT_WeaponArt_Audit'/'UE_BT_Prop_Receipt.json').read_text());oldbounds=oldreceipt['asset']['actual_bounds']
assert all(actualbounds[i][0]>=oldbounds[i][0]-.02 and actualbounds[i][1]<=oldbounds[i][1]+.02 for i in range(3)),(actualbounds,oldbounds)
guard_old();guard_dirty({TARGET},'presave');assert not file(TARGET).exists();assert L.save_loaded_asset(mesh,False);guard_dirty(set(),'postsave');guard_old();assert file(TARGET).is_file()
receipt=dict(version=m['version'],source_manifest_sha256=sha(P/'BV_IntegrationManifest.json'),source_receipt_sha256=sha(meta_file),protected_asset_sha256=m['protected_asset_sha256'],new_hashes={TARGET:sha(file(TARGET))},asset=dict(path=TARGET,triangles=triangles,sections=sections,actual_bounds=actualbounds,render_bounds=renderbounds,material_slots=actualslots,section_triangles=section_triangles,collision=0,vertex_colors=1,axis_verified_by_asymmetric_bounds=1,old_artist_envelope_preserved=True),saved_new_only=True)
(P/'UE_BV_Art_Receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8');u.log(f'RAVENWOOD_BV_ART_IMPORTED triangles={triangles} sections=4 collision=0 reusedAcceptedPigment=1 protectedAssets={len(m["protected_asset_sha256"])} savedNewOnly=1')