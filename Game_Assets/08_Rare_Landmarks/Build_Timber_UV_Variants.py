import bpy, math, random, json
from pathlib import Path
from mathutils import Vector
from math import sin,cos,pi
P=Path(r'G:\Bear_or_man_UE59\Game_Assets\08_Rare_Landmarks')/'Timber_UV_Variants'
P.mkdir(exist_ok=True)
(P/'FBX').mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.unit_settings.system='METRIC'
sc.unit_settings.scale_length=1
rng=random.Random(8926)
names=['LM_Bark','LM_WeatheredWood','LM_EndGrain','LM_Roof','LM_Moss','LM_Void']
cols=[(.16,.105,.068),(.20,.164,.122),(.29,.215,.132),(.092,.082,.07),(.12,.138,.068),(.016,.012,.008)]
mats=[]
for i,(name,col) in enumerate(zip(names,cols)):
 m=bpy.data.materials.new(name);m.diffuse_color=(*col,1);m.use_nodes=True
 n=m.node_tree.nodes;l=m.node_tree.links;bs=n.get('Principled BSDF');bs.inputs['Base Color'].default_value=(*col,1);bs.inputs['Roughness'].default_value=.84
 if i==0:
  maps=P.parent.parent/'04_Photoscans'
  for suffix in ('diffuse','nor_dx','rough'):
   tx=n.new('ShaderNodeTexImage');tx.image=bpy.data.images.load(str(maps/('pine_bark_'+suffix+'.jpg')),check_existing=True)
   if suffix=='diffuse':l.new(tx.outputs['Color'],bs.inputs['Base Color'])
   else:
    tx.image.colorspace_settings.name='Non-Color'
    if suffix=='rough':l.new(tx.outputs['Color'],bs.inputs['Roughness'])
    else:
     # Convert documented DirectX scan to OpenGL for Blender; UE keeps its native scan orientation.
     sep=n.new('ShaderNodeSeparateColor');comb=n.new('ShaderNodeCombineColor');inv=n.new('ShaderNodeMath');inv.operation='SUBTRACT';inv.inputs[0].default_value=1
     l.new(tx.outputs['Color'],sep.inputs[0]);l.new(sep.outputs['Red'],comb.inputs['Red']);l.new(sep.outputs['Green'],inv.inputs[1]);l.new(inv.outputs[0],comb.inputs['Green']);l.new(sep.outputs['Blue'],comb.inputs['Blue'])
     norm=n.new('ShaderNodeNormalMap');l.new(comb.outputs[0],norm.inputs['Color']);l.new(norm.outputs[0],bs.inputs['Normal'])
 elif i<5:
  tex=n.new('ShaderNodeTexCoord');scale=n.new('ShaderNodeVectorMath');scale.operation='MULTIPLY';scale.inputs[1].default_value=(2,33,1)
  noise=n.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=3.0
  l.new(tex.outputs['UV'],scale.inputs[0]);l.new(scale.outputs[0],noise.inputs['Vector'])
  ramp=n.new('ShaderNodeValToRGB')
  ramp.color_ramp.elements[0].color=(*(c*.48 for c in col),1)
  ramp.color_ramp.elements[1].color=(*(c*1.35 for c in col),1)
  l.new(noise.outputs['Fac'],ramp.inputs[0]);l.new(ramp.outputs[0],bs.inputs['Base Color'])
  bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.24;bump.inputs['Distance'].default_value=.022
  l.new(noise.outputs['Fac'],bump.inputs['Height']);l.new(bump.outputs[0],bs.inputs['Normal'])
 mats.append(m)
class Mesh:
 def __init__(self):self.v=[];self.f=[];self.u=[];self.m=[]
 def face(self,ids,uv,mat):
  self.f.append(tuple(ids));self.u.append(uv);self.m.append(mat)
 def member(self,a,b,width,depth=None,mat=1,sides=4,end=None):
  a,b=Vector(a),Vector(b);delta=b-a;axis=delta.normalized()
  guide=Vector((0,0,1)) if abs(axis.z)<.94 else Vector((0,1,0))
  v=axis.cross(guide).normalized();w=axis.cross(v).normalized()
  d=depth or width;k=len(self.v)
  for t,c in enumerate((a,b)):
   for i in range(sides):
    theta=(i+.5)*2*pi/sides
    factor=rng.uniform(.91,1.08) if sides>4 else 1.41421356
    self.v.append(c+v*(cos(theta)*width*.5*factor)+w*(sin(theta)*d*.5*factor))
  # Independent stable phase from geometry index; do not touch the geometry RNG.
  uv_rand=random.Random(137513 + k*2654435761 + int(abs(a.x+2*a.y+3*a.z)*200))
  u0=uv_rand.random();v0=uv_rand.uniform(-.24,.24)
  for i in range(sides):
   j=(i+1)%sides
   self.face((k+i,k+j,k+sides+j,k+sides+i),[(u0,v0+i/sides),(u0,v0+(i+1)/sides),(u0+delta.length/1.6,v0+(i+1)/sides),(u0+delta.length/1.6,v0+i/sides)],mat)
  for t in (0,1):
   ids=list(range(k+t*sides,k+(t+1)*sides))
   if t==0:ids.reverse()
   self.face(ids,[(.5+.45*cos((i+.5)*2*pi/sides),.5+.45*sin((i+.5)*2*pi/sides)) for i in (range(sides-1,-1,-1) if t==0 else range(sides))],mat if end is None else end)
 def obj(self,name):
  me=bpy.data.meshes.new(name);me.from_pydata(self.v,[],self.f);me.update()
  o=bpy.data.objects.new(name,me);sc.collection.objects.link(o)
  for m in mats:me.materials.append(m)
  uv=me.uv_layers.new(name='SurfaceUV')
  for poly,coords,slot in zip(me.polygons,self.u,self.m):
   poly.material_index=slot
   for li,co in zip(poly.loop_indices,coords):uv.data[li].uv=co
  return o
def bar(obj,a,b,w,d=None,mat=1):obj.member(a,b,w,d,mat)
def log(obj,a,b,d,mat=0):obj.member(a,b,d,d,mat,10,2)
def ramp(obj,a,b,across,depth,mat=3):
 a,b=Vector(a),Vector(b);side=Vector(across)*.5
 edge=[a-side,b-side,b+side,a+side]; k=len(obj.v)
 obj.v += edge+[v-Vector((0,0,depth)) for v in edge]
 U=[(0,0),((b-a).length,0),((b-a).length,1),(0,1)]
 obj.face([k,k+1,k+2,k+3],U,mat)
 obj.face([k+7,k+6,k+5,k+4],U,mat)
 for i in range(4):
  j=(i+1)%4;obj.face([k+j,k+i,k+i+4,k+j+4],[(0,0),(1,0),(1,1),(0,1)],mat)
def collision(name,center,dims):
 bpy.ops.mesh.primitive_cube_add(size=1,location=center);o=bpy.context.object;o.name=name;o.dimensions=dims
 bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 o.hide_render=True;o.display_type='WIRE';return o
def pack(name,mesh,boxes):
 o=mesh.obj(name); coll=[collision(f'UCX_{name}_{i:02}',p,d) for i,(p,d) in enumerate(boxes)]
 bpy.ops.object.select_all(action='DESELECT')
 for ob in [o,*coll]:ob.select_set(True)
 bpy.context.view_layer.objects.active=o
 bpy.ops.export_scene.fbx(filepath=str(P/'FBX'/f'{name}.fbx'),use_selection=True,object_types={'MESH'},apply_unit_scale=True,axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=False,path_mode='AUTO')
 o.data.calc_loop_triangles()
 meta=dict(name=name, triangles=len(o.data.loop_triangles), dimensions_m=list(o.dimensions),origin=list(o.location),materials=names,collision_m=boxes)
 print('LANDMARK_READY',json.dumps(meta),flush=True)
 return o,coll,meta
m=Mesh()
for n in range(13):
 z=.22+n*.226
 for side in (-1,1):
  y=side*2.15+.022*sin(n*1.6)
  spans=[(-3.13,3.13)]
  if side<0 and z<2.1:spans=[(-3.13,-1.31),(-.21,3.13)]
  for a,b in spans:log(m,(a,y,z),(b,y+.027*sin(n),z+.025*sin(n*.79)),rng.uniform(.24,.29))
  x=side*2.84+.023*sin(n*1.17)
  log(m,(x,-2.49,z+.10),(x+.019*sin(n),2.50,z+.105),rng.uniform(.235,.285))
# Recessed, boarded door and shutter; no emissive surfaces.
for i in range(7):
 x=-1.24+i*.154;bar(m,(x,-2.105,.10),(x+.024*sin(i),-2.105,2.13),.145,.080,1)
for x,zl,zh in [(-1.30,.08,2.27),(-.17,.08,2.27),(1.24,1.18,2.15),(2.14,1.18,2.15)]:
 bar(m,(x,-2.31,zl),(x+.016,-2.31,zh),.12,.14,1)
for z in (1.20,2.13):bar(m,(1.18,-2.32,z),(2.21,-2.32,z+.025),.13,.14,1)
for i in range(6):
 x=1.27+.14*i;bar(m,(x,-2.405-(.031 if i==4 else 0),1.13+(.28 if i==4 else 0)),(x+.035*sin(i*1.3),-2.405,2.17),.123,.067,1)
bar(m,(1.19,-2.466,1.25),(2.24,-2.466,2.02),.085,.10,2)
bar(m,(-1.33,-2.25,2.22),(-.13,-2.25,2.22),.15,.22,1)
bar(m,(-1.46,-2.44,.18),(.05,-2.44,.17),.39,.18,2)
# Front and rear gable cladding; weathered gray shingles split by small variations.
for i in range(13):
 y=-2.13+i*.355; top=4.34-1.42*abs(y)/2.58
 for x in (-2.85,2.85):bar(m,(x,y,2.92),(x,y,top),.09,.36,1)
for sign in (-1,1):
 for row in range(7):
  y0=sign*(.01+row*.379); y1=sign*(.01+(row+1)*.379+.08)
  za=4.43-(abs(y0)/2.70)*1.46; zb=4.43-(abs(y1)/2.70)*1.46
  for i in range(17):
   x=-3.27+i*.397+(.07 if row%2 else 0)+rng.uniform(-.026,.018)
   tilt=rng.uniform(-.032,.023)
   if row>=5 and i==15 and sign>0 and rng.random()<.54:continue
   ramp(m,(x,y0,za+tilt),(x+rng.uniform(-.02,.02),y1,zb+tilt),(.408 if sign<0 else -.408,0,0),.052,3)
 for x in (-3.38,3.37):bar(m,(x,0,4.42),(x,sign*2.75,2.90),.14,.20,1)
 for i in range(9):
  x=rng.uniform(-3.18,3.18);y=sign*rng.uniform(1.7,2.5)
  z=4.454-abs(y)*1.46/2.70;ramp(m,(x,y,z),(x+.05,y+sign*.16,z-.077),(.18*sign,0,0),.015,4)
bar(m,(-3.38,0,4.465),(3.4,.035,4.493),.16,.13,1)
# A shallow metal-dark chimney cap and tilted wood stack are silhouettes, not interactables.
bar(m,(1.06,1.08,3.73),(1.04,1.08,4.72),.46,.46,5)
bar(m,(.74,1.08,4.72),(1.36,1.08,4.73),.59,.07,3)
for i in range(5):log(m,(-2.39+i*.18,-2.49,.14+(i%2)*.13),(-2.38+i*.18,-3.04,.13+(i%2)*.13),.17,0)
cabin,cc,mc=pack('SM_Raven_AbandonedCabin',m,[((0,0,1.46),(5.93,4.54,2.92))])
m=Mesh()
feet=[(1.56,1.50,0),(-1.57,1.49,0),(-1.50,-1.51,0),(1.55,-1.54,0)]
head=[(1.05,1.07,5.67),(-.99,1.04,5.62),(-1.06,-.99,5.61),(1.035,-1.04,5.68)]
for f,t in zip(feet,head):log(m,f,t,.26)
for i in range(4):
 j=(i+1)%4
 def at(ix,t):return Vector(feet[ix]).lerp(Vector(head[ix]),t)
 bar(m,at(i,.21),at(j,.82),.12,.13,1)
 bar(m,at(j,.33),at(i,.76),.105,.10,1)
 bar(m,at(i,.25),at(j,.25),.145,.145,0)
 bar(m,at(i,.97),at(j,.97),.17,.21,1)
for i in range(12):
 x=-1.29+i*.231+ rng.uniform(-.011,.011)
 bar(m,(x,-1.41,5.61),(x,1.34,5.63+rng.uniform(-.022,.023)),.218,.084,1)
for sign in (-1,1):
 for y in (-1.25,1.22):bar(m,(sign*1.19,y,5.65),(sign*1.14,y,7.88+rng.uniform(-.03,.02)),.17,.15,1)
 for i in range(5):
  k=-1.15+i*.52
  bar(m,(sign*1.20,k,5.68),(sign*1.20,k,6.45+rng.uniform(-.12,.14)),.10,.44,1)
  if sign>0 and i in (0,2,4):bar(m,(k,1.25,5.68),(k,1.25,6.53+rng.uniform(-.08,.12)),.11,.43,1)
 bar(m,(sign*1.22,-1.28,6.49),(sign*1.22,1.29,6.52),.14,.13,1)
# Lean-to of split boards with a missing edge plank.
for i in range(14):
 x=-1.56+i*.236
 if i==13:continue
 ramp(m,(x,-1.53,7.74),(x,1.53,8.17),(.224,0,0),.068,3)
for y in (-1.46,.15,1.46):bar(m,(-1.61,y,7.91+.14*y),(1.61,y,7.91+.14*y),.15,.15,1)
# Ladder is scenery. Legs and deck collisions are separate convex primitives.
for x in (-.38,.36):bar(m,(x,-2.94,.04),(x+.08,-1.12,5.83),.105,.102,1)
for i in range(16):
 if i==12:continue
 z=.35+i*.33; y=-2.94+1.82*z/5.83
 bar(m,(-.39+.08*z/5.83,y,z),(.39+.08*z/5.83,y,z+.03*sin(i)),.08,.076,2)
boxes=[(((f[0]+t[0])*.5,(f[1]+t[1])*.5,2.77),(.47,.47,5.55)) for f,t in zip(feet,head)]
boxes.append(((0,0,5.57),(2.7,2.7,.16)))
tower,tc,mt=pack('SM_Raven_HunterWatchtower',m,boxes)
for ob in [tower,*tc]:ob.location.x+=10
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(P/'Ravenwood_Rare_Landmarks.blend'))
(P/'Landmarks.json').write_text(json.dumps([mc,mt],indent=2),encoding='utf-8')
