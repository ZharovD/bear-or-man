"""Isolated BD cold camp prop import. Full UE editor only; no live shared modifications.
Requires Blender-generated manifest and FBX in Saved/BD_ForestTrace_Audit.
"""
import unreal as u
from pathlib import Path
import hashlib,json
P=Path(__file__).parent; meta=json.loads((P/'ColdCampTrace_Manifest.json').read_text())
name='SM_Raven_ColdCampTrace';dst='/Game/Ravenwood/ReferenceArt/ColdCampTrace'
charname='M_Raven_ColdCamp_Charcoal';tinname='M_Raven_ColdCamp_OxidizedTin'
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;A=u.AssetToolsHelpers.get_asset_tools();S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))
def pkg(a):return a.get_path_name().partition('.')[0] if a else None
def sha(p):assert p.startswith('/Game/');return hashlib.sha256((content/(p[6:]+'.uasset')).read_bytes()).hexdigest()
fbx=P/(name+'.fbx');assert meta['name']==name and 200<meta['triangles']<1000 and hashlib.sha256(fbx.read_bytes()).hexdigest()==meta['fbx_sha256']
assert set(meta['materials'])=={'LM_ColdStone','LM_CharredWood','LM_OxidizedTin'}
assert all(not L.does_asset_exist(dst+'/'+x) for x in (name,charname,tinname))
stonepath='/Game/Ravenwood/ForestFloor/Materials/M_Floor_Shale';assert sha(stonepath)=='9f041a1005a6e1dbfdba44f3f4484d6a43fba80bc2bd0035b8a4cf6c7455a6ce'
stone=L.load_asset(stonepath);assert isinstance(stone,u.MaterialInterface)
base='/Game/Ravenwood/PhotoscanTextures/T_Scan_pine_bark';tex={k:L.load_asset(base+v) for k,v in [('Color','_diffuse'),('Normal','_nor_dx'),('Rough','_rough')]}
assert all(isinstance(t,u.Texture2D) for t in tex.values()) and tex['Color'].get_editor_property('srgb') and not tex['Normal'].get_editor_property('srgb') and not tex['Rough'].get_editor_property('srgb')
assert tex['Normal'].get_editor_property('compression_settings')==u.TextureCompressionSettings.TC_NORMALMAP
protected_pkgs={stonepath}|{pkg(t) for t in tex.values()}|{pkg(t) for t in E.get_material_used_textures(stone)}
protected={p:sha(p) for p in protected_pkgs}
MP=u.MaterialProperty

def material(n):
 m=A.create_asset(n,dst,u.Material,u.MaterialFactoryNew());assert isinstance(m,u.Material)
 m.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE);m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT);m.set_editor_property('two_sided',False);m.set_editor_property('used_with_instanced_static_meshes',True)
 return m

def node(m,t,x,y):n=E.create_material_expression(m,t,x,y);assert n,t;return n
def scalar(m,v,x,y):n=node(m,u.MaterialExpressionConstant,x,y);n.set_editor_property('r',v);return n
def vector(m,v,x,y):n=node(m,u.MaterialExpressionConstant3Vector,x,y);n.set_editor_property('constant',u.LinearColor(*v,1));return n
def wire(a,o,b,i):assert E.connect_material_expressions(a,o,b,i),(a,o,b,i)
def prop(n,p,o=''):assert E.connect_material_property(n,o,p),p

def sample(m,k,y):
 n=node(m,u.MaterialExpressionTextureSample,-900,y);n.set_editor_property('texture',tex[k]);n.set_editor_property('sampler_type',{'Color':u.MaterialSamplerType.SAMPLERTYPE_COLOR,'Normal':u.MaterialSamplerType.SAMPLERTYPE_NORMAL,'Rough':u.MaterialSamplerType.SAMPLERTYPE_MASKS}[k]);return n
# Original pine bark surface photo, dark charcoal without emissive/macro cost.
char=material(charname);c=sample(char,'Color',-500);n=sample(char,'Normal',50);r=sample(char,'Rough',360)
desat=node(char,u.MaterialExpressionDesaturation,-620,-500);wire(c,'RGB',desat,'Input');wire(scalar(char,1.,-880,-250),'',desat,'Fraction')
color=node(char,u.MaterialExpressionMultiply,-340,-500);wire(desat,'',color,'A');wire(vector(char,(.23,.20,.17),-630,-250),'',color,'B');prop(color,MP.MP_BASE_COLOR);prop(n,MP.MP_NORMAL,'RGB')
clamp=node(char,u.MaterialExpressionClamp,-340,360);wire(r,'R',clamp,'Input');wire(scalar(char,.88,-630,510),'',clamp,'Min');wire(scalar(char,.99,-630,590),'',clamp,'Max');prop(clamp,MP.MP_ROUGHNESS);prop(scalar(char,.13,-200,160),MP.MP_SPECULAR)
# Mostly oxidized tin/corrosion, no shiny chrome. Clamp vertex color so even
# a bad/incomplete import cannot produce a bright white beacon.
tin=material(tinname);v=node(tin,u.MaterialExpressionVertexColor,-880,-400);tclamp=node(tin,u.MaterialExpressionClamp,-540,-400);wire(v,'RGB',tclamp,'Input');wire(scalar(tin,.018,-870,-120),'',tclamp,'Min');wire(scalar(tin,.125,-870,-40),'',tclamp,'Max');prop(tclamp,MP.MP_BASE_COLOR);prop(scalar(tin,.82,-520,120),MP.MP_ROUGHNESS);prop(scalar(tin,.28,-520,200),MP.MP_METALLIC);prop(scalar(tin,.18,-520,280),MP.MP_SPECULAR)
for m in (char,tin):
 for p in (MP.MP_EMISSIVE_COLOR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET):assert E.get_material_property_input_node(m,p) is None
 E.recompile_material(m)
assert {pkg(t) for t in E.get_material_used_textures(char)}=={pkg(t) for t in tex.values()}
assert not list(E.get_material_used_textures(tin))
# Legacy importer only; fresh one mesh and no generated collision or other assets.
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
opts=u.FbxImportUI()
for k,v in dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH,import_mesh=True,import_materials=False,import_textures=False,import_as_skeletal=False).items():opts.set_editor_property(k,v)
md=opts.get_editor_property('static_mesh_import_data')
for k,v in dict(combine_meshes=True,auto_generate_collision=False,convert_scene_unit=True,normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,vertex_color_import_option=u.VertexColorImportOption.REPLACE).items():md.set_editor_property(k,v)
t=u.AssetImportTask()
for k,v in dict(automated=True,save=False,replace_existing=False,filename=str(fbx),destination_path=dst,destination_name=name,factory=u.FbxFactory(),options=opts).items():t.set_editor_property(k,v)
A.import_asset_tasks([t]);paths=list(t.get_editor_property('imported_object_paths'));assert len(paths)==1 and str(paths[0]) in (dst+'/'+name,dst+'/'+name+'.'+name),paths
mesh=L.load_asset(dst+'/'+name);assert isinstance(mesh,u.StaticMesh) and mesh.get_num_triangles(0)==meta['triangles'] and mesh.get_num_sections(0)==3
assert S.get_num_uv_channels(mesh,0)>0 and S.has_vertex_colors(mesh) and S.get_simple_collision_count(mesh)==0
body=mesh.get_editor_property('body_setup');assert body and body.get_editor_property('collision_trace_flag')!=u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
b=mesh.get_bounds();assert max(b.box_extent.x,b.box_extent.y)*2<160 and b.box_extent.z*2<27 and abs(b.origin.z-b.box_extent.z)<8,b
expected={'lm_coldstone':stone,'lm_charredwood':char,'lm_oxidizedtin':tin};slots=[str(s.get_editor_property('imported_material_slot_name')).casefold() for s in mesh.get_editor_property('static_materials')];assert len(slots)==3 and set(slots)==set(expected),slots
for i,k in enumerate(slots):mesh.set_material(i,expected[k]);assert mesh.get_material(i)==expected[k]
for i in range(3):
 v,ind,norm,uv,tan=u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,0,i);sem=slots[S.get_lod_material_slot(mesh,0,i)]
 count=next(n for k,n in meta['slot_triangles'].items() if k.casefold()==sem)
 assert len(ind)==count*3 and v and len(uv)==len(v),(sem,len(ind),count)
assert {p:sha(p) for p in protected}==protected
assert L.save_loaded_asset(char,False) and L.save_loaded_asset(tin,False) and L.save_loaded_asset(mesh,False)
assert {p:sha(p) for p in protected}==protected
u.log(f'RAVENWOOD_COLD_CAMP_ASSET_READY mesh={pkg(mesh)} triangles={meta["triangles"]} sections=3 vertexColors=1 collision=0 bounds={b} originalFilesUnchanged={len(protected)}')
