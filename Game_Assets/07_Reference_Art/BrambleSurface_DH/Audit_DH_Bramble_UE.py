"""Read-only current bramble material/UV/geometry audit. No live asset writes."""
import unreal as u,json,hashlib
from pathlib import Path
D=Path(__file__).parent;R=next(p for p in D.parents if(p/'Bear_or_man.uproject').is_file());C=R/'Content';L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;MP=u.MaterialProperty;sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem);assert sm
base='/Game/Ravenwood/ForestFloor';mpath=base+'/Meshes/SM_Understory_Bramble';mesh=L.load_asset(mpath);assert isinstance(mesh,u.StaticMesh)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();file=lambda p:C/(p[6:]+'.uasset');pkg=lambda a:a.get_path_name().partition('.')[0]if a else None
assert sha(file(mpath))=='820275015b5eb6ee14c56416841ed28d9358814aaaf4dc9cbea7100f5e809ad9'
guard=lambda: not u.EditorLoadingAndSavingUtils.get_dirty_content_packages() and not u.EditorLoadingAndSavingUtils.get_dirty_map_packages()
assert guard();props=[MP.MP_BASE_COLOR,MP.MP_NORMAL,MP.MP_ROUGHNESS,MP.MP_SPECULAR,MP.MP_METALLIC,MP.MP_WORLD_POSITION_OFFSET,MP.MP_SUBSURFACE_COLOR,MP.MP_OPACITY,MP.MP_OPACITY_MASK,MP.MP_EMISSIVE_COLOR,MP.MP_PIXEL_DEPTH_OFFSET]
def desc(mat,node,seen):
 if node is None:return None
 n=node.get_name()
 if n in seen:return {'ref':n}
 seen.add(n);r={'name':n,'class':node.get_class().get_name()}
 for k in ('r','g','b','a','constant','default_value','parameter_name','texture','sampler_type','u_tiling','v_tiling','coordinate_index','operation','desc'):
  try:
   v=node.get_editor_property(k)
   if v is not None:r[k]=pkg(v)if hasattr(v,'get_path_name')else str(v)
  except Exception:pass
 try:r['inputs']=[desc(mat,x,seen)for x in E.get_inputs_for_material_expression(mat,node)]
 except Exception:pass
 return r
slots=[];mats={}
for i,s in enumerate(mesh.get_editor_property('static_materials')):
 mat=s.get_editor_property('material_interface');p=pkg(mat);slots.append(dict(index=i,name=str(s.get_editor_property('material_slot_name')),path=p))
 if not p or not p.startswith('/Game/'):continue
 mats[p]=dict(sha256=sha(file(p)),blend=str(mat.get_editor_property('blend_mode')),shading=str(mat.get_editor_property('shading_model')),twoSided=mat.get_editor_property('two_sided'),textures=[pkg(t)for t in E.get_material_used_textures(mat)],roots={str(prop):desc(mat,E.get_material_property_input_node(mat,prop),set())for prop in props})
b=mesh.get_bounds();sections=[]
for i in range(mesh.get_num_sections(0)):
 v,idx,n,uv,tan=u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,0,i)
 assert v and idx and len(uv)==len(v)
 uvs=[(float(x.x),float(x.y))for x in uv]
 sections.append(dict(section=i,slot=sm.get_lod_material_slot(mesh,0,i),triangles=len(idx)//3,vertices=len(v),uv0bounds=[[min(x[j]for x in uvs)for j in range(2)],[max(x[j]for x in uvs)for j in range(2)]],collision=sm.is_section_collision_enabled(mesh,0,i)))
report=dict(mesh=mpath,meshSHA256=sha(file(mpath)),lods=[mesh.get_num_triangles(i)for i in range(mesh.get_num_lods())],screens=list(sm.get_lod_screen_sizes(mesh)),bounds=[(b.origin.x,b.origin.y,b.origin.z),(b.box_extent.x,b.box_extent.y,b.box_extent.z)],simpleCollision=sm.get_simple_collision_count(mesh),slots=slots,sections=sections,materials=mats)
assert guard();(D/'DH_Bramble_Current.json').write_text(json.dumps(report,indent=2));u.log(f'RAVEN_DH_BRAMBLE_AUDIT {json.dumps({k:report[k]for k in ("lods","bounds","slots","sections")})}')
