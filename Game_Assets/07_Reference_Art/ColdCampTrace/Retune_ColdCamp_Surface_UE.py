"""One-shot BD stone/charcoal retune, after actual seed314159 A/B.
New isolated stone clone plus existing BD charcoal tint only. Full UE editor.
No global light, torch, textures, topology, collision, original materials changed.
"""
import unreal as u
from pathlib import Path
import hashlib,struct,json,shutil
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
P=Path(__file__).parent;base='/Game/Ravenwood/ReferenceArt/ColdCampTrace'
meshpath=base+'/SM_Raven_ColdCampTrace';stonepath='/Game/Ravenwood/ForestFloor/Materials/M_Floor_Shale';newstone=base+'/M_ColdCamp_WeatheredStone';charpath=base+'/M_Raven_ColdCamp_Charcoal';tinpath=base+'/M_Raven_ColdCamp_OxidizedTin'
STONE_OLD=(.44,.48,.43,1.);STONE_NEW=(.095,.090,.079,1.);CHAR_OLD=(.23,.20,.17,1.);CHAR_NEW=(.085,.075,.066,1.)
content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))
def path(a):return a.get_path_name() if a else None
def pkg(a):return path(a).partition('.')[0] if a else None
def file(p):assert p.startswith('/Game/');return content/(p[6:]+'.uasset')
def sha(p):return hashlib.sha256(file(p).read_bytes()).hexdigest()
PIN={meshpath:'227290687c86ce2e1d0e51eae4d8f3ff30f9b7ea25550ba6e1f493027803a58a',stonepath:'9f041a1005a6e1dbfdba44f3f4484d6a43fba80bc2bd0035b8a4cf6c7455a6ce',charpath:'c6826d667b4d6f658a7a09bc81b1189d546578a5d07ecb8fc697bbd9e3d49115',tinpath:'ad9f145e5381117c559170cad9899e04961d21b115eaf1470a2c9f976538f49a'}
assert all(sha(p)==h for p,h in PIN.items()),[(p,sha(p),h) for p,h in PIN.items()]
assert not L.does_asset_exist(newstone)
mesh=L.load_asset(meshpath);stone=L.load_asset(stonepath);char=L.load_asset(charpath);tin=L.load_asset(tinpath)
assert isinstance(mesh,u.StaticMesh) and all(isinstance(a,u.Material) for a in (stone,char,tin))
assert pkg(mesh)==meshpath and pkg(stone)==stonepath and pkg(char)==charpath and pkg(tin)==tinpath
refs={str(p) for p in L.find_package_referencers_for_asset(charpath,False)}
assert refs and refs<={meshpath},refs

def slots(m):return [(str(s.get_editor_property('imported_material_slot_name')).casefold(),pkg(m.get_material(i))) for i,s in enumerate(m.get_editor_property('static_materials'))]
s0=slots(mesh);assert len(s0)==3 and dict(s0)=={'lm_coldstone':stonepath,'lm_charredwood':charpath,'lm_oxidizedtin':tinpath},s0
idx=[i for i,(sem,p) in enumerate(s0) if sem=='lm_coldstone'];assert len(idx)==1;idx=idx[0]
MP=u.MaterialProperty
PROPS=(MP.MP_BASE_COLOR,MP.MP_NORMAL,MP.MP_ROUGHNESS,MP.MP_METALLIC,MP.MP_SPECULAR,MP.MP_EMISSIVE_COLOR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET)
def rgba(c):return (c.r,c.g,c.b,c.a)
def close(a,b):return all(abs(x-y)<1e-5 for x,y in zip(a,b))
def inputs(m,n):return list(E.get_inputs_for_material_expression(m,n))
def outputs(n):return list(E.get_input_node_output_names_for_material_expression(n))
def name(n):return n.get_name() if n else None

def graph(m,editable):
 rows={}
 for n in E.get_material_expressions(m):
  assert path(n).startswith(path(m)+':'),(path(n),path(m))
  t=n.get_class().get_name(); params={}
  if isinstance(n,u.MaterialExpressionConstant3Vector):params={'color':'EDITABLE' if n==editable else rgba(n.get_editor_property('constant'))}
  elif isinstance(n,u.MaterialExpressionConstant):params={'r':float(n.get_editor_property('r'))}
  elif isinstance(n,u.MaterialExpressionTextureSample):params={'texture':pkg(n.get_editor_property('texture')),'sampler':str(n.get_editor_property('sampler_type'))}
  elif isinstance(n,u.MaterialExpressionDesaturation):params={'luminance':rgba(n.get_editor_property('luminance_factors'))}
  else:assert t in ('MaterialExpressionMultiply','MaterialExpressionClamp'),t
  assert name(n) not in rows;rows[name(n)]=(t,params,tuple(name(i) for i in inputs(m,n)),tuple(outputs(n)))
 return rows,{str(p):(name(E.get_material_property_input_node(m,p)),E.get_material_property_input_node_output_name(m,p)) for p in PROPS}

def material_guard(m):
 assert m.get_editor_property('blend_mode')==u.BlendMode.BLEND_OPAQUE and m.get_editor_property('tangent_space_normal')
 assert all(E.get_material_property_input_node(m,p) is None for p in (MP.MP_EMISSIVE_COLOR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET))

def stone_preflight(m,expected):
 material_guard(m);b=E.get_material_property_input_node(m,MP.MP_BASE_COLOR);assert isinstance(b,u.MaterialExpressionMultiply)
 tint,diff=inputs(m,b);assert isinstance(tint,u.MaterialExpressionConstant3Vector) and isinstance(diff,u.MaterialExpressionTextureSample)
 assert close(rgba(tint.get_editor_property('constant')),expected) and outputs(b)[1]=='RGB'
 assert pkg(diff.get_editor_property('texture'))=='/Game/StarterContent/Textures/T_Rock_Slate_D'
 n=E.get_material_property_input_node(m,MP.MP_NORMAL);assert isinstance(n,u.MaterialExpressionTextureSample) and pkg(n.get_editor_property('texture'))=='/Game/StarterContent/Textures/T_Rock_Slate_N'
 r=E.get_material_property_input_node(m,MP.MP_ROUGHNESS);assert isinstance(r,u.MaterialExpressionConstant) and abs(r.get_editor_property('r')-.91)<.00001
 assert [x for x in E.get_material_expressions(m) if tint in inputs(m,x)]==[b]
 return tint,graph(m,tint)

def char_preflight(m,expected):
 material_guard(m);b=E.get_material_property_input_node(m,MP.MP_BASE_COLOR);assert isinstance(b,u.MaterialExpressionMultiply)
 d,tint=inputs(m,b);assert isinstance(d,u.MaterialExpressionDesaturation) and isinstance(tint,u.MaterialExpressionConstant3Vector) and close(rgba(tint.get_editor_property('constant')),expected)
 ds=inputs(m,d);assert len(ds)>=2 and isinstance(ds[0],u.MaterialExpressionTextureSample) and isinstance(ds[1],u.MaterialExpressionConstant)
 prefix='/Game/Ravenwood/PhotoscanTextures/T_Scan_pine_bark';assert pkg(ds[0].get_editor_property('texture'))==prefix+'_diffuse' and abs(ds[1].get_editor_property('r')-1.)<.00001
 n=E.get_material_property_input_node(m,MP.MP_NORMAL);assert isinstance(n,u.MaterialExpressionTextureSample) and pkg(n.get_editor_property('texture'))==prefix+'_nor_dx'
 r=E.get_material_property_input_node(m,MP.MP_ROUGHNESS);assert isinstance(r,u.MaterialExpressionClamp)
 assert any(isinstance(x,u.MaterialExpressionTextureSample) and pkg(x.get_editor_property('texture'))==prefix+'_rough' for x in inputs(m,r))
 assert [x for x in E.get_material_expressions(m) if tint in inputs(m,x)]==[b]
 return tint,graph(m,tint)

def geometry(m):
 h=hashlib.sha256();count=0
 for i in range(m.get_num_sections(0)):
  v,ind,norm,uv,tan=u.ProceduralMeshLibrary.get_section_from_static_mesh(m,0,i)
  assert v and ind and len(ind)%3==0 and len(v)==len(norm)==len(uv)
  h.update(struct.pack('<III',i,len(v),len(ind)))
  for p,n,t in zip(v,norm,uv):h.update(struct.pack('<8f',p.x,p.y,p.z,n.x,n.y,n.z,t.x,t.y))
  for j in ind:h.update(struct.pack('<I',j))
  count+=len(ind)//3
 assert count==934 and m.get_num_sections(0)==3 and S.has_vertex_colors(m)
 b=m.get_bounds();body=m.get_editor_property('body_setup')
 assert S.get_simple_collision_count(m)==0 and body.get_editor_property('collision_trace_flag')!=u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
 return (h.hexdigest(),m.get_num_lods(),tuple(m.get_num_triangles(i) for i in range(m.get_num_lods())),(b.origin.x,b.origin.y,b.origin.z,b.box_extent.x,b.box_extent.y,b.box_extent.z),str(body.get_editor_property('collision_trace_flag')),m.get_editor_property('lod_for_collision'),tuple(S.get_lod_material_slot(m,0,i) for i in range(m.get_num_sections(0))))
geom=geometry(mesh);st,sg=stone_preflight(stone,STONE_OLD);ct,cg=char_preflight(char,CHAR_OLD)
# Preserve every old shared asset byte hash. Back up two edited BD packages and
# pinned originals before any mutation; do not overwrite an existing backup.
protected_paths={stonepath,tinpath}|{pkg(t) for m in (stone,char) for t in E.get_material_used_textures(m)}
protected={p:sha(p) for p in protected_paths}
backup=P/'SurfaceRetune_Backup';assert not backup.exists(),backup;backup.mkdir()
for p,h in PIN.items():
 src=file(p);out=backup/src.name;shutil.copy2(src,out);assert hashlib.sha256(out.read_bytes()).hexdigest()==h
 for ext in ('.uexp','.ubulk'):
  side=src.with_suffix(ext)
  if side.is_file():shutil.copy2(side,backup/side.name)
(backup/'manifest.json').write_text(json.dumps({'pinned':PIN,'protected':protected,'geometry':geom,'slots':s0},indent=2))
u.log(f'RAVENWOOD_COLD_CAMP_SURFACE_PREFLIGHT stone={STONE_OLD}->{STONE_NEW} char={CHAR_OLD}->{CHAR_NEW} geometryHash={geom[0]} backup=1')
# Duplicate only the old shared stone graph. Proof all original links and values intact.
dup=L.duplicate_loaded_asset(stone,newstone);assert isinstance(dup,u.Material) and pkg(dup)==newstone
nt,ng=stone_preflight(dup,STONE_OLD);assert ng==sg and nt!=st
nt.set_editor_property('constant',u.LinearColor(*STONE_NEW));assert close(rgba(nt.get_editor_property('constant')),STONE_NEW) and graph(dup,nt)==sg
E.recompile_material(dup);assert graph(dup,nt)==sg and stone_preflight(stone,STONE_OLD)[1]==sg
assert L.save_loaded_asset(dup,False) and {p:sha(p) for p in protected}==protected
# Only remaining mutation is existing isolated BD charcoal tint and exact stone slot.
try:
 ct.set_editor_property('constant',u.LinearColor(*CHAR_NEW));assert close(rgba(ct.get_editor_property('constant')),CHAR_NEW) and graph(char,ct)==cg
 E.recompile_material(char);assert graph(char,ct)==cg
 mesh.set_material(idx,dup);s1=[(s,newstone if s=='lm_coldstone' else p) for s,p in s0]
 assert slots(mesh)==s1 and geometry(mesh)==geom
 assert {p:sha(p) for p in protected}==protected and stone_preflight(stone,STONE_OLD)[1]==sg
 assert L.save_loaded_asset(char,False) and L.save_loaded_asset(mesh,False)
 assert graph(char,ct)==cg and close(rgba(ct.get_editor_property('constant')),CHAR_NEW) and slots(mesh)==s1 and geometry(mesh)==geom
 assert {p:sha(p) for p in protected}==protected
except Exception:
 # Restore only isolated BD inputs. Exact original bytes remain in backup.
 ct.set_editor_property('constant',u.LinearColor(*CHAR_OLD));E.recompile_material(char);mesh.set_material(idx,stone)
 assert L.save_loaded_asset(char,False) and L.save_loaded_asset(mesh,False)
 raise
u.log(f'RAVENWOOD_COLD_CAMP_SURFACE_READY stoneClone={newstone} charTint={CHAR_NEW} oldSharedUnchanged={len(protected)} geometryHash={geom[0]} triangles=934 collision=0 slots={s1}')
