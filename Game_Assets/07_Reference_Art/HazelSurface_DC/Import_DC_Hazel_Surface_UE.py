"""Hazel-exclusive membrane art: new texture and copied materials; retain exact WPO and geometry."""
import unreal as u,json,hashlib,os,shutil
from pathlib import Path
D=Path(__file__).parent;R=next(p for p in D.parents if(p/'Bear_or_man.uproject').is_file());S=D/'CandidateV1';C=R/'Content';L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;A=u.AssetToolsHelpers.get_asset_tools();MP=u.MaterialProperty;sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem);assert sm
audit=json.loads((D/'DC_Hazel_Current.json').read_text());m=json.loads((S/'DC_Texture_Manifest.json').read_text());base='/Game/Ravenwood/ReferenceArt/HazelSurface_DC';mpath=audit['mesh'];SAVE=os.environ.get('RAVEN_DC_SAVE')=='1';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();file=lambda p:C/(p[6:]+'.uasset');pkg=lambda a:a.get_path_name().partition('.')[0]if a else None
for name,h in m['files'].items():assert sha(S/name)==h
assert m['size']==[512,512] and m['originalProcedural'] and .009<m['normalXYRMS']<.02
assert sha(file(mpath))==audit['meshSHA256'];mesh=L.load_asset(mpath);assert isinstance(mesh,u.StaticMesh)
pin={p:r['sha256']for p,r in audit['materials'].items()}
for n in ('SM_Understory_Bramble','SM_Understory_Broadleaf'):
 p='/Game/Ravenwood/ForestFloor/Meshes/'+n;pin[p]=sha(file(p))
def guard_pins():assert all(sha(file(p))==h for p,h in pin.items())
dirty=set();assets={}
def guard():
 guard_pins();actual={str(x.get_name())for x in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()};assert actual==dirty and not u.EditorLoadingAndSavingUtils.get_dirty_map_packages(),(actual,dirty)
guard()
def add(a):
 p=pkg(a);assert p.startswith(base+'/') and p not in assets;assets[p]=a;dirty.add(p);guard();return a
names=['T_DC_HazelPigment','T_DC_HazelNormal_GL']+['M_DC_Hazel_'+n for n in ('forest','lime','shade','autumn')];assert all(not L.does_asset_exist(base+'/'+n)and not file(base+'/'+n).exists()for n in names)
def signature():
 b=mesh.get_bounds();slots=[str(s.get_editor_property('material_slot_name'))for s in mesh.get_editor_property('static_materials')]
 sec=[(l,i,sm.get_lod_material_slot(mesh,l,i),sm.is_section_collision_enabled(mesh,l,i))for l in range(mesh.get_num_lods())for i in range(mesh.get_num_sections(l))]
 return (tuple(mesh.get_num_triangles(i)for i in range(mesh.get_num_lods())),tuple(sm.get_lod_screen_sizes(mesh)),tuple((b.origin.x,b.origin.y,b.origin.z,b.box_extent.x,b.box_extent.y,b.box_extent.z)),tuple(slots),tuple(sec),sm.get_simple_collision_count(mesh))
before=signature();assert list(before[0])==audit['lods'] and list(before[3])==[x['name']for x in audit['slots']]
def tex(n,normal):
 t=u.AssetImportTask()
 for k,v in dict(automated=True,save=False,replace_existing=False,filename=str(S/(n+'.png')),destination_path=base,destination_name=n,factory=u.TextureFactory()).items():t.set_editor_property(k,v)
 A.import_asset_tasks([t]);assert {str(x).split('.')[0]for x in t.get_editor_property('imported_object_paths')}=={base+'/'+n}
 a=add(L.load_asset(base+'/'+n));assert isinstance(a,u.Texture2D)
 a.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP if normal else u.TextureCompressionSettings.TC_MASKS);a.set_editor_property('srgb',False);a.set_editor_property('flip_green_channel',normal)
 ad=u.AssetRegistryHelpers.create_asset_data(a);tag=ad.get_tag_value('Dimensions');tag=tag[1]if isinstance(tag,tuple)else tag;assert str(tag).strip().lower()=='512x512';guard();return a
tone=tex('T_DC_HazelPigment',False);normal=tex('T_DC_HazelNormal_GL',True)
props=(MP.MP_BASE_COLOR,MP.MP_NORMAL,MP.MP_ROUGHNESS,MP.MP_SPECULAR,MP.MP_METALLIC,MP.MP_WORLD_POSITION_OFFSET,MP.MP_SUBSURFACE_COLOR,MP.MP_OPACITY,MP.MP_OPACITY_MASK,MP.MP_EMISSIVE_COLOR,MP.MP_PIXEL_DEPTH_OFFSET)
copied={};details=[]
for kind in ('forest','lime','shade','autumn'):
 oldpath='/Game/Ravenwood/ForestFloor/Materials/M_Floor_Leaf_'+kind;old=L.load_asset(oldpath);assert isinstance(old,u.Material)
 mat=add(L.duplicate_asset(oldpath,base+'/M_DC_Hazel_'+kind));assert isinstance(mat,u.Material)
 roots={p:E.get_material_property_input_node(mat,p)for p in props};oldbase=roots[MP.MP_BASE_COLOR];oldnormal=roots[MP.MP_NORMAL];wpo=roots[MP.MP_WORLD_POSITION_OFFSET];orig_wpo=E.get_material_property_input_node(old,MP.MP_WORLD_POSITION_OFFSET)
 assert isinstance(oldbase,u.MaterialExpressionCustom) and isinstance(oldnormal,u.MaterialExpressionCustom) and isinstance(wpo,u.MaterialExpressionCustom) and wpo.get_editor_property('code')==orig_wpo.get_editor_property('code')
 assert mat.get_editor_property('blend_mode')==old.get_editor_property('blend_mode')==u.BlendMode.BLEND_OPAQUE and mat.get_editor_property('two_sided') and mat.get_editor_property('tangent_space_normal')
 inputs=list(E.get_inputs_for_material_expression(mat,oldbase));assert len(inputs)==3 and isinstance(inputs[0],u.MaterialExpressionMultiply) and isinstance(inputs[1],u.MaterialExpressionTextureCoordinate) and isinstance(inputs[2],u.MaterialExpressionPixelDepth)
 def node(cls,x,y):a=E.create_material_expression(mat,cls,x,y);assert a;return a
 def wire(s,o,t,i):assert E.connect_material_expressions(s,o,t,i),(s,o,t,i)
 def custom(desc,code,pins,x,y):
  a=node(u.MaterialExpressionCustom,x,y);a.set_editor_property('description',desc);a.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3);items=[]
  for n in pins:
   pin=u.CustomInput();pin.set_editor_property('input_name',n);items.append(pin)
  a.set_editor_property('inputs',items);a.set_editor_property('code',code);return a
 t=node(u.MaterialExpressionTextureSample,150,-1110);t.set_editor_property('texture',tone);t.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_MASKS);wire(inputs[1],'',t,'Coordinates')
 pigment=custom('DC_HAZEL_PIGMENT_NO_BANDS','''float Near=1.0-smoothstep(400.0,1200.0,Distance);
 float Var=frac(floor(LeafUV.y)*0.618034+0.121);
 float3 Pigment=lerp(float3(0.413,0.381,0.373),Tone,Near);
 return Base*Pigment*lerp(0.86,1.13,Var);''',('Base','LeafUV','Distance','Tone'),540,-1000)
 for s,o,n in ((inputs[0],'','Base'),(inputs[1],'','LeafUV'),(inputs[2],'','Distance'),(t,'RGB','Tone')):wire(s,o,pigment,n)
 assert E.connect_material_property(pigment,'',MP.MP_BASE_COLOR)
 n=node(u.MaterialExpressionTextureSample,140,-700);n.set_editor_property('texture',normal);n.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_NORMAL);wire(inputs[1],'',n,'Coordinates')
 relief=custom('DC_HAZEL_VEIN_RELIEF','''float Near=1.0-smoothstep(300.0,850.0,Distance);
 return normalize(lerp(float3(0,0,1),N,Near*0.85));''',('N','Distance'),540,-700);wire(n,'RGB',relief,'N');wire(inputs[2],'',relief,'Distance');assert E.connect_material_property(relief,'',MP.MP_NORMAL)
 spec=roots[MP.MP_SPECULAR];assert isinstance(spec,u.MaterialExpressionConstant);spec_before=spec.get_editor_property('r');assert abs(spec_before-.20)<.001;spec.set_editor_property('r',.16)
 E.recompile_material(mat);assert all(E.get_material_property_input_node(mat,p)==v for p,v in roots.items()if p not in (MP.MP_BASE_COLOR,MP.MP_NORMAL))
 assert E.get_material_property_input_node(mat,MP.MP_BASE_COLOR)==pigment and E.get_material_property_input_node(mat,MP.MP_NORMAL)==relief and wpo.get_editor_property('code')==orig_wpo.get_editor_property('code')
 assert {pkg(t)for t in E.get_material_used_textures(mat)}=={pkg(t)for t in E.get_material_used_textures(old)}|{pkg(tone),pkg(normal)}
 details.append(dict(old=oldpath,new=pkg(mat),wpoSHA256=hashlib.sha256(wpo.get_editor_property('code').encode()).hexdigest(),specularOld=spec_before,specularNew=.16,roughnessUnchanged=True));copied[oldpath]=mat;guard()
# Keep current mesh identity, exact geometry and all slot/LOD/collision metadata. Reassign only its four leaf membrane materials, including aliases.
count=0
for i,s in enumerate(mesh.get_editor_property('static_materials')):
 old=pkg(s.get_editor_property('material_interface'))
 if old in copied:mesh.set_material(i,copied[old]);count+=1
assert count==8 and signature()==before and sha(file(mpath))==audit['meshSHA256'];dirty.add(mpath);guard()
assert set(assets)=={base+'/'+n for n in names};u.log(f'RAVEN_DC_HAZEL_SURFACE_PASS slots={count} lods={before[0]} preservedWPO=4 geometryUnchanged=1 noSharedEdit=1')
if SAVE:
 B=D/'Backup';B.mkdir(exist_ok=True);backup=B/'SM_Understory_Hazel.uasset';assert not backup.exists();shutil.copyfile(file(mpath),backup);assert sha(backup)==audit['meshSHA256']
 for p,a in assets.items():assert L.save_loaded_asset(a,False) and file(p).exists()
 assert L.save_loaded_asset(mesh,False);dirty.clear();guard();assert sha(file(mpath))!=audit['meshSHA256'] and signature()==before
 out=dict(assets={p:sha(file(p))for p in assets},meshOld=audit['meshSHA256'],meshNew=sha(file(mpath)),lods=audit['lods'],screens=audit['screens'],slotsReassigned=count,materialDetails=details,protected=pin,collisionUnchanged=True,geometryUnchanged=True);(D/'DC_UE_Save_Receipt.json').write_text(json.dumps(out,indent=2));u.log('RAVEN_DC_HAZEL_SAVED '+json.dumps(out))
else:u.log('RAVEN_DC_HAZEL_UNSAVED_PASS')
