"""Original isolated cold campfire trace. No flame, ash plane, glow, blood or path.
Run only after approved Blender slot: blender -b -t 2 --python-exit-code 1 --python this.py.
Outputs only this Saved audit directory, no production changes; no render.
"""
import bpy,math,random,json,hashlib
from mathutils import Vector,Matrix
from pathlib import Path
P=Path(__file__).resolve().parent
R=random.Random(741639)
bpy.ops.wm.read_factory_settings(use_empty=True)
V=[];F=[];UV=[];COL=[];MAT=[]
WHITE=(1.,1.,1.,1.)
def vertex(q,c=WHITE):V.append(tuple(q));COL.append(c);return len(V)-1
def poly(ids,uv,mat):assert len(ids)==len(uv);F.append(tuple(ids));UV.append(uv);MAT.append(mat)
def planar(ids,mat,scale=.35):
 a,b,c=(Vector(V[i]) for i in ids[:3]);n=(b-a).cross(c-a).normalized();k=max(range(3),key=lambda j:abs(n[j]));axes=[i for i in range(3) if i!=k]
 poly(ids,[(V[j][axes[0]]/scale,V[j][axes[1]]/scale) for j in ids],mat)
# Irregular 80-triangle closed stones (single subdivided icosahedron).
phi=(1+math.sqrt(5))/2
base=[(-1,phi,0),(1,phi,0),(-1,-phi,0),(1,-phi,0),(0,-1,phi),(0,1,phi),(0,-1,-phi),(0,1,-phi),(phi,0,-1),(phi,0,1),(-phi,0,-1),(-phi,0,1)]
faces=[(0,11,5),(0,5,1),(0,1,7),(0,7,10),(0,10,11),(1,5,9),(5,11,4),(11,10,2),(10,7,6),(7,1,8),(3,9,4),(3,4,2),(3,2,6),(3,6,8),(3,8,9),(4,9,5),(2,4,11),(6,2,10),(8,6,7),(9,8,1)]
sv=[Vector(x).normalized() for x in base];mid={};sf=[]
def middle(a,b):
 k=tuple(sorted((a,b)))
 if k not in mid:mid[k]=len(sv);sv.append((sv[a]+sv[b]).normalized())
 return mid[k]
for a,b,c in faces:
 x,y,z=middle(a,b),middle(b,c),middle(c,a);sf.extend([(a,x,z),(b,y,x),(c,z,y),(x,y,z)])
# Imperfect broken arc, two absent stones; no near-perfect circle.
STONE_SPEC=[(-32,.49,.15,.105,.095),(23,.54,.17,.12,.105),(83,.52,.13,.105,.08),(151,.47,.16,.12,.10),(218,.54,.12,.09,.08),(278,.48,.14,.10,.09)]
for ang,dist,rx,ry,rz in STONE_SPEC:
 a=math.radians(ang);center=Vector((math.cos(a)*dist,math.sin(a)*dist,0));rot=Matrix.Rotation(a+R.uniform(-.6,.6),3,'Z');pts=[]
 for q in sv:
  k=R.uniform(.84,1.13);loc=rot@Vector((q.x*rx*k,q.y*ry*k,q.z*rz*k));pts.append(loc)
 zoff=-min(q.z for q in pts)-.009
 ids=[vertex(center+q+Vector((0,0,zoff))) for q in pts]
 for tri in sf:planar([ids[j] for j in tri],0,.31)
# Broken charcoal sticks resting at slightly different lean/angle. Irregular
# jagged tapered rings, no straight cloned poles or fresh bright cut ends.
def charstick(points,radii,sides=7):
 ids=[];plen=[0.]
 for i,p in enumerate(points):
  p=Vector(p)
  if i:plen.append(plen[-1]+(p-Vector(points[i-1])).length)
  along=(Vector(points[min(i+1,len(points)-1)])-Vector(points[max(i-1,0)])).normalized();side=along.cross(Vector((0,0,1))).normalized();up=along.cross(side).normalized()
  ring=[]
  for j in range(sides):
   a=2*math.pi*j/sides;rad=radii[i]*R.uniform(.84,1.15);v=p+side*(rad*math.cos(a))+up*(rad*math.sin(a))
   if i in (0,len(points)-1):v+=along*R.uniform(-.014,.014)
   ring.append(vertex(v))
  ids.append(ring)
 for i in range(len(ids)-1):
  for j in range(sides):
   k=(j+1)%sides;a,b,c,d=ids[i][j],ids[i][k],ids[i+1][k],ids[i+1][j];u0,u1=plen[i]/.18,plen[i+1]/.18;v0,v1=j/sides,(j+1)/sides
   poly((a,b,c),[(u0,v0),(u0,v1),(u1,v1)],1);poly((a,c,d),[(u0,v0),(u1,v1),(u1,v0)],1)
 for ring in (ids[0][::-1],ids[-1]):
  for j in range(1,len(ring)-1):planar([ring[0],ring[j],ring[j+1]],1,.09)
charstick([(-.30,-.24,.037),(-.12,-.11,.048),(.06,.06,.062),(.24,.23,.043)],[.034,.031,.026,.017])
charstick([(.29,-.20,.029),(.12,-.07,.041),(-.02,.08,.056),(-.18,.21,.036)],[.027,.023,.022,.012])
charstick([(-.21,.12,.037),(-.05,.10,.058),(.12,.15,.045)],[.024,.019,.013],6)
charstick([(.05,.13,.045),(.10,.24,.048),(.08,.31,.023)],[.012,.011,.006],5)
# Small dark char chunks; no flat decal or ash disk that clips terrain.
for _ in range(6):
 x,y=R.uniform(-.26,.26),R.uniform(-.25,.25);rx,ry,rz=R.uniform(.022,.048),R.uniform(.019,.043),R.uniform(.016,.03)
 a=vertex((x-rx,y,0.001));b=vertex((x,y-ry,0.001));c=vertex((x+rx,y,0.001));d=vertex((x,y+ry,0.001));e=vertex((x+R.uniform(-.01,.01),y,rz));f=vertex((x,y,-.007))
 for tri in ((a,b,e),(b,c,e),(c,d,e),(d,a,e),(b,a,f),(c,b,f),(d,c,f),(a,d,f)):planar(tri,1,.08)
# Dented, dull oxidized tin cup tipped over at edge. Sparse vertex color aging,
# no shiny chrome or lettering. Double-walled rim and recessed real interior.
start=len(V);N=16
rot=Matrix.Rotation(math.radians(69),3,'X')@Matrix.Rotation(math.radians(-18),3,'Z')
def tin_color(j,k):
 noise=.5+.5*math.sin(j*1.72+k*2.15+.6*math.sin(j*3.1)); rust=(.059,.028,.016); steel=(.105,.118,.112);mix=max(0.,min(1.,(noise-.28)/.68));return tuple(rust[i]*(1-mix)+steel[i]*mix for i in range(3))+(1.,)
rings=[]
for k,(z,r) in enumerate([(0,.041),(.068,.045),(.091,.046),(.091,.041),(.066,.040),(.007,.036)]):
 ids=[]
 for j in range(N):
  a=2*math.pi*j/N;dent=1.-.15*max(0.,math.cos(a-1.6))**5;zz=z+(.003*math.sin(3*a+1.1) if k in (2,3) else .001*math.sin(2*a))
  ids.append(vertex(rot@Vector((r*dent*math.cos(a),r*math.sin(a),zz)),tin_color(j,k)))
 rings.append(ids)
for k in range(len(rings)-1):
 for j in range(N):
  q=(j+1)%N;planar([rings[k][j],rings[k][q],rings[k+1][q]],2,.11);planar([rings[k][j],rings[k+1][q],rings[k+1][j]],2,.11)
for ring in (rings[0][::-1],rings[-1]):
 for j in range(1,N-1):planar([ring[0],ring[j],ring[j+1]],2,.11)
# A thin bent C-shaped handle welded at two points, no floating separate loop.
handle=[];centers=[(.038,0,.026),(.058,.002,.023),(.071,.006,.034),(.073,.005,.054),(.059,.001,.071),(.041,0,.074)]
for k,p in enumerate(centers):
 p=Vector(p);axis=(Vector(centers[min(k+1,len(centers)-1)])-Vector(centers[max(0,k-1)])).normalized();side=axis.cross(Vector((0,1,0))).normalized();up=axis.cross(side).normalized();row=[]
 for j in range(5):
  a=2*math.pi*j/5;row.append(vertex(rot@(p+side*(.0032*math.cos(a))+up*(.0032*math.sin(a))),tin_color(j,k)))
 handle.append(row)
for k in range(len(handle)-1):
 for j in range(5):q=(j+1)%5;planar([handle[k][j],handle[k][q],handle[k+1][q]],2,.06);planar([handle[k][j],handle[k+1][q],handle[k+1][j]],2,.06)
for ring in (handle[0][::-1],handle[-1]):
 for j in range(1,len(ring)-1):planar([ring[0],ring[j],ring[j+1]],2,.06)
zoff=-min(V[i][2] for i in range(start,len(V)))-.004
for i in range(start,len(V)):x,y,z=V[i];V[i]=(x+.54,y-.26,z+zoff)
# Single origin-zero composite; three opaque materials later bound from UE.
me=bpy.data.meshes.new('Raven_ColdCampTrace_Geometry');me.from_pydata(V,[],F);me.update()
obj=bpy.data.objects.new('SM_Raven_ColdCampTrace',me);bpy.context.scene.collection.objects.link(obj)
for name,color in [('LM_ColdStone',(.16,.18,.17,1)),('LM_CharredWood',(.03,.026,.023,1)),('LM_OxidizedTin',(.075,.064,.053,1))]:
 m=bpy.data.materials.new(name);m.diffuse_color=color;me.materials.append(m)
uv=me.uv_layers.new(name='SurfaceUV');col=me.color_attributes.new(name='Color',type='FLOAT_COLOR',domain='CORNER')
for poly,coords,slot in zip(me.polygons,UV,MAT):
 poly.material_index=slot;poly.use_smooth=(slot!=0)
 for li,q in zip(poly.loop_indices,coords):uv.data[li].uv=q;col.data[li].color=COL[me.loops[li].vertex_index]
assert not me.validate(verbose=False);me.calc_loop_triangles();assert all(poly.area>1e-8 for poly in me.polygons)
assert len(me.loop_triangles)<1000 and len(me.materials)==3 and len(me.uv_layers)==1
# Closed manifold pieces, no degenerate geometry. Shared cap edges must have 2 faces.
from collections import Counter
edges=Counter(tuple(sorted((f[i],f[(i+1)%len(f)]))) for f in F for i in range(len(f)))
assert set(edges.values())=={2},Counter(edges.values())
bounds=[[min(v[i] for v in V),max(v[i] for v in V)] for i in range(3)]
assert bounds[2][0]>-.06 and bounds[2][1]<.26 and max(bounds[0][1]-bounds[0][0],bounds[1][1]-bounds[1][0])<1.6,bounds
bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
fbx=P/(obj.name+'.fbx');bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={'MESH'},apply_unit_scale=True,axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=False,path_mode='AUTO',colors_type='LINEAR')
bpy.ops.wm.save_as_mainfile(filepath=str(P/'Ravenwood_ColdCampTrace.blend'),compress=True)
meta=dict(name=obj.name,triangles=len(me.loop_triangles),vertices=len(V),bounds_m=bounds,materials=[m.name for m in me.materials],slot_triangles={me.materials[i].name:sum(1 for p in me.loop_triangles if me.polygons[p.polygon_index].material_index==i) for i in range(3)},collision='none',fbx_sha256=hashlib.sha256(fbx.read_bytes()).hexdigest())
(P/'ColdCampTrace_Manifest.json').write_text(json.dumps(meta,indent=2));print('RAVENWOOD_COLD_CAMP_READY',json.dumps(meta))
