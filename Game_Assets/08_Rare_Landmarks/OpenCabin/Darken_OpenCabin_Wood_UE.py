"""AZ material-only candidate: duplicate two exact source woods and bind only open cabin.
Full UE editor (-ExecutePythonScript); no -NullRHI. Existing closed cabin/lookout,
common materials, textures, mesh orientation/collision, all other slots unchanged.
"""
import unreal as u
from pathlib import Path
import hashlib,struct
lib=u.EditorAssetLibrary; ed=u.MaterialEditingLibrary
static=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
base='/Game/Ravenwood/ReferenceArt/RareLandmarks'; mats=base+'/Materials'; tx=base+'/Textures'
open_name='SM_Raven_AbandonedCabin_Open'
content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))
def path(a):return a.get_path_name() if a else None
def package(a):return path(a).partition('.')[0] if a else None
def file_for(pkg):assert pkg.startswith('/Game/');return content/(pkg[6:]+'.uasset')
def sha(pkg):return hashlib.sha256(file_for(pkg).read_bytes()).hexdigest()
expected_sha={base+'/'+open_name:'df439d40f10c8afa5fa90e7b3b90afeb951c9d789dfa8bf6f102c8edc7d33bae',base+'/SM_Raven_AbandonedCabin':'84d6754fb3897ceb152eac11736ccef5a974e3f02769bfe43b20005d3e72f6d1',base+'/SM_Raven_HunterWatchtower':'ab0cd1e932cd80e6900029c08220c0f0542a66ea325298b5d7defed46c51f922',mats+'/M_Landmark_LogWood':'c130e4c26cab9fbb914f51804ad07df44044a670219a27b5496eb566d1beb8d3',mats+'/M_Landmark_WeatheredWood':'1b01db9ac778e9d7a64e9dcbe7fc45f6d043812d247f0c3ad6e9d39ddb d8a59b'.replace(' ','')}
for pkg,h in expected_sha.items():assert sha(pkg)==h,(pkg,sha(pkg),h)
SPECS={
 'lm_bark':('M_Landmark_LogWood','M_OpenCabin_LogWood_Weathered','T_Landmark_LogWood',(.55,.49,.42,1.),(.20,.23,.27,1.)),
 'lm_weatheredwood':('M_Landmark_WeatheredWood','M_OpenCabin_Planks_Weathered','T_Landmark_Planks',(.88,.87,.83,1.),(.30,.36,.45,1.)),
}
mesh=lib.load_asset(base+'/'+open_name); old_mesh=lib.load_asset(base+'/SM_Raven_AbandonedCabin'); lookout=lib.load_asset(base+'/SM_Raven_HunterWatchtower')
assert all(isinstance(a,u.StaticMesh) for a in (mesh,old_mesh,lookout))
assert package(mesh)==base+'/'+open_name

def slots(m):
 return [(str(s.get_editor_property('imported_material_slot_name')).casefold(),package(m.get_material(i))) for i,s in enumerate(m.get_editor_property('static_materials'))]
old_slots=slots(mesh); assert len(old_slots)==6 and len(dict(old_slots))==6
assert dict(old_slots)==dict(slots(old_mesh)),(old_slots,slots(old_mesh))
for sem,(src,dst,_,old,new) in SPECS.items():
 assert dict(old_slots)[sem]==mats+'/'+src and not lib.does_asset_exist(mats+'/'+dst)
other_mesh_slots=(slots(old_mesh),slots(lookout))
protected_pkgs={p for p in expected_sha if p!=package(mesh)}
protected_pkgs.update(p for s,p in old_slots)
protected_pkgs.update(p for s,p in slots(lookout))
for _,_,prefix,_,_ in SPECS.values():protected_pkgs.update(tx+'/'+prefix+suffix for suffix in ('_BaseColor','_NormalDX','_Roughness'))
protected={p:sha(p) for p in protected_pkgs}

def rgba(c):return (float(c.r),float(c.g),float(c.b),float(c.a))
def close(a,b):return all(abs(x-y)<1e-5 for x,y in zip(a,b))
MP=u.MaterialProperty
PROPS=(MP.MP_BASE_COLOR,MP.MP_NORMAL,MP.MP_ROUGHNESS,MP.MP_METALLIC,MP.MP_SPECULAR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET)
def inputs(m,n):return list(ed.get_inputs_for_material_expression(m,n))
def outputs(n):return list(ed.get_input_node_output_names_for_material_expression(n))
def name(n):return n.get_name() if n else None

def graph(m,ignore_tint=None):
 # Deep clone must contain own expression nodes; compare entire graph and values
 # for the known material node types. Only the isolated tint value may differ.
 rows={}
 for n in ed.get_material_expressions(m):
  assert path(n).startswith(path(m)+':'),(path(n),path(m))
  typ=n.get_class().get_name(); params={}
  if isinstance(n,u.MaterialExpressionTextureSample):params={'texture':package(n.get_editor_property('texture')),'sampler':str(n.get_editor_property('sampler_type'))}
  elif isinstance(n,u.MaterialExpressionConstant3Vector):params={'color':'EDITABLE_TINT' if n==ignore_tint else rgba(n.get_editor_property('constant'))}
  elif isinstance(n,u.MaterialExpressionConstant):params={'value':float(n.get_editor_property('r'))}
  elif isinstance(n,u.MaterialExpressionTextureCoordinate):params={k:n.get_editor_property(k) for k in ('coordinate_index','u_tiling','v_tiling')}
  else:assert isinstance(n,(u.MaterialExpressionMultiply,u.MaterialExpressionAdd)),typ
  assert name(n) not in rows
  rows[name(n)]=(typ,params,tuple(name(i) for i in inputs(m,n)),tuple(outputs(n)))
 roots={str(p):name(ed.get_material_property_input_node(m,p)) for p in PROPS}
 return rows,roots

def preflight(m,prefix,expected):
 assert isinstance(m,u.Material) and m.get_editor_property('blend_mode')==u.BlendMode.BLEND_OPAQUE and m.get_editor_property('tangent_space_normal')
 b=ed.get_material_property_input_node(m,MP.MP_BASE_COLOR); assert isinstance(b,u.MaterialExpressionMultiply)
 assert list(ed.get_material_expression_input_names(b))==['A','B']
 diffuse,tint=inputs(m,b)
 assert isinstance(diffuse,u.MaterialExpressionTextureSample) and isinstance(tint,u.MaterialExpressionConstant3Vector)
 assert outputs(b)[0]=='RGB' and close(rgba(tint.get_editor_property('constant')),expected)
 assert package(diffuse.get_editor_property('texture'))==tx+'/'+prefix+'_BaseColor'
 normal=ed.get_material_property_input_node(m,MP.MP_NORMAL);assert isinstance(normal,u.MaterialExpressionTextureSample)
 assert package(normal.get_editor_property('texture'))==tx+'/'+prefix+'_NormalDX'
 rough=ed.get_material_property_input_node(m,MP.MP_ROUGHNESS);assert rough
 nodes=list(ed.get_material_expressions(m)); texnodes=[n for n in nodes if isinstance(n,u.MaterialExpressionTextureSample)]
 assert len(texnodes)==3 and {package(n.get_editor_property('texture')) for n in texnodes}=={tx+'/'+prefix+x for x in ('_BaseColor','_NormalDX','_Roughness')}
 assert [n for n in nodes if tint in inputs(m,n)]==[b]
 assert all(ed.get_material_property_input_node(m,p)!=tint for p in PROPS)
 assert all(ed.get_material_property_input_node(m,p) is None for p in (MP.MP_WORLD_POSITION_OFFSET,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET))
 return tint,graph(m,tint)

# Read actual LOD0 render buffers, already confirmed by orientation audit.
# Include positions/indices, normals/UVs and section partition; no mesh mutation.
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
geom=geometry(mesh); assert mesh.get_num_sections(0)==6
originals={}; ready={}
# Complete both preflights before any duplicates.
for sem,(src,dst,prefix,old,new) in SPECS.items():
 mat=lib.load_asset(mats+'/'+src); tint,sig=preflight(mat,prefix,old)
 originals[sem]=(mat,tint,sig)
 u.log(f'RAVEN_OPEN_CABIN_WOOD_PREFLIGHT slot={sem} source={package(mat)} old={rgba(tint.get_editor_property("constant"))} new={new}')
for sem,(src,dst,prefix,old,new) in SPECS.items():
 mat,tint,sig=originals[sem]
 duplicate=lib.duplicate_loaded_asset(mat,mats+'/'+dst)
 assert isinstance(duplicate,u.Material) and package(duplicate)==mats+'/'+dst
 dc,dsig=preflight(duplicate,prefix,old); assert dsig==sig,'Duplicate graph differs; stop before binding mesh'
 assert dc!=tint
 dc.set_editor_property('constant',u.LinearColor(*new)); assert close(rgba(dc.get_editor_property('constant')),new)
 assert graph(duplicate,dc)==sig and preflight(mat,prefix,old)[1]==sig
 ed.recompile_material(duplicate)
 assert graph(duplicate,dc)==sig
 ready[sem]=duplicate
# only new materials are saved first. Old assets remain byte-identical.
for d in ready.values():assert lib.save_loaded_asset(d,False),package(d)
assert {p:sha(p) for p in protected}==protected
assert slots(mesh)==old_slots and geometry(mesh)==geom
indices={sem:i for i,(sem,_) in enumerate(old_slots)}
try:
 for sem,dup in ready.items():mesh.set_material(indices[sem],dup)
 result=[(sem,package(ready[sem]) if sem in ready else orig) for sem,orig in old_slots]
 assert slots(mesh)==result and geometry(mesh)==geom
 assert (slots(old_mesh),slots(lookout))==other_mesh_slots
 assert {p:sha(p) for p in protected}==protected
 assert lib.save_loaded_asset(mesh,False),package(mesh)
 assert geometry(mesh)==geom and slots(mesh)==result
 assert {p:sha(p) for p in protected}==protected
except Exception:
 # Restore only this new open mesh if an unexpected validation fails.
 for sem,(mat,_,_) in originals.items():mesh.set_material(indices[sem],mat)
 assert lib.save_loaded_asset(mesh,False),package(mesh)
 raise
u.log(f'RAVEN_OPEN_CABIN_WOOD_READY materials=2 slots=2 geometryHash={geom[0]} originalFilesUnchanged={len(protected)} result={result}')
