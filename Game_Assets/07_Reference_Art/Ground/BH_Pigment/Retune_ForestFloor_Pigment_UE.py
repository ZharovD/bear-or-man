"""BH: one-shot existing ground shader pigment retune. Run only with root approval.
Default read-only preflight; RAVENWOOD_BH_APPLY=1 allows exact guarded save.
No added expression, texture, pass, runtime code or light change.
"""
import unreal as u
from pathlib import Path
import hashlib, json, os, re, shutil
E=u.MaterialEditingLibrary; L=u.EditorAssetLibrary; MP=u.MaterialProperty
P=Path(__file__).resolve().parent
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
assert P==project/'Saved'/'BH_ForestFloor_Audit',P
content=project/'Content'; target='/Game/Ravenwood/ReferenceArt/Ground/M_Raven_WetForestSoil'
ref='/Game/Ravenwood/ReferenceArt/Ground/T_Ref_brown_mud_leaves_01_'; scan='/Game/Ravenwood/PhotoscanTextures/T_Scan_forest_leaves_02_'
PIN={target:'c080f5a06409d07e071e6bcdeb41945ae7b21b65916f858764874f4725486965',ref+'diffuse':'923ad6d4e9627f403c55e6969a9ef6274afda4146ff9a639bc1de2cea539cc31',ref+'nor_dx':'e962b4f40d8a055bd1e06b5e57e31a95cacb55f7eDE48431959001486be2b7e2'.lower(),ref+'rough':'2d948470156d5403ca4e1f886ddbcb5763a8bdb9bd38153dac8f8039ce9eeea8',scan+'diffuse':'19c77f733100502154552171453900670fb194e46eb0ed21d9ff072ab1c6dff9',scan+'nor_dx':'918255d23908d90d428fb0dedc7f6101aeaa1bc345d90f68712d3fa2b3153f1e',scan+'rough':'4f857126c3bf3f904cef60d799d914ca09caa33d28631291b90f88e600c17852'}
def file(p): assert p.startswith('/Game/'); return content/(p[6:]+'.uasset')
def sha(f): return hashlib.sha256(f.read_bytes()).hexdigest()
assert all(sha(file(p))==h for p,h in PIN.items()),[(p,sha(file(p)),h) for p,h in PIN.items()]
# Hash runtime and all sibling water materials in this process; never save those.
protect=[project/'Source/Bear_or_man'/name for name in ('ForestGenerator.cpp','ForestGenerator.h','Flashlight.cpp','BearOrManCharacter.cpp')]
protect += [f for f in (content/'Ravenwood').rglob('*.uasset') if 'water' in f.stem.casefold() or 'shore' in f.stem.casefold()]
protected={str(f):sha(f) for f in protect}
m=L.load_asset(target); assert isinstance(m,u.Material) and m.get_path_name()==target+'.'+target.rsplit('/',1)[1]
assert m.get_editor_property('blend_mode')==u.BlendMode.BLEND_OPAQUE and m.get_editor_property('tangent_space_normal')
props=(MP.MP_BASE_COLOR,MP.MP_NORMAL,MP.MP_ROUGHNESS,MP.MP_SPECULAR,MP.MP_METALLIC,MP.MP_EMISSIVE_COLOR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_OPACITY_MASK,MP.MP_PIXEL_DEPTH_OFFSET)
roots={p:E.get_material_property_input_node(m,p) for p in props}
base=roots[MP.MP_BASE_COLOR]; normal=roots[MP.MP_NORMAL]; rough=roots[MP.MP_ROUGHNESS]; spec=roots[MP.MP_SPECULAR]
assert isinstance(base,u.MaterialExpressionCustom) and base.get_editor_property('description')=='RAVENWOOD_MOSS_SOIL_TONE_V1'
assert base.get_editor_property('output_type')==u.CustomMaterialOutputType.CMOT_FLOAT3
assert [str(x.get_editor_property('input_name')) for x in base.get_editor_property('inputs')]==['ScannedColor']
assert isinstance(normal,u.MaterialExpressionLinearInterpolate) and isinstance(rough,u.MaterialExpressionClamp)
assert isinstance(spec,u.MaterialExpressionConstant) and abs(spec.get_editor_property('r')-.23)<1e-5
assert all(roots[p] is None for p in props[4:]),roots
nodes=list(E.get_material_expressions(m)); assert nodes
inputs=lambda n:list(E.get_inputs_for_material_expression(m,n))
assert len(inputs(base))==1 and isinstance(inputs(base)[0],u.MaterialExpressionMultiply)
assert inputs(base)[0].get_editor_property('desc')=='RW_SurfaceResponse_01'
assert not any(base in inputs(n) for n in nodes), 'Color output unexpectedly reused'
assert sum(isinstance(n,u.MaterialExpressionCustom) and n.get_editor_property('description')=='RAVENWOOD_MOSS_SOIL_TONE_V1' for n in nodes)==1
tex=[n for n in nodes if isinstance(n,u.MaterialExpressionTextureSample)]
assert len(tex)==6 and {n.get_editor_property('texture').get_path_name().partition('.')[0] for n in tex}==set(PIN)-{target}
code=base.get_editor_property('code')
# Verify entire current body, excluding only comments/whitespace, not merely two substring values.
canonical=lambda c:re.sub(r'\s+','',re.sub(r'//[^\n]*','',c))
old_body='''float3 B=max(ScannedColor,0.0); float Greenness=(B.g-B.r)/max(B.g+B.r,0.035); float Moss=smoothstep(-0.025,0.16,Greenness); float3 LitterTone=float3(0.86,0.85,0.82); float3 MossTone=float3(0.67,0.91,0.75); return B*lerp(LitterTone,MossTone,Moss);'''
assert canonical(code)==canonical(old_body),code
changes={'float3(0.86,0.85,0.82)':'float3(0.56,0.52,0.56)', 'float3(0.67,0.91,0.75)':'float3(0.64,0.52,0.60)'}
updated=code
for before,after in changes.items():
 assert updated.count(before)==1
 updated=updated.replace(before,after,1)
name=lambda n:n.get_path_name() if n else None
def snap():
 rows={}
 for n in E.get_material_expressions(m):
  t=n.get_class().get_name(); param=None
  if isinstance(n,u.MaterialExpressionConstant3Vector):
   c=n.get_editor_property('constant'); param=(c.r,c.g,c.b,c.a)
  elif isinstance(n,u.MaterialExpressionConstant): param=n.get_editor_property('r')
  elif isinstance(n,u.MaterialExpressionCustom): param=('EDITABLE' if n==base else n.get_editor_property('code'),n.get_editor_property('description'),str(n.get_editor_property('output_type')),tuple(str(x.get_editor_property('input_name')) for x in n.get_editor_property('inputs')))
  elif isinstance(n,u.MaterialExpressionTextureSample): param=(name(n.get_editor_property('texture')),str(n.get_editor_property('sampler_type')))
  elif isinstance(n,u.MaterialExpressionTextureCoordinate): param=(n.get_editor_property('coordinate_index'),n.get_editor_property('u_tiling'),n.get_editor_property('v_tiling'))
  rows[name(n)]=(t,param,tuple(name(i) for i in inputs(n)),tuple(E.get_input_node_output_names_for_material_expression(n)))
 return rows,{str(p):(name(E.get_material_property_input_node(m,p)),E.get_material_property_input_node_output_name(m,p)) for p in props}
before=snap()
u.log(f'RAVENWOOD_BH_GROUND_PREFLIGHT material={target} nodes={len(nodes)} maps={len(tex)} oldHash={PIN[target]} exactHLSL=1 normal=1 roughness=1 macro=1')
if os.environ.get('RAVENWOOD_BH_APPLY')=='1':
 backup=P/'OriginalPackage'; assert not backup.exists(),'One-shot backup already exists; inspect before retry'
 backup.mkdir(); dst=backup/file(target).name; shutil.copy2(file(target),dst); assert sha(dst)==PIN[target]
 base.set_editor_property('code',updated)
 assert base.get_editor_property('code')==updated and snap()==before
 E.recompile_material(m)
 assert snap()==before and base.get_editor_property('code')==updated
 assert L.save_loaded_asset(m,False)
 newsha=sha(file(target)); assert newsha!=PIN[target]
 assert all(sha(file(p))==h for p,h in PIN.items() if p!=target)
 assert all(sha(Path(f))==h for f,h in protected.items())
 receipt={'material':target,'oldSHA256':PIN[target],'newSHA256':newsha,'backup':str(dst),'oldCode':code,'newCode':updated,'protected':protected,'textureHashes':{p:h for p,h in PIN.items() if p!=target},'graphUnchanged':True}
 (P/'AppliedReceipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
 u.log(f'RAVENWOOD_BH_GROUND_READY material={target} oldHash={PIN[target]} newHash={newsha} graphUnchanged=1 mapsUnchanged=1 normalUnchanged=1 roughnessUnchanged=1 protectedUnchanged=1')
else: u.log('RAVENWOOD_BH_GROUND_READONLY_PASS no asset saved; explicitly set RAVENWOOD_BH_APPLY=1 to apply')
