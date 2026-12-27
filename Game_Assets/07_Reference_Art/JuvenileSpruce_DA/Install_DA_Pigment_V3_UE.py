"""DA V3: isolated juvenile spruce pigment copies, never shared material edits. Diagnostic by default."""
import unreal as u,hashlib,os,json
from pathlib import Path
D=Path(__file__).parent;ROOT=next(p for p in D.parents if (p/'Bear_or_man.uproject').is_file());L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;MP=u.MaterialProperty;C=ROOT/'Content';base='/Game/Ravenwood/ReferenceArt/JuvenileSpruce_DA/';meshpath=base+'SM_Raven_JuvenileSpruce_DA';oldB='/Game/Ravenwood/Materials/M_Bark_Spruce';oldN='/Game/Ravenwood/Materials/M_Needles_Spruce';newB=base+'M_DA_JuvenileBark';newN=base+'M_DA_JuvenileNeedles';SAVE=os.environ.get('RAVEN_DA_PIGMENT_SAVE')=='1';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();file=lambda p:C/(p[6:]+'.uasset');pin={oldB:'33e0f6afdd2b4d36176ae77658c496c81ca5ed6b8d3d0d969f03f95b26b324a3',oldN:'7419fb995cc5cf19cc3bb2f016031ef645cd110824fd4659b4fe5addfc9a18c9',meshpath:'4e193c9ae44670591389d8e683bd57ca50e8c1e91f9f77adccfe71fef21c857f'}
name=lambda a:a.get_path_name().partition('.')[0]if a else None
def guard(expected):
 actual={str(x.get_name())for x in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()};assert actual==expected and not u.EditorLoadingAndSavingUtils.get_dirty_map_packages(),(actual,expected)
def check_pin(skip=False):assert all(sha(file(p))==h for p,h in pin.items()if not skip or p!=meshpath)
check_pin();guard(set());assert all(not L.does_asset_exist(p)and not file(p).exists()for p in (newB,newN))
mesh=L.load_asset(meshpath);assert isinstance(mesh,u.StaticMesh);sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem);assert sm
assert [mesh.get_num_triangles(i)for i in range(4)]==[8306,4319,1745,623] and len(mesh.get_editor_property('static_materials'))==2 and {name(mesh.get_material(i))for i in range(2)}=={oldB,oldN}
assert sm.get_simple_collision_count(mesh)==0 and all(not sm.is_section_collision_enabled(mesh,lod,i)for lod in range(4)for i in range(mesh.get_num_sections(lod)))
props=(MP.MP_BASE_COLOR,MP.MP_NORMAL,MP.MP_ROUGHNESS,MP.MP_SPECULAR,MP.MP_METALLIC,MP.MP_WORLD_POSITION_OFFSET,MP.MP_SUBSURFACE_COLOR,MP.MP_OPACITY,MP.MP_OPACITY_MASK,MP.MP_EMISSIVE_COLOR,MP.MP_PIXEL_DEPTH_OFFSET)
created={};dirty=set()
for old,new,tint,sub in ((oldB,newB,(.36,.27,.20),False),(oldN,newN,(.43,.50,.30),True)):
 src=L.load_asset(old);assert isinstance(src,u.Material);mat=L.duplicate_asset(old,new);assert isinstance(mat,u.Material)and name(mat)==new;dirty.add(new);guard(dirty)
 roots={p:E.get_material_property_input_node(mat,p)for p in props};textures={name(x)for x in E.get_material_used_textures(mat)};chosen=[MP.MP_BASE_COLOR]+([MP.MP_SUBSURFACE_COLOR]if sub and roots[MP.MP_SUBSURFACE_COLOR]else[]);assert roots[MP.MP_BASE_COLOR]
 for j,prop in enumerate(chosen):
  oldnode=roots[prop];out=E.get_material_property_input_node_output_name(mat,prop);t=E.create_material_expression(mat,u.MaterialExpressionConstant3Vector,1100,900+j*270);mul=E.create_material_expression(mat,u.MaterialExpressionMultiply,1390,900+j*270);assert t and mul;t.set_editor_property('constant',u.LinearColor(*tint,1.));mul.set_editor_property('desc','DA juvenile pigment only');assert E.connect_material_expressions(oldnode,out,mul,'A')and E.connect_material_expressions(t,'',mul,'B')and E.connect_material_property(mul,'',prop)
 E.recompile_material(mat);assert all(E.get_material_property_input_node(mat,p)==v for p,v in roots.items()if p not in chosen);assert {name(x)for x in E.get_material_used_textures(mat)}==textures;assert name(src)==old;guard(dirty);check_pin();created[old]=mat
for i in range(2):mesh.set_material(i,created[name(mesh.get_material(i))])
dirty.add(meshpath);guard(dirty);check_pin();assert all(not file(p).exists() for p in (newB,newN));assert {name(mesh.get_material(i))for i in range(2)}=={newB,newN};assert sm.get_simple_collision_count(mesh)==0 and all(not sm.is_section_collision_enabled(mesh,lod,i)for lod in range(4)for i in range(mesh.get_num_sections(lod)))
u.log('RAVEN_DA_PIGMENT_VERIFIED two isolated colors, exact shared materials, normal/WPO/opacity/roughness unchanged, zero collision')
if SAVE:
 for mat in created.values():assert L.save_loaded_asset(mat,False)
 assert L.save_loaded_asset(mesh,False);guard(set());check_pin(True);report={p:sha(file(p))for p in (meshpath,newB,newN)};(D/'DA_Pigment_V3_Receipt.json').write_text(json.dumps(report,indent=2));u.log('RAVEN_DA_PIGMENT_SAVE '+json.dumps(report))
else:u.log('RAVEN_DA_PIGMENT_UNSAVED_PASS')
