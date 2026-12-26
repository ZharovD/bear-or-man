"""BP local prop surface retune. Default read-only. RAVENWOOD_BP_PIGMENT_APPLY=1
allows exact guarded one-shot saves. No mesh reimport, no global light/exposure.
"""
import unreal as u
from pathlib import Path
import hashlib,json,os,shutil,struct
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem);MP=u.MaterialProperty
P=Path(__file__).resolve().parent; content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve();project=content.parent
assert P==project/'Saved'/'BP_ExplorationLoop_Audit'/'VisualPolish_Audit'
D='/Game/Ravenwood/ReferenceArt/Escape';W='/Game/Ravenwood/ReferenceArt/RareLandmarks';woodpath=W+'/Materials/M_OpenCabin_Planks_Weathered';surfpath=D+'/M_Escape_WeatheredSurface';newwoodpath=D+'/M_Escape_WeatheredWood';meshpaths=[D+'/SM_Escape_NoteStake',D+'/SM_Escape_RadioStand']
PIN={woodpath:'2f457dfec12786942ac2ba520c3891b531d1e9547f49732793a85d8d7bd1d54a',W+'/Textures/T_Landmark_Planks_BaseColor':'1e30cbca07daa7ded5fffcb1c1f4a8f652de3a4f8b7d5b714295fdbd8c61cf9e',W+'/Textures/T_Landmark_Planks_NormalDX':'e8357e5232fa0b567960f554af05e25d81e8f915103e7415bbd926c7ead031e2',W+'/Textures/T_Landmark_Planks_Roughness':'e7544e73e096a5c12784060aa4b572486605fcd690ee274cc8f8f2a6781f6f86',surfpath:'aea8d454937bfc9bcf0cb439d84039bf4bedf23a63810fbba1e2529dae996de7',meshpaths[0]:'15c1ef7d69c13e01a9ff540e6a1494f0d295740c0e4e77de9facccada5e89c05',meshpaths[1]:'eeffcb0bfd44d09f3ea1fc0b8bf8ba8c7fdcb22b95ee07f67d6d7126863b7fe3',W+'/SM_Raven_AbandonedCabin_Open':'75dae5ea68b68244b5a56703f15abfeda55fd83b126ecd430493aaf5d30cf597',W+'/SM_Raven_AbandonedCabin':'84d6754fb3897ceb152eac11736ccef5a974e3f02769bfe43b20005d3e72f6d1',W+'/SM_Raven_HunterWatchtower':'ab0cd1e932cd80e6900029c08220c0f0542a66ea325298b5d7defed46c51f922'}
edit={surfpath,*meshpaths};protected=set(PIN)-edit
ORIG_WOOD=(.30,.36,.45,1.); NEW_WOOD=(.065,.075,.09,1.)
SURFACE_SCALE=.24; OLD_ROUGH=.84;NEW_ROUGH=.93;OLD_SPEC=.20;NEW_SPEC=.055;WOOD_SPEC=.08

def pkg(a):return a.get_path_name().partition('.')[0] if a else None
def file(p): assert p.startswith('/Game/');return content/(p[6:]+'.uasset')
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def guard_hash(paths):assert all(sha(file(p))==PIN[p] for p in paths),[(p,sha(file(p)),PIN[p]) for p in paths]
def dirty():return {str(p.get_name()) for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
def dirty_maps():return {str(p.get_name()) for p in u.EditorLoadingAndSavingUtils.get_dirty_map_packages()}
def guard_dirty(expected,phase):
 c,m=dirty(),dirty_maps();assert c==expected and not m,(phase,c,m,expected);u.log(f'RAVENWOOD_BP_PIGMENT_DIRTY phase={phase} content={sorted(c)} maps={sorted(m)}')
guard_hash(PIN);guard_dirty(set(),'preflight');assert not L.does_asset_exist(newwoodpath) and not file(newwoodpath).exists()
props=(MP.MP_BASE_COLOR,MP.MP_NORMAL,MP.MP_ROUGHNESS,MP.MP_METALLIC,MP.MP_SPECULAR,MP.MP_EMISSIVE_COLOR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET)
name=lambda n:n.get_name() if n else None
rgba=lambda c:(c.r,c.g,c.b,c.a)
close=lambda a,b:len(a)==len(b) and all(abs(x-y)<1e-5 for x,y in zip(a,b))
inputs=lambda m,n:list(E.get_inputs_for_material_expression(m,n))
outs=lambda n:list(E.get_input_node_output_names_for_material_expression(n))
root=lambda m,p:E.get_material_property_input_node(m,p)
def read(p,t):a=L.load_asset(p);assert isinstance(a,t) and a.get_path_name()==p+'.'+p.rsplit('/',1)[1],p;return a
def baseguard(m):
 assert m.get_editor_property('blend_mode')==u.BlendMode.BLEND_OPAQUE and m.get_editor_property('tangent_space_normal')
 assert m.get_editor_property('shading_model')==u.MaterialShadingModel.MSM_DEFAULT_LIT and not m.get_editor_property('two_sided')
 assert all(root(m,p) is None for p in props[5:])
def graph(m,ignore=(),skip=(),ignore_roots=()):
 rows={}
 for n in E.get_material_expressions(m):
  if n in skip:continue
  kind=n.get_class().get_name();param=None
  if isinstance(n,u.MaterialExpressionConstant3Vector):param='EDIT' if n in ignore else rgba(n.get_editor_property('constant'))
  elif isinstance(n,u.MaterialExpressionConstant):param='EDIT' if n in ignore else n.get_editor_property('r')
  elif isinstance(n,u.MaterialExpressionTextureSample):param=(pkg(n.get_editor_property('texture')),str(n.get_editor_property('sampler_type')))
  elif isinstance(n,u.MaterialExpressionTextureCoordinate):param=(n.get_editor_property('coordinate_index'),n.get_editor_property('u_tiling'),n.get_editor_property('v_tiling'))
  else:assert kind in ('MaterialExpressionMultiply','MaterialExpressionClamp','MaterialExpressionVertexColor'),kind
  assert name(n) not in rows;rows[name(n)]=(kind,param,tuple(name(i) for i in inputs(m,n)),tuple(outs(n)))
 return rows,{str(p):(name(root(m,p)),E.get_material_property_input_node_output_name(m,p)) for p in props if p not in ignore_roots}
wood=read(woodpath,u.Material);surf=read(surfpath,u.Material);baseguard(wood);baseguard(surf)
refs={str(p) for p in L.find_package_referencers_for_asset(surfpath,False)};assert refs==set(meshpaths),refs
# Exact source wood graph and tint, preserve normal/rough texture and prior cabin assets.
def wood_guard(m,expected):
 baseguard(m);b=root(m,MP.MP_BASE_COLOR);assert isinstance(b,u.MaterialExpressionMultiply)
 diff,tint=inputs(m,b);assert isinstance(diff,u.MaterialExpressionTextureSample) and isinstance(tint,u.MaterialExpressionConstant3Vector) and close(rgba(tint.get_editor_property('constant')),expected) and outs(b)[0]=='RGB'
 assert pkg(diff.get_editor_property('texture'))==W+'/Textures/T_Landmark_Planks_BaseColor'
 for p,suffix in ((MP.MP_NORMAL,'NormalDX'),(MP.MP_ROUGHNESS,'Roughness')):
  n=root(m,p);assert isinstance(n,u.MaterialExpressionTextureSample) and pkg(n.get_editor_property('texture'))==W+'/Textures/T_Landmark_Planks_'+suffix
 assert isinstance(root(m,MP.MP_METALLIC),u.MaterialExpressionConstant) and abs(root(m,MP.MP_METALLIC).get_editor_property('r'))<1e-5
 assert root(m,MP.MP_SPECULAR) is None
 nodes=list(E.get_material_expressions(m)); assert len(nodes)==6 and [n for n in nodes if tint in inputs(m,n)]==[b]
 assert {pkg(t) for t in E.get_material_used_textures(m)}=={p for p in PIN if p.startswith(W+'/Textures/')}
 return tint,graph(m,(tint,),ignore_roots=(MP.MP_SPECULAR,))
wtint,wgraph=wood_guard(wood,ORIG_WOOD);w_original=graph(wood)
# Existing isolated surface must be the exact original BP vertex-color clamp + constants.
clamp=root(surf,MP.MP_BASE_COLOR);assert isinstance(clamp,u.MaterialExpressionClamp)
vc,mn,mx=inputs(surf,clamp);assert isinstance(vc,u.MaterialExpressionVertexColor) and outs(clamp)[0]=='RGB'
def scalar_value(n,v):assert isinstance(n,u.MaterialExpressionConstant) and abs(n.get_editor_property('r')-v)<1e-5,(n,v)
scalar_value(mn,.018);scalar_value(mx,.24);rough=root(surf,MP.MP_ROUGHNESS);spec=root(surf,MP.MP_SPECULAR);metal=root(surf,MP.MP_METALLIC);scalar_value(rough,OLD_ROUGH);scalar_value(spec,OLD_SPEC);scalar_value(metal,0.)
assert root(surf,MP.MP_NORMAL) is None and not list(E.get_material_used_textures(surf)) and len(E.get_material_expressions(surf))==7
surf_snapshot=graph(surf,(rough,spec),ignore_roots=(MP.MP_BASE_COLOR,))
# Actual LOD render buffers, ordered slots, collision, bounds and original vertex-color presence.
def slots(m):return [(str(s.get_editor_property('imported_material_slot_name')),str(s.get_editor_property('material_slot_name')),pkg(m.get_material(i))) for i,s in enumerate(m.get_editor_property('static_materials'))]
def geom(m,n):
 h=hashlib.sha256();count=0
 for i in range(m.get_num_sections(0)):
  v,ind,norm,uv,tan=u.ProceduralMeshLibrary.get_section_from_static_mesh(m,0,i);assert v and ind and len(ind)%3==0 and len(v)==len(norm)==len(uv)==len(tan)
  h.update(struct.pack('<III',i,len(v),len(ind)))
  for p,q,t,k in zip(v,norm,uv,tan):
   x=k.get_editor_property('tangent_x');flip=k.get_editor_property('flip_tangent_y');h.update(struct.pack('<11f?',p.x,p.y,p.z,q.x,q.y,q.z,t.x,t.y,x.x,x.y,x.z,flip))
  for j in ind:h.update(struct.pack('<I',j))
  count+=len(ind)//3
 assert count==n and m.get_num_sections(0)==2 and S.get_lod_count(m)==1 and S.has_vertex_colors(m) and S.get_num_uv_channels(m,0)>0
 body=m.get_editor_property('body_setup');assert body and S.get_simple_collision_count(m)==0 and body.get_editor_property('collision_trace_flag')!=u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE and all(not S.is_section_collision_enabled(m,0,i) for i in range(2))
 b=m.get_bounds();return (h.hexdigest(),count,tuple((b.origin.x,b.origin.y,b.origin.z,b.box_extent.x,b.box_extent.y,b.box_extent.z)),tuple(S.get_lod_material_slot(m,0,i) for i in range(2)),str(body.get_editor_property('collision_trace_flag')),m.get_editor_property('lod_for_collision'),S.get_num_uv_channels(m,0))
meshes=[read(p,u.StaticMesh) for p in meshpaths]; before={};counts=(372,886)
for m,n in zip(meshes,counts):
 s=slots(m);assert len(s)==2 and dict((a,c) for a,b,c in s)=={'LM_EscapeWood':woodpath,'LM_EscapeSurface':surfpath};before[pkg(m)]=(s,geom(m,n))
guard_dirty(set(),'read_only_complete');u.log(f'RAVENWOOD_BP_PIGMENT_PREFLIGHT materials=2 props=2 originalWoodTint={ORIG_WOOD} surfaceClamp=.018..24 graphExact=1')
if os.environ.get('RAVENWOOD_BP_PIGMENT_APPLY')=='1':
 backup=P/'OriginalPackages';assert not backup.exists(),'one-shot backup exists; inspect before retry';backup.mkdir()
 for p in edit:dst=backup/file(p).name;shutil.copy2(file(p),dst);assert sha(dst)==PIN[p]
 duplicate=L.duplicate_loaded_asset(wood,newwoodpath);assert isinstance(duplicate,u.Material) and pkg(duplicate)==newwoodpath
 dt,dsig=wood_guard(duplicate,ORIG_WOOD);assert dsig==wgraph and dt!=wtint
 dt.set_editor_property('constant',u.LinearColor(*NEW_WOOD));assert close(rgba(dt.get_editor_property('constant')),NEW_WOOD)
 def scalar(m,value,x,y):n=E.create_material_expression(m,u.MaterialExpressionConstant,x,y);n.set_editor_property('r',value);return n
 woodspec=scalar(duplicate,WOOD_SPEC,-180,430);assert E.connect_material_property(woodspec,'',MP.MP_SPECULAR)
 assert graph(duplicate,(dt,),skip=(woodspec,),ignore_roots=(MP.MP_SPECULAR,))==wgraph
 # Keep exact old palette clamp, scale the entire diffuse palette (never clip colors to same value).
 gain=scalar(surf,SURFACE_SCALE,-440,-580);mul=E.create_material_expression(surf,u.MaterialExpressionMultiply,-230,-400)
 assert E.connect_material_expressions(clamp,'',mul,'A') and E.connect_material_expressions(gain,'',mul,'B') and E.connect_material_property(mul,'',MP.MP_BASE_COLOR)
 rough.set_editor_property('r',NEW_ROUGH);spec.set_editor_property('r',NEW_SPEC)
 scalar_value(rough,NEW_ROUGH);scalar_value(spec,NEW_SPEC);scalar_value(gain,SURFACE_SCALE);scalar_value(woodspec,WOOD_SPEC)
 assert inputs(surf,mul)==[clamp,gain] and root(surf,MP.MP_BASE_COLOR)==mul
 assert graph(surf,(rough,spec),skip=(mul,gain),ignore_roots=(MP.MP_BASE_COLOR,))==surf_snapshot
 assert graph(wood)==w_original and wood_guard(wood,ORIG_WOOD)[1]==wgraph
 for m in (duplicate,surf):E.recompile_material(m);baseguard(m)
 assert graph(duplicate,(dt,),skip=(woodspec,),ignore_roots=(MP.MP_SPECULAR,))==wgraph and graph(surf,(rough,spec),skip=(mul,gain),ignore_roots=(MP.MP_BASE_COLOR,))==surf_snapshot
 for m,n in zip(meshes,counts):
  s,g=before[pkg(m)];idx=[i for i,(a,b,c) in enumerate(s) if a=='LM_EscapeWood'];assert len(idx)==1;m.set_material(idx[0],duplicate)
  assert slots(m)==[(a,b,newwoodpath if a=='LM_EscapeWood' else c) for a,b,c in s] and geom(m,n)==g
 guard_dirty(edit|{newwoodpath},'presave');guard_hash(PIN);assert not file(newwoodpath).exists()
 for m in [duplicate,surf]+meshes:assert L.save_loaded_asset(m,False),pkg(m)
 guard_dirty(set(),'postsave');guard_hash(protected)
 for m,n in zip(meshes,counts):assert geom(m,n)==before[pkg(m)][1]
 newhash={p:sha(file(p)) for p in edit|{newwoodpath}};assert all(newhash[p]!=PIN[p] for p in edit)
 receipt={'old_hashes':{p:PIN[p] for p in edit},'new_hashes':newhash,'protected':{p:PIN[p] for p in protected},'geometry_signatures':{p:g for p,(s,g) in before.items()},'woodTint':NEW_WOOD,'woodSpec':WOOD_SPEC,'surfaceScale':SURFACE_SCALE,'surfaceSpec':NEW_SPEC,'surfaceRough':NEW_ROUGH}
 (P/'AppliedReceipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8');u.log(f'RAVENWOOD_BP_PIGMENT_READY meshes=2 materials=2 slotsUnchanged=1 geometryUnchanged=1 collisionUnchanged=1 existingCabinUnchanged=1 texturesUnchanged=1 protected={len(protected)}')
else:u.log('RAVENWOOD_BP_PIGMENT_READONLY_PASS no package saved; explicitly set RAVENWOOD_BP_PIGMENT_APPLY=1')
