"""Standalone spruce-02 canopy variant for Ravenwood; source model preserved.
Run in Blender with --python this file; output only a distinct candidate folder.
"""
import bpy, math, random, json, struct
from math import sin, cos, pi
from mathutils import Vector
from pathlib import Path
# Script may be run from Saved during experimentation or from repository art folder.
project=next(p for p in Path(__file__).resolve().parents if (p/'Bear_or_man.uproject').is_file())
assert (project/'Bear_or_man.uproject').is_file(),project
art=project/'Game_Assets'/'07_Reference_Art'/'Spruce02_Refinement'
art.mkdir(exist_ok=True)
base=project/'Game_Assets'/'01_Ravenwood_Trees'/'Ravenwood_Trees.blend'
bpy.ops.wm.open_mainfile(filepath=str(base))
original=bpy.data.objects['SM_Shade_Spruce_02']
assert original.type=='MESH'
materials=list(original.data.materials)
assert len(materials)==2,(original.name,materials)
bm={'Spruce':materials[0]};fm={'Spruce':materials[1]}
trees=bpy.data.collections.new('Spruce02 - distinct drooping canopy');bpy.context.scene.collection.children.link(trees)
class Model:
 def __init__(self): self.v=[];self.f=[];self.uv=[];self.m=[]
 def face(self,ids,uv,m=0):
  self.f.append(tuple(ids));self.uv.append(uv);self.m.append(m)
 def tube(self,pts,rs,ns,rng,rough=.09):
  base=len(self.v); total=0; vs=[];phase=rng.uniform(0,6.28)
  for i,(p,r) in enumerate(zip(pts,rs)):
   axis=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
   ref=Vector((1,0,0)) if abs(axis.x)<.85 else Vector((0,1,0))
   aa=(ref-axis*ref.dot(axis)).normalized(); bb=axis.cross(aa)
   if i: total+=(p-pts[i-1]).length
   vs.append(total/2.5)
   for j in range(ns):
    ang=2*pi*j/ns
    rr=r*(1+rough*(.68*sin(3*ang+phase+i*.22)+.46*cos(7*ang+phase-i*.19)+rng.uniform(-.17,.17)))
    self.v.append(tuple(p+rr*(aa*cos(ang)+bb*sin(ang))))
  repeats=max(.75,rs[0]*2*pi/2.4)
  for i in range(len(pts)-1):
   c=base+i*ns
   for j in range(ns):
    k=(j+1)%ns; u=j*repeats/ns; U=(j+1)*repeats/ns
    self.face((c+j,c+k,c+ns+k,c+ns+j),[(u,vs[i]),(U,vs[i]),(U,vs[i+1]),(u,vs[i+1])])
  self.face(range(base+ns*(len(pts)-1),base+ns*len(pts)),[(.5,.5)]*ns)
  self.face(reversed(range(base,base+ns)),[(.5,.5)]*ns)
 def card(self,start,end,width,roll):
  tangent=(end-start).normalized(); flat=tangent.cross(Vector((0,0,1)))
  if flat.length<.05: flat=tangent.cross(Vector((1,0,0)))
  flat.normalize(); perp=tangent.cross(flat); side=flat*cos(roll)+perp*sin(roll)
  i=len(self.v)
  # two segments follow a subtly bowed twig; clipped corners keep overdraw in check.
  mid=start.lerp(end,.53)+perp*width*.075
  self.v += [tuple(start-.25*width*side),tuple(start+.25*width*side),tuple(mid-.50*width*side),tuple(mid+.50*width*side),tuple(end-.24*width*side),tuple(end+.24*width*side)]
  self.face([i,i+1,i+3,i+2],[(.25,0),(.75,0),(1,.53),(0,.53)],1)
  self.face([i+2,i+3,i+5,i+4],[(0,.53),(1,.53),(.74,1),(.26,1)],1)
 def obj(self,name,mats,c):
  me=bpy.data.meshes.new(name); me.from_pydata(self.v,[],self.f); me.update()
  for m in mats: me.materials.append(m)
  uv=me.uv_layers.new(name='UVMap')
  for p,co,ma in zip(me.polygons,self.uv,self.m):
   p.material_index=ma;p.use_smooth=ma==0
   for j,xy in zip(p.loop_indices,co): uv.data[j].uv=xy
  o=bpy.data.objects.new(name,me); c.objects.link(o);return o
def tree(name,h,spread,kind,seed,lean,rootr):
 rng=random.Random(seed); q=Model(); phase=rng.uniform(0,2*pi)
 def stem(t):
  return Vector((lean*t*t+.36*sin(t*7.1+phase)*t,.65*sin(t*4.7+phase)*t,h*t))
 pts=[stem(k/42) for k in range(43)]
 rs=[max(.018,rootr*(1-k/42)**.86)*(1+.53*math.exp(-k*.67)) for k in range(43)]
 q.tube(pts,rs,20,rng,.16)
 for j in range(9):
  a=j*2.4; dr=Vector((cos(a),sin(a),0)); length=rng.uniform(.75,2.05)
  op=Vector((0,0,.62)); ex=dr*length; q.tube([op,dr*length*.34+Vector((0,0,.38)),dr*length*.71+Vector((0,0,.11)),ex+Vector((0,0,-.08))],[rootr*.66,rootr*.42,rootr*.18,.018],8,rng,.21)
 dense=kind in ['Spruce','Fir']; dead=kind=='Deadwood'
 base=.255 if dense else (.30 if dead else .59)
 rings=28 if dense else (17 if dead else 21)
 def treebough(t,a,length,green):
  ori=stem(t); radial=Vector((cos(a),sin(a),0)); side=Vector((-sin(a),cos(a),0))
  drop=length*rng.uniform(-.24,.025) if dense else length*rng.uniform(.08,.30)
  end=ori+radial*length+side*length*rng.uniform(-.20,.20)+Vector((0,0,drop))
  b=[ori,ori.lerp(end,.26)+Vector((0,0,-length*.09)),ori.lerp(end,.62)+Vector((0,0,-length*.074)),end]
  r=max(.025,length*rng.uniform(.019,.032))
  q.tube(b,[r,r*.71,r*.40,.009],7 if green else 6,rng)
  twig_count=(7 if kind=='Fir' else 6) if green else 3
  for k in range(twig_count):
   u=.20+(k+rng.uniform(0,.35))*.70/twig_count; c=ori.lerp(end,u)+Vector((0,0,-length*.066*sin(pi*u)))
   for sg in ([-1,1] if green else [rng.choice([-1,1])]):
    wh=length*(1-u)*rng.uniform(.29,.64)*(1.14 if kind=='Fir' else 1.)
    reach=length*rng.uniform(.15,.28)*(1-u*.58)
    ex=c+side*(wh*sg)+radial*reach+Vector((0,0,rng.uniform(-.36,.30)*wh))
    if k%2==0 or k==1 or not green: q.tube([c,c.lerp(ex,.55)+Vector((0,0,-.085)),ex],[r*(1-u)*.40,r*.11,.007],5,rng)
    if green:
     shift=ex-c
     # Distinct overlapping, narrower needle sprays on the bowed branch.
     for a0,b0 in ((.22,.66),(.53,1.06)):
      st=c+shift*(a0+rng.uniform(-.045,.045))
      cap=c+shift*(b0+rng.uniform(-.04,.06))+radial*rng.uniform(.035,.12)*shift.length
      q.card(st,cap,shift.length*rng.uniform(.36,.53),rng.uniform(-.73,.78))
     if k%3==1:
      m=c.lerp(ex,rng.uniform(.50,.68)); e=ex+Vector((0,0,shift.length*rng.uniform(.04,.23)))
      q.card(m,e,shift.length*.37,rng.uniform(.67,1.44)*rng.choice([-1,1]))
  if green:
   for u in [.58,.79]:
    c=ori.lerp(end,u)+Vector((0,0,-length*.06*sin(pi*u)))
    e=end+radial*(length*.08)+Vector((0,0,length*rng.uniform(.014,.093)))
    q.card(c,e,length*(.32-u*.15),rng.uniform(-.48,.65))
 if not dead:
  for i in range(17 if dense else 18):
   t=.13+base*.83*rng.random(); t=min(t,base-.009)
   treebough(t,phase+i*2.399,rng.uniform(.37,2.16)*(1.05 if t>.5 else .78),False)
 for i in range(rings):
  t=base+(.973-base)*(i+.35)/rings + .009*sin(i*1.03+phase)
  if dead:
   count=rng.choice([1,1,2]); shape=(1-t)*1.45
  else:
   frac=(t-base)/(1-base)
   shape=(1-frac)**.82*(.88+.20*sin(frac*3.2)) if dense else (.49+.66*sin(pi*(.19+frac*.76)))*(1-frac)**.36
   count=(4 if i%4 in (0,1) else 3) if dense else (3 if i%3==0 else 2)
  for j in range(count):
   a=phase+i*2.399+j*2*pi/count+.58*sin(i*.88+phase)+.27*cos(i*2.13)+rng.uniform(-.32,.32)
   zt=max(.12,min(.985,t+rng.uniform(-.016,.016)))
   L=spread*shape*rng.uniform(.78,1.20)*(1+.25*cos(a-phase-.35*sin(i*.52)))
   if dead or rng.random()>.075:
    treebough(zt,a,L,not dead)
 if not dead:
  for i in range(9):
   t=.935+.007*i; a=i*2.40; dr=Vector((cos(a),sin(a),0))
   c=stem(t); e=c+dr*rng.uniform(.38,.85)+Vector((0,0,h*rng.uniform(.016,.044)))
   q.card(c,e,(e-c).length*.89,rng.uniform(-.8,1.4))
 bark= 'Spruce' if kind=='Fir' else kind
 o=q.obj(name,[bm[bark]]+([fm[kind]] if not dead else []),trees)
 o['Height_m']=round(max(v[2] for v in q.v),1);o['Crown']=kind;o['Pivot']='Base, Z up'
 o.data.calc_loop_triangles(); return o,len(o.data.loop_triangles)
specs=[
 ('SM_Raven_Pine_01',32.2,5.6,'Pine',52,.92,.44),
 ('SM_Raven_Pine_02',36.0,5.4,'Pine',169,-1.62,.49),
 ('SM_Shade_Spruce_01',30.7,6.9,'Spruce',31,.45,.52),
 ('SM_Shade_Spruce_02',34.8,7.2,'Spruce',83,-.75,.56),
 ('SM_Shade_Fir_01',29.6,7.8,'Fir',116,.74,.57),
 ('SM_Dead_Snag_01',26.8,4.2,'Deadwood',259,1.26,.62),
]


# Same scale and trunk base as the original spruce-02, distinct lower skirt.
spec=next(x for x in specs if x[0]=='SM_Shade_Spruce_02')
obj,count=tree('SM_Shade_Spruce_02_Canopy_Drooping',*spec[1:])
assert obj.location.length<.00001
assert [m.name for m in obj.data.materials]==[m.name for m in original.data.materials]
assert .96<obj.dimensions.z/original.dimensions.z<1.05,(obj.dimensions,original.dimensions)
assert max(obj.dimensions.x,obj.dimensions.y)<max(original.dimensions.x,original.dimensions.y)*1.25
assert 18000<count<47000,count
bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
fbx=art/'SM_Shade_Spruce_02_Canopy_Drooping.fbx'
bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={'MESH'},apply_unit_scale=True,axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False,path_mode='AUTO',bake_anim=False)
original.data.calc_loop_triangles()
print('RAVENWOOD_SPRUCE02_CANDIDATE',count,'original',len(original.data.loop_triangles),'new bounds',list(obj.dimensions),'old bounds',list(original.dimensions),flush=True)
# Two orthographic geometry comparisons, same physical scale; actual UE visuals separately tested.
w,h=900,640
pix=bytearray(bytes((27,23,20))*w*h)
palette=((173,184,194),(84,145,107))
def fill(poly,color):
    t=max(0,math.ceil(min(y for x,y in poly)));b=min(h,math.ceil(max(y for x,y in poly)))
    for y in range(t,b):
        xs=[]
        for (x1,y1),(x2,y2) in zip(poly,poly[1:]+poly[:1]):
            if min(y1,y2)<=y<max(y1,y2):xs.append(x1+(y-y1)*(x2-x1)/(y2-y1))
        xs.sort()
        for l,r in zip(xs[::2],xs[1::2]):
            l=max(0,math.ceil(l));r=min(w,math.ceil(r))
            if r>l:pix[(y*w+l)*3:(y*w+r)*3]=bytes(color)*(r-l)
for row,mesh in enumerate((original,obj)):
    xyz=[v.co for v in mesh.data.vertices]
    for col,angle in enumerate((20,110)):
        a=math.radians(angle);ca=cos(a);sa=sin(a);scale=8.15
        uv=[(225+450*col+(v.x*ca+v.y*sa)*scale,310+320*row-v.z*scale) for v in xyz]
        for index in (1,0):
            for f in mesh.data.polygons:
                if bool(f.material_index)==bool(index):fill([uv[j] for j in f.vertices],palette[index])
stride=(w*3+3)&~3
head=struct.pack('<2sIHHI',b'BM',54+stride*h,0,0,54)+struct.pack('<IiiHHIIiiII',40,w,-h,1,24,0,stride*h,2835,2835,0,0)
(project/'Saved'/'Spruce02_AG_Compare.bmp').write_bytes(head+b''.join(pix[y*w*3:(y+1)*w*3]+b'\0'*(stride-w*3) for y in range(h)))
# Save the candidate with the original reference in a new blend; never overwrite source.
scene=bpy.data.scenes.new('Spruce02 comparison');scene.collection.objects.link(obj)
ref=original.copy();ref.data=original.data;scene.collection.objects.link(ref);ref.location=Vector((-16,0,0));ref.rotation_euler=(0,0,0);ref.scale=(1,1,1)
obj.location=Vector((0,0,0))
bpy.context.window.scene=scene
for sc in list(bpy.data.scenes):
    if sc!=scene:bpy.data.scenes.remove(sc)
for o in list(bpy.data.objects):
    if o!=obj and o!=ref:bpy.data.objects.remove(o,do_unlink=True)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(art/'Spruce02_Drooping.blend'),compress=True)
print('RAVENWOOD_SPRUCE02_SOURCE_SAVED',fbx,flush=True)
