"""CZ fictional NPC jacket cuffs. Source-only candidate; no live asset edits."""
import bpy,bmesh,ast,sys,math,json,hashlib,subprocess
from pathlib import Path
from mathutils import Vector
ROOT=Path(r'G:\Bear_or_man_UE59'); P=ROOT/'Saved/CZ_Cuff_Audit'; OUT=P/'CraftsmanV1'; assert not OUT.exists()
SOURCE=ROOT/'Game_Assets/09_Male_Enemies/CraftsmanHands_CX/CandidateV1/Pinewatch_Craftsman_CX_Hands.blend'; mf=json.loads((SOURCE.parent/'CX_Hands_Manifest.json').read_text()); LIVE=ROOT/'Content/Ravenwood/Enemies/CH_Broad_Craftsman/CH_Broad_Craftsman.uasset'
helper_names={'require','sha','digest','weight','rotate_min','face_record','bbox','bone_state','update','select','export'}
tree=ast.parse((ROOT/'Saved/BB_MaleVisual_Audit/Build_BB_SleeveSilhouettes.py').read_text()); helpers=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in helper_names];assert {n.name for n in helpers}==helper_names;exec(compile(ast.Module(body=helpers,type_ignores=[]),'helpers','exec'))
require(sha(SOURCE)==mf['blend_sha256'],'source hash');require(sha(LIVE)=='196f0f646abbbe8957f83a4c36b03dfc1b88dff1a78da7c30a97e84634c7ed9e','live hash');require(subprocess.check_output(['git','-C',str(ROOT),'status','--porcelain'],text=True).strip()=='','dirty project')
bpy.ops.wm.open_mainfile(filepath=str(SOURCE)); ID='CH_Broad_Craftsman';m=bpy.data.objects[ID];r=bpy.data.objects[ID+'_Rig'];d=m.data;oldpose=r.data.pose_position;r.data.pose_position='REST';update();X=r.matrix_world.inverted()@m.matrix_world;inv=X.inverted();bones=bone_state(r);mats=[v.name for v in d.materials];co=[v.co.copy() for v in d.vertices];pts=[X@v for v in co];wg=[weight(v) for v in d.vertices];uv=d.uv_layers.active;bounds0=bbox(pts);d.calc_loop_triangles();tris0=len(d.loop_triangles)
remove=set(mf['cuff_indices']['L']+mf['cuff_indices']['R']); terminal={};axes={};caps={};records={}
for side in ('L','R'):
 b=r.data.bones['Hand_'+side];h=b.head_local;u=(b.tail_local-h).normalized();v=Vector((0,-1,0));v=(v-u*v.dot(u)).normalized();w=u.cross(v); axes[side]=(h,u,v,w)
 ids=sorted(mf['sleeve_indices'][side],key=lambda i:(pts[i]-h).dot(u),reverse=True)[:16];s=set(ids); assert min((pts[i]-h).dot(u)for i in ids)>-.003
 terminal[side]=s; caps[side]=[f.index for f in d.polygons if set(f.vertices)<=s];assert len(caps[side])==1,(side,caps[side]);print('terminal',side,ids,'cap',caps[side],flush=True)
keep=set(range(len(pts)))-remove-set.union(*terminal.values());identity={i:i for i in keep};oldfaces={}
for f in d.polygons:
 if all(i in keep for i in f.vertices):k,v=face_record(f,uv,identity);oldfaces[k]=v
oldedges={tuple(sorted(e.vertices)):(bool(e.use_seam),bool(e.use_edge_sharp))for e in d.edges if all(i in keep for i in e.vertices)}
bm=bmesh.new();bm.from_mesh(d);bm.verts.ensure_lookup_table();bm.faces.ensure_lookup_table();mark=bm.verts.layers.int.new('CZ_old');deform=bm.verts.layers.deform.active;tuv=bm.loops.layers.uv.get(uv.name)
for v in bm.verts:v[mark]=v.index
termverts={side:{i:bm.verts[i]for i in s}for side,s in terminal.items()}; capfaces=[bm.faces[i]for arr in caps.values() for i in arr];bmesh.ops.delete(bm,geom=capfaces,context='FACES_ONLY');bmesh.ops.delete(bm,geom=[bm.verts[i]for i in sorted(remove)],context='VERTS')
new={}; cuffmat=4
for side in ('L','R'):
 h,u,v,w=axes[side];s=terminal[side];arr=sorted(s,key=lambda i:math.atan2((pts[i]-h).dot(w),(pts[i]-h).dot(v)));N=len(arr);ring=[termverts[side][i]for i in arr];cent=sum((pts[i]-h for i in arr),Vector())/N
 coords=[((pts[i]-h).dot(v),(pts[i]-h).dot(w),(pts[i]-h).dot(u))for i in arr];cv=cent.dot(v);cw=cent.dot(w);sgn=1 if side=='L' else -1;fg=m.vertex_groups['Forearm_'+side].index;hg=m.vertex_groups['Hand_'+side].index
 for i,vert in enumerate(ring):vert.co=inv@(h+u*(-.035+coords[i][2])+v*coords[i][0]+w*coords[i][1])
 # Cuff body, a narrow stitched hem, and a rounded edge. Continuous topology and gradual blend across wrist.
 profile=[(-.032,1.035,.10),(-.025,1.025,.25),(-.012,.86,.55),(-.005,.76,.80),(.002,.775,1.),(.006,.73,1.),(.007,.67,1.)]
 created=[]
 prev=ring
 for k,(a,scale,blend)in enumerate(profile):
  rr=[]
  for i,(y,z,x) in enumerate(coords):
   yy=cv+(y-cv)*scale+.003*blend;zz=cw+(z-cw)*scale+.003*sgn*blend
   vert=bm.verts.new(inv@(h+u*(a+x*(1-blend)*.6)+v*yy+w*zz));vert[mark]=-1
   if blend<1:vert[deform][fg]=1-blend
   if blend>0:vert[deform][hg]=blend
   rr.append(vert);created.append(vert)
  for i in range(N):
   j=(i+1)%N; verts=[prev[i],prev[j],rr[j],rr[i]];f=bm.faces.new(verts);f.material_index=cuffmat;f.smooth=True
   for loop,uvv in zip(f.loops,[(i/N,k/len(profile)),((i+1)/N,k/len(profile)),((i+1)/N,(k+1)/len(profile)),(i/N,(k+1)/len(profile))]):loop[tuv].uv=uvv
  prev=rr
 f=bm.faces.new(prev);f.material_index=cuffmat;f.smooth=False
 for l in f.loops:l[tuv].uv=(.5,.5)
 # Ensure consistent normals using the sleeve's already-existing connected component.
 new[side]=created;records[side]=dict(terminal_original_indices=arr,profile=profile)
# recalc only modified connected cuff faces, relying on existing sleeve boundary orientation
modified=[f for f in bm.faces if any(v[mark]<0 for v in f.verts)];bmesh.ops.recalc_face_normals(bm,faces=modified)
bm.verts.index_update();bm.verts.ensure_lookup_table();mapping={p[mark]:p.index for p in bm.verts if p[mark]>=0};assert set(mapping)==set(range(len(pts)))-remove
newids={side:[a.index for a in arr]for side,arr in new.items()};bm.verts.layers.int.remove(mark);bm.normal_update();bm.to_mesh(d);bm.free();d.update();update();rev={mapping[i]:i for i in keep}
for i in keep:assert (d.vertices[mapping[i]].co-co[i]).length<1e-7 and weight(d.vertices[mapping[i]])==wg[i],i
faces1={}
for f in d.polygons:
 if all(i in rev for i in f.vertices):k,v=face_record(f,d.uv_layers.active,rev);faces1[k]=v
edges1={tuple(sorted(rev[i]for i in e.vertices)):(bool(e.use_seam),bool(e.use_edge_sharp))for e in d.edges if all(i in rev for i in e.vertices)}
assert oldfaces==faces1 and oldedges==edges1 and bones==bone_state(r) and mats==[v.name for v in d.materials]
assert max(abs(bbox([X@p.co for p in d.vertices])[k][j]-bounds0[k][j])for k in range(2)for j in range(3))<1e-5
# All cuffs must be connected directly to existing sleeve; all edges exactly two faces in modified garment region.
for side in ('L','R'):
 zone=set(newids[side]+[mapping[i]for i in terminal[side]]);counts={}
 for f in d.polygons:
  for a,b in zip(f.vertices,list(f.vertices)[1:]+[f.vertices[0]]):
   if a in zone and b in zone:
    e=tuple(sorted((a,b)));counts[e]=counts.get(e,0)+1
 assert counts and set(counts.values())=={2},(side,'boundary edge')
d.calc_loop_triangles();tris1=len(d.loop_triangles);assert tris1-tris0<500
OUT.mkdir();r.data.pose_position=oldpose;update();blend=OUT/'Pinewatch_Craftsman_CZ_Cuffs.blend';fbx=OUT/'CH_Broad_Craftsman.fbx';export(m,r,fbx,'Armature.001');bpy.ops.wm.save_as_mainfile(filepath=str(blend));json.dump(dict(source=str(SOURCE.relative_to(ROOT)),sourceSHA256=sha(SOURCE),liveSHA256=sha(LIVE),blendSHA256=sha(blend),fbxSHA256=sha(fbx),oldVerts=len(co),newVerts=len(d.vertices),oldTris=tris0,newTris=tris1,protectedPairs=sorted((i,mapping[i])for i in keep),oldToNew=sorted(mapping.items()),oldCuffs=mf['cuff_indices'],oldSleeves=mf['sleeve_indices'],oldHands=mf['new_hand_indices'],newCuffIds=newids,terminal=records,newTerminal={k:[mapping[i]for i in terminal[k]]for k in terminal},hand_records=mf['hand_records']),open(OUT/'CZ_Manifest.json','w'),indent=2);print('CZ_SOURCE_PASS',len(co),len(d.vertices),tris0,tris1,flush=True)

