"""BO: actual accepted BB Traveler only; raise weather hood, no action/rig edits.
Blender background -t2, only after parent's slot: -- PROJECT FRESH_OUTPUT
"""
import bpy,bmesh,ast,sys,math,json,hashlib
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
PROJECT,OUT=map(Path,sys.argv[sys.argv.index('--')+1:sys.argv.index('--')+3]); PROJECT,OUT=PROJECT.resolve(),OUT.resolve()
AUDIT=PROJECT/'Saved'/'BO_NPCShape_Audit'; assert OUT.is_relative_to(AUDIT) and OUT!=AUDIT and not OUT.exists()
BASE=PROJECT/'Game_Assets'/'09_Male_Enemies'; BB=BASE/'RoundedSleeves_BB'; ID='CH_Average_Traveler'
SOURCE=BB/'Pinewatch_Male_Enemies_RoundedSleeves_BB.blend'; BBM=json.loads((BB/'BB_Sleeve_Manifest.json').read_text()); REC=BBM['variants'][ID]
PIN=json.loads((AUDIT/'PinnedInputs.json').read_text()); sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert len(PIN)==80 and all(sha(PROJECT/f)==h for f,h in PIN.items())
assert sha(SOURCE)==BBM['editable_candidate_sha256']=='971122a74b60b092a274ed5ea610a76d71ca8326b42f2a65fba1b8c6052b829a'
# Reuse tested, exact-hash-pinned pure function definitions only (not executable module).
helper_names={'require','sha','digest','weight','rotate_min','face_record','connected_components','component_mats','component_groups','body_faces','bbox','bone_state','sign_distance','update','select','export'}
helper_tree=ast.parse((BB/'Build_BB_SleeveSilhouettes.py').read_text(encoding='utf-8')); helpers=[n for n in helper_tree.body if isinstance(n,ast.FunctionDef) and n.name in helper_names]; assert {n.name for n in helpers}==helper_names
exec(compile(ast.Module(body=helpers,type_ignores=[]),'BB functional helpers','exec'))
spec_nodes=ast.parse((BASE/'Original_Build_Cast.py').read_text()).body
table=next(ast.literal_eval(n.value) for n in spec_nodes if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='specs' for t in n.targets)); spec=next(x for x in table if x[0]==ID)
_,H,chest,belly,hip,depth,leg,hw,kind,palette=spec; Z=H-.133; top=H-.28; require(abs(H-1.84)<1e-6 and abs(hw-.101)<1e-6 and kind=='regular','source spec')
bpy.ops.wm.open_mainfile(filepath=str(SOURCE)); sc=bpy.context.scene
rig=bpy.data.objects[ID+'_Rig']; mesh=bpy.data.objects[ID]; require(rig.type=='ARMATURE' and mesh.type=='MESH',ID)
bones=bone_state(rig);require(len(bones)==16 and digest(bones)==REC['bone_rest_sha256'],'BB exact bone state')
actions={a.name:a.as_pointer() for a in bpy.data.actions}; before_pose=rig.data.pose_position; rig.data.pose_position='REST'; update(); data=mesh.data
materials=[m.name for m in data.materials]; require(materials==REC['materials'] and len(data.vertices)==REC['candidate_vertices'] and data.shape_keys is None and len(data.uv_layers)==1,'not accepted BB mesh')
original=[v.co.copy() for v in data.vertices]; transform=rig.matrix_world.inverted()@mesh.matrix_world; inv=transform.inverted(); points=[transform@c for c in original]; weights=[weight(v) for v in data.vertices]; bounds0=bbox(points)
require(max(abs(bounds0[i][k]-REC['candidate_bounds'][i][k]) for i in range(2) for k in range(3))<1e-5,'BB bounds differ')
matids={name:materials.index(ID+' '+name) for name in ('jacket','trim','skin','hair')}
comps=connected_components(data); face=None; cap=None; temples={}; forelock=None; folded={}
def loft_points(rows):return [Vector((x+rx*math.sin(math.tau*i/12),y-ry*math.cos(math.tau*i/12),z)) for x,y,z,rx,ry in rows for i in range(12)]
def match_loft(comp,expected):return len(comp)==len(expected) and max(min((points[k]-v).length for k in comp) for v in expected)<.0002
def ell_exact(comp,center,radii):
 c=Vector(center);return len(comp)==42 and (sum((points[k] for k in comp),Vector())/len(comp)-c).length<.0002 and max(abs(sum(((points[k][j]-c[j])/radii[j])**2 for j in range(3))-1.) for k in comp)<.0002
face_rows=[(0,-.013,Z-.110,hw*.53,.102*.62),(0,-.008,Z-.083,hw*.81,.102*.82),(0,-.007,Z-.043,hw*.98,.102*.96),(0,.004,Z+.002,hw,.102),(0,.010,Z+.061,hw*.93,.102*.94),(0,.013,Z+.099,hw*.69,.102*.70),(0,.017,Z+.107,hw*.34,.102*.48)]
cap_rows=[(0,.021,Z+.052,hw*1.05,.094),(0,.017,Z+.080,hw*1.07,.102),(0,.020,Z+.119,hw*.83,.084),(0,.026,Z+.136,hw*.40,.049)]
for comp in comps:
 mats=component_mats(data,comp); groups=component_groups(mesh,comp)
 if mats=={matids['skin']} and groups=={'Head'} and match_loft(comp,loft_points(face_rows)):
  require(face is None,'ambiguous actual Face');face=comp
 if mats=={matids['hair']} and groups=={'Head'}:
  if match_loft(comp,loft_points(cap_rows)): require(cap is None,'ambiguous hair cap'); cap=comp
  for side in (-1,1):
   if ell_exact(comp,(side*hw*.89,.027,Z+.043),(.022,.067,.053)):require(side not in temples,'ambiguous Temple hair');temples[side]=comp
  if ell_exact(comp,(.035,-.054,Z+.079),(.067,.051,.041)):require(forelock is None,'ambiguous Side-swept forelock');forelock=comp
 # Existing authored double-wall folded hood and edge at upper back. Preserve them in full.
 if groups=={'Spine'} and len(comp) in (418,152):
  b=bbox([points[i] for i in comp]); k='base' if len(comp)==418 else 'edge'
  if mats=={matids['jacket' if k=='base' else 'trim']} and b[0][2]>top-.17 and b[1][2]<top+.05:
   require(k not in folded,'ambiguous lower folded hood'); folded[k]=comp
require(face is not None and cap is not None and set(temples)=={-1,1} and forelock is not None and set(folded)=={'base','edge'},'exact target face/hair/folded hood components not found; no guess')
remove=cap|temples[-1]|temples[1]|forelock; require(len(remove)==174,'unexpected removed hair count')
keep=set(range(len(original)))-remove; require(face<=keep and all(c<=keep for c in folded.values()),'face/lower hood must remain')
uv0=data.uv_layers.active; identity={i:i for i in keep}; oldfaces={}; oldedges={}
for f in data.polygons:
 if all(i in keep for i in f.vertices):k,r=face_record(f,uv0,identity); require(k not in oldfaces,'duplicate kept face');oldfaces[k]=r
 else:require(all(i in remove for i in f.vertices),'hair welded to protected anatomy')
for e in data.edges:
 if all(i in keep for i in e.vertices):oldedges[tuple(sorted(e.vertices))]=(bool(e.use_seam),bool(e.use_edge_sharp))
geom0=digest({'verts':[(i,list(original[i]),weights[i]) for i in sorted(keep)],'faces':sorted(oldfaces.items()),'edges':sorted(oldedges.items())})
data.calc_loop_triangles();tris0=len(data.loop_triangles); require(tris0==REC['candidate_triangles'],'BB tri mismatch')
# Head hood, open face, front-center angular aperture. Outer crown max Z exactly
# equals old hair highest point. Lower edge embeds in the retained folded hood collar.
# row (Z relative to facial center, x-center, y-center, radius X, radius Y, aperture radians)
rows=[(-.145,0,.026,.089,.082,.86),(-.116,0,.026,.112,.104,.91),(-.086,-.002,.021,.129,.117,.91),(-.048,-.002,.017,.138,.125,.86),(-.004,-.001,.014,.141,.129,.85),(.038,.001,.013,.135,.130,.75),(.075,.002,.013,.118,.123,.53),(.101,.003,.020,.093,.104,.29),(.121,.001,.027,.049,.063,.12)]
require(Z+rows[-1][0]<bounds0[1][2]-.005,'old height leaves no dome room')
N=24; bm=bmesh.new();bm.from_mesh(data);bm.verts.ensure_lookup_table(); marker=bm.verts.layers.int.new('BO_original_vertex_id'); deform=bm.verts.layers.deform.active; uv=bm.loops.layers.uv.get(uv0.name); require(deform and uv,'expected UV/weights')
for v in bm.verts:v[marker]=v.index
bmesh.ops.delete(bm,geom=[bm.verts[i] for i in sorted(remove)],context='VERTS')
new=[]; rings=[[],[]]; apex=[]; faces=[]; jidx=mesh.vertex_groups['Spine'].index; hidx=mesh.vertex_groups['Head'].index
clamp=lambda x:min(1.,max(0.,x))
def make_v(p):
 v=bm.verts.new(inv@p);v[marker]=-1;w=clamp((p.z-(top+.009))/.093);w=w*w*(3-2*w)
 if w>1e-8:v[deform][hidx]=w
 if 1-w>1e-8:v[deform][jidx]=1-w
 require(abs(sum(v[deform].values())-1)<1e-6,'hood skin weights');new.append(v);return v
for layer in (0,1):
 for j,(zr,cx,cy,rx,ry,gap) in enumerate(rows):
  ring=[]
  for i in range(N+1):
   s=i/N;a=gap+(math.tau-2*gap)*s
   fold=.0022*math.sin(math.pi*j/(len(rows)-1))*math.sin(math.pi*s)*math.sin(3*a+j*.61)
   offset=fold-.005*layer
   p=Vector((cx+(rx+offset)*math.sin(a),cy-(ry+offset)*math.cos(a),Z+zr))
   ring.append(make_v(p))
  rings[layer].append(ring)
 apex.append(make_v(Vector((.001,.030,bounds0[1][2]-.006*layer))))
def add(vs,coords,mat):
 f=bm.faces.new(vs);f.material_index=mat;f.smooth=True
 for loop,(u,v) in zip(f.loops,coords):loop[uv].uv=(u,v)
 faces.append(f)
for layer in (0,1):
 for j in range(len(rows)-1):
  for i in range(N):
   corners=[rings[layer][j][i],rings[layer][j][i+1],rings[layer][j+1][i+1],rings[layer][j+1][i]]; coords=[(i/N,j/len(rows)),((i+1)/N,j/len(rows)),((i+1)/N,(j+1)/len(rows)),(i/N,(j+1)/len(rows))]
   if layer:corners.reverse();coords.reverse()
   add(corners,coords,matids['jacket' if not layer else 'trim'])
 for i in range(N):
  vs=[rings[layer][-1][i],rings[layer][-1][i+1],apex[layer]]; coords=[(i/N,(len(rows)-1)/len(rows)),((i+1)/N,(len(rows)-1)/len(rows)),((i+.5)/N,1.)]
  if layer:vs.reverse();coords.reverse()
  add(vs,coords,matids['jacket' if not layer else 'trim'])
# Stitch both face opening edges and crown seam; lower hem closes through actual collar.
for side in (0,N):
 edge0=[ring[side] for ring in rings[0]]+[apex[0]];edge1=[ring[side] for ring in rings[1]]+[apex[1]]
 for j in range(len(edge0)-1):add([edge0[j],edge0[j+1],edge1[j+1],edge1[j]],[(0,j/len(rows)),(0,(j+1)/len(rows)),(.015,(j+1)/len(rows)),(.015,j/len(rows))],matids['trim'])
for i in range(N):add([rings[0][0][i],rings[0][0][i+1],rings[1][0][i+1],rings[1][0][i]],[(i/N,0),((i+1)/N,0),((i+1)/N,.015),(i/N,.015)],matids['trim'])
bmesh.ops.recalc_face_normals(bm,faces=faces); require(all(len(e.link_faces)==2 for v in new for e in v.link_edges),'hood nonmanifold')
require(all(f.calc_area()>1e-9 for f in faces),'hood degenerate face')
# Exact original rest geometry/weights/UV0/face material/edges retained outside removed hair.
bm.verts.index_update();bm.verts.ensure_lookup_table(); old_to_new={v[marker]:v.index for v in bm.verts if v[marker]>=0};require(set(old_to_new)==keep,'protected original vertex IDs lost')
hood_ids=[v.index for v in new]; inner_upper=[v.index for ring in rings[1][2:] for v in ring]+[apex[1].index]; lower_ids=[v.index for ring in (rings[0][0],rings[1][0]) for v in ring]
face_ids=[old_to_new[i] for i in sorted(face)]; folded_ids=[old_to_new[i] for i in sorted(folded['base']|folded['edge'])]
# Include all preserved Head-weighted skin/eyes/nose/lips for pose intersection QA, excluding neck.
protected_head=set()
for comp in comps:
 if comp<=keep and component_groups(mesh,comp)=={'Head'}:
  b=bbox([points[i] for i in comp]); center=sum((points[i] for i in comp),Vector())/len(comp)
  if center.z>Z-.12 and b[1][2]>Z-.09:protected_head|=comp
head_ids=[old_to_new[i] for i in sorted(protected_head|face)]
bm.verts.layers.int.remove(marker);bm.normal_update();bm.to_mesh(data);bm.free();data.update();update()
reverse={v:k for k,v in old_to_new.items()}; afterfaces={}
for old,k in old_to_new.items():v=data.vertices[k]; require((v.co-original[old]).length<1e-7 and weight(v)==weights[old],('outside vertex changed',old))
for f in data.polygons:
 if all(i in reverse for i in f.vertices):k,r=face_record(f,data.uv_layers.active,reverse);afterfaces[k]=r
 else:require(all(i not in reverse for i in f.vertices),'hood welded into old geometry')
afteredges={tuple(sorted(reverse[i] for i in e.vertices)):(bool(e.use_seam),bool(e.use_edge_sharp)) for e in data.edges if all(i in reverse for i in e.vertices)}
require(oldfaces==afterfaces and oldedges==afteredges,'outside topology changed'); geom1=digest({'verts':[(i,list(data.vertices[old_to_new[i]].co),weight(data.vertices[old_to_new[i]])) for i in sorted(keep)],'faces':sorted(afterfaces.items()),'edges':sorted(afteredges.items())});require(geom1==geom0,'outside geometry hash differs')
require(bone_state(rig)==bones and [m.name for m in data.materials]==materials,'bone/material change')
now=[transform@v.co for v in data.vertices]; bounds1=bbox(now); require(max(abs(bounds1[i][k]-bounds0[i][k]) for i in range(2) for k in range(3))<1e-5,('original bounds drift',bounds0,bounds1))
# No actual original face intersection: closed Face mesh is independent of eyes/nose.
face_tree=BVHTree.FromPolygons(now,body_faces(data,set(face_ids)),all_triangles=False)
require(all(sign_distance(face_tree,now[i])>.001 for i in inner_upper),'hood inner surface intersects exact Face; stop for fit correction')
hood_tree=BVHTree.FromPolygons(now,body_faces(data,set(hood_ids)),all_triangles=False)
require(not hood_tree.overlap(face_tree),'actual hood/face triangle intersection')
# Original collar body still present; lower cowl should overlap it at rear, no detached seam.
folded_tree=BVHTree.FromPolygons(now,body_faces(data,set(folded_ids)),all_triangles=False)
near=[folded_tree.find_nearest(now[i])[3] for i in lower_ids if now[i].y>.035]
require(near and min(near)<.024 and max(near)<.070,('lower hood seam unattached',near))
data.calc_loop_triangles();tris1=len(data.loop_triangles); require(0<tris1-tris0<900,('triangle budget',tris0,tris1))
rig.data.pose_position=before_pose;update();require(all(bpy.data.actions.get(n).as_pointer()==p for n,p in actions.items()),'existing action objects changed')
OUT.mkdir(parents=True); fbx=OUT/ID/(ID+'.fbx');fbx.parent.mkdir();export(mesh,rig,fbx,'Armature.002'); blend=OUT/'Pinewatch_Male_Enemies_BO_Hood.blend';bpy.ops.wm.save_as_mainfile(filepath=str(blend))
require(all(sha(PROJECT/f)==h for f,h in PIN.items()),'protected live/source bytes changed')
record={'original_vertices':len(original),'candidate_vertices':len(data.vertices),'original_triangles':tris0,'candidate_triangles':tris1,'removed_hair_vertices':len(remove),'new_hood_vertices':len(hood_ids),'original_bounds':bounds0,'candidate_bounds':bounds1,'bone_count':16,'bone_rest_sha256':digest(bones),'materials':materials,'unaffected_geometry_sha256':geom0,'after_unaffected_geometry_sha256':geom1,'hood_indices':hood_ids,'hood_inner_upper_indices':inner_upper,'hood_lower_indices':lower_ids,'facial_indices':face_ids,'protected_head_indices':head_ids,'folded_hood_indices':folded_ids,'sleeve_indices':[old_to_new[i] for i in REC['candidate_sleeve_indices']['L']+REC['candidate_sleeve_indices']['R']],'fbx_sha256':sha(fbx),'fbx_relpath':str(fbx.relative_to(OUT)),'fbx_armature_object':'Armature.002'}
target='Content/Ravenwood/Enemies/'+ID+'/'+ID+'.uasset';manifest={'version':'RAVENWOOD_BO_HOOD_V1','source_blend':str(SOURCE.relative_to(PROJECT)),'source_blend_sha256':sha(SOURCE),'editable_candidate_sha256':sha(blend),'variants':{ID:record},'protected_paths_sha256':{f:h for f,h in PIN.items() if f!=target},'replaced_mesh_base_sha256':{target:PIN[target]}}
(OUT/'BO_Hood_Manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8');print('RAVEN_BO_SOURCE_PASS',json.dumps({k:v for k,v in record.items() if not k.endswith('indices')}),flush=True)
