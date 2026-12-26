"""BO actual accepted-source pose fitting. No live edits. Optional two short Workbench
comparison renders only if --render requested and parent permits. Default no rendering.
Run after builder: Blender -b -t2 --python ... -- PROJECT CANDIDATE [--render]
"""
import bpy,sys,json,hashlib,math
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
args=sys.argv[sys.argv.index('--')+1:]; PROJECT,CAND=map(Path,args[:2]);PROJECT,CAND=PROJECT.resolve(),CAND.resolve(); render='--render' in args[2:]
P=PROJECT/'Saved/BO_NPCShape_Audit';assert CAND.is_relative_to(P)
PIN=json.loads((P/'PinnedInputs.json').read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();assert all(sha(PROJECT/f)==h for f,h in PIN.items())
m=json.loads((CAND/'BO_Hood_Manifest.json').read_text());ID='CH_Average_Traveler';r=m['variants'][ID]; source=PROJECT/m['source_blend']; candidate=CAND/'Pinewatch_Male_Enemies_BO_Hood.blend';assert sha(source)==m['source_blend_sha256'] and sha(candidate)==m['editable_candidate_sha256'] and sha(CAND/r['fbx_relpath'])==r['fbx_sha256']
BASE=PROJECT/'Game_Assets/09_Male_Enemies'
if render:
 for blend,label in ((source,'Before'),(candidate,'After')):
  bpy.ops.wm.open_mainfile(filepath=str(blend));sc=bpy.context.scene;rig=bpy.data.objects[ID+'_Rig'];rig.data.pose_position='REST'
  for obj in sc.objects:
   if obj.type=='MESH':obj.hide_render=obj.name!=ID
  bpy.context.view_layer.update();cam_data=bpy.data.cameras.new('BO_Camera');cam=bpy.data.objects.new('BO_Camera',cam_data);sc.collection.objects.link(cam);sc.camera=cam;cam_data.type='ORTHO';cam_data.ortho_scale=.9
  sc.render.engine='BLENDER_WORKBENCH';s=sc.display.shading;s.light='STUDIO';s.color_type='MATERIAL';s.show_shadows=True;s.show_cavity=True;s.cavity_type='BOTH';s.background_type='WORLD'
  if sc.world is None:sc.world=bpy.data.worlds.new('BO_World')
  sc.world.color=(.065,.075,.09);sc.render.resolution_x=720;sc.render.resolution_y=720;sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG';sc.render.film_transparent=False
  target=rig.matrix_world@Vector((0,.012,1.56))
  for view,delta in [('Front',Vector((0,-2.,.10))),('ThreeQuarter',Vector((1.3,-1.7,.15))),('Back',Vector((.6,2.,.10)))]:
   cam.location=target+delta;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();sc.render.filepath=str(CAND/f'BO_{view}_{label}.png');bpy.ops.render.render(write_still=True)
bpy.ops.wm.open_mainfile(filepath=str(candidate));sc=bpy.context.scene;rig=bpy.data.objects[ID+'_Rig'];mesh=bpy.data.objects[ID];data=mesh.data
rig.data.pose_position='REST';bpy.context.view_layer.update(); X=rig.matrix_world.inverted()@mesh.matrix_world;rest=[X@v.co for v in data.vertices]
hood=set(r['hood_indices']);inner=set(r['hood_inner_upper_indices']);lower=set(r['hood_lower_indices']);head=set(r['protected_head_indices']);folded=set(r['folded_hood_indices']);sleeves=set(r['sleeve_indices']);face=set(r['facial_indices'])
def faces(ids):return [tuple(f.vertices) for f in data.polygons if all(i in ids for i in f.vertices)]
# Ignore deliberate lower collar overlap; require upper hood not to intersect actual face/head or shoulder.
upper={i for i in hood if rest[i].z>=1.621};upper_faces=faces(upper); hood_faces=faces(hood); face_faces=faces(face); head_faces=faces(head); sleeve_faces=faces(sleeves); folded_faces=faces(folded)
assert upper_faces and hood_faces and face_faces and head_faces and sleeve_faces and folded_faces
edges=[(tuple(e.vertices),(rest[e.vertices[0]]-rest[e.vertices[1]]).length) for e in data.edges if all(i in hood for i in e.vertices)];assert edges and all(d>1e-6 for _,d in edges)
# Actual accepted source actions. Append into unsaved QA scene, not authored blend.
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
   assert len(tmp.vertices)==len(data.vertices);posed=[X@v.co for v in tmp.vertices]
   tree=lambda fs:BVHTree.FromPolygons(posed,fs,all_triangles=False)
   u=tree(upper_faces); allhood=tree(hood_faces);f=tree(face_faces);h=tree(head_faces);s=tree(sleeve_faces);c=tree(folded_faces)
   # Old temple/primary hair removed, sideburns and eyes retained. Upper actual
   # head/face and shoulder intersections are unacceptable. Lower overlap collar intended.
   face_pairs=len(allhood.overlap(f)); head_pairs=len(u.overlap(h)); sleeve_pairs=len(allhood.overlap(s));assert face_pairs==head_pairs==sleeve_pairs==0,(clip,phase,'hood clipping',face_pairs,head_pairs,sleeve_pairs)
   ds=[]
   for j in inner:
    q,n,_,_=f.find_nearest(posed[j]);assert q is not None;ds.append((posed[j]-q).dot(n))
   assert min(ds)>-.001,(clip,phase,'inner hood penetrated face',min(ds))
   seam=[c.find_nearest(posed[j])[3] for j in lower if rest[j].y>.035];assert seam and min(seam)<.035 and max(seam)<.085,(clip,phase,'detached collar seam',seam)
   strain=[(posed[k]-posed[l]).length/d for (k,l),d in edges];assert min(strain)>.5 and max(strain)<1.9,(clip,phase,'hood strain',min(strain),max(strain))
   samples.append(dict(phase=phase,face_pairs=face_pairs,head_pairs=head_pairs,shoulder_pairs=sleeve_pairs,min_face_clearance_cm=min(ds)*100,seam_max_cm=max(seam)*100,min_edge_ratio=min(strain),max_edge_ratio=max(strain)))
  finally:evaluated.to_mesh_clear()
 report[clip]=dict(source=str(path.relative_to(PROJECT)),sourceSHA256=sha(path),action=actname,samples=samples);print('RAVEN_BO_ACCEPTED_POSE',clip,'samples',len(samples),'maxSeamCm',max(x['seam_max_cm'] for x in samples),flush=True)
assert sha(source)==m['source_blend_sha256'] and sha(candidate)==m['editable_candidate_sha256'] and sha(CAND/r['fbx_relpath'])==r['fbx_sha256'] and all(sha(PROJECT/f)==h for f,h in PIN.items())
(CAND/'BO_AcceptedPose_QA.json').write_text(json.dumps({'candidateSHA256':sha(candidate),'fbxSHA256':r['fbx_sha256'],'clips':report},indent=2),encoding='utf-8');print('RAVEN_BO_ALL_POSES_PASS 5 clips x 13 phases',flush=True)
