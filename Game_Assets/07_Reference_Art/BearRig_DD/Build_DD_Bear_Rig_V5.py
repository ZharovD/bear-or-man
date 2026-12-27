"""Source-only, cosmetic quadruped rig on accepted DB bear. No production Unreal or gameplay changes."""
import bpy,math,json,hashlib,collections,numpy as np
from pathlib import Path
from mathutils import Vector,Matrix,Quaternion
D=Path(__file__).parent;R=next(p for p in D.parents if(p/'Bear_or_man.uproject').is_file());S=R/'Game_Assets/07_Reference_Art/BearVisual_DB/CandidateV5_Fur';O=D/'CandidateV5';assert not O.exists();O.mkdir();m=json.loads((S/'DB_V5_Manifest.json').read_text());source=S/'Ravenwood_Bear_DB_V5.blend';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();assert sha(source)==m['blendSHA256']
bpy.ops.wm.open_mainfile(filepath=str(source));sc=bpy.context.scene;o=next(x for x in sc.objects if x.type=='MESH');mesh=o.data;mesh.calc_loop_triangles();assert len(mesh.vertices)==11312 and len(mesh.loop_triangles)==22470 and [x.name for x in mesh.materials]==m['slots']
audit=json.loads((D/'DD_Bear_Rig_Anatomy.json').read_text());assert audit['sourceSHA256']==sha(source);comps=audit['components'];body=set(comps[0]);assert len(body)==9302
# Root at floor; all render proportions and original physical pivot retained.
spec={}
def bone(name,h,t,parent=None,connect=False,deform=True):
 spec[name]=(Vector(h),Vector(t),parent,connect,deform)
bone('root',(0,0,0),(0,0,.20),deform=False)
bone('pelvis',(0,.43,.84),(0,.03,.87),'root')
bone('spine',(0,.03,.87),(0,-.43,.95),'pelvis',True)
bone('neck',(0,-.43,.95),(0,-.81,.96),'spine',True)
bone('head',(0,-.81,.96),(0,-1.27,.91),'neck',True)
legs={}
for sign,suffix in ((1,'L'),(-1,'R')):
 for kind in ('fore','hind'):
  if kind=='fore':
   a=(.242*sign,-.46,.82);b=(.247*sign,-.295,.44);c=(.260*sign,-.37,.17);toe=(.260*sign,-.49,.045);parent='spine'
  else:
   a=(.235*sign,.40,.80);b=(.233*sign,.265,.46);c=(.242*sign,.46,.18);toe=(.242*sign,.325,.045);parent='pelvis'
  names=tuple(kind+'_'+j+'.'+suffix for j in ('upper','lower','paw'))
  bone(names[0],a,b,parent);bone(names[1],b,c,names[0],True);bone(names[2],c,toe,names[1],True)
  legs[(kind,suffix)]=dict(names=names,joints=[Vector(a),Vector(b),Vector(c),Vector(toe)])
arm_data=bpy.data.armatures.new('DD_BearSkeleton');arm=bpy.data.objects.new('DD_BearRig',arm_data);sc.collection.objects.link(arm);arm.show_in_front=True;arm_data.display_type='OCTAHEDRAL'
bpy.ops.object.select_all(action='DESELECT');arm.select_set(True);bpy.context.view_layer.objects.active=arm;bpy.ops.object.mode_set(mode='EDIT')
for name,(h,t,parent,connect,deform) in spec.items():
 b=arm_data.edit_bones.new(name);b.head=h;b.tail=t;b.use_deform=deform
 if parent:b.parent=arm_data.edit_bones[parent];b.use_connect=connect
bpy.ops.object.mode_set(mode='OBJECT');bpy.context.view_layer.update()
for n in spec:arm.pose.bones[n].rotation_mode='QUATERNION'
def sm(a,b,t):q=max(0,min(1,(t-a)/(b-a)));return q*q*(3-2*q)
def add(w,k,v):
 if v>1e-8:w[k]=w.get(k,0)+v
def torso_weights(y):
 # Smooth partitions with head and ears moving together.
 wh=1-sm(-.98,-.77,y);wn=(1-wh)*(1-sm(-.69,-.45,y));wp=(1-wh-wn)*sm(-.02,.27,y);ws=1-wh-wn-wp
 return {'head':wh,'neck':wn,'pelvis':wp,'spine':ws}
weights={};groups={n:o.vertex_groups.new(name=n)for n in spec if spec[n][4]}
for v in mesh.vertices:
 x,y,z=v.co;suf='L'if x>=0 else'R';kind='fore'if y<-.12 else'hind';w={}
 if v.index not in body:
  w[legs[(kind,suf)]['names'][2] if z<.18 else 'head']=1.0
 else:
  width=sm(.025,.10+.07*sm(.30,.55,z),abs(x));front=1-sm(-.24,.05,y);left=sm(-.07,.07,x)
  nearFore=1-sm(.15,.43,abs(y-(-.38-.12*sm(.42,.85,z))))
  nearHind=1-sm(.15,.43,abs(y-.40))
  shoulder=width*max(nearFore,nearHind)
  base=1-sm(.37,.79,z)
  blend=sm(.32,.54,z)
  limb=base*shoulder
  limb*=sm(-.92,-.71,y);limb=max(0,min(1,limb))
  for k,val in torso_weights(y).items():add(w,k,val*(1-limb))
  paw=1-sm(.11,.26,z);upper=(1-paw)*sm(.31,.52,z);lower=1-paw-upper
  for k,kw in [('fore',front),('hind',1-front)]:
   for side,sw in [('L',left),('R',1-left)]:
    names=legs[(k,side)]['names'];v0=limb*kw*sw
    add(w,names[0],v0*upper);add(w,names[1],v0*lower);add(w,names[2],v0*paw)
 weights[v.index]=w
# Smooth weights along actual connected mesh topology, never across separate eyes/claws.
adj=collections.defaultdict(list)
for e in mesh.edges:
 a,b=e.vertices
 if a in body and b in body:adj[a].append(b);adj[b].append(a)
for _ in range(14):
 nxt={}
 for i,w in weights.items():
  if i not in body or mesh.vertices[i].co.z<.10 or not adj[i]:nxt[i]=w;continue
  mix=.46*sm(.10,.30,mesh.vertices[i].co.z);nw={k:val*(1-mix)for k,val in w.items()}
  for j in adj[i]:
   for k,val in weights[j].items():add(nw,k,mix*val/len(adj[i]))
  nxt[i]=nw
 weights=nxt
for i,w in weights.items():
 w=dict(sorted(w.items(),key=lambda kv:-kv[1])[:4]);s=sum(w.values());assert s>0;w={k:v/s for k,v in w.items()}
 for k,val in w.items():groups[k].add([i],val,'REPLACE')
 weights[i]=w
assert len(weights)==len(mesh.vertices) and all(abs(sum(w.values())-1)<1e-6 and 1<=len(w)<=4 for w in weights.values())
o.parent=arm;o.matrix_parent_inverse=arm.matrix_world.inverted();mod=o.modifiers.new('DD Cosmetic Skin','ARMATURE');mod.object=arm;mod.use_deform_preserve_volume=True
# Keep bind mesh exactly at original world transform. Store actual rest edges for deformation checks.
rest=np.array([list(v.co)for v in mesh.vertices]);edges=np.array([tuple(e.vertices)for e in mesh.edges]);edgelens=np.linalg.norm(rest[edges[:,0]]-rest[edges[:,1]],axis=1);assert min(edgelens)>1e-10
for n in spec:arm.pose.bones[n].matrix_basis=Matrix.Identity(4)
bpy.context.view_layer.update()
def eval_coords():
 dep=bpy.context.evaluated_depsgraph_get();ev=o.evaluated_get(dep);tmp=ev.to_mesh();a=np.array([list(v.co)for v in tmp.vertices]);ev.to_mesh_clear();return a
resterr=float(np.max(np.abs(eval_coords()-rest)));assert resterr<2e-6,resterr
def absolute(name,h,t):
 rb=arm_data.bones[name];d0=(rb.tail_local-rb.head_local).normalized();d1=(t-h).normalized();q=d0.rotation_difference(d1)@rb.matrix_local.to_quaternion();mat=q.to_matrix().to_4x4();mat.translation=h;arm.pose.bones[name].matrix=mat;bpy.context.view_layer.update()
def solve(a,restA,restB,restC,target):
 l1=(restB-restA).length;l2=(restC-restB).length;delta=target-a;distance=delta.length;direction=delta.normalized();maxd=l1+l2-.001;mind=abs(l1-l2)+.001;d=max(mind,min(maxd,distance));c=a+direction*d
 rdir=(restC-restA).normalized();bend=restB-(restA+rdir*(restB-restA).dot(rdir));bend=bend-direction*bend.dot(direction);assert bend.length>1e-5;bend.normalize()
 along=(l1*l1-l2*l2+d*d)/(2*d);height=math.sqrt(max(0,l1*l1-along*along));b=a+direction*along+bend*height
 return b,c,abs(d-distance)
phase_offsets={('hind','L'):0.,('fore','L'):.75,('hind','R'):.50,('fore','R'):.25}
def pose(cycle,kind):
 walk=kind=='Walk';phase=cycle%1;bob=-.025-.010*(.5+.5*math.cos(4*math.pi*phase))if walk else .008*math.sin(2*math.pi*phase)
 shift=Vector((0,0,bob));rootH,rootT,*_=spec['root'];absolute('root',rootH,rootT)
 for n in ('pelvis','spine','neck'):
  h,t,*_=spec[n];absolute(n,h+shift,t+shift)
 h,t,*_=spec['head'];q=Quaternion(Vector((1,0,0)),.028*math.sin(4*math.pi*phase+.3)if walk else .025*math.sin(2*math.pi*phase))@Quaternion(Vector((0,0,1)),.012*math.sin(2*math.pi*phase)if walk else .045*math.sin(2*math.pi*phase))
 absolute('head',h+shift,h+shift+q@(t-h))
 feet={};maxclamp=0
 for key,leg in legs.items():
  names=leg['names'];a0,b0,c0,toe=leg['joints'];a=a0+shift;p=(phase+phase_offsets[key])%1;stance=p<.62
  if walk:
   stride=.40
   if stance:dy=-stride*.5+stride*(p/.62);z=0.
   else:
    u=(p-.62)/.38;ease=u*u*(3-2*u);dy=stride*.5-stride*ease;z=.085*math.sin(math.pi*u)**1.35
  else:dy=z=0.;stance=True
  target=c0+Vector((0,dy,z));b,c,clamp=solve(a,a0,b0,c0,target);maxclamp=max(maxclamp,clamp)
  absolute(names[0],a,b);absolute(names[1],b,c)
  roll=0 if stance else .055*math.sin(math.pi*(p-.62)/.38)
  tail=c+Quaternion(Vector((1,0,0)),roll)@(toe-c0);absolute(names[2],c,tail)
  feet[str(key)]=dict(stance=stance,target=list(target),actual=list(c),clamp=clamp)
 return feet,maxclamp
def build_action(name,kind,end):
 act=bpy.data.actions.new(name);arm.animation_data_create();arm.animation_data.action=act;metrics=[]
 for f in range(1,end+1):
  cycle=(f-1)/(end-1);sc.frame_set(f);feet,clamp=pose(cycle,kind)
  for n in spec:
   pb=arm.pose.bones[n];pb.keyframe_insert(data_path='location',frame=f,group=n);pb.keyframe_insert(data_path='rotation_quaternion',frame=f,group=n);pb.keyframe_insert(data_path='scale',frame=f,group=n)
  if f in (1,1+(end-1)//4,1+(end-1)//2,1+3*(end-1)//4,end):
   a=eval_coords();lens=np.linalg.norm(a[edges[:,0]]-a[edges[:,1]],axis=1);ratio=lens/edgelens
   metrics.append(dict(frame=f,feet=feet,maxClamp=clamp,minZ=float(a[:,2].min()),maxZ=float(a[:,2].max()),p95Stretch=float(np.percentile(ratio,95)),p99Stretch=float(np.percentile(ratio,99)),maxStretch=float(ratio.max()),minShrink=float(ratio.min()),edgesOver2=int((ratio>2).sum()),largeEdgesOver2=int(((ratio>2)&(edgelens>.004)).sum()),maxAbsDelta=float(np.max(np.abs(lens-edgelens))),worst=[dict(edge=list(map(int,edges[j])),length=float(edgelens[j]),stretch=float(ratio[j]),midpoint=list(map(float,(rest[edges[j][0]]+rest[edges[j][1]])*.5)))for j in np.argsort(ratio)[-8:]]))
 act.use_fake_user=True
 return act,metrics
sc.render.fps=30
walk,walk_audit=build_action('DD_Bear_Walk_InPlace','Walk',25)
idle,idle_audit=build_action('DD_Bear_Idle','Idle',61)
for r in walk_audit+idle_audit:
 print('DD_RIG_POSE',r['frame'],'z',r['minZ'],r['maxZ'],'clamp',r['maxClamp'],'stretch95',r['p95Stretch'],'99',r['p99Stretch'],'max',r['maxStretch'],'edges>2',r['edgesOver2'],'large>2',r['largeEdgesOver2'],'maxAbs',r['maxAbsDelta'],flush=True)
 assert r['minZ']>-.028 and r['maxClamp']<.027 and r['p99Stretch']<1.6 and r['largeEdgesOver2']<15 and r['maxAbsDelta']<.05,r
# Inspect actual skinned frames, not a drawn animation storyboard.
arm.animation_data.action=walk;sc.frame_start=1;sc.frame_end=25;cam=sc.camera;cam.data.ortho_scale=2.85;sc.render.resolution_x=1100;sc.render.resolution_y=740;sc.cycles.samples=16;target=Vector((0,-.25,.65))
for f,view,offset in [(1,'Side_01',Vector((1,0,.03))),(7,'Quarter_07',Vector((.85,-1,.16))),(13,'Side_13',Vector((1,0,.03))),(19,'Front_19',Vector((0,-1,.08)))]:
 sc.frame_set(f);bpy.context.view_layer.update();cam.location=target+offset*5;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();sc.render.filepath=str(O/f'DD_{view}.png');bpy.ops.render.render(write_still=True)
sc.frame_set(1);bpy.ops.object.select_all(action='DESELECT');arm.select_set(True);o.select_set(True);bpy.context.view_layer.objects.active=arm;blend=O/'Ravenwood_Bear_DD_Rig_V5.blend';bpy.ops.wm.save_as_mainfile(filepath=str(blend))
report=dict(sourceSHA256=sha(source),blendSHA256=sha(blend),vertices=len(mesh.vertices),triangles=len(mesh.loop_triangles),bones=list(spec),weightedVerts=len(weights),maxWeights=max(map(len,weights.values())),restMaxError=resterr,walkFrames=25,walkStanceFraction=.62,walkStanceTravelM=.40,nominalWalkSpeedMps=.40/(.8*.62),idleFrames=61,fps=30,walk=walk_audit,idle=idle_audit,visualOnly=True);(O/'DD_Rig_V5_Manifest.json').write_text(json.dumps(report,indent=2));print('DD_RIG_SOURCE_PASS',resterr,flush=True)
