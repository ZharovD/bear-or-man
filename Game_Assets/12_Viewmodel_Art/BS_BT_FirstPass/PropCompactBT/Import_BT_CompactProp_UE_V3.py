"""Guarded import of one fictional, nonfunctional cosmetic game shell.
No existing asset replacement, no actor spawning, no gameplay edits or test.
Only after actual Blender receipt, isolated import directory, explicit save.
"""
import unreal as u
from pathlib import Path
import hashlib, json, os, struct, math
P=Path(__file__).resolve().parent
SRC=Path(os.environ.get('RAVENWOOD_BT_PROP_SOURCE',str(P/'Candidate'))).resolve()
assert SRC.is_relative_to(P) and SRC!=P
content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve(); project=content.parent
assert P==project/'Saved'/'BT_WeaponArt_Audit'
D='/Game/Ravenwood/ReferenceArt/ViewmodelArt'
NAME='SM_BT_CompactProp_Solid'; TEX='T_BT_PropWear_RGBA'
SLOTS=('LM_BT_Graphite','LM_BT_DarkComposite','LM_BT_SatinEdge','LM_BT_DullBadge')
MATNAMES=('M_BT_Graphite','M_BT_DarkComposite','M_BT_SatinEdge','M_BT_DullBadge')
TARGETS={D+'/'+n for n in (NAME,TEX,*MATNAMES)}
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;A=u.AssetToolsHelpers.get_asset_tools();S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem);MP=u.MaterialProperty

def sha(f): return hashlib.sha256(f.read_bytes()).hexdigest()
def pkg(a):return a.get_path_name().partition('.')[0] if a else None
def file(p): assert p.startswith('/Game/');return content/(p[6:]+'.uasset')
def missing(paths):assert all(not L.does_asset_exist(p) and not file(p).exists() for p in paths),paths
def dirty():return {str(p.get_name()) for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
def dirty_maps():return {str(p.get_name()) for p in u.EditorLoadingAndSavingUtils.get_dirty_map_packages()}
def guard_dirty(expect,phase):
 c,m=dirty(),dirty_maps();assert c==expect and not m,(phase,c,m,expect);u.log(f'RAVENWOOD_BT_ART_DIRTY phase={phase} content={sorted(c)} maps={sorted(m)}')
manifest=json.loads((P/'BT_SourceManifest_V3.json').read_text(encoding='utf-8'));meta=json.loads((SRC/'BT_ActualSource.json').read_text(encoding='utf-8'))
old_mesh=content/'Models/Shotgun/SM_Bearclaw_Prop.uasset'
def guard_old():
 assert sha(old_mesh)==manifest['protected_existing_heavy_prop_sha256']
 # BS hand art may intentionally advance independently. All other pinned files
 # must be unchanged; integration is authorized only after this import returns.
 for n,h in manifest['protected_existing_source_sha256'].items():
  if n not in ('RavenHands.cpp','RavenHands.h'):assert sha(project/'Source'/'Bear_or_man'/n)==h,(n,'source changed before visual import')
assert manifest['script_sha256']==sha(P/'Build_BT_CompactProp.py')==meta['builder_sha256']
assert meta['version']=='BT_COMPACT_SOLID_PROP_V1' and meta['asset']==NAME
assert meta['solid_ornamental_shell'] and not meta['collision'] and not meta['functional_components'] and meta['grip_envelope_unchanged']
assert meta['all_edges_manifold'] and meta['uv_layers']==1 and meta['vertex_color_attribute']=='Color' and len(meta['actual_material_slots'])==4 and set(meta['actual_material_slots'])==set(SLOTS)
assert 0<meta['actual_source_triangles']<12000 and 0<meta['actual_source_vertices']<16000
expected_files={NAME+'.blend',NAME+'.fbx',TEX+'.png'}
assert set(meta['files'])==expected_files
for n in expected_files:assert sha(SRC/n)==meta['files'][n],n
png=(SRC/(TEX+'.png')).read_bytes();assert png[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack('>IIBB',png[16:26])==(512,512,8,6)
# Actual authored source bounds are checked against the portable old visual envelope;
# imported render buffers below must agree in unsorted axis order.
expected=meta['actual_source_bounds_cm'];planned=meta['source_art_bounds']
assert len(expected)==2 and all(abs(expected[k][i]-planned[k][i])<.8 for k in (0,1) for i in range(3))
ueexpected=[[expected[0][0],expected[1][0]],[-expected[1][1],-expected[0][1]],[expected[0][2],expected[1][2]]]
guard_old();missing(TARGETS);guard_dirty(set(),'preflight');assert S is not None
made=[];created=set()
# One original generic cosmetic age/grain texture, no external imagery.
t=u.AssetImportTask()
for k,v in dict(automated=True,save=False,replace_existing=False,filename=str(SRC/(TEX+'.png')),destination_path=D,destination_name=TEX,factory=u.TextureFactory()).items():t.set_editor_property(k,v)
A.import_asset_tasks([t]);created.add(D+'/'+TEX);guard_dirty(created,'texture_imported')
assert {str(x).split('.')[0] for x in t.get_editor_property('imported_object_paths')}=={D+'/'+TEX}
tex=L.load_asset(D+'/'+TEX);assert isinstance(tex,u.Texture2D)
tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS);tex.set_editor_property('srgb',False)
# UE5.9 UTexture2D::GetAssetRegistryTags("Dimensions") uses GetImportedSize(),
# which returns the actual Texture.Source.GetLogicalSize() in an uncooked asset.
# CreateAssetData(tex) gathers fresh tags from this exact unsaved UObject; the
# platform/GPU size getters are unreliable in NullRHI or async compilation.
fresh=u.AssetRegistryHelpers.create_asset_data(tex)
source_value=None;source_api='fresh_asset_data';source_error=''
try:
 getter=getattr(fresh,'get_tag_value',None)
 source_value=getter('Dimensions') if callable(getter) else u.AssetRegistryHelpers.get_tag_value(fresh,'Dimensions')
except Exception as exc:source_error=repr(exc)
# Python bindings may expose an optional string or a bool/string out tuple.
if isinstance(source_value,tuple):
 source_value=source_value[1] if len(source_value)==2 and source_value[0] else None
if source_value is None or str(source_value).strip()=='':
 # Newly imported exact object: no existing package can supply this tag because
 # the preflight required it absent. Same UTexture2D actual imported-source tag.
 source_api='asset_registry_new_object';tags=L.get_tag_values(tex.get_path_name())
 source_value=next((str(v) for k,v in tags.items() if str(k)=='Dimensions'),None)
source_dims=str(source_value).strip().lower()
surface={}
for axis in ('x','y'):
 for method in ('get_size_'+axis,'blueprint_get_size_'+axis):
  f=getattr(tex,method,None)
  if callable(f):
   try:surface[method]=f()
   except Exception as exc:surface[method]=repr(exc)
  else:surface[method]='unavailable'
srgb=tex.get_editor_property('srgb');compression=tex.get_editor_property('compression_settings')
source_ok=source_dims=='512x512';srgb_ok=not srgb;mask_ok=compression==u.TextureCompressionSettings.TC_MASKS
u.log(f'RAVENWOOD_BT_TEXTURE_ACTUAL sourceDimensions={source_dims} sourceAPI={source_api} sourceOK={int(source_ok)} srgb={srgb} srgbOK={int(srgb_ok)} compression={compression} maskOK={int(mask_ok)} platformDiagnostics={surface} freshError={source_error}')
assert source_ok and srgb_ok and mask_ok,(source_dims,source_api,source_error,srgb,compression,surface)
made.append(tex)
# Exactly 4 isolated materials. Generic painted vertex color + one detail map;
# no emissive, WPO, transparency, physical asset or functional device simulation.
metallic=(.64,0.,.28,.05);roughness=(.42,.76,.62,.73);bind={}
for slot,name,metal,rough in zip(SLOTS,MATNAMES,metallic,roughness):
 material=A.create_asset(name,D,u.Material,u.MaterialFactoryNew());assert isinstance(material,u.Material) and pkg(material)==D+'/'+name
 material.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE);material.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT);material.set_editor_property('two_sided',False)
 def node(cls,x,y):n=E.create_material_expression(material,cls,x,y);assert n;return n
 def scalar(v,x,y):n=node(u.MaterialExpressionConstant,x,y);n.set_editor_property('r',v);return n
 def wire(a,o,b,i):assert E.connect_material_expressions(a,o,b,i),(name,a,o,b,i)
 def prop(n,p,o=''):assert E.connect_material_property(n,o,p),p
 vc=node(u.MaterialExpressionVertexColor,-880,-400)
 ts=node(u.MaterialExpressionTextureSample,-880,-100);ts.set_editor_property('texture',tex);ts.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_MASKS)
 value=node(u.MaterialExpressionAdd,-580,-240);wire(ts,'G',value,'A');wire(scalar(.20,-820,80),'',value,'B')
 mul=node(u.MaterialExpressionMultiply,-340,-300);wire(vc,'RGB',mul,'A');wire(value,'',mul,'B');prop(mul,MP.MP_BASE_COLOR)
 rm=node(u.MaterialExpressionMultiply,-590,220);wire(ts,'R',rm,'A');wire(scalar(.20,-820,260),'',rm,'B')
 ra=node(u.MaterialExpressionAdd,-340,180);wire(rm,'',ra,'A');wire(scalar(rough-.12,-590,350),'',ra,'B');prop(ra,MP.MP_ROUGHNESS)
 prop(scalar(metal,-340,400),MP.MP_METALLIC);prop(scalar(.28,-340,480),MP.MP_SPECULAR)
 for p in (MP.MP_EMISSIVE_COLOR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET):assert E.get_material_property_input_node(material,p) is None
 E.recompile_material(material);assert {pkg(a) for a in E.get_material_used_textures(material)}=={D+'/'+TEX}
 created.add(D+'/'+name);made.append(material);bind[slot]=material;guard_dirty(created,'material_'+name)
# Static decorative FBX only; legacy FBX mode already validated by BP source.
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0');assert u.SystemLibrary.get_console_variable_int_value('Interchange.FeatureFlags.Import.FBX')==0
opts=u.FbxImportUI()
for k,v in dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH,import_mesh=True,import_materials=False,import_textures=False,import_as_skeletal=False).items():opts.set_editor_property(k,v)
md=opts.get_editor_property('static_mesh_import_data')
for k,v in dict(combine_meshes=True,auto_generate_collision=False,convert_scene=True,convert_scene_unit=True,normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,vertex_color_import_option=u.VertexColorImportOption.REPLACE).items():md.set_editor_property(k,v)
t=u.AssetImportTask()
for k,v in dict(automated=True,save=False,replace_existing=False,filename=str(SRC/(NAME+'.fbx')),destination_path=D,destination_name=NAME,factory=u.FbxFactory(),options=opts).items():t.set_editor_property(k,v)
A.import_asset_tasks([t]);created.add(D+'/'+NAME);guard_dirty(created,'mesh_imported')
assert created==TARGETS and {str(x).split('.')[0] for x in t.get_editor_property('imported_object_paths')}=={D+'/'+NAME}
mesh=L.load_asset(D+'/'+NAME);assert isinstance(mesh,u.StaticMesh) and pkg(mesh)==D+'/'+NAME
assert mesh.get_num_triangles(0)==meta['actual_source_triangles'] and mesh.get_num_sections(0)==4 and S.get_lod_count(mesh)==1 and S.get_num_uv_channels(mesh,0)>0 and S.has_vertex_colors(mesh) and S.get_simple_collision_count(mesh)==0
body=mesh.get_editor_property('body_setup');assert body and body.get_editor_property('collision_trace_flag')!=u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
actualslots=[str(s.get_editor_property('imported_material_slot_name')) for s in mesh.get_editor_property('static_materials')];assert len(actualslots)==4 and set(actualslots)==set(SLOTS),actualslots
for i,k in enumerate(actualslots):mesh.set_material(i,bind[k]);assert mesh.get_material(i)==bind[k]
allverts=[];section_triangles={}
for i in range(4):
 S.enable_section_collision(mesh,False,0,i);assert not S.is_section_collision_enabled(mesh,0,i)
 v,idx,norm,uv,tan=u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,0,i)
 assert v and idx and len(idx)%3==0 and len(uv)==len(v)
 allverts.extend(v);section_triangles[actualslots[S.get_lod_material_slot(mesh,0,i)]]=len(idx)//3
assert sum(section_triangles.values())==meta['actual_source_triangles'] and set(section_triangles)==set(SLOTS)
bounds=mesh.get_bounds();actualbounds=[]
for axis in ('x','y','z'):
 origin=getattr(bounds.origin,axis);ext=getattr(bounds.box_extent,axis);actualbounds.append([origin-ext,origin+ext])
renderbounds=[[min(getattr(v,axis) for v in allverts),max(getattr(v,axis) for v in allverts)] for axis in ('x','y','z')]
for actual in (actualbounds,renderbounds):assert max(abs(a-b) for xa,xb in zip(actual,ueexpected) for a,b in zip(xa,xb))<.8,(actual,ueexpected)
# Asymmetric virtual art envelope proves axis+origin; no functional model test.
assert actualbounds[0][1]>abs(actualbounds[0][0]) and actualbounds[2][0]<-abs(actualbounds[2][1])
made.append(mesh);guard_dirty(TARGETS,'presave');guard_old();assert all(not file(p).exists() for p in TARGETS)
for a in made:assert pkg(a) in TARGETS and L.save_loaded_asset(a,False),pkg(a)
guard_dirty(set(),'postsave');guard_old();assert all(file(p).is_file() for p in TARGETS)
receipt=dict(version=manifest['version'],source_manifest_sha256=sha(P/'BT_SourceManifest_V3.json'),source_receipt_sha256=sha(SRC/'BT_ActualSource.json'),new_hashes={p:sha(file(p)) for p in sorted(TARGETS)},old_heavy_prop_sha256=sha(old_mesh),asset=dict(path=pkg(mesh),triangles=mesh.get_num_triangles(0),sections=4,actual_bounds=actualbounds,render_bounds=renderbounds,material_slots=actualslots,section_triangles=section_triangles,collision=0,vertex_colors=1,axis_verified_by_asymmetric_bounds=1),saved_new_only=True)
(P/'UE_BT_Prop_Receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8');u.log(f'RAVENWOOD_BT_ART_ACTUAL asset={NAME} sections=4 triangles={mesh.get_num_triangles(0)} collision=0 vertexColors=1 onlyNew=6 bounds={actualbounds}')