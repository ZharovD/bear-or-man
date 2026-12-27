"""Import isolated cosmetic bear visual candidate, textures and color-parameter materials. No existing asset edits."""
import unreal as u,json,hashlib,os
from pathlib import Path
D=Path(__file__).parent;ROOT=next(p for p in D.parents if (p/'Bear_or_man.uproject').is_file());S=D/'CandidateV5_Fur';m=json.loads((S/'DB_V5_Manifest.json').read_text());C=ROOT/'Content';L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;A=u.AssetToolsHelpers.get_asset_tools();MP=u.MaterialProperty;sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem);assert sm
base='/Game/Ravenwood/ReferenceArt/BearVisual_DB';old='/Game/Models/Bear/SM_BrownBear';meshname='SM_BrownBear_DB';meshpath=base+'/'+meshname;SAVE=os.environ.get('RAVEN_DB_SAVE')=='1';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();file=lambda p:C/(p[6:]+'.uasset');pkg=lambda a:a.get_path_name().partition('.')[0]if a else None
for name,key in [('SM_BrownBear_DB.fbx','fbxSHA256'),('Ravenwood_Bear_DB_V5.blend','blendSHA256'),('T_DB_FurTone.png','toneSHA256'),('T_DB_FurNormal_GL.png','normalSHA256')]:assert sha(S/name)==m[key],name
assert m['triangles']==22470 and m['uvs']==1 and m['vertexColors']==1 and m['degenerate']==0 and len(m['slots'])==8
assert sha(file(old))==m['originalAssetSHA256'];oldmesh=L.load_asset(old);ob=oldmesh.get_bounds();assert isinstance(oldmesh,u.StaticMesh)
dirty=set();assets={}
def guard():
 assert sha(file(old))==m['originalAssetSHA256'];actual={str(x.get_name())for x in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()};assert actual==dirty and not u.EditorLoadingAndSavingUtils.get_dirty_map_packages(),(actual,dirty)
guard();allnames=[meshname,'T_DB_FurTone','T_DB_FurNormal_GL','M_DB_Fur','M_DB_Muzzle','M_DB_Eye','M_DB_Nose','M_DB_Claw'];assert all(not L.does_asset_exist(base+'/'+n)and not file(base+'/'+n).exists()for n in allnames)
def add(a):
 p=pkg(a);assert p.startswith(base+'/') and p not in assets;assets[p]=a;dirty.add(p);guard();return a
def tex(n,normal):
 t=u.AssetImportTask()
 for k,v in dict(automated=True,save=False,replace_existing=False,filename=str(S/(n+'.png')),destination_path=base,destination_name=n,factory=u.TextureFactory()).items():t.set_editor_property(k,v)
 A.import_asset_tasks([t]);assert {str(x).split('.')[0]for x in t.get_editor_property('imported_object_paths')}=={base+'/'+n}
 a=add(L.load_asset(base+'/'+n));assert isinstance(a,u.Texture2D)
 a.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP if normal else u.TextureCompressionSettings.TC_MASKS);a.set_editor_property('srgb',False);a.set_editor_property('flip_green_channel',normal)
 ad=u.AssetRegistryHelpers.create_asset_data(a);tag=ad.get_tag_value('Dimensions');tag=tag[1]if isinstance(tag,tuple)else tag;assert str(tag).strip().lower()=='1024x1024';guard();return a
tone=tex('T_DB_FurTone',False);normal=tex('T_DB_FurNormal_GL',True)
def make(n,color,rough,spec,furry=False,repeat=1):
 a=add(A.create_asset(n,base,u.Material,u.MaterialFactoryNew()));assert isinstance(a,u.Material)
 def node(cls,x,y):r=E.create_material_expression(a,cls,x,y);assert r;return r
 def wire(s,o,t,i):assert E.connect_material_expressions(s,o,t,i),(s,o,t,i)
 def scalar(v,x,y):r=node(u.MaterialExpressionConstant,x,y);r.set_editor_property('r',v);return r
 def prop(s,o,p):assert E.connect_material_property(s,o,p)
 col=node(u.MaterialExpressionVectorParameter,-760,-220);col.set_editor_property('parameter_name','Color');col.set_editor_property('default_value',u.LinearColor(*color,1.))
 if furry:
  uv=node(u.MaterialExpressionTextureCoordinate,-1000,150);uv.set_editor_property('u_tiling',repeat);uv.set_editor_property('v_tiling',repeat)
  st=node(u.MaterialExpressionTextureSample,-760,130);st.set_editor_property('texture',tone);st.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_MASKS);wire(uv,'',st,'Coordinates')
  sn=node(u.MaterialExpressionTextureSample,-760,475);sn.set_editor_property('texture',normal);sn.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_NORMAL);wire(uv,'',sn,'Coordinates')
  vc=node(u.MaterialExpressionVertexColor,-760,-30);mul=node(u.MaterialExpressionMultiply,-470,60);wire(st,'RGB',mul,'A');wire(vc,'RGB',mul,'B');out=node(u.MaterialExpressionMultiply,-180,-100);wire(col,'RGB',out,'A');wire(mul,'',out,'B');prop(out,'',MP.MP_BASE_COLOR)
  flat=node(u.MaterialExpressionConstant3Vector,-470,650);flat.set_editor_property('constant',u.LinearColor(0,0,1,1));nw=node(u.MaterialExpressionLinearInterpolate,-180,475);wire(flat,'',nw,'A');wire(sn,'RGB',nw,'B');wire(scalar(.46,-470,850),'',nw,'Alpha');prop(nw,'',MP.MP_NORMAL)
 else:prop(col,'RGB',MP.MP_BASE_COLOR)
 prop(scalar(rough,-440,960),'',MP.MP_ROUGHNESS);prop(scalar(spec,-440,1100),'',MP.MP_SPECULAR);prop(scalar(0.,-440,1240),'',MP.MP_METALLIC)
 E.recompile_material(a);assert E.get_material_property_input_node(a,MP.MP_BASE_COLOR) and a.get_editor_property('blend_mode')==u.BlendMode.BLEND_OPAQUE
 assert {pkg(t)for t in E.get_material_used_textures(a)}==({pkg(tone),pkg(normal)} if furry else set());assert all(E.get_material_property_input_node(a,p) is None for p in (MP.MP_WORLD_POSITION_OFFSET,MP.MP_EMISSIVE_COLOR,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET));guard();return a
colors=m['colors'];fur=make('M_DB_Fur',colors[0],.85,.30,True,7.5);muzzle=make('M_DB_Muzzle',colors[5],.85,.30,True,4.5);eye=make('M_DB_Eye',colors[3],.55,.32);nose=make('M_DB_Nose',colors[6],.43,.30);claw=make('M_DB_Claw',colors[7],.63,.32)
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0');assert u.SystemLibrary.get_console_variable_int_value('Interchange.FeatureFlags.Import.FBX')==0
opt=u.FbxImportUI()
for k,v in dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH,import_mesh=True,import_materials=False,import_textures=False,import_as_skeletal=False).items():opt.set_editor_property(k,v)
data=opt.get_editor_property('static_mesh_import_data')
for k,v in dict(combine_meshes=True,auto_generate_collision=False,remove_degenerates=False,convert_scene=True,convert_scene_unit=True,vertex_color_import_option=u.VertexColorImportOption.REPLACE).items():data.set_editor_property(k,v)
task=u.AssetImportTask()
for k,v in dict(automated=True,save=False,replace_existing=False,filename=str(S/(meshname+'.fbx')),destination_path=base,destination_name=meshname,factory=u.FbxFactory(),options=opt).items():task.set_editor_property(k,v)
A.import_asset_tasks([task]);assert {str(x).split('.')[0]for x in task.get_editor_property('imported_object_paths')}=={meshpath}
mesh=add(L.load_asset(meshpath));assert isinstance(mesh,u.StaticMesh);u.log(f"RAVEN_DB_IMPORT_GEOMETRY triangles={mesh.get_num_triangles(0)} sections={mesh.get_num_sections(0)} bounds={mesh.get_bounds()}");assert mesh.get_num_triangles(0)==22470 and mesh.get_num_sections(0)==8
slots=mesh.get_editor_property('static_materials');assert len(slots)==8;actual=[str(s.get_editor_property('imported_material_slot_name'))for s in slots];assert set(actual)==set(m['slots'])
mats=[fur,fur,fur,eye,eye,muzzle,nose,claw]
for i,s in enumerate(slots):
 n=str(s.get_editor_property('imported_material_slot_name'));assert str(s.get_editor_property('material_slot_name'))==n;mesh.set_material(i,mats[m['slots'].index(n)])
opts=u.StaticMeshReductionOptions();opts.set_editor_property('auto_compute_lod_screen_size',False);levels=[]
for fraction,screen in ((1.,1.),(.48,.27),(.17,.11),(.055,.042)):
 level=u.StaticMeshReductionSettings();level.set_editor_property('percent_triangles',fraction);level.set_editor_property('screen_size',screen);levels.append(level)
opts.set_editor_property('reduction_settings',levels);assert sm.set_lods(mesh,opts)==4
tri=[mesh.get_num_triangles(i)for i in range(4)];assert tri[0]==22470 and all(0<b<a for a,b in zip(tri,tri[1:]));screens=[1.,.27,.11,.042];sm.set_lod_screen_sizes(mesh,screens);assert all(abs(a-b)<.0001 for a,b in zip(sm.get_lod_screen_sizes(mesh),screens))
for lod in range(4):
 for sec in range(mesh.get_num_sections(lod)):sm.enable_section_collision(mesh,False,lod,sec);assert not sm.is_section_collision_enabled(mesh,lod,sec)
assert sm.get_simple_collision_count(mesh)==0 and mesh.get_editor_property('body_setup').get_editor_property('collision_trace_flag')!=u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
b=mesh.get_bounds();assert all(abs(getattr(b.origin,ax)-getattr(ob.origin,ax))<.003 and abs(getattr(b.box_extent,ax)-getattr(ob.box_extent,ax))<.003 for ax in ('x','y','z')),(b,ob)
assert sm.get_num_uv_channels(mesh,0)>0;assert mesh.get_editor_property('asset_import_data').get_editor_property('vertex_color_import_option')==u.VertexColorImportOption.REPLACE
assert set(assets)=={base+'/'+n for n in allnames};guard();u.log(f'RAVEN_DB_ART_IMPORT_PASS tris={tri} bounds={b} original={ob} slots={actual} collision=0 colorImportReplace=1 materials=5 textures=2')
if SAVE:
 for p,a in assets.items():assert L.save_loaded_asset(a,False) and file(p).exists(),p
 dirty.clear();guard();receipt=dict(assets={p:sha(file(p))for p in assets},originalAssetSHA256=sha(file(old)),triangles=tri,screens=list(sm.get_lod_screen_sizes(mesh)),slots=actual,bounds=[list((b.origin.x,b.origin.y,b.origin.z)),list((b.box_extent.x,b.box_extent.y,b.box_extent.z))],zeroCollision=True,vertexColorReplace=True,sourceManifestSHA256=sha(S/'DB_V5_Manifest.json'));(D/'DB_UE_Import_Receipt.json').write_text(json.dumps(receipt,indent=2));u.log('RAVEN_DB_ART_SAVED '+json.dumps(receipt))
else:u.log('RAVEN_DB_ART_UNSAVED_PASS')
