"""Original BP note stake and obsolete field radio stand. No outside content, no light.
Pure geometry design audit: python Build_BP_Escape_Props.py --audit-only
Actual authoring after parent grants Blender slot: blender -b -t 2 --python-exit-code 1 --python this.py -- --out <fresh Saved/Props_Source/Candidate>
Coordinates in metres; authoring Blender +X is front, UE actual +X verified on import.
"""
import math, json, hashlib, random, sys, argparse
from pathlib import Path
from collections import Counter
P=Path(__file__).resolve().parent
R=random.Random(741982)
WOOD=(.15,.12,.085,1.); WHITE=(1.,1.,1.,1.)
NAMES=('SM_Escape_NoteStake','SM_Escape_RadioStand')
SLOTS=('LM_EscapeWood','LM_EscapeSurface')

def add(a,b):return tuple(x+y for x,y in zip(a,b))
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def mul(a,k):return tuple(x*k for x in a)
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def norm(a):return math.sqrt(dot(a,a))
def unit(a):return mul(a,1/norm(a))
def front_axis(p):u,v,z=p;return (-v,u,z)  # Blender +X = conceptual front -Y; UE expected X+, Y mirrored

def tint(base,amount=.13):
 k=R.uniform(1-amount,1+amount);return tuple(max(.018,min(.24,c*k)) for c in base[:3])+(1.,)

class Mesh:
 def __init__(self,name):self.name=name;self.v=[];self.f=[];self.uv=[];self.color=[];self.mat=[];self.smooth=[]
 def point(self,p,c):self.v.append(front_axis(p));self.color.append(c);return len(self.v)-1
 def face(self,ids,slot,smooth=False):
  ids=tuple(ids);assert len(ids)>=3 and len(set(ids))==len(ids)
  a,b,c=(self.v[i] for i in ids[:3]);n=unit(cross(sub(b,a),sub(c,a)));k=max(range(3),key=lambda j:abs(n[j]));a1,a2=[i for i in range(3) if i!=k]
  self.f.append(ids);self.uv.append([(self.v[i][a1]/.45,self.v[i][a2]/.45) for i in ids]);self.mat.append(slot);self.smooth.append(smooth)
 def rings(self,rings,slot,color,smooth=False):
  ids=[[self.point(p,WHITE if slot==0 else tint(color)) for p in ring] for ring in rings];n=len(ids[0]);assert all(len(r)==n for r in ids)
  self.face(ids[0][::-1],slot)
  for lo,hi in zip(ids,ids[1:]):
   for i in range(n):j=(i+1)%n;self.face((lo[i],lo[j],hi[j],hi[i]),slot,smooth)
  self.face(ids[-1],slot)
 def box(self,center,size,slot,color=WOOD,bevel=.004,lean=(0.,0.)):
  # Closed chamfered hex/rectangle body, not a perfect razor-edged solid block.
  x,y,z=center;rx,ry,rz=[q*.5 for q in size];b=min(bevel,rx*.33,ry*.33,rz*.33)
  if bevel<=0:
   rows=[[(x+dx+lean[0]*j,y+dy+lean[1]*j,z+zz) for dx,dy in ((-rx,-ry),(rx,-ry),(rx,ry),(-rx,ry))] for j,zz in enumerate((-rz,rz))]
   self.rings(rows,slot,color);return
  rows=[]
  for k,(zz,shrink) in enumerate(((-rz,b),(-rz+b,0),(rz-b,0),(rz,b))):
   hx,hy=rx-shrink,ry-shrink;d=min(b,hx*.3,hy*.3);u=x+lean[0]*k/3;v=y+lean[1]*k/3
   rows.append([(u+xx,v+yy,z+zz) for xx,yy in ((-hx+d,-hy),(hx-d,-hy),(hx,-hy+d),(hx,hy-d),(hx-d,hy),(-hx+d,hy),(-hx,hy-d),(-hx,-hy+d))])
  self.rings(rows,slot,color)
 def prism_xz(self,outline,back,front,color,slot=1):
  # outline CCW in x/z (normal -Y); front must be closer (-Y).
  assert front<back; rr=[[self.point((x,y,z),tint(color,.08)) for x,z in outline] for y in (back,front)];n=len(outline)
  self.face(rr[0][::-1],slot);self.face(rr[1],slot)
  for i in range(n):j=(i+1)%n;self.face((rr[0][i],rr[0][j],rr[1][j],rr[1][i]),slot)
 def tube(self,centers,radii,slot,color,n=8):
  rows=[]
  for i,(p,r) in enumerate(zip(centers,radii)):
   t=unit(sub(centers[min(i+1,len(centers)-1)],centers[max(0,i-1)]));ref=(1.,0.,0.) if abs(t[0])<.85 else (0.,1.,0.)
   u=unit(sub(ref,mul(t,dot(ref,t))));w=cross(t,u)
   rows.append([add(p,add(mul(u,r*math.cos(math.tau*j/n)),mul(w,r*math.sin(math.tau*j/n)))) for j in range(n)])
  self.rings(rows,slot,color,True)
 def bolt(self,x,y,z,r,color,depth=.009,n=8):
  self.tube([(x,y,z),(x,y-depth,z)],[r,r*.90],1,color,n)
 def triangles(self):
  return [(f[0],f[i],f[i+1],m) for f,m in zip(self.f,self.mat) for i in range(1,len(f)-1)]
 def audit(self,point,lim):
  ts=self.triangles();edge=Counter();orient=Counter()
  for f in self.f:
   for a,b in zip(f,f[1:]+f[:1]):key=tuple(sorted((a,b)));edge[key]+=1;orient[key]+=1 if a<b else -1
  assert set(edge.values())=={2} and set(orient.values())=={0},(self.name,'manifold winding',Counter(edge.values()),Counter(orient.values()))
  assert all(norm(cross(sub(self.v[b],self.v[a]),sub(self.v[c],self.v[a])))>1e-10 for a,b,c,m in ts)
  bounds=[[min(q[i] for q in self.v),max(q[i] for q in self.v)] for i in range(3)]
  assert bounds[2][0]>=-.035 and bounds[2][0]<-.005 and bounds[2][1]<=lim[2] and max(abs(x) for x in bounds[0])<=lim[0] and max(abs(x) for x in bounds[1])<=lim[1],bounds
  assert len(ts)<=900 and set(self.mat)=={0,1},(self.name,len(ts))
  # Compute frontmost surface intersection along +X to -X at authored interaction Y,Z.
  # For UE mirror Y, source query Y=-point.y, same X/Z. Project triangle onto Y/Z plane.
  y,z=-point[1]/100,point[2]/100;hits=[]
  for a,b,c,m in ts:
   A,B,C=[self.v[i] for i in (a,b,c)];den=(B[1]-A[1])*(C[2]-A[2])-(B[2]-A[2])*(C[1]-A[1])
   if abs(den)<1e-12:continue
   w=((y-A[1])*(C[2]-A[2])-(z-A[2])*(C[1]-A[1]))/den;q=((B[1]-A[1])*(z-A[2])-(B[2]-A[2])*(y-A[1]))/den
   if w>=-1e-8 and q>=-1e-8 and w+q<=1+1e-8:hits.append(((A[0]+w*(B[0]-A[0])+q*(C[0]-A[0]))*100,m))
  assert hits;hit,slot=max(hits);assert slot==1 and 0.3<point[0]-hit<5.0,(self.name,hit,point,slot)
  return dict(name=self.name,triangles=len(ts),vertices=len(self.v),faces=len(self.f),bounds_m=bounds,pivot=[0,0,0],collision=False,front_axis='UE +X',expected_ue_bounds_cm=[[bounds[0][0]*100,bounds[0][1]*100],[-bounds[1][1]*100,-bounds[1][0]*100],[bounds[2][0]*100,bounds[2][1]*100]],interaction_ue_cm=point,interaction_ray_front_hit_ue_x_cm=hit,interaction_ray_material=SLOTS[slot],materials=list(SLOTS),section_triangles={SLOTS[i]:sum(m==i for a,b,c,m in ts) for i in range(2)},closed_edges=len(edge))

# Note: narrow stake, warped plank, paper held under two oxidized fasteners.
# Blank illegible weathered lines (actual clue displayed by game journal, not tiny label).
M=Mesh(NAMES[0]);paper=(.18,.145,.096,1.);ink=(.040,.033,.024,1.);metal=(.045,.038,.030,1.)
M.box((0,.012,.543),(.083,.080,1.136),0,bevel=.004,lean=(.012,.003))
M.box((0,-.038,.987),(.366,.048,.252),0,bevel=.005,lean=(.005,.0))
M.box((-.076,.003,.910),(.13,.047,.048),0,bevel=.003)  # back short support brace
M.prism_xz([(-.133,.886),(.122,.891),(.130,.965),(.122,1.081),(-.122,1.077),(-.135,1.012)],-.063,-.068,paper)
# Dark graphite marks: irregular broken ruled lines and a directional sketch. No letter/number content.
for cx,zz,w,h in [(-.041,1.050,.144,.0038),(.004,1.036,.203,.0032),(-.023,1.022,.162,.0035),(.014,1.008,.182,.003),(-.031,.994,.139,.003),(-.020,.951,.154,.0034),(-.049,.937,.091,.0032)]:
 M.box((cx,-.069,zz),(w,.002,h),1,ink,bevel=0)
# A tiny drawn route arrow without a world direction encoded in the prop itself.
M.box((.063,-.070,.918),(.053,.002,.0035),1,ink,bevel=0)
M.prism_xz([(.081,.909),(.099,.918),(.081,.927)],-.069,-.071,ink)
for x,z in ((-.105,1.065),(.103,1.061)):
 M.bolt(x,-.068,z,.008,metal,.009,8)
# A few damp marks, represented by irregular matte patches, not emission or decals.
M.prism_xz([(-.125,.892),(-.092,.894),(-.098,.922),(-.119,.934)],-.0685,-.0695,(.108,.078,.045,1.))
note=M; note_meta=note.audit([9.,0.,100.],[.25,.25,1.25])

# Radio: low planted wooden stand, broad small support and a recognisable old field set.
# No live screen, glowing indicators, labels, or mission beacon. Painted dull case, knobs,
# recessed-looking dark dial, speaker grille, handle and bent whip antenna all physical.
M=Mesh(NAMES[1]);case=(.078,.087,.063,1.);trim=(.048,.052,.044,1.);dark=(.023,.026,.023,1.);dial=(.115,.107,.079,1.);rust=(.095,.055,.033,1.)
M.box((0,.018,.325),(.102,.103,.70),0,bevel=.004,lean=(-.005,.003))
M.box((0,.007,.680),(.435,.341,.056),0,bevel=.006)
M.box((0,.017,.625),(.235,.080,.061),0,bevel=0)
M.box((0,.017,.625),(.078,.209,.061),0,bevel=0)
# Main case bottom seats on platform top .708m. Front in conceptual -Y.
M.box((0,-.034,.807),(.347,.254,.198),1,case,bevel=.010)
M.box((0,-.165,.810),(.315,.018,.169),1,trim,bevel=0)
# central unlit tuning window: covers the exact interaction ray at z=.85, u=0.
M.box((0,-.177,.851),(.143,.014,.046),1,dark,bevel=0)
M.box((0,-.186,.851),(.121,.005,.033),1,dial,bevel=0)
# old analog tick marks dark, narrow, not readable numeric station labels.
for x in (-.045,-.030,-.015,.015,.030,.045):M.box((x,-.1895,.851),(.0018,.0018,.017),1,dark,bevel=0)
M.box((.012,-.190,.850),(.002,.002,.026),1,rust,bevel=0)
# speaker plate & slots below dial, right/left tactile knobs, black rubber switch.
M.box((-.057,-.177,.782),(.132,.009,.057),1,case,bevel=0)
for i in range(5):M.box((-.057,-.183,.762+i*.010),(.111,.003,.0052),1,dark,bevel=0)
for x,z,rad in ((.097,.785,.026),(.112,.850,.018),(-.123,.849,.016)):
 M.bolt(x,-.176,z,rad,trim,.021,12);M.bolt(x,-.197,z,rad*.63,case,.005,10)
for x,z in ((-.130,.744),(.130,.744),(-.143,.878),(.143,.878)):M.bolt(x,-.174,z,.005,rust,.006,6)
# Compact carry handle integral to top, distinct bent antenna near rear; no long pole.
M.tube([(-.062,.007,.902),(-.062,.008,.935),(-.043,.010,.951),(.040,.012,.951),(.061,.014,.932),(.061,.014,.902)],[.009,.008,.008,.008,.008,.009],1,trim,8)
M.tube([(.136,.068,.900),(.136,.069,.926),(.138,.075,.965),(.149,.079,1.031),(.128,.096,1.069)],[.008,.007,.005,.003,.0025],1,trim,7)
# A few worn corner marks, softly rust-colored, no chrome highlights.
M.box((-.145,-.169,.852),(.021,.004,.012),1,rust,bevel=0)
radio=M;radio_meta=radio.audit([20.,0.,85.],[.35,.35,1.10])

MESHES=(note,radio); meta={'version':'RAVENWOOD_BP_ESCAPE_PROPS_V1','assets':[note_meta,radio_meta]}

def author(out):
 import bpy
 assert out.is_relative_to(P) and out!=P and not out.exists();out.mkdir(parents=True)
 bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene;sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=1.0
 mats=[]
 for name,c in zip(SLOTS,(WOOD,(.09,.075,.050,1.))):m=bpy.data.materials.new(name);m.diffuse_color=c;m.roughness=.84;mats.append(m)
 for shape,record in zip(MESHES,meta['assets']):
  me=bpy.data.meshes.new(shape.name+'_Geometry');me.from_pydata(shape.v,[],shape.f);me.update();assert not me.validate(verbose=False)
  obj=bpy.data.objects.new(shape.name,me);sc.collection.objects.link(obj)
  for m in mats:me.materials.append(m)
  uv=me.uv_layers.new(name='SurfaceUV');col=me.color_attributes.new(name='Color',type='FLOAT_COLOR',domain='CORNER')
  for poly,coords,slot,smooth in zip(me.polygons,shape.uv,shape.mat,shape.smooth):
   poly.material_index=slot;poly.use_smooth=smooth
   for li,q in zip(poly.loop_indices,coords):uv.data[li].uv=q;col.data[li].color=shape.color[me.loops[li].vertex_index]
  me.calc_loop_triangles();assert len(me.loop_triangles)==record['triangles'] and all(poly.area>1e-11 for poly in me.polygons),shape.name
  assert len(me.uv_layers)==1 and len(me.materials)==2 and tuple(obj.location)==(0,0,0) and tuple(obj.scale)==(1,1,1)
  bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
  path=out/(shape.name+'.fbx');bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={'MESH'},apply_unit_scale=True,axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=False,path_mode='AUTO',colors_type='LINEAR')
  record['fbx_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
 bpy.ops.wm.save_as_mainfile(filepath=str(out/'Ravenwood_BP_Escape_Props.blend'),compress=True)
 meta['builder_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest();(out/'BP_Escape_Props_Manifest.json').write_text(json.dumps(meta,indent=2),encoding='utf-8');print('RAVENWOOD_BP_PROPS_READY',json.dumps(meta),flush=True)
if __name__=='__main__':
 if '--audit-only' in sys.argv:
  meta['portableGeometryOnly']=True;meta['builder_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(); print(json.dumps(meta,indent=2))
 else:
  p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);author(a.out.resolve())
