"""BJ: fresh grass pigment only, default read-only. RAVENWOOD_BJ_APPLY=1 to save.
No edits to dry grass, ferns, geometry, material WPO, normal, lighting or runtime.
"""
import unreal as u
from pathlib import Path
import hashlib, json, os, shutil, re
E=u.MaterialEditingLibrary; L=u.EditorAssetLibrary; MP=u.MaterialProperty
P=Path(__file__).resolve().parent
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
assert P==project/'Saved'/'BJ_VegetationSurface_Audit',P
content=project/'Content'; root='/Game/Ravenwood/ForestFloor/Materials/'
target=root+'M_Raven_GrassFresh'; mpc='/Game/Ravenwood/Materials/MPC_RavenWind'
PIN={target:'312e2527f1df9bbc9909699f0bfd08c23226d1c6fd8238fbf52ea715498cea0e',root+'M_Raven_GrassDry':'ff6e642b2cfed97b95987a9ceb15c10a25b94513dc1c993b48a1ed769c75cb3d','/Game/Ravenwood/ScanProps/Materials/M_Scan_Fern':'5c68eb3799e641d1760c2bf79ece5243da90a936ddfa9bf8023b38c443d7fe96','/Game/Ravenwood/ReferenceArt/SenescentFern/M_Raven_SenescentFern':'72be6bec6bbafd7d9ce73a64896ec8b50420f13b0e8a0a3cb7a26d6f31178df5','/Game/Ravenwood/ReferenceArt/Ground/M_Raven_WetForestSoil':'ec7a4b2fabd89204ba308737d800588bbd8bbc2a5f9e5b8d38b23f1b851532f9',mpc:'b02a7a57d180f3db0dcbfd510925956deadd833b365baf89a7fe52c3b07e3e1b'}
def file(p): assert p.startswith('/Game/'); return content/(p[6:]+'.uasset')
def sha(f): return hashlib.sha256(f.read_bytes()).hexdigest()
assert all(sha(file(p))==h for p,h in PIN.items()),[(p,sha(file(p)),h) for p,h in PIN.items()]
# Hash runtime and all existing fern packages, no saves to them.
protect=[project/'Source/Bear_or_man'/name for name in ('ForestGenerator.cpp','ForestGenerator.h','Flashlight.cpp','BearOrManCharacter.cpp','BearOrManCharacter.h')]
protect += [f for f in (content/'Ravenwood').rglob('*.uasset') if 'fern' in f.stem.casefold()]
protected={str(f):sha(f) for f in protect}
m=L.load_asset(target); assert isinstance(m,u.Material) and m.get_path_name()==target+'.'+target.rsplit('/',1)[1]
assert m.get_editor_property('blend_mode')==u.BlendMode.BLEND_OPAQUE and m.get_editor_property('tangent_space_normal') and m.get_editor_property('two_sided')
assert m.get_editor_property('shading_model')==u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE
props=(MP.MP_BASE_COLOR,MP.MP_NORMAL,MP.MP_ROUGHNESS,MP.MP_SPECULAR,MP.MP_SUBSURFACE_COLOR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_METALLIC,MP.MP_EMISSIVE_COLOR,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET)
roots={p:E.get_material_property_input_node(m,p) for p in props}
base,normal,rough,spec,sub,wpo=[roots[p] for p in props[:6]]
nodes=list(E.get_material_expressions(m)); assert nodes
inputs=lambda n:list(E.get_inputs_for_material_expression(m,n))
outs=lambda n:list(E.get_input_node_output_names_for_material_expression(n))
name=lambda n:n.get_path_name() if n else None
for n,tag in [(base,'RAVENWOOD_GRASS_LEAF_DETAIL_V1'),(normal,'RAVENWOOD_GRASS_FOLDED_NORMAL_V1'),(wpo,'RAVENWOOD_WIND_BODY_V2')]:
 assert isinstance(n,u.MaterialExpressionCustom) and n.get_editor_property('description')==tag
 assert n.get_editor_property('output_type')==u.CustomMaterialOutputType.CMOT_FLOAT3
 assert sum(isinstance(x,u.MaterialExpressionCustom) and x.get_editor_property('description')==tag for x in nodes)==1
assert all(roots[p] is None for p in props[6:]),roots
assert len(inputs(base))==2 and isinstance(inputs(base)[0],u.MaterialExpressionMultiply) and isinstance(inputs(base)[1],u.MaterialExpressionTextureCoordinate)
assert [str(x.get_editor_property('input_name')) for x in base.get_editor_property('inputs')]==['BaseColor','BladeUV']
col=inputs(base)[0]
assert isinstance(sub,u.MaterialExpressionMultiply) and len(inputs(sub))==2 and col in inputs(sub)
trans=[x for x in inputs(sub) if isinstance(x,u.MaterialExpressionConstant)]; assert len(trans)==1
for n,v in [(rough,.87),(spec,.26),(trans[0],.28)]: assert isinstance(n,u.MaterialExpressionConstant) and abs(n.get_editor_property('r')-v)<1e-5
assert len(inputs(col))==2 and isinstance(inputs(col)[0],u.MaterialExpressionVertexColor) and isinstance(inputs(col)[1],u.MaterialExpressionConstant3Vector)
assert outs(col)[0]=='RGB',outs(col)
tint=inputs(col)[1]; OLD=(.105,.152,.036,1.); NEW=(.078,.098,.039,1.)
rgba=lambda c:(c.r,c.g,c.b,c.a)
close=lambda a,b:len(a)==len(b) and all(abs(x-y)<1e-5 for x,y in zip(a,b))
assert close(rgba(tint.get_editor_property('constant')),OLD),rgba(tint.get_editor_property('constant'))
assert [n for n in nodes if tint in inputs(n)]==[col]
assert set(n for n in nodes if col in inputs(n))=={base,sub}
assert not any(n in roots.values() for n in (tint,col))
# Preserve critical exact procedural code, verify body-contact and weather connections.
canonical=lambda c:re.sub(r'\s+','',re.sub(r'//[^\n]*','',c))
expected='''float H = saturate(BladeUV.y); float U = saturate(BladeUV.x); float Midrib = 1.0 - smoothstep(0.012, 0.065, abs(U - 0.5)); float Parallel = 1.0 - smoothstep(0.03, 0.13, abs(frac(U * 4.0) - 0.5)); float Edge = smoothstep(0.30, 0.50, abs(U - 0.5)); float Tip = smoothstep(0.66, 1.0, H); float Tone = 0.94 + 0.14 * Midrib + 0.055 * Parallel - 0.10 * Edge; float3 Leaf = BaseColor * Tone; float RootShade = lerp(0.72, 0.87, smoothstep(0.04, 0.62, H)); float3 SoftLeaf = Leaf * RootShade * float3(0.96, 0.88, 1.05); return lerp(SoftLeaf, SoftLeaf * float3(1.14, 0.93, 0.71), Tip * 0.34);'''
assert canonical(base.get_editor_property('code'))==canonical(expected)
assert canonical(normal.get_editor_property('code'))==canonical('float U = saturate(BladeUV.x); float H = saturate(BladeUV.y); float Fold = (2.0 * U - 1.0) * (0.18 + 0.14 * H); return normalize(float3(Fold, 0.0, 1.0)) * FaceSign;')
assert 'RAVENWOOD_WEATHER_WIND_V1' in wpo.get_editor_property('code')
winputs=inputs(wpo)
players=[n for n in winputs if isinstance(n,u.MaterialExpressionVectorParameter) and str(n.get_editor_property('parameter_name'))=='RavenPlayerPosition']; assert len(players)==1
winds=[n for n in winputs if isinstance(n,u.MaterialExpressionCollectionParameter) and str(n.get_editor_property('parameter_name'))=='RavenWind' and name(n.get_editor_property('collection')).partition('.')[0]==mpc]; assert len(winds)==1
assert not any(isinstance(n,u.MaterialExpressionTextureSample) for n in nodes)
# Preserve all node identities, classes, input/output connections and node data relevant to this graph.
def snap():
 rows={}
 for n in E.get_material_expressions(m):
  t=n.get_class().get_name(); param=None
  if isinstance(n,u.MaterialExpressionConstant3Vector): param='EDITABLE' if n==tint else rgba(n.get_editor_property('constant'))
  elif isinstance(n,u.MaterialExpressionConstant): param=n.get_editor_property('r')
  elif isinstance(n,u.MaterialExpressionCustom): param=(n.get_editor_property('code'),n.get_editor_property('description'),str(n.get_editor_property('output_type')),tuple(str(x.get_editor_property('input_name')) for x in n.get_editor_property('inputs')))
  elif isinstance(n,u.MaterialExpressionTextureCoordinate): param=(n.get_editor_property('coordinate_index'),n.get_editor_property('u_tiling'),n.get_editor_property('v_tiling'))
  elif isinstance(n,u.MaterialExpressionCollectionParameter): param=(str(n.get_editor_property('parameter_name')),name(n.get_editor_property('collection')))
  elif isinstance(n,u.MaterialExpressionVectorParameter): param=(str(n.get_editor_property('parameter_name')),rgba(n.get_editor_property('default_value')))
  elif isinstance(n,u.MaterialExpressionWorldPosition): param=str(n.get_editor_property('world_position_shader_offset'))
  elif isinstance(n,u.MaterialExpressionTime): param=(n.get_editor_property('ignore_pause'),n.get_editor_property('override_period'),n.get_editor_property('period'))
  else: assert t in ('MaterialExpressionMultiply','MaterialExpressionVertexColor','MaterialExpressionTwoSidedSign'),t
  rows[name(n)]=(t,param,tuple(name(i) for i in inputs(n)),tuple(outs(n)))
 return rows,{str(p):(name(E.get_material_property_input_node(m,p)),E.get_material_property_input_node_output_name(m,p)) for p in props}
before=snap()
u.log(f'RAVENWOOD_BJ_GRASS_PREFLIGHT material={target} nodes={len(nodes)} oldHash={PIN[target]} oldTint={OLD} sharedDiffuseSubsurface=1 wpo=1 normal=1 detail=1')
if os.environ.get('RAVENWOOD_BJ_APPLY')=='1':
 backup=P/'OriginalPackage'; assert not backup.exists(),'One-shot backup already exists; inspect before retry'
 backup.mkdir(); dst=backup/file(target).name; shutil.copy2(file(target),dst); assert sha(dst)==PIN[target]
 tint.set_editor_property('constant',u.LinearColor(*NEW))
 assert close(rgba(tint.get_editor_property('constant')),NEW) and snap()==before
 E.recompile_material(m)
 assert snap()==before and close(rgba(tint.get_editor_property('constant')),NEW)
 assert L.save_loaded_asset(m,False)
 newsha=sha(file(target)); assert newsha!=PIN[target]
 assert all(sha(file(p))==h for p,h in PIN.items() if p!=target)
 assert all(sha(Path(f))==h for f,h in protected.items())
 receipt={'material':target,'oldSHA256':PIN[target],'newSHA256':newsha,'backup':str(dst),'oldTint':OLD,'newTint':NEW,'protected':protected,'protectedAssets':{p:h for p,h in PIN.items() if p!=target},'graphUnchanged':True}
 (P/'AppliedReceipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
 u.log(f'RAVENWOOD_BJ_GRASS_READY oldHash={PIN[target]} newHash={newsha} graphUnchanged=1 WPOUnchanged=1 normalUnchanged=1 detailUnchanged=1 protectedUnchanged=1')
else: u.log('RAVENWOOD_BJ_GRASS_READONLY_PASS no asset saved; explicitly set RAVENWOOD_BJ_APPLY=1 to apply')
