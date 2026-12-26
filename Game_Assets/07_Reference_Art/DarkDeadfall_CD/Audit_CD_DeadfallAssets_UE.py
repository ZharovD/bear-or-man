"""Read-only actual material/section audit for four existing deadfall assets. No edits."""
import unreal as u
from pathlib import Path
import hashlib,json
P=Path(__file__).resolve().parent;C=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve();project=C.parent
assert P==project/'Saved/CD_DeadfallSurface_Audit'
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem);MP=u.MaterialProperty
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def pkg(a):return a.get_path_name().partition('.')[0]if a else None
def file(a):return C/(a[6:]+'.uasset')
def clean():assert not u.EditorLoadingAndSavingUtils.get_dirty_content_packages() and not u.EditorLoadingAndSavingUtils.get_dirty_map_packages()
mfile=P/'CD_ReplayManifest.json';m=json.loads(mfile.read_text())
assert sha(P/'ForestGenerator.cpp')==m['candidate_cpp_sha256']
def guard():
 assert sha(project/'Source/Bear_or_man/ForestGenerator.cpp')==m['source_sha256']
 for a,h in m['protected_assets_sha256'].items():assert sha(file(a))==h,a
 assert sha(project/'Game_Assets/03_Forest_Floor/Build_Forest_Floor.py')==m['historical_geometry_sha256']
guard();clean()
records=[];refs={};materials={}
for path in m['target_assets']:
 mesh=L.load_asset(path);assert isinstance(mesh,u.StaticMesh)and pkg(mesh)==path
 slots=[]
 for i,s in enumerate(mesh.get_editor_property('static_materials')):
  mat=mesh.get_material(i);matpath=pkg(mat);assert matpath
  slots.append(dict(index=i,imported=str(s.get_editor_property('imported_material_slot_name')),runtime=str(s.get_editor_property('material_slot_name')),material=matpath))
  if matpath in materials:continue
  matrefs=sorted(str(x)for x in L.find_package_referencers_for_asset(matpath,False))
  dependencies=[pkg(x)for x in E.get_material_used_textures(mat)] if isinstance(mat,u.Material) else []
  materialNodes={}
  if isinstance(mat,u.Material):
   for prop in (MP.MP_BASE_COLOR,MP.MP_NORMAL,MP.MP_ROUGHNESS,MP.MP_SPECULAR,MP.MP_WORLD_POSITION_OFFSET,MP.MP_EMISSIVE_COLOR):
    node=E.get_material_property_input_node(mat,prop);materialNodes[str(prop)]=str(node.get_class().get_name())if node else None
  materials[matpath]=dict(refs=matrefs,texture_paths=dependencies,properties=materialNodes)
  for a in [matpath,*matrefs,*dependencies]:
   if a and a.startswith('/Game/')and file(a).is_file():refs[a]=sha(file(a))
 lods=[]
 for lod in range(mesh.get_num_lods()):
  nsec=mesh.get_num_sections(lod);sections=[]
  for sec in range(nsec):
   slot=S.get_lod_material_slot(mesh,lod,sec);assert 0<=slot<len(slots)
   v,indices,normals,uv,tangent=u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,lod,sec);assert len(indices)%3==0
   sections.append(dict(section=sec,slot=slot,material=slots[slot]['material'],triangles=len(indices)//3,vertices=len(v),uv0_count=len(uv)))
  assert sum(x['triangles']for x in sections)==mesh.get_num_triangles(lod)
  lods.append(dict(lod=lod,sections=sections,triangles=mesh.get_num_triangles(lod)))
 body=mesh.get_editor_property('body_setup')
 trace=str(body.get_editor_property('collision_trace_flag'))if body else None
 record=dict(path=path,slots=slots,lods=lods,collision_trace_flag=trace)
 records.append(record)
 u.log(f'RAVENWOOD_CD_ASSET path={path} collision={trace} slots={slots} LOD0={lods[0]}')
guard();clean();assert all(sha(file(a))==h for a,h in refs.items())
r=dict(version=m['version'],manifest_sha256=sha(mfile),assets=records,materials=materials,referenced_asset_sha256=refs,no_packages_dirty_or_saved=True,qualification='Actual asset metadata only. Real replay ray/section must establish which visible subject is being hit; no material change authorized.')
(P/'UE_CD_AssetReceipt.json').write_text(json.dumps(r,indent=2),encoding='utf-8')
u.log(f'RAVENWOOD_CD_ASSET_AUDIT_PASS assets={len(records)} materials={len(materials)} protectedRefs={len(refs)} dirty=0 saved=0')
