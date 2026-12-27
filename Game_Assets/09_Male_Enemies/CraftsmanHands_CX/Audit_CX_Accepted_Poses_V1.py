"""CW actual comparative relaxed NPC hand fit over 65 existing poses. No authored or live changes."""
import bpy,sys,json,hashlib,math
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT=Path(sys.argv[sys.argv.index('--')+1]).resolve();P=ROOT/'Saved/CX_CraftsmanHand_Audit';C=P/'CandidateV1';m=json.loads((C/'CX_Hands_Manifest.json').read_text());source=ROOT/m['source_path'];candidate=C/'Pinewatch_Craftsman_CX_Hands.blend';fbx=C/'CH_Broad_Craftsman.fbx';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(source)==m['source_sha256'] and sha(candidate)==m['blend_sha256'] and sha(fbx)==m['fbx_sha256'] and all(sha(ROOT/f)==h for f,h in m['protected_packages_sha256'].items())
ID='CH_Broad_Craftsman';BASE=ROOT/'Game_Assets/09_Male_Enemies';pairs=m['protected_vertex_map'];mapping=dict(pairs);reverse={b:a for a,b in pairs};assert len(pairs)==8317-108==len(mapping)==len(reverse)
paths={'Idle':(BASE/'QuietIdle_AY/Pinewatch_Male_Enemies_QuietIdle_AY.blend',ID+'_Idle'),'Walk':(BASE/'Pinewatch_Male_Enemies_PlantedGait.blend',ID+'_Walk'),'Run':(BASE/'RunArms_BE/Pinewatch_Male_Enemies_RunArms_BE.blend',ID+'_Run_BE'),'Attack':(BASE/'Pinewatch_Male_Enemies_PlantedGait.blend',ID+'_Attack'),'Death':(BASE/'Pinewatch_Male_Enemies_Rigged_Death.blend',ID+'_Death')}
def load(path):
 bpy.ops.wm.open_mainfile(filepath=str(path));sc=bpy.context.scene;rig=bpy.data.objects[ID+'_Rig'];mesh=bpy.data.objects[ID];rig.data.pose_position='REST';bpy.context.view_layer.update();X=rig.matrix_world.inverted()@mesh.matrix_world;return sc,rig,mesh,X,[X@v.co for v in mesh.data.vertices]
def faces(data,ids):return [tuple(f.vertices)for f in data.polygons if all(i in ids for i in f.vertices)]
def capture(sc,rig,mesh,X,actpath,actname):
 with bpy.data.libraries.load(str(actpath),link=False)as(fr,to):assert actname in fr.actions;to.actions=[actname]
 act=to.actions[0];rig.animation_data_create();rig.data.pose_position='POSE';rig.animation_data.action=act;rig.animation_data.action_slot=act.slots[0];a,b=act.frame_range
 for j in range(13):
  phase=j/12;t=a+(b-a)*phase;sc.frame_set(int(t),subframe=t-int(t));bpy.context.view_layer.update();ev=mesh.evaluated_get(bpy.context.evaluated_depsgraph_get());tmp=ev.to_mesh()
  try:yield phase,[X@v.co for v in tmp.vertices]
  finally:ev.to_mesh_clear()
sc,rig,mesh,X,oldrest=load(source);oldhands={k:set(v)for k,v in m['old_hand_indices'].items()};oldcuffs={k:{reverse[i]for i in ids}for k,ids in m['cuff_indices'].items()};oldsleeves={k:{reverse[i]for i in ids}for k,ids in m['sleeve_indices'].items()}
def bodysets(n,hs,cs,ss,k):return set(range(n))-hs['L']-hs['R']-cs[k]-ss[k]
oldf={k:faces(mesh.data,oldhands[k])for k in ('L','R')};oldbodyf={k:faces(mesh.data,bodysets(len(oldrest),oldhands,oldcuffs,oldsleeves,k))for k in ('L','R')};oldcf={k:faces(mesh.data,oldcuffs[k])for k in ('L','R')}
def intersect(pts,hf,bf):
 h=BVHTree.FromPolygons(pts,hf);b=BVHTree.FromPolygons(pts,bf);pairs=h.overlap(b);return {tuple(sorted(bf[j]))for i,j in pairs},h,b
oldresults={}
for clip,(path,actname)in paths.items():
 out=[]
 for phase,pts in capture(sc,rig,mesh,X,path,actname):
  body={};seams={}
  for k in ('L','R'):
   overlaps,_,_=intersect(pts,oldf[k],oldbodyf[k]);body[k]=overlaps
   c=BVHTree.FromPolygons(pts,oldcf[k]);seams[k]=min(c.find_nearest(pts[i])[3]for i in oldhands[k])
  out.append((phase,pts,body,seams))
 oldresults[clip]=out
sc,rig,mesh,X,rest=load(candidate);hands={k:set(v)for k,v in m['new_hand_indices'].items()};cuffs={k:set(v)for k,v in m['cuff_indices'].items()};sleeves={k:set(v)for k,v in m['sleeve_indices'].items()}
hf={k:faces(mesh.data,hands[k])for k in ('L','R')};bf={k:faces(mesh.data,bodysets(len(rest),hands,cuffs,sleeves,k))for k in ('L','R')};cf={k:faces(mesh.data,cuffs[k])for k in ('L','R')};sf={k:faces(mesh.data,sleeves[k])for k in ('L','R')}
distal={};wrist={};edges={}
for rec in m['hand_records']:
 k=rec['side'];a=Vector(rec['wristJoint']);u=Vector(rec['targetLong']);wrist[k]=[i for i in hands[k]if (rest[i]-a).dot(u)<.012];distal[k]=faces(mesh.data,{i for i in hands[k]if (rest[i]-a).dot(u)>.04});edges[k]=[(tuple(e.vertices),(rest[e.vertices[0]]-rest[e.vertices[1]]).length)for e in mesh.data.edges if all(i in hands[k]for i in e.vertices)]
 assert len(wrist[k])>=10 and distal[k] and all(d>1e-8 for _,d in edges[k]),(k,'wrist/distal/edge topology')
report={}
for clip,(path,actname)in paths.items():
 out=[]
 for (phase,pts),(op,oldpts,oldbody,seams) in zip(capture(sc,rig,mesh,X,path,actname),oldresults[clip],strict=True):
  assert phase==op;max_protected=max((oldpts[i]-pts[j]).length for i,j in pairs);assert max_protected<1e-5,(clip,phase,'protected pose changed',max_protected)
  rows={}
  for k in ('L','R'):
   overlap,handtree,bodytree=intersect(pts,hf[k],bf[k]);oldface={tuple(sorted(reverse[i]for i in f))for f in overlap};fresh=oldface-oldbody[k]
   assert not fresh,(clip,phase,k,'new hand vs other body surface intersection',len(fresh),len(oldbody[k]),len(overlap))
   cuff=BVHTree.FromPolygons(pts,cf[k]);sleeve=BVHTree.FromPolygons(pts,sf[k]);dt=BVHTree.FromPolygons(pts,distal[k])
   assert not dt.overlap(cuff) and not dt.overlap(sleeve),(clip,phase,k,'distal fingers intersect own cuff/sleeve')
   seam=[cuff.find_nearest(pts[i])[3]for i in wrist[k]];assert min(seam)<.004 and max(seam)<.035 and handtree.overlap(cuff),(clip,phase,k,'wrist not seated in cuff',min(seam),max(seam),len(handtree.overlap(cuff)),seams[k])
   ratio=[(pts[a]-pts[b]).length/d for (a,b),d in edges[k]];assert min(ratio)>.97 and max(ratio)<1.03,(clip,phase,k,'rigid hand strain',min(ratio),max(ratio))
   rows[k]=dict(previous_other_body_intersections=len(oldbody[k]),candidate_other_body_intersections=len(overlap),new_other_body_intersections=0,wrist_min_m=min(seam),wrist_max_m=max(seam),cuff_overlap_pairs=len(handtree.overlap(cuff)),min_edge_ratio=min(ratio),max_edge_ratio=max(ratio))
  out.append(dict(phase=phase,protected_pose_max_m=max_protected,hands=rows))
 report[clip]=dict(source=str(path.relative_to(ROOT)),sourceSHA256=sha(path),action=actname,samples=out);print('CX_POSE',clip,'samples',len(out),'maxProtected',max(x['protected_pose_max_m']for x in out),'wristMax',max(v['wrist_max_m']for x in out for v in x['hands'].values()),flush=True)
assert sha(source)==m['source_sha256'] and sha(candidate)==m['blend_sha256'] and sha(fbx)==m['fbx_sha256'] and all(sha(ROOT/f)==h for f,h in m['protected_packages_sha256'].items())
(C/'CX_AcceptedPose_QA.json').write_text(json.dumps({'candidateSHA256':sha(candidate),'fbxSHA256':sha(fbx),'clips':report},indent=2),encoding='utf-8');print('CX_ALL_POSES_PASS 5 clips x 13 phases',flush=True)
