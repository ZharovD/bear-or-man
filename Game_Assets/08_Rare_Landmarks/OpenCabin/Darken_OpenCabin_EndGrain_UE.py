"""Optional third open-cabin-only slot, after or before both wood tints.
No map/actor/mesh geometry modification; duplicated exact SplitWood graph only.
"""
import unreal as u
from pathlib import Path
import hashlib,struct
lib=u.EditorAssetLibrary; ed=u.MaterialEditingLibrary
static=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
base='/Game/Ravenwood/ReferenceArt/RareLandmarks'; mats=base+'/Materials'
source='/Game/Ravenwood/ForestFloor/Materials/M_Floor_SplitWood'; target=mats+'/M_OpenCabin_EndGrain_Weathered'
OLD=(.56,.37,.22,1.); NEW=(.20,.24,.28,1.)
content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))
def path(a):return a.get_path_name() if a else None
def package(a):return path(a).partition('.')[0] if a else None
def sha(p):assert p.startswith('/Game/');return hashlib.sha256((content/(p[6:]+'.uasset')).read_bytes()).hexdigest()
assert sha(source)=='3d68f159ffe4daae7571b9231f5f8f452d54f253023d5e21757d311d2861b6d8'
assert sha(base+'/SM_Raven_AbandonedCabin')=='84d6754fb3897ceb152eac11736ccef5a974e3f02769bfe43b20005d3e72f6d1'
assert sha(base+'/SM_Raven_HunterWatchtower')=='ab0cd1e932cd80e6900029c08220c0f0542a66ea325298b5d7defed46c51f922'
assert not lib.does_asset_exist(target)
mesh=lib.load_asset(base+'/SM_Raven_AbandonedCabin_Open'); closed=lib.load_asset(base+'/SM_Raven_AbandonedCabin'); lookout=lib.load_asset(base+'/SM_Raven_HunterWatchtower')
assert all(isinstance(a,u.StaticMesh) for a in (mesh,closed,lookout)) and package(mesh)==base+'/SM_Raven_AbandonedCabin_Open'
def slots(m):return [(str(s.get_editor_property('imported_material_slot_name')).casefold(),package(m.get_material(i))) for i,s in enumerate(m.get_editor_property('static_materials'))]
s0=slots(mesh); c0=slots(closed); l0=slots(lookout)
assert len(s0)==6 and len(dict(s0))==6 and set(dict(s0))==set(dict(c0))
assert dict(s0)['lm_endgrain']==source and dict(c0)['lm_endgrain']==source
allowed={'lm_bark':mats+'/M_OpenCabin_LogWood_Weathered','lm_weatheredwood':mats+'/M_OpenCabin_Planks_Weathered'}
assert all(p==dict(c0)[sem] or p==allowed.get(sem) for sem,p in s0),s0
# Allow exact prior 2-material stage or original state, not partial/unrelated changes.
assert sum(dict(s0)[s]==p for s,p in allowed.items()) in (0,2)
if all(dict(s0)[s]!=p for s,p in allowed.items()):assert sha(package(mesh))=='df439d40f10c8afa5fa90e7b3b90afeb951c9d789dfa8bf6f102c8edc7d33bae'
protected_pkgs={p for s,p in s0+c0+l0};protected_pkgs.update([package(closed),package(lookout),'/Game/StarterContent/Textures/T_Wood_Pine_D','/Game/StarterContent/Textures/T_Wood_Pine_N'])
protected={p:sha(p) for p in protected_pkgs}
MP=u.MaterialProperty
PROPS=(MP.MP_BASE_COLOR,MP.MP_NORMAL,MP.MP_ROUGHNESS,MP.MP_METALLIC,MP.MP_SPECULAR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET)
def rgba(c):return (c.r,c.g,c.b,c.a)
def close(a,b):return all(abs(x-y)<1e-5 for x,y in zip(a,b))
def inputs(m,n):return list(ed.get_inputs_for_material_expression(m,n))
def outs(n):return list(ed.get_input_node_output_names_for_material_expression(n))
def name(n):return n.get_name() if n else None

def graph(mat,editable):
 nodes={}
 for n in ed.get_material_expressions(mat):
  assert path(n).startswith(path(mat)+':')
  t=n.get_class().get_name(); params={}
  if isinstance(n,u.MaterialExpressionConstant3Vector):params={'color':'EDITABLE' if n==editable else rgba(n.get_editor_property('constant'))}
  elif isinstance(n,u.MaterialExpressionConstant):params={'r':float(n.get_editor_property('r'))}
  elif isinstance(n,u.MaterialExpressionTextureSample):params={'texture':package(n.get_editor_property('texture')),'sampler':str(n.get_editor_property('sampler_type'))}
  elif isinstance(n,u.MaterialExpressionCustom):params={'code':str(n.get_editor_property('code')),'description':str(n.get_editor_property('description')),'type':str(n.get_editor_property('output_type')),'pin_names':[str(x.get_editor_property('input_name')) for x in n.get_editor_property('inputs')]}
  else:assert t in ('MaterialExpressionMultiply','MaterialExpressionLinearInterpolate','MaterialExpressionWorldPosition','MaterialExpressionClamp'),t
  assert name(n) not in nodes;nodes[name(n)]=(t,params,tuple(name(i) for i in inputs(mat,n)),tuple(outs(n)))
 return nodes,{str(p):(name(ed.get_material_property_input_node(mat,p)),ed.get_material_property_input_node_output_name(mat,p)) for p in PROPS}

def preflight(mat,expected):
 assert isinstance(mat,u.Material) and mat.get_editor_property('blend_mode')==u.BlendMode.BLEND_OPAQUE and mat.get_editor_property('tangent_space_normal')
 outer=ed.get_material_property_input_node(mat,MP.MP_BASE_COLOR)
 assert isinstance(outer,u.MaterialExpressionMultiply) and outer.get_editor_property('desc')=='RW_SurfaceResponse_01'
 original,macro=inputs(mat,outer)
 assert isinstance(original,u.MaterialExpressionMultiply) and isinstance(macro,u.MaterialExpressionLinearInterpolate)
 tint,color=inputs(mat,original)
 assert isinstance(tint,u.MaterialExpressionConstant3Vector) and isinstance(color,u.MaterialExpressionTextureSample)
 assert close(rgba(tint.get_editor_property('constant')),expected) and outs(original)[1]=='RGB'
 assert package(color.get_editor_property('texture'))=='/Game/StarterContent/Textures/T_Wood_Pine_D'
 normal=ed.get_material_property_input_node(mat,MP.MP_NORMAL);assert isinstance(normal,u.MaterialExpressionTextureSample) and package(normal.get_editor_property('texture'))=='/Game/StarterContent/Textures/T_Wood_Pine_N'
 rough=ed.get_material_property_input_node(mat,MP.MP_ROUGHNESS);assert isinstance(rough,u.MaterialExpressionClamp)
 assert all(ed.get_material_property_input_node(mat,p) is None for p in (MP.MP_WORLD_POSITION_OFFSET,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET))
 assert [n for n in ed.get_material_expressions(mat) if tint in inputs(mat,n)]==[original]
 return tint,graph(mat,tint)

def geometry(m):
 h=hashlib.sha256();count=0
 for i in range(m.get_num_sections(0)):
  v,ind,norm,uv,tan=u.ProceduralMeshLibrary.get_section_from_static_mesh(m,0,i)
  assert v and ind and len(ind)%3==0 and len(v)==len(norm)==len(uv)
  h.update(struct.pack('<III',i,len(v),len(ind)))
  for p,n,t in zip(v,norm,uv):h.update(struct.pack('<8f',p.x,p.y,p.z,n.x,n.y,n.z,t.x,t.y))
  for j in ind:h.update(struct.pack('<I',j))
  count+=len(ind)//3
 assert count==6552,count
 b=m.get_bounds();body=m.get_editor_property('body_setup')
 assert static.get_simple_collision_count(m)==0 and body.get_editor_property('collision_trace_flag')!=u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
 return (h.hexdigest(),m.get_num_lods(),tuple(m.get_num_triangles(i) for i in range(m.get_num_lods())),(b.origin.x,b.origin.y,b.origin.z,b.box_extent.x,b.box_extent.y,b.box_extent.z),str(body.get_editor_property('collision_trace_flag')),m.get_editor_property('lod_for_collision'),tuple(static.get_lod_material_slot(m,0,i) for i in range(m.get_num_sections(0))))
geom=geometry(mesh);assert mesh.get_num_sections(0)==6
original=lib.load_asset(source);orig_tint,sig=preflight(original,OLD)
# Only duplicate target modified. The shared SplitWood supplies snapped snags,
# forest props, closed cabin and lookout; none may be altered by this script.
dup=lib.duplicate_loaded_asset(original,target);assert isinstance(dup,u.Material) and package(dup)==target
new_tint,dsig=preflight(dup,OLD);assert dsig==sig and new_tint!=orig_tint
new_tint.set_editor_property('constant',u.LinearColor(*NEW));assert close(rgba(new_tint.get_editor_property('constant')),NEW)
assert graph(dup,new_tint)==sig and preflight(original,OLD)[1]==sig
ed.recompile_material(dup);assert graph(dup,new_tint)==sig
assert lib.save_loaded_asset(dup,False)
assert {p:sha(p) for p in protected}==protected and slots(mesh)==s0 and geometry(mesh)==geom
idx=[i for i,(sem,p) in enumerate(s0) if sem=='lm_endgrain'];assert len(idx)==1;idx=idx[0]
try:
 mesh.set_material(idx,dup);s1=[(s,target if s=='lm_endgrain' else p) for s,p in s0]
 assert slots(mesh)==s1 and geometry(mesh)==geom and (slots(closed),slots(lookout))==(c0,l0)
 assert {p:sha(p) for p in protected}==protected
 assert lib.save_loaded_asset(mesh,False)
 assert geometry(mesh)==geom and slots(mesh)==s1 and {p:sha(p) for p in protected}==protected
except Exception:
 mesh.set_material(idx,original);assert lib.save_loaded_asset(mesh,False);raise
u.log(f'RAVEN_OPEN_CABIN_ENDGRAIN_READY slot={idx} old={OLD} new={NEW} geometryHash={geom[0]} protectedFiles={len(protected)} result={s1}')
