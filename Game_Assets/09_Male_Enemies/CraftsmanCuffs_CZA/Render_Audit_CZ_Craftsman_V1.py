import bpy,sys,json,hashlib,math
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT=Path(r'G:\Bear_or_man_UE59');P=ROOT/'Saved/CZ_Cuff_Audit/CraftsmanV1';m=json.loads((P/'CZ_Manifest.json').read_text());source=ROOT/m['source'];candidate=P/'Pinewatch_Craftsman_CZ_Cuffs.blend'; ID='CH_Broad_Craftsman';BASE=ROOT/'Game_Assets/09_Male_Enemies';pairs=m['protectedPairs'];map0=dict(m['oldToNew']);rev={b:a for a,b in pairs}
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();assert sha(source)==m['sourceSHA256'] and sha(candidate)==m['blendSHA256']
paths={'Idle':(BASE/'QuietIdle_AY/Pinewatch_Male_Enemies_QuietIdle_AY.blend',ID+'_Idle'),'Walk':(BASE/'Pinewatch_Male_Enemies_PlantedGait.blend',ID+'_Walk'),'Run':(BASE/'RunArms_BE/Pinewatch_Male_Enemies_RunArms_BE.blend',ID+'_Run_BE'),'Attack':(BASE/'Pinewatch_Male_Enemies_PlantedGait.blend',ID+'_Attack'),'Death':(BASE/'Pinewatch_Male_Enemies_Rigged_Death.blend',ID+'_Death')}
def load(path):
 bpy.ops.wm.open_mainfile(filepath=str(path));sc=bpy.context.scene;r=bpy.data.objects[ID+'_Rig'];o=bpy.data.objects[ID];r.data.pose_position='REST';bpy.context.view_layer.update();X=r.matrix_world.inverted()@o.matrix_world;return sc,r,o,X,[X@v.co for v in o.data.vertices]
def render(path,label):
 sc,r,o,X,rest=load(path)
 for obj in sc.objects:
  if obj.type=='MESH':obj.hide_render=obj.name!=ID
 camdata=bpy.data.cameras.new('CZ_Camera');cam=bpy.data.objects.new('CZ_Camera',camdata);sc.collection.objects.link(cam);sc.camera=cam;camdata.type='ORTHO';camdata.ortho_scale=.265
 sc.render.engine='BLENDER_WORKBENCH';s=sc.display.shading;s.light='STUDIO';s.color_type='MATERIAL';s.show_shadows=True;s.show_cavity=True;s.cavity_type='BOTH';s.cavity_ridge_factor=1.;s.cavity_valley_factor=.7;s.show_specular_highlight=True;s.background_type='WORLD'
 if sc.world is None:sc.world=bpy.data.worlds.new('CZ_Compare')
 sc.world.color=(.065,.075,.09);sc.render.resolution_x=768;sc.render.resolution_y=768;sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG';sc.render.film_transparent=False
 target=r.matrix_world@(r.data.bones['Hand_R'].head_local+Vector((0,-.015,-.015)))
 for view,offset in [('Front',Vector((0,-1.,.07))),('Quarter',Vector((.47,-1.,.1))),('Profile',Vector((1.,0,.06)))]:
  cam.location=target+offset;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();out=P/f'CZ_{view}_{label}.png';assert not out.exists();sc.render.filepath=str(out);bpy.ops.render.render(write_still=True);print('CZ_RENDER',view,label,flush=True)
for path,label in ((source,'Before'),(candidate,'After')):render(path,label)
def faces(data,ids):return [tuple(f.vertices)for f in data.polygons if all(i in ids for i in f.vertices)]
def capture(sc,rig,mesh,X,actpath,actname):
 with bpy.data.libraries.load(str(actpath),link=False)as(fr,to):assert actname in fr.actions;to.actions=[actname]
 act=to.actions[0];rig.animation_data_create();rig.data.pose_position='POSE';rig.animation_data.action=act;rig.animation_data.action_slot=act.slots[0];a,b=act.frame_range
 for j in range(13):
  phase=j/12;t=a+(b-a)*phase;sc.frame_set(int(t),subframe=t-int(t));bpy.context.view_layer.update();ev=mesh.evaluated_get(bpy.context.evaluated_depsgraph_get());tmp=ev.to_mesh()
  try:yield phase,[X@v.co for v in tmp.vertices]
  finally:ev.to_mesh_clear()
sc,r,o,X,rest=load(source);oldhs={k:set(v)for k,v in m['oldHands'].items()};oldcs={k:set(v)for k,v in m['oldCuffs'].items()};oldts={k:set(m['terminal'][k]['terminal_original_indices'])for k in oldhs};oldss={k:set(v)for k,v in m['oldSleeves'].items()};oldzone={k:oldcs[k]|oldss[k] for k in oldhs};oldbody={k:faces(o.data,set(range(len(rest)))-oldzone[k]-oldhs[k])for k in oldhs};oldcf={k:faces(o.data,oldcs[k])for k in oldhs};oldsf={k:faces(o.data,oldss[k])for k in oldhs};oldhf={k:faces(o.data,oldhs[k])for k in oldhs}
def overlaps(pts,a,b):return BVHTree.FromPolygons(pts,a).overlap(BVHTree.FromPolygons(pts,b))
old={}
for clip,(p,n)in paths.items():
 data=[]
 for phase,pts in capture(sc,r,o,X,p,n):
  data.append((phase,pts,{k:{tuple(sorted(oldbody[k][j])) for i,j in overlaps(pts,oldcf[k]+oldsf[k],oldbody[k])}for k in oldhs}))
 old[clip]=data
sc,r,o,X,rest=load(candidate);hs={k:{map0[i]for i in oldhs[k]}for k in oldhs};cs={k:set(m['newCuffIds'][k]+m['newTerminal'][k])for k in oldhs};ss={k:{map0[i]for i in oldss[k]}for k in oldhs};cf={k:faces(o.data,cs[k])for k in hs};sf={k:faces(o.data,ss[k])for k in hs};hf={k:faces(o.data,hs[k])for k in hs};bf={k:faces(o.data,set(range(len(rest)))-cs[k]-ss[k]-hs[k])for k in hs};dist={};wrist={}
for rec in m['hand_records']:
 k=rec['side'];a=Vector(rec['wristJoint']);u=Vector(rec['targetLong']);wrist[k]=[i for i in hs[k]if (rest[i]-a).dot(u)<.012];dist[k]=faces(o.data,{i for i in hs[k]if (rest[i]-a).dot(u)>.04})
report={};fail=[]
for clip,(p,n)in paths.items():
 rows=[]
 for (phase,pts),(op,oldpts,oldoverlap) in zip(capture(sc,r,o,X,p,n),old[clip],strict=True):
  assert phase==op;max_protected=max((oldpts[i]-pts[j]).length for i,j in pairs);assert max_protected<1e-5,(clip,phase,max_protected)
  results={}
  for k in hs:
   h=BVHTree.FromPolygons(pts,hf[k]);c=BVHTree.FromPolygons(pts,cf[k]);s=BVHTree.FromPolygons(pts,sf[k]);dt=BVHTree.FromPolygons(pts,dist[k]);newbody={tuple(sorted(rev.get(i,-1) for i in bf[k][j])) for i,j in overlaps(pts,cf[k]+sf[k],bf[k])};fresh=newbody-oldoverlap[k];seam=[c.find_nearest(pts[i])[3]for i in wrist[k]];hit=len(h.overlap(c));distal=len(dt.overlap(c))+len(dt.overlap(s));
   if fresh or not hit or distal or min(seam)>.004:fail.append([clip,phase,k,len(fresh),hit,distal,min(seam)])
   results[k]=dict(newOtherBodyFaces=len(fresh),oldOtherBodyFaces=len(oldoverlap[k]),candidateOtherBodyFaces=len(newbody),wristOverlap=hit,wristMin=min(seam),distalIntersections=distal)
  rows.append(dict(phase=phase,protectedMax=max_protected,results=results))
 report[clip]=rows;print('CZ_POSE',clip,'maxProtected',max(x['protectedMax'] for x in rows),'fails',len(fail),flush=True)
json.dump({'report':report,'fails':fail},open(P/'CZ_PoseReport.json','w'),indent=2);print('CZ_POSE_RESULT',len(fail),fail[:10],flush=True);assert not fail

