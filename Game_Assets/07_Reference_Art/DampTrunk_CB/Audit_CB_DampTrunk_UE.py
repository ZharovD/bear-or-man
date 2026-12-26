# Actual read-only standing-tree material audit; no package edits or saves.
import unreal as u
from pathlib import Path
import hashlib,json,math
P=Path(__file__).resolve().parent
C=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve();project=C.parent
assert P==project/'Saved'/'CB_DampTrunk_Audit'
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem);MP=u.MaterialProperty
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def pkg(a):return a.get_path_name().partition('.')[0]if a else None
def file(a):return C/(a[6:]+'.uasset')
def clean():assert not u.EditorLoadingAndSavingUtils.get_dirty_content_packages() and not u.EditorLoadingAndSavingUtils.get_dirty_map_packages()
mfile=P/'CB_ReadOnlyManifest.json';m=json.loads(mfile.read_text())
assert sha(Path(__file__))==m['script_sha256']
def guard():
 for a,h in m['assets'].items():assert sha(file(a))==h,a
 for a,h in m['forest_source'].items():assert sha(project/'Source/Bear_or_man'/a)==h,a
 assert sha(project/'Game_Assets/04_Photoscans/Install_Spruce_Bark_Variation_UE.py')==m['historical_al_sha256']
guard();clean()
material=L.load_asset(m['base']);assert isinstance(material,u.Material) and pkg(material)==m['base']
base=E.get_material_property_input_node(material,MP.MP_BASE_COLOR)
assert isinstance(base,u.MaterialExpressionMultiply) and base.get_editor_property('desc')=='RW_SurfaceResponse_01'
def inputs(n):return list(E.get_inputs_for_material_expression(material,n))
def one(nodes,cls,predicate=lambda v:True):
 a=[v for v in nodes if isinstance(v,cls) and predicate(v)];assert len(a)==1,a;return a[0]
def color(n,c):
 v=n.get_editor_property('constant');return max(abs(getattr(v,k)-x)for k,x in zip(('r','g','b'),c))<.001
tint=one(inputs(base),u.MaterialExpressionLinearInterpolate);parts=inputs(tint)
dark=one(parts,u.MaterialExpressionConstant3Vector,lambda n:color(n,(.55,.65,.59)))
warm=one(parts,u.MaterialExpressionConstant3Vector,lambda n:color(n,(.95,.83,.72)))
macro=one(parts,u.MaterialExpressionCustom,lambda n:n.get_editor_property('description')=='Broad broken substrate variation')
span=one(inputs(macro),u.MaterialExpressionConstant,lambda n:abs(n.get_editor_property('r')-365.)<.01)
props={str(prop):str(E.get_material_property_input_node(material,prop).get_class().get_name())if E.get_material_property_input_node(material,prop) else None for prop in (MP.MP_BASE_COLOR,MP.MP_NORMAL,MP.MP_ROUGHNESS,MP.MP_SPECULAR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_EMISSIVE_COLOR,MP.MP_PIXEL_DEPTH_OFFSET)}
textures={pkg(x):sha(file(pkg(x)))for x in E.get_material_used_textures(material)if pkg(x).startswith('/Game/')}
refs=sorted(str(x)for x in L.find_package_referencers_for_asset(m['base'],False));assert set(m['targets'])<=set(refs)
refs_hash={a:sha(file(a))for a in refs if a.startswith('/Game/')and file(a).is_file()}
trees=[]
for path in m['targets']+m['excluded_legacy_fallback']:
 mesh=L.load_asset(path);assert isinstance(mesh,u.StaticMesh) and pkg(mesh)==path
 slots=[]
 for i,s in enumerate(mesh.get_editor_property('static_materials')):
  slots.append(dict(index=i,imported=str(s.get_editor_property('imported_material_slot_name')),runtime=str(s.get_editor_property('material_slot_name')),material=pkg(mesh.get_material(i))))
 bark=[s['index']for s in slots if s['material']==m['base']];assert len(bark)==1,(path,slots)
 box=mesh.get_bounds();lo=float(box.origin.z-box.box_extent.z);hi=float(box.origin.z+box.box_extent.z)
 lods=[];ready=True
 for lod in range(mesh.get_num_lods()):
  bark_sections=[]
  for sec in range(mesh.get_num_sections(lod)):
   idx=S.get_lod_material_slot(mesh,lod,sec);assert 0<=idx<len(slots)
   if idx!=bark[0]:continue
   v,indices,normals,uv,tangent=u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,lod,sec)
   assert v and indices and len(indices)%3==0 and all(0<=i<len(v)for i in indices) and all(math.isfinite(float(z.z))for z in v)
   # Count actual lower-trunk area by triangle centroid and area, not simply vertex count.
   bands=[0.,0.,0.,0.];counts=[0,0,0,0];lower_rad=0.
   for j in range(0,len(indices),3):
    a,b,c=(v[indices[j+k]]for k in range(3));z=(a.z+b.z+c.z)/3
    x=b-a;y=c-a;cross=(x.y*y.z-x.z*y.y,x.z*y.x-x.x*y.z,x.x*y.y-x.y*y.x)
    area=.5*math.sqrt(sum(t*t for t in cross));k=0 if z<0 else 1 if z<70 else 2 if z<160 else 3;bands[k]+=area;counts[k]+=1
   for x in v:
    if x.z<160:lower_rad=max(lower_rad,math.hypot(x.x,x.y))
   bark_sections.append(dict(section=sec,slot=idx,z_min=min(float(x.z)for x in v),z_max=max(float(x.z)for x in v),triangles=len(indices)//3,area_cm2_bands=bands,triangle_bands=counts,lower_vertex_max_radius_cm=lower_rad))
  lods.append(dict(lod=lod,triangles=mesh.get_num_triangles(lod),sections=mesh.get_num_sections(lod),bark_sections=bark_sections))
  ready &= bool(bark_sections) and sum(x['area_cm2_bands'][1]+x['area_cm2_bands'][2]for x in bark_sections)>0
  ready &= all(x['lower_vertex_max_radius_cm']<180 for x in bark_sections)
 ready &= abs(lo)<70 and hi>1000 and mesh.get_num_lods()==4 and len(slots)==2
 target=path in m['targets']
 trees.append(dict(path=path,target=target,slots=slots,bark_slot=bark[0],local_bounds_z_cm=[lo,hi],lods=lods,geometry_ready=bool(ready)))
 u.log(f'RAVENWOOD_CB_TRUNK_ASSET path={path} target={int(target)} barkSlot={bark[0]} localZ={lo:.2f}..{hi:.2f} lods={len(lods)} geometryReady={int(ready)}')
guard();clean();assert all(sha(file(a))==h for a,h in {**textures,**refs_hash}.items())
r=dict(version=m['version'],manifest_sha256=sha(mfile),graph=dict(AL_dark=[.55,.65,.59],AL_warm=[.95,.83,.72],AL_span_cm=365,macro_code=str(macro.get_editor_property('code')),properties=props,tangent_space_normal=bool(material.get_editor_property('tangent_space_normal')),textures_sha256=textures),shared_refs=refs,shared_ref_hashes=refs_hash,trees=trees,scope_ready=all(x['geometry_ready']for x in trees if x['target']),no_packages_dirty_or_saved=True)
(P/'UE_CB_ReadOnlyReceipt.json').write_text(json.dumps(r,indent=2),encoding='utf-8')
u.log(f'RAVENWOOD_CB_READONLY_PASS targetAssets={len(m["targets"])} protectedSharedRefs={len(refs)} scopeReady={int(r["scope_ready"])} dirty=0 saved=0')
