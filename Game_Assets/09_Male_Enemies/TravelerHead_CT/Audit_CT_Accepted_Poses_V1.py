"""CR source-only visual fit QA using existing animated poses. No production changes."""
import bpy,sys,json,hashlib,math,ast
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT,CAND=map(Path,sys.argv[sys.argv.index('--')+1:sys.argv.index('--')+3]);ROOT=ROOT.resolve();CAND=CAND.resolve();P=ROOT/'Saved/CT_TravelerHead_Audit';assert CAND==P/'CandidateV1'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
m=json.loads((CAND/'CT_Head_Manifest.json').read_text());source=ROOT/m['source_path'];candidate=CAND/'Pinewatch_Traveler_CT_CC0_Head.blend';fbx=CAND/'CH_Average_Traveler.fbx';assert sha(source)==m['source_sha256'] and sha(candidate)==m['blend_sha256'] and sha(fbx)==m['fbx_sha256'];assert all(sha(ROOT/f)==h for f,h in m['protected_packages_sha256'].items())
ID='CH_Average_Traveler';BASE=ROOT/'Game_Assets/09_Male_Enemies';bpy.ops.wm.open_mainfile(filepath=str(candidate));sc=bpy.context.scene;rig=bpy.data.objects[ID+'_Rig'];mesh=bpy.data.objects[ID];data=mesh.data
rig.data.pose_position='REST';bpy.context.view_layer.update();X=rig.matrix_world.inverted()@mesh.matrix_world;rest=[X@v.co for v in data.vertices];head_id=mesh.vertex_groups['Head'].index
head={v.index for v in data.vertices if len(v.groups)==1 and v.groups[0].group==head_id and abs(v.groups[0].weight-1.)<1e-6}
hood=set(m['hood_geometry_indices']['hood_indices']);inner=set(m['hood_geometry_indices']['hood_inner_upper_indices']);folded=set(m['hood_geometry_indices']['folded_hood_indices']);sleeves=set(m['hood_geometry_indices']['sleeve_indices']);hoodlower=set(m['hood_geometry_indices']['hood_lower_indices'])
newhead=head-hood-folded-sleeves;assert len(newhead)==m['new_head_vertices'],(len(newhead),m['new_head_vertices'])
body=set(range(len(rest)))-newhead-hood
upper={i for i in newhead if rest[i].z>=1.621};lower={i for i in newhead if abs(rest[i].z-1.519)<.00001};assert len(lower)>15
faces=lambda ids:[tuple(f.vertices)for f in data.polygons if all(i in ids for i in f.vertices)]
headfaces=faces(newhead);upperfaces=faces(upper);bodyfaces=faces(body);hoodfaces=faces(hood);hoodupper=faces({i for i in hood if rest[i].z>=1.621});sleevefaces=faces(sleeves);foldedfaces=faces(folded)
clothes=[tuple(f.vertices)for f in data.polygons if all(i in body for i in f.vertices) and any(rest[i].z>1.40 for i in f.vertices)]
assert headfaces and upperfaces and bodyfaces and hoodfaces and hoodupper and clothes and sleevefaces and foldedfaces
edges=[(tuple(e.vertices),(rest[e.vertices[0]]-rest[e.vertices[1]]).length)for e in data.edges if all(i in newhead for i in e.vertices)];assert edges and all(d>1e-8 for _,d in edges)
paths={'Idle':(BASE/'QuietIdle_AY/Pinewatch_Male_Enemies_QuietIdle_AY.blend',ID+'_Idle'),'Walk':(BASE/'Pinewatch_Male_Enemies_PlantedGait.blend',ID+'_Walk'),'Run':(BASE/'RunArms_BE/Pinewatch_Male_Enemies_RunArms_BE.blend',ID+'_Run_BE'),'Attack':(BASE/'Pinewatch_Male_Enemies_PlantedGait.blend',ID+'_Attack'),'Death':(BASE/'Pinewatch_Male_Enemies_Rigged_Death.blend',ID+'_Death')}
report={}
for clip,(path,actname) in paths.items():
 with bpy.data.libraries.load(str(path),link=False) as (fr,to):
  assert actname in fr.actions,(clip,actname,list(fr.actions));to.actions=[actname]
 act=to.actions[0];rig.animation_data_create();rig.data.pose_position='POSE';rig.animation_data.action=act;assert len(act.slots)==1;rig.animation_data.action_slot=act.slots[0]
 a,b=act.frame_range;samples=[]
 for i in range(13):
  phase=i/12;t=a+(b-a)*phase;sc.frame_set(int(t),subframe=t-int(t));bpy.context.view_layer.update();evaluated=mesh.evaluated_get(bpy.context.evaluated_depsgraph_get());tmp=evaluated.to_mesh()
  try:
   assert len(tmp.vertices)==len(data.vertices);posed=[X@v.co for v in tmp.vertices];tree=lambda fs:BVHTree.FromPolygons(posed,fs,all_triangles=False)
   u=tree(upperfaces);bdy=tree(bodyfaces);coat=tree(clothes);h=tree(headfaces);hu=tree(hoodupper);hh=tree(hoodfaces);sl=tree(sleevefaces);cf=tree(foldedfaces)
   pairs=len(u.overlap(bdy));hp=len(hu.overlap(h));sp=len(hh.overlap(sl));up=len(hh.overlap(u));assert pairs==hp==sp==up==0,(clip,phase,'upper/head/hood intersection',pairs,hp,sp,up)
   seam=[coat.find_nearest(posed[j])[3] for j in lower];assert min(seam)<.035 and max(seam)<.12,(clip,phase,'neck seam clearance',min(seam),max(seam))
   hoodseam=[cf.find_nearest(posed[j])[3] for j in hoodlower if rest[j].y>.035];assert hoodseam and min(hoodseam)<.035 and max(hoodseam)<.085,(clip,phase,'hood seam',min(hoodseam),max(hoodseam))
   strain=[(posed[k]-posed[l]).length/d for (k,l),d in edges];assert min(strain)>.97 and max(strain)<1.03,(clip,phase,'head geometry strain',min(strain),max(strain))
   samples.append(dict(phase=phase,upper_body_pairs=pairs,hood_head_pairs=hp,hood_shoulder_pairs=sp,hood_upper_face_pairs=up,hood_seam_max_cm=max(hoodseam)*100,seam_min_cm=min(seam)*100,seam_max_cm=max(seam)*100,min_edge_ratio=min(strain),max_edge_ratio=max(strain)))
  finally:evaluated.to_mesh_clear()
 report[clip]=dict(source=str(path.relative_to(ROOT)),sourceSHA256=sha(path),action=actname,samples=samples);print('CT_POSE',clip,'samples',len(samples),'maxSeamCm',max(x['seam_max_cm']for x in samples),'minRatio',min(x['min_edge_ratio']for x in samples),flush=True)
assert sha(source)==m['source_sha256'] and sha(candidate)==m['blend_sha256'] and sha(fbx)==m['fbx_sha256'] and all(sha(ROOT/f)==h for f,h in m['protected_packages_sha256'].items())
(CAND/'CT_AcceptedPose_QA.json').write_text(json.dumps({'candidateSHA256':sha(candidate),'fbxSHA256':sha(fbx),'clips':report},indent=2),encoding='utf-8');print('CT_ALL_POSES_PASS 5 clips x 13 phases',flush=True)


