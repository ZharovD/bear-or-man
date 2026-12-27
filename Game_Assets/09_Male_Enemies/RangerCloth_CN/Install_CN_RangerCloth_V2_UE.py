"""CN V2: same muted colors by modifying only original palette constants.
Avoid extra custom shader node; preserve exact original existing shader graph topology and texture sampling.
Read-only by default; CN_APPLY=1 only on exact base after backup.
"""
import os,hashlib,unreal as u
from pathlib import Path
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;P=u.MaterialProperty
ROOT='/Game/Ravenwood/Enemies/CH_Tall_Ranger';MESH=ROOT+'/CH_Tall_Ranger'
CONTENT=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve()
def pkg(o):return o.get_path_name().partition('.')[0] if o else None
def file(p):return CONTENT/(p[6:]+'.uasset')
def sha(p):return hashlib.sha256(file(p).read_bytes()).hexdigest()
assert sha(MESH)=='6c7b9a0c0420c7d4ad4117866c0cc4f84dc3a6058148e77eab097920e5c7fecf'
mesh=L.load_asset(MESH);assert isinstance(mesh,u.SkeletalMesh)
slots={pkg(s.get_editor_property('material_interface')) for s in mesh.get_editor_property('materials')}
plans=[('jacket','0403592ef38dca15b39b34f414b97f0afc68a1a2c38809c5cccd0166c3c18f6f','Canvas','3.0',(.125,.22,.124),(0.68,0.53,0.60)),('accent','2789a5a68c085addcebad84cc4de3fafcacb2c143d508c3044622c8126c185ff','Wool','2.4',(.59,.173,.06),(0.43,0.55,0.73))]
pending=[];protected={MESH:sha(MESH)}
for logical,expected,kind,scale,old,gain in plans:
 path=ROOT+'/Materials/M_CH_Tall_Ranger_'+logical; assert sha(path)==expected and path in slots
 m=L.load_asset(path); assert isinstance(m,u.Material) and m.get_editor_property('used_with_skeletal_mesh') and m.get_editor_property('tangent_space_normal')
 assert set(str(x) for x in L.find_package_referencers_for_asset(path,False))=={MESH}
 b=E.get_material_property_input_node(m,P.MP_BASE_COLOR);rough=E.get_material_property_input_node(m,P.MP_ROUGHNESS);normal=E.get_material_property_input_node(m,P.MP_NORMAL);spec=E.get_material_property_input_node(m,P.MP_SPECULAR)
 assert isinstance(b,u.MaterialExpressionCustom) and b.get_editor_property('description')==f'RAVENWOOD_MALE_VISUAL_V1:{kind}:{scale}'
 assert b.get_editor_property('code').strip()=='return OriginalColor * (0.72 + 0.56 * saturate(Tone));'
 assert isinstance(rough,u.MaterialExpressionTextureSample) and isinstance(normal,u.MaterialExpressionTextureSample)
 tex=set(pkg(x) for x in E.get_material_used_textures(m));expected_tex={f'/Game/Ravenwood/Enemies/SharedTextures/T_RavenHumanV1_{kind}_Surface',f'/Game/Ravenwood/Enemies/SharedTextures/T_RavenHumanV1_{kind}_NormalDX'}; assert tex==expected_tex,tex
 constants=[n for n in E.get_inputs_for_material_expression(m,b) if isinstance(n,u.MaterialExpressionConstant3Vector)];assert len(constants)==1
 constant=constants[0];c=constant.get_editor_property('constant'); assert max(abs(x-y)for x,y in zip((c.r,c.g,c.b),old))<.003
 new=tuple(x*y for x,y in zip((c.r,c.g,c.b),gain));protected.update({p:sha(p) for p in tex})
 pending.append((logical,m,b,rough,normal,spec,tex,constant,new,c.a))
 u.log(f'RAVENWOOD_CN_V2_PREFLIGHT {logical} palette={c.r:.5f},{c.g:.5f},{c.b:.5f} new={new} unchangedShaderGraph=1')
if os.environ.get('CN_APPLY')!='1':u.log('RAVENWOOD_CN_V2_READ_ONLY no changes')
else:
 for logical,m,b,rough,normal,spec,tex,constant,new,alpha in pending:
  constant.set_editor_property('constant',u.LinearColor(*new,alpha)); E.recompile_material(m)
  assert E.get_material_property_input_node(m,P.MP_BASE_COLOR)==b and E.get_material_property_input_node(m,P.MP_ROUGHNESS)==rough and E.get_material_property_input_node(m,P.MP_NORMAL)==normal and E.get_material_property_input_node(m,P.MP_SPECULAR)==spec
  assert set(pkg(x) for x in E.get_material_used_textures(m))==tex
  assert b.get_editor_property('code').strip()=='return OriginalColor * (0.72 + 0.56 * saturate(Tone));'
 for logical,m,*_ in pending:
  assert L.save_loaded_asset(m,False);u.log(f'RAVENWOOD_CN_V2_APPLIED {logical} palette constant only')
 assert all(sha(p)==h for p,h in protected.items())
 u.log('RAVENWOOD_CN_V2_PASS original shader topology, mesh and 4 texture hashes unchanged')
