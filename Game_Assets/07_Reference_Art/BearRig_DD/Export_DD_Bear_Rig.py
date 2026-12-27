"""Audit all actual skinned frames and export a fresh rig/idle/walk roundtrip. Cosmetic source only."""
import bpy,math,hashlib,json,numpy as np
from pathlib import Path
from mathutils import Vector,Matrix
D=Path(__file__).parent;S=D/'CandidateV5';O=S/'Export';assert not O.exists();O.mkdir();m=json.loads((S/'DD_Rig_V5_Manifest.json').read_text());blend=S/'Ravenwood_Bear_DD_Rig_V5.blend';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();assert sha(blend)==m['blendSHA256']
bpy.ops.wm.open_mainfile(filepath=str(blend));sc=bpy.context.scene;o=next(x for x in sc.objects if x.type=='MESH');arm=next(x for x in sc.objects if x.type=='ARMATURE');d=o.data;d.calc_loop_triangles();assert len(d.loop_triangles)==22470 and len(arm.data.bones)==17
original_slots=[x.name for x in d.materials];assert len(original_slots)==8 and len(d.uv_layers)==1 and len(d.color_attributes)==1;rest=np.array([list(v.co)for v in d.vertices]);ed=np.array([tuple(x.vertices)for x in d.edges]);restlens=np.linalg.norm(rest[ed[:,0]]-rest[ed[:,1]],axis=1);assert min(restlens)>0
def world_eval(obj):
 dep=bpy.context.evaluated_depsgraph_get();ev=obj.evaluated_get(dep);tmp=ev.to_mesh();a=np.array([list(ev.matrix_world@v.co)for v in tmp.vertices]);ev.to_mesh_clear();return a
def bounds(a):return [a.min(axis=0).tolist(),a.max(axis=0).tolist()]
arm.animation_data.action=None
for b in arm.pose.bones:b.matrix_basis=Matrix.Identity(4)
bpy.context.view_layer.update();assert np.max(np.abs(world_eval(o)-rest))<2e-6
paw={}
for kind in ('fore','hind'):
 for side in ('L','R'):
  name=kind+'_paw.'+side;gi=o.vertex_groups[name].index
  ids=[v.index for v in d.vertices if v.co.z<.065 and any(g.group==gi and g.weight>.85 for g in v.groups)]
  assert len(ids)>=70,(name,len(ids));paw[(kind,side)]=ids
phase_offset={('hind','L'):0.,('fore','L'):.75,('hind','R'):.50,('fore','R'):.25};speed=.40/(.8*.62);records={};worst=[]
for action_name,frames in [('DD_Bear_Walk_InPlace',25),('DD_Bear_Idle',61)]:
 action=bpy.data.actions[action_name];arm.animation_data.action=action;data=[]
 for frame in range(1,frames+1):
  sc.frame_set(frame);bpy.context.view_layer.update();a=world_eval(o);lens=np.linalg.norm(a[ed[:,0]]-a[ed[:,1]],axis=1);ratio=lens/restlens;sample=dict(frame=frame,minZ=float(a[:,2].min()),p99=float(np.percentile(ratio,99)),largeOver2=int(((ratio>2)&(restlens>.004)).sum()),maxDelta=float(np.max(np.abs(lens-restlens))),paw={})
  assert sample['minZ']>-.028 and sample['p99']<1.6 and sample['largeOver2']<15 and sample['maxDelta']<.05,sample
  for key,ids in paw.items():
   phase=((frame-1)/(frames-1)+phase_offset[key])%1;stance=phase<.62 or action_name.endswith('Idle');pts=a[ids];center=pts.mean(axis=0);foot=dict(stance=stance,minZ=float(pts[:,2].min()),center=center.tolist(),rootCompY=float(center[1]-speed*(frame-1)/30.));sample['paw'][str(key)]=foot
   if stance:assert -.016<foot['minZ']<.018,(key,frame,foot)
  data.append(sample)
 records[action_name]=data
# Ground stance foot motion relative to a hypothetical forward-travelling cosmetic actor.
drifts={}
for key in paw:
 vals=[];last=None
 for fr in records['DD_Bear_Walk_InPlace']:
  s=fr['paw'][str(key)]
  if s['stance']:
   if last is not None:vals.append(abs(s['rootCompY']-last))
   last=s['rootCompY']
  else:last=None
 drifts[str(key)]=dict(samples=len(vals),maxPerFrameM=max(vals),meanPerFrameM=sum(vals)/len(vals));assert max(vals)<.012,drifts
# Asset export uses the actual metre-size object. UE conversion should yield ~221 cm length.
def selection():
 bpy.ops.object.select_all(action='DESELECT');arm.select_set(True);o.select_set(True);bpy.context.view_layer.objects.active=arm
def export(path,anim,end=1):
 sc.frame_start=1;sc.frame_end=end;selection()
 bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={'ARMATURE','MESH'},apply_unit_scale=True,axis_forward='-Y',axis_up='Z',add_leaf_bones=False,mesh_smooth_type='FACE',use_armature_deform_only=False,bake_anim=anim,bake_anim_use_all_actions=False,bake_anim_use_nla_strips=False,bake_anim_force_startend_keying=True,bake_anim_simplify_factor=0.,path_mode='AUTO')
 assert path.stat().st_size>10000
arm.animation_data.action=None
for b in arm.pose.bones:b.matrix_basis=Matrix.Identity(4)
bpy.context.view_layer.update();bind=O/'SK_Bear_DD.fbx';export(bind,False)
for name,filename,end in [('DD_Bear_Walk_InPlace','A_Bear_DD_Walk.fbx',25),('DD_Bear_Idle','A_Bear_DD_Idle.fbx',61)]:
 arm.animation_data.action=bpy.data.actions[name];sc.frame_set(1);bpy.context.view_layer.update();export(O/filename,True,end)
# Independently reimport each FBX in fresh scene; preserve names, weights, bind envelope and action samples.
reimports={}
for name,frames in [('SK_Bear_DD.fbx',0),('A_Bear_DD_Walk.fbx',25),('A_Bear_DD_Idle.fbx',61)]:
 bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.fbx(filepath=str(O/name),use_anim=True,automatic_bone_orientation=False);sc=bpy.context.scene;ob=next(x for x in sc.objects if x.type=='MESH');rig=next(x for x in sc.objects if x.type=='ARMATURE');nd=ob.data;nd.calc_loop_triangles()
 assert len(nd.loop_triangles)==22470 and [x.name for x in nd.materials]==original_slots and len(nd.uv_layers)==1 and len(nd.color_attributes)==1
 assert {b.name for b in rig.data.bones}==set(m['bones']) and len(rig.data.bones)==17
 wt=[len(v.groups)for v in nd.vertices];assert min(wt)>=1 and max(wt)<=4
 ri=dict(triangles=len(nd.loop_triangles),bones=[b.name for b in rig.data.bones],maxWeights=max(wt),uvs=len(nd.uv_layers),vertexColors=len(nd.color_attributes))
 if frames==0:
  assert not rig.animation_data or not rig.animation_data.action
  b=bounds(world_eval(ob));assert np.max(np.abs(np.array(b)-np.array(bounds(rest))))<.003,(b,bounds(rest));ri['bindBoundsM']=b
 else:
  assert rig.animation_data and rig.animation_data.action;ac=rig.animation_data.action;lo,hi=ac.frame_range;assert abs((hi-lo)-(frames-1))<.2,(lo,hi,frames)
  ri['range']=[lo,hi];ri['sourceFPS']=sc.render.fps;ri['poseBounds']=[]
  src=records['DD_Bear_Walk_InPlace' if frames==25 else 'DD_Bear_Idle']
  for f in (1,1+(frames-1)//4,1+(frames-1)//2,frames):
   sc.frame_set(round(lo+f-1));a=world_eval(ob);bd=bounds(a);assert abs(bd[0][2]-src[f-1]['minZ'])<.019,(f,bd,src[f-1]['minZ']);ri['poseBounds'].append(dict(frame=f,bounds=bd))
 reimports[name]=ri
 print('DD_FBX_AUDIT',name,'tri',ri['triangles'],'bones',len(ri['bones']),'weights',ri['maxWeights'],'range',ri.get('range'),flush=True)
r=dict(sourceBlendSHA256=sha(blend),files={p.name:sha(p)for p in O.glob('*.fbx')},nominalWalkSpeedMps=speed,walkCycleSeconds=.8,idleSeconds=2.,stanceDrift=drifts,sourceFrameAudit=records,reimports=reimports,visualOnly=True);(O/'DD_FBX_Roundtrip.json').write_text(json.dumps(r,indent=2));print('DD_RIG_FBX_FULL_PASS',drifts,flush=True)
