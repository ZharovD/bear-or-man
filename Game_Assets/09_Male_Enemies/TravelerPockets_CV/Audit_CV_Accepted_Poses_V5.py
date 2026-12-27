"""CV actual comparative garment pose QA. Never saves authored source or live assets."""
import bpy,sys,json,hashlib,math
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT=Path(sys.argv[sys.argv.index('--')+1]).resolve();P=ROOT/'Saved/CV_CharacterBody_Audit';C=P/'CandidateV5';m=json.loads((C/'CV_Jacket_Manifest.json').read_text());source=ROOT/m['source_path'];candidate=C/'Pinewatch_Traveler_CV_Jacket.blend';fbx=C/'CH_Average_Traveler.fbx'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(source)==m['source_sha256'] and sha(candidate)==m['blend_sha256'] and sha(fbx)==m['fbx_sha256'] and all(sha(ROOT/f)==h for f,h in m['protected_packages_sha256'].items())
ID='CH_Average_Traveler';BASE=ROOT/'Game_Assets/09_Male_Enemies';audit=json.loads((P/'CV_BodyComponents.json').read_text())[ID]['components'];oldmap={str(c['first']):c['indices']for c in audit};newmap=m['protected_component_indices'];assert all(len(newmap[k])==len(oldmap[k])for k in newmap)
pairs=[(i,j)for k,a in newmap.items()for i,j in zip(oldmap[k],a)];assert len(pairs)==7437-96 and len({i for i,j in pairs})==len({j for i,j in pairs})==len(pairs)
paths={'Idle':(BASE/'QuietIdle_AY/Pinewatch_Male_Enemies_QuietIdle_AY.blend',ID+'_Idle'),'Walk':(BASE/'Pinewatch_Male_Enemies_PlantedGait.blend',ID+'_Walk'),'Run':(BASE/'RunArms_BE/Pinewatch_Male_Enemies_RunArms_BE.blend',ID+'_Run_BE'),'Attack':(BASE/'Pinewatch_Male_Enemies_PlantedGait.blend',ID+'_Attack'),'Death':(BASE/'Pinewatch_Male_Enemies_Rigged_Death.blend',ID+'_Death')}
keylist=('96','168','1296','1308','1320','1902','2000','2056','2112','684','2296')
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
sc,rig,mesh,X,oldrest=load(source);torso_old=faces(mesh.data,set(range(60)));assert torso_old
oldtree=BVHTree.FromPolygons(oldrest,torso_old);probes={}
for k in keylist:
 ids=[i for i in oldmap[k] if (k not in ('684','2296')or oldrest[i].z>1.43) and oldtree.find_nearest(oldrest[i])[3]<.025]
 if not ids:
  ranked=sorted((oldtree.find_nearest(oldrest[i])[3],i)for i in oldmap[k]);assert ranked and ranked[0][0]>=.025;ids=[i for d,i in ranked if d<=ranked[0][0]+.01];print('CV_OLD_INDIRECT_ATTACHMENT',k,ranked[0][0],len(ids),flush=True)
 probes[k]=ids
oldresults={}
for clip,(path,actname)in paths.items():
 rows=[]
 for phase,pts in capture(sc,rig,mesh,X,path,actname):
  tree=BVHTree.FromPolygons(pts,torso_old);d={k:[tree.find_nearest(pts[i])[3]for i in ids]for k,ids in probes.items()}
  chest=[[tree.find_nearest(pts[i])[3]for i in oldmap[k]]for k in ('1200','1224','1248','1272')];rows.append((phase,pts,d,chest))
 oldresults[clip]=rows
sc,rig,mesh,X,newrest=load(candidate);torso=set(m['jacket_indices']);pockets=set(m['pocket_indices']);torsof=faces(mesh.data,torso);pocketf=faces(mesh.data,pockets);sleevef=faces(mesh.data,set(newmap['684'])|set(newmap['2296']));headf=faces(mesh.data,{i for i in newmap['192'] if newrest[i].z>=1.621});assert torsof and pocketf and sleevef and headf
mapping=dict(pairs);pocket_groups=[m['pocket_indices'][a:b]for a,b in [(0,169),(169,338),(338,386),(386,555),(555,724),(724,772)]];assert all(pocket_groups)
edges=[(tuple(e.vertices),(newrest[e.vertices[0]]-newrest[e.vertices[1]]).length)for e in mesh.data.edges if all(i in pockets for i in e.vertices)]
assert edges and all(d>1e-8 for _,d in edges)
torso_edges=[(tuple(e.vertices),(newrest[e.vertices[0]]-newrest[e.vertices[1]]).length)for e in mesh.data.edges if all(i in torso for i in e.vertices)];assert torso_edges and all(d>1e-8 for _,d in torso_edges)
report={}
for clip,(path,actname)in paths.items():
 out=[]
 for (phase,pts),(oldphase,oldpts,old_dist,old_chest)in zip(capture(sc,rig,mesh,X,path,actname),oldresults[clip],strict=True):
  assert phase==oldphase;max_protected=max((oldpts[i]-pts[j]).length for i,j in pairs);assert max_protected<1e-5,(clip,phase,'protected pose changed',max_protected)
  tree=BVHTree.FromPolygons(pts,torsof);po=BVHTree.FromPolygons(pts,pocketf);sl=BVHTree.FromPolygons(pts,sleevef);head=BVHTree.FromPolygons(pts,headf)
  assert len(po.overlap(sl))==0 and len(tree.overlap(head))==0,(clip,phase,'pocket/sleeve or torso/upper-head overlap')
  delta={}
  for k,ids in probes.items():
   ds=[tree.find_nearest(pts[mapping[i]])[3]for i in ids];delta[k]=max(abs(a-b)for a,b in zip(ds,old_dist[k],strict=True))
  assert max(delta.values())<.018,(clip,phase,'attachment surface changed',delta)
  pd=[[tree.find_nearest(pts[i])[3]for i in group]for group in pocket_groups]
  # Compare original thick pocket/flap physical envelope at the same actual
  # pose. The exact original jacket is protected; a new fabric panel must
  # remain attached and thinner, not merely meet an arbitrary world distance.
  for new_i,old_i in ((0,0),(1,1),(3,2),(4,3)):
   assert min(pd[new_i])<.009 and max(pd[new_i])<max(old_chest[old_i]),(clip,phase,'panel attachment/envelope regression',new_i,(min(pd[new_i]),max(pd[new_i])),(min(old_chest[old_i]),max(old_chest[old_i])))
  snapdist=[]
  for button,flap in ((2,1),(5,4)):
   ft=BVHTree.FromPolygons(pts,faces(mesh.data,set(pocket_groups[flap])))
   ds=[ft.find_nearest(pts[i])[3]for i in pocket_groups[button]];snapdist.append((min(ds),max(ds)))
   assert min(ds)<.003 and max(ds)<.009,(clip,phase,'decorative snap detached',min(ds),max(ds))
  ratio=[(pts[a]-pts[b]).length/d for (a,b),d in edges];tr=[(pts[a]-pts[b]).length/d for (a,b),d in torso_edges];print('CV_DIAG_STRAIN',clip,phase,min(ratio),max(ratio),min(tr),max(tr),flush=True);assert min(ratio)>=min(tr)-.012 and max(ratio)<=max(tr)+.012,(clip,phase,'pocket cloth strain beyond actual garment',min(ratio),max(ratio),min(tr),max(tr))
  out.append(dict(phase=phase,protected_pose_max_m=max_protected,attachment_delta_max_m=max(delta.values()),attachment_by_component_m=delta,pocket_seam_min_m=[min(x)for x in pd],pocket_seam_max_m=[max(x)for x in pd],pocket_sleeve_intersections=0,torso_upper_head_intersections=0,pocket_edge_ratio_min=min(ratio),pocket_edge_ratio_max=max(ratio),original_pocket_envelopes_m=[(min(x),max(x))for x in old_chest],snap_to_flap_range_m=snapdist,torso_edge_ratio_min=min(tr),torso_edge_ratio_max=max(tr)))
 report[clip]=dict(source=str(path.relative_to(ROOT)),sourceSHA256=sha(path),action=actname,samples=out);print('CV_POSE',clip,'samples',len(out),'maxProtectedM',max(x['protected_pose_max_m']for x in out),'maxAttachmentDeltaM',max(x['attachment_delta_max_m']for x in out),flush=True)
assert sha(source)==m['source_sha256'] and sha(candidate)==m['blend_sha256'] and sha(fbx)==m['fbx_sha256'] and all(sha(ROOT/f)==h for f,h in m['protected_packages_sha256'].items())
(C/'CV_AcceptedPose_QA.json').write_text(json.dumps({'candidateSHA256':sha(candidate),'fbxSHA256':sha(fbx),'clips':report},indent=2),encoding='utf-8');print('CV_ALL_POSES_PASS 5 clips x 13 phases',flush=True)
