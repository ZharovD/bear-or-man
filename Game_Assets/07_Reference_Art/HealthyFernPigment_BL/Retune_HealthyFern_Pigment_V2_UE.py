"""BL: healthy photo fern pigment only. Default read-only; RAVENWOOD_BL_V2_APPLY=1 to save.
No edits to BA dry fern, textures, meshes, normal, mask, WPO, runtime or lighting.
"""
import unreal as u
from pathlib import Path
import hashlib, json, os, shutil
E=u.MaterialEditingLibrary; L=u.EditorAssetLibrary; MP=u.MaterialProperty
P=Path(__file__).resolve().parent
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
assert P==project/'Saved'/'BL_ForestCharacter_Audit',P
content=project/'Content'; root='/Game/Ravenwood/ScanProps'; tx=root+'/Textures/'; mesh=root+'/Meshes/'; target=root+'/Materials/M_Scan_Fern'; mpc='/Game/Ravenwood/Materials/MPC_RavenWind'
PIN={target:'f2f8c7a052c3a9fa7677296c70543ce9532765c9d1d6ca57ed66854d145894de',tx+'T_Fern_Alpha':'5b23de1e2c1cd13454df932d15477442ae8a5225f09e1379676703bba0ea1b65',tx+'T_Fern_Color':'084cfcae55f6d57caf5cd550c1ee272a16a063e01928dfa515eb7aa10e9a8418',tx+'T_Fern_Normal':'d22758e07b21184988d3e9619cd857dcffa08abf1335fccd627e8d721d71993b',tx+'T_Fern_RoughMask':'ffe8058e46f1627d2f5b255f47fed487fefbdbcee0afe82f4f1c98698a93e0e3',mesh+'SM_Scan_Fern_01':'5c68e8f626331229b655e6b8e2ccff0817f74661653ccb0aadc7d15344682574',mesh+'SM_Scan_Fern_02':'967331019bcf202231824bf8d8e4df4a766c150623c940df87e22120753e3e96',mesh+'SM_Scan_Fern_03':'c07f9a545e63068392eb1f90bc0837effa256860681145cbfa73bdb0cdfca534',mesh+'SM_Scan_Fern_04':'708704363cb9c3923e8ed9b02bf4b27bd53db78d1a6b10501d9870b30f928e81','/Game/Ravenwood/ReferenceArt/SenescentFern/M_Raven_SenescentFern':'72be6bec6bbafd7d9ce73a64896ec8b50420f13b0e8a0a3cb7a26d6f31178df5','/Game/Ravenwood/ReferenceArt/SenescentFern/SM_Raven_SenescentFern_01':'36cc173536fbd375709efaba68b3ab4109bca1ed4e73a5ccbc4fceddf145e641','/Game/Ravenwood/ReferenceArt/Ground/M_Raven_WetForestSoil':'ec7a4b2fabd89204ba308737d800588bbd8bbc2a5f9e5b8d38b23f1b851532f9','/Game/Ravenwood/ForestFloor/Materials/M_Raven_GrassFresh':'19bf89467555105cd4ef825bcb16f8803566d469a69deb803b7a10a50680e8fe','/Game/Ravenwood/ForestFloor/Materials/M_Raven_GrassDry':'ff6e642b2cfed97b95987a9ceb15c10a25b94513dc1c993b48a1ed769c75cb3d',mpc:'b02a7a57d180f3db0dcbfd510925956deadd833b365baf89a7fe52c3b07e3e1b'}
def file(p): assert p.startswith('/Game/'); return content/(p[6:]+'.uasset')
def sha(f): return hashlib.sha256(f.read_bytes()).hexdigest()
assert all(sha(file(p))==h for p,h in PIN.items()),[(p,sha(file(p)),h) for p,h in PIN.items()]
# Hash runtime and all pinned foliage packages; no saves to them.
protect=[project/'Source/Bear_or_man'/name for name in ('ForestGenerator.cpp','ForestGenerator.h','Flashlight.cpp','BearOrManCharacter.cpp','BearOrManCharacter.h')]
protected={str(f):sha(f) for f in protect}
m=L.load_asset(target); assert isinstance(m,u.Material) and m.get_path_name()==target+'.'+target.rsplit('/',1)[1]
allowed={mesh+'SM_Scan_Fern_%02d'%i for i in range(1,5)}
refs={str(p) for p in L.find_package_referencers_for_asset(target,False)}
assert refs and refs<=allowed,refs
for p in sorted(allowed):
 a=L.load_asset(p); assert isinstance(a,u.StaticMesh) and len(a.get_editor_property('static_materials'))==1 and a.get_material(0)==m,p
assert m.get_editor_property('blend_mode')==u.BlendMode.BLEND_MASKED and m.get_editor_property('tangent_space_normal') and m.get_editor_property('two_sided')
assert m.get_editor_property('shading_model')==u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE
props=(MP.MP_BASE_COLOR,MP.MP_NORMAL,MP.MP_ROUGHNESS,MP.MP_SPECULAR,MP.MP_SUBSURFACE_COLOR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_OPACITY_MASK,MP.MP_METALLIC,MP.MP_EMISSIVE_COLOR,MP.MP_PIXEL_DEPTH_OFFSET)
roots={p:E.get_material_property_input_node(m,p) for p in props}
base,normal,rough,spec,sub,wpo,mask=[roots[p] for p in props[:7]]
nodes=list(E.get_material_expressions(m)); assert nodes
inputs=lambda n:list(E.get_inputs_for_material_expression(m,n))
outs=lambda n:list(E.get_input_node_output_names_for_material_expression(n))
name=lambda n:n.get_path_name() if n else None
pkg=lambda n:name(n).partition('.')[0] if n else None
rgba=lambda c:(c.r,c.g,c.b,c.a)
close=lambda a,b:len(a)==len(b) and all(abs(x-y)<1e-5 for x,y in zip(a,b))
assert isinstance(base,u.MaterialExpressionMultiply) and base.get_editor_property('desc')=='RW_SurfaceResponse_01'
assert isinstance(sub,u.MaterialExpressionMultiply) and isinstance(rough,u.MaterialExpressionClamp)
assert isinstance(spec,u.MaterialExpressionConstant) and abs(spec.get_editor_property('r')-.19)<1e-5
assert all(roots[p] is None for p in props[7:]),roots
assert len(inputs(base))==2 and isinstance(inputs(base)[0],u.MaterialExpressionMultiply) and isinstance(inputs(base)[1],u.MaterialExpressionLinearInterpolate)
col,macro_mix=inputs(base)
assert len(inputs(sub))==2 and col in inputs(sub)
trans=[x for x in inputs(sub) if isinstance(x,u.MaterialExpressionConstant)]; assert len(trans)==1 and abs(trans[0].get_editor_property('r')-.25)<1e-5
assert len(inputs(col))==2 and isinstance(inputs(col)[0],u.MaterialExpressionTextureSample) and isinstance(inputs(col)[1],u.MaterialExpressionConstant3Vector)
assert pkg(inputs(col)[0].get_editor_property('texture'))==tx+'T_Fern_Color' and outs(col)[0]=='RGB'
tint=inputs(col)[1]; OLD=(.44,.41,.42,1.); NEW=(.30,.27,.31,1.)
assert close(rgba(tint.get_editor_property('constant')),OLD),rgba(tint.get_editor_property('constant'))
assert [n for n in nodes if tint in inputs(n)]==[col]
assert sorted(name(n) for n in nodes if col in inputs(n))==sorted(name(n) for n in (base,sub))
assert not any(n in roots.values() for n in (tint,col))
assert isinstance(normal,u.MaterialExpressionTextureSample) and pkg(normal.get_editor_property('texture'))==tx+'T_Fern_Normal'
assert isinstance(mask,u.MaterialExpressionTextureSample) and pkg(mask.get_editor_property('texture'))==tx+'T_Fern_Alpha'
ri=inputs(rough); assert len(ri)==3 and isinstance(ri[0],u.MaterialExpressionTextureSample) and pkg(ri[0].get_editor_property('texture'))==tx+'T_Fern_RoughMask' and outs(rough)[0]=='G'
assert all(isinstance(n,u.MaterialExpressionConstant) for n in ri[1:]) and close(tuple(n.get_editor_property('r') for n in ri[1:]),(.79,.96))
assert set(pkg(n.get_editor_property('texture')) for n in nodes if isinstance(n,u.MaterialExpressionTextureSample))=={tx+'T_Fern_'+s for s in ('Color','Normal','RoughMask','Alpha')}
assert sum(isinstance(n,u.MaterialExpressionTextureSample) for n in nodes)==4
assert len(inputs(macro_mix))==3 and isinstance(inputs(macro_mix)[2],u.MaterialExpressionCustom) and inputs(macro_mix)[2].get_editor_property('description')=='Broad broken substrate variation'
assert isinstance(wpo,u.MaterialExpressionCustom) and wpo.get_editor_property('description')=='RAVENWOOD_WEATHER_WIND_V1'
assert wpo.get_editor_property('output_type')==u.CustomMaterialOutputType.CMOT_FLOAT3
wcode=wpo.get_editor_property('code'); assert 'float H = saturate((Local.z - 2.0) / 60.0);' in wcode and 'float Scale = 5.0 * saturate(Weather.z) * Weight;' in wcode
wi=inputs(wpo)
winds=[n for n in wi if isinstance(n,u.MaterialExpressionCollectionParameter) and str(n.get_editor_property('parameter_name'))=='RavenWind' and pkg(n.get_editor_property('collection'))==mpc]; assert len(winds)==1
local=[n for n in wi if isinstance(n,u.MaterialExpressionLocalPosition)]; assert len(local)==1 and local[0].get_editor_property('local_origin')==u.LocalPositionOrigin.INSTANCE and local[0].get_editor_property('included_offsets')==u.PositionIncludedOffsets.EXCLUDE_OFFSETS
# Snapshot every node identity, wiring, root, and graph data relevant to this exact material.
def snap():
 rows={}
 for n in E.get_material_expressions(m):
  t=n.get_class().get_name(); param=None
  if isinstance(n,u.MaterialExpressionConstant3Vector): param='EDITABLE' if n==tint else rgba(n.get_editor_property('constant'))
  elif isinstance(n,u.MaterialExpressionConstant): param=n.get_editor_property('r')
  elif isinstance(n,u.MaterialExpressionCustom): param=(n.get_editor_property('code'),n.get_editor_property('description'),str(n.get_editor_property('output_type')),tuple(str(x.get_editor_property('input_name')) for x in n.get_editor_property('inputs')))
  elif isinstance(n,u.MaterialExpressionTextureSample): param=(pkg(n.get_editor_property('texture')),str(n.get_editor_property('sampler_type')))
  elif isinstance(n,u.MaterialExpressionCollectionParameter): param=(str(n.get_editor_property('parameter_name')),pkg(n.get_editor_property('collection')))
  elif isinstance(n,u.MaterialExpressionLocalPosition): param=(str(n.get_editor_property('local_origin')),str(n.get_editor_property('included_offsets')))
  elif isinstance(n,u.MaterialExpressionWorldPosition): param=str(n.get_editor_property('world_position_shader_offset'))
  elif isinstance(n,u.MaterialExpressionTime): param=(n.get_editor_property('ignore_pause'),n.get_editor_property('override_period'),n.get_editor_property('period'))
  else: assert t in ('MaterialExpressionMultiply','MaterialExpressionLinearInterpolate','MaterialExpressionClamp'),t
  rows[name(n)]=(t,param,tuple(name(i) for i in inputs(n)),tuple(outs(n)))
 return rows,{str(p):(name(E.get_material_property_input_node(m,p)),E.get_material_property_input_node_output_name(m,p)) for p in props}
before=snap()
u.log(f'RAVENWOOD_BL_V2_FERN_PREFLIGHT material={target} nodes={len(nodes)} refs={sorted(refs)} oldHash={PIN[target]} oldTint={OLD} sharedDiffuseSubsurface=1 wpo=1 normal=1 mask=1 maps=4')
if os.environ.get('RAVENWOOD_BL_V2_APPLY')=='1':
 backup=P/'V1Package'; assert not backup.exists(),'One-shot backup already exists; inspect before retry'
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
 (P/'AppliedReceiptV2.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
 u.log(f'RAVENWOOD_BL_V2_FERN_READY oldHash={PIN[target]} newHash={newsha} graphUnchanged=1 WPOUnchanged=1 normalUnchanged=1 maskUnchanged=1 protectedUnchanged=1')
else: u.log('RAVENWOOD_BL_V2_FERN_READONLY_PASS no asset saved; explicitly set RAVENWOOD_BL_V2_APPLY=1 to apply')
