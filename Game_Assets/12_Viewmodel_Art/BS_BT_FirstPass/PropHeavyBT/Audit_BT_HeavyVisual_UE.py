"""Read-only actual decorative Bearclaw material/UV audit. No geometry positions,
no functional analysis, no actors/spawn, no asset edits/saves. Reports only
section/material names, UV0 coverage, authored color presence, texture IDs.
"""
import unreal as u
from pathlib import Path
import hashlib,json,math
P=Path(__file__).resolve().parent;content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve();project=content.parent;assert P==project/'Saved'/'BT_HeavyMaterial_Audit'
L=u.EditorAssetLibrary;E=u.MaterialEditingLibrary;S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
PACKAGE='/Game/Models/Shotgun/SM_Bearclaw_Prop';EXPECTED={'M_CinnamonWood','M_RoastedUmber','M_InkSteel','M_HoneyBronze','M_JadeEnamel','M_SatinSteel','M_PaleGold'}
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def pkg(a):return a.get_path_name().partition('.')[0] if a else None
def file(p):assert p.startswith('/Game/');return content/(p[6:]+'.uasset')
def dirty():return {str(p.get_name())for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
def dirty_maps():return {str(p.get_name())for p in u.EditorLoadingAndSavingUtils.get_dirty_map_packages()}
def guard_clean(phase):c,m=dirty(),dirty_maps();assert not c and not m,(phase,c,m);u.log(f'RAVENWOOD_BT_HEAVY_AUDIT_DIRTY phase={phase} content=[] maps=[]')
def body(raw,n):
 a=raw.index(n);start=raw.index(b'{',a);depth=0
 for i in range(start,len(raw)):
  depth+=(raw[i]==123)-(raw[i]==125)
  if depth==0:return raw[a:i+1]
 raise ValueError(n)
manifest=json.loads((P/'BT_Heavy_AuditManifest.json').read_text(encoding='utf-8'));compact_file=P.parent/'BT_WeaponArt_Audit'/'UE_BT_Prop_Receipt.json';assert sha(compact_file)==manifest['compact_receipt_sha256'];compact=json.loads(compact_file.read_text());assert compact['new_hashes']==manifest['compact_protected_package_sha256']
# Ignore independent long/compact presentation code elsewhere; these two exact
# existing heavy visual functions and original mesh remain protected.
def guard_old():
 assert sha(file(PACKAGE))==manifest['old_mesh_sha256']
 for p,h in manifest['compact_protected_package_sha256'].items():assert sha(file(p))==h,p
 for n,h in manifest['protected_source_sha256'].items():assert sha(project/'Source'/'Bear_or_man'/n)==h,n
 raw=(project/'Source'/'Bear_or_man'/'WeaponTypes.cpp').read_bytes()
 for n,h in manifest['heavy_exact_visual_function_hashes'].items():assert hashlib.sha256(body(raw,n.encode())).hexdigest()==h,n
guard_old();guard_clean('preflight');assert S is not None
mesh=L.load_asset(PACKAGE);assert isinstance(mesh,u.StaticMesh) and mesh.get_path_name()==PACKAGE+'.SM_Bearclaw_Prop'
# HasVertexColors in UE5.9 means a non-white source vertex instance exists in
# any source LOD, not merely a color buffer. Never infer per-section coverage.
nonwhite=bool(S.has_vertex_colors(mesh));lodcount=S.get_lod_count(mesh);assert lodcount>0
slots=[];referenced_hashes={}
def remember_project_package(path):
 if path and path.startswith('/Game/'):
  p=file(path);assert p.is_file(),path;referenced_hashes[path]=sha(p)
for i,s in enumerate(mesh.get_editor_property('static_materials')):
 imported=str(s.get_editor_property('imported_material_slot_name'));runtime=str(s.get_editor_property('material_slot_name'));material=mesh.get_material(i);material_path=pkg(material);remember_project_package(material_path)
 textures=[];texture_error=None
 if material:
  try:
   for t in E.get_material_used_textures(material):
    p=pkg(t);textures.append(p);remember_project_package(p)
  except Exception as exc:texture_error=repr(exc)
 slots.append(dict(index=i,imported_slot=imported,runtime_slot=runtime,material=material_path,textures=sorted(set(textures)),texture_query_error=texture_error))
 u.log(f'RAVENWOOD_BT_HEAVY_SLOT index={i} imported={imported} runtime={runtime} material={material_path} textures={textures}')
# Only UV coordinates and counts; do not emit position, shape, dimension,
# triangulation indices or other geometric detail from the old visual asset.
sections=[];lods=[]
for lod in range(lodcount):
 nsec=mesh.get_num_sections(lod);nuv=S.get_num_uv_channels(mesh,lod);lods.append(dict(lod=lod,sections=nsec,uv_channels=nuv,triangles=mesh.get_num_triangles(lod)))
 if lod!=0:continue
 for sec in range(nsec):
  slot_index=S.get_lod_material_slot(mesh,lod,sec);assert 0<=slot_index<len(slots)
  v,indices,normals,uv,tangent=u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,lod,sec)
  assert len(indices)%3==0
  valid_uv=len(uv)==len(v) and bool(uv) and all(math.isfinite(float(p.x)) and math.isfinite(float(p.y))for p in uv)
  triangles=len(indices)//3;nondegenerate=0;bad_index=0;uv_range=None;unique=0
  if valid_uv:
   uv_range=[[min(float(q.x)for q in uv),max(float(q.x)for q in uv)],[min(float(q.y)for q in uv),max(float(q.y)for q in uv)]]
   unique=len({(round(float(q.x),7),round(float(q.y),7))for q in uv})
   for j in range(0,len(indices),3):
    ii=[indices[j+k]for k in range(3)]
    if any(k<0 or k>=len(uv)for k in ii):bad_index+=1;continue
    a,b,c=(uv[k]for k in ii);area=abs((float(b.x)-float(a.x))*(float(c.y)-float(a.y))-(float(b.y)-float(a.y))*(float(c.x)-float(a.x)))
    if area>1e-10:nondegenerate+=1
  ratio=nondegenerate/triangles if triangles else 0.
  sections.append(dict(lod=lod,section=sec,slot_index=slot_index,runtime_slot=slots[slot_index]['runtime_slot'],imported_slot=slots[slot_index]['imported_slot'],vertex_count=len(v),triangles=triangles,uv0_count=len(uv),uv0_valid=valid_uv,uv0_unique=unique,uv0_range=uv_range,uv0_nondegenerate_triangles=nondegenerate,uv0_nondegenerate_ratio=ratio,bad_index=bad_index))
  u.log(f'RAVENWOOD_BT_HEAVY_UV section={sec} slot={slots[slot_index]["runtime_slot"]} uv0={len(uv)} valid={int(valid_uv)} unique={unique} nondegenerate={ratio:.4f} range={uv_range} badIndex={bad_index}')
assert sum(s['triangles']for s in sections)==mesh.get_num_triangles(0)
# Do not assume slot names or UV suitability: capture actual evidence even if
# a future materials-only variant is not suitable. Require exact old palette
# names and useful UV0 on all important broad surfaces before textured override.
runtime_names={s['runtime_slot']for s in slots};imported_names={s['imported_slot']for s in slots};exact_runtime=runtime_names==EXPECTED and len(slots)==7
wood={'M_CinnamonWood','M_RoastedUmber'};broad=wood|{'M_InkSteel','M_SatinSteel'}
wood_sections=[s for s in sections if s['runtime_slot'] in wood];broad_sections=[s for s in sections if s['runtime_slot'] in broad]
uv_ready=bool(broad_sections) and {s['runtime_slot']for s in broad_sections}==broad and all(s['uv0_valid'] and not s['bad_index'] and s['uv0_nondegenerate_ratio']>=.90 for s in broad_sections)
guard_old();guard_clean('postread');assert all(sha(file(p))==h for p,h in referenced_hashes.items())
r=dict(version=manifest['version'],source_manifest_sha256=sha(P/'BT_Heavy_AuditManifest.json'),asset=PACKAGE,asset_sha256=sha(file(PACKAGE)),lods=lods,slots=slots,lod0_sections=sections,has_nonwhite_authored_source_vertex_colors_any_lod=nonwhite,exact_runtime_palette_slots=exact_runtime,exact_imported_palette_slots=imported_names==EXPECTED and len(slots)==7,broad_surface_uv0_ready=uv_ready,material_only_textured_candidate_ready=exact_runtime and uv_ready,referenced_project_asset_hashes=referenced_hashes,compact_protected_package_sha256=manifest['compact_protected_package_sha256'],no_packages_dirty_or_saved=True,qualification='Actual existing decorative asset metadata/UV only, no held render or new material proof.')
(P/'UE_BT_Heavy_ReadOnlyReceipt.json').write_text(json.dumps(r,indent=2),encoding='utf-8');u.log(f'RAVENWOOD_BT_HEAVY_AUDIT_PASS slots={len(slots)} lods={lodcount} uvChannels={lods[0]["uv_channels"]} nonwhiteVertexColors={int(nonwhite)} exactRuntimeSlots={int(exact_runtime)} broadUVReady={int(uv_ready)} materialCandidateReady={int(exact_runtime and uv_ready)} dirty=0 saved=0')