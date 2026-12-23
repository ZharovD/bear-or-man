import bpy,sys,os,math,bmesh,json,zipfile
from mathutils import Vector
from math import sin,cos,pi
out=sys.argv[sys.argv.index('--')+1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.name='Pinewatch | Character cast'
sc.unit_settings.system='METRIC'
def mat(n,c):
 m=bpy.data.materials.new(n);m.diffuse_color=(*c,1);m.use_nodes=True
 p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*c,1);p.inputs['Roughness'].default_value=.82
 return m
hide=mat('Boot leather',(.063,.039,.026))
sole=mat('Boot sole',(.028,.021,.017))
brass=mat('Old brass',(.63,.35,.13))
eye=mat('Ink',(.019,.013,.01))
white=mat('Warm ivory',(.76,.64,.48))
parts=[]
def finish(o,n,m):
 o.name=n;o.data.materials.append(m);parts.append(o);return o
def mesh(n,v,faces,m):
 d=bpy.data.meshes.new(n);d.from_pydata(v,[],faces);d.update()
 o=bpy.data.objects.new(n,d);sc.collection.objects.link(o);return finish(o,n,m)
def ell(n,p,s,m,sub=2):
 bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub,radius=1,location=p)
 o=bpy.context.object;o.scale=s;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 return finish(o,n,m)
def box(n,p,sz,m,b=.008,rot=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=p)
 o=bpy.context.object;o.scale=sz;o.rotation_euler.y=rot;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 if b:
  be=o.modifiers.new('Facet','BEVEL');be.width=b;be.segments=1;bpy.ops.object.modifier_apply(modifier=be.name)
 return finish(o,n,m)
def loft(n,rs,m,N=12):
 v=[]
 for x,y,z,rx,ry in rs:
  v.extend([(x+rx*sin(2*pi*i/N),y-ry*cos(2*pi*i/N),z) for i in range(N)])
 f=[tuple(reversed(range(N)))]
 for j in range(len(rs)-1):
  a=j*N;b=a+N
  f.extend([(a+i,a+(i+1)%N,b+(i+1)%N,b+i) for i in range(N)])
 f.append(tuple(range(len(v)-N,len(v))))
 return mesh(n,v,f,m)
def lim(n,rows,m,N=10):
 v=[]
 for j,(p,rx,ry) in enumerate(rows):
  a=Vector(rows[max(j-1,0)][0]); b=Vector(rows[min(j+1,len(rows)-1)][0])
  q=(b-a).to_track_quat('Z','Y')
  for i in range(N):v.append(Vector(p)+q@Vector((rx*cos(2*pi*i/N),ry*sin(2*pi*i/N),0)))
 f=[tuple(reversed(range(N)))]
 for j in range(len(rows)-1):
  a=j*N;b=a+N
  f.extend([(a+i,a+(i+1)%N,b+(i+1)%N,b+i) for i in range(N)])
 f.append(tuple(range(len(v)-N,len(v))))
 return mesh(n,v,f,m)
def joined(n):
 bpy.ops.object.select_all(action='DESELECT')
 for p in parts:p.select_set(True)
 bpy.context.view_layer.objects.active=parts[0];bpy.ops.object.join()
 o=bpy.context.object;o.name=n;o.data.name=n+'_Mesh'
 bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
 bm=bmesh.new();bm.from_mesh(o.data);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(o.data);bm.free()
 bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.uv.smart_project(island_margin=.009);bpy.ops.object.mode_set(mode='OBJECT')
 return o
def make(id,H,chest,belly,hip,depth,leg,hw,kind,palette):
 parts.clear()
 skin,cloth,lining,pants,hair,accent=[mat(id+' '+k,v) for k,v in zip(['skin','jacket','trim','pants','hair','accent'],palette)]
 base=leg*H
 top=H-.28
 Y=depth
 loft('Fitted jacket',[(0,0,base-.034,hip*.97,Y*.91),(0,0,base+.050,belly,Y),(0,.006,top-.10,chest,Y*.86),(0,.012,top-.037,chest*.92,Y*.80),(0,.014,top+.011,.104,.085)],cloth)
 loft('Trouser hips',[(0,.009,base-.128,hip*.88,Y*.76),(0,.006,base-.045,hip,Y*.87),(0,.002,base+.01,hip*.96,Y*.91)],pants)
 loft('Worn belt',[(0,0,base-.028,hip*1.03,Y*.97),(0,0,base+.006,belly*1.026,Y*1.02)],hide)
 box('Belt buckle',(0,-Y-.007,base-.007),(.054,.020,.034),brass,.005)
 box('Buckle inset',(0,-Y-.018,base-.007),(.027,.005,.014),hide,.001)
 loft('High collar',[(0,.014,top-.025,.105,.094),(0,.014,top+.043,.075,.069)],lining)
 ell('Neck',(0,.017,top+.045),(.062,.066,.087),skin)
 hw=hw;hd=.094 if kind=='woman' else .102
 Z=H-.133
 loft('Face',[(0,-.013,Z-.110,hw*.53,hd*.62),(0,-.008,Z-.083,hw*.81,hd*.82),(0,-.007,Z-.043,hw*.98,hd*.96),(0,.004,Z+.002,hw,hd),(0,.010,Z+.061,hw*.93,hd*.94),(0,.013,Z+.099,hw*.69,hd*.70),(0,.017,Z+.107,hw*.34,hd*.48)],skin,12)
 for s in (-1,1):
  ell('Ear',(s*hw*.96,.004,Z-.009),(.021,.017,.031),skin,1)
  ell('Upper eyelid',(s*.039,-.093,Z+.001),(.020,.010,.0087),hair,1)
  ell('Eye',(s*.039,-.100,Z-.004),(.012,.006,.007),white,1)
  ell('Iris',(s*.039,-.104,Z-.004),(.0061,.0036,.0057),eye,1)
  b=box('Eyebrow',(s*.039,-.097,Z+.014),(.030,.010,.0075),hair,.002,-s*.13)
 ell('Nose',(0,-.098,Z-.023),(.025,.028,.034),skin,1)
 lip=mat(id+' lips',tuple(c*.66 for c in palette[0]))
 ell('Mouth',(0,-.092,Z-.060),(.023,.007,.004),lip,1)
 if kind=='heavy':
  loft('Full square beard',[(0,-.019,Z-.130,hw*.55,.062),(0,-.007,Z-.119,hw*.82,.082),(0,-.007,Z-.070,hw*.92,.082),(0,.007,Z-.037,hw*.90,.077)],hair)
  for s in (-1,1):ell('Moustache',(s*.021,-.103,Z-.053),(.027,.014,.014),hair,1)
  loft('Knitted cap',[(0,.011,Z+.048,hw*1.1,.105),(0,.012,Z+.078,hw*1.10,.107),(0,.018,Z+.121,hw*.87,.086),(0,.021,Z+.142,hw*.55,.059)],lining)
  loft('Cap turned hem',[(0,.009,Z+.043,hw*1.14,.109),(0,.009,Z+.072,hw*1.15,.11)],accent)
 else:
  loft('Faceted hair cap',[(0,.021,Z+.052,hw*1.05,.094),(0,.017,Z+.080,hw*1.07,.102),(0,.020,Z+.119,hw*.83,.084),(0,.026,Z+.136,hw*.40,.049)],hair)
  for s in (-1,1):
   ell('Temple hair',(s*hw*.89,.027,Z+.043),(.022,.067,.053),hair)
  if kind=='woman':
   ell('Hair nape',(0,.053,Z-.007),(hw*.91,.069,.096),hair)
   tail=[((-.058,.075,Z+.032),.047,.042),((-.082,.093,Z-.052),.046,.043),((-.088,.083,Z-.128),.036,.036),((-.077,.045,Z-.198),.016,.025)]
   lim('Low side braid',tail,hair,8)
   ell('Hair tie',(-.082,.054,Z-.181),(.023,.026,.014),accent,1)
   for i in range(4):
    x=-.059+i*.030
    o=ell('Swept fringe',(x,-.070+i*.004,Z+.059+i*.010),(.050,.034,.022),hair)
    o.rotation_euler.y=-.32
   for s in (-1,1):ell('Brass earring',(s*hw*.985,-.005,Z-.036),(.009,.009,.014),brass,1)
  else:
   if kind=='tall':
    for i in range(3):ell('Brush-up hair',(-.040+i*.039,-.025+i*.010,Z+.110+i*.006),(.046,.070,.041),hair,1)
   else:
    ell('Side-swept forelock',(.035,-.054,Z+.079),(.067,.051,.041),hair)
    for s in (-1,1):ell('Sideburn',(s*.079,-.027,Z-.016),(.013,.025,.038),hair,1)
 shoulder=chest*.92
 for s in (-1,1):
  upper=chest*.27 if kind=='heavy' else chest*.28
  fore=upper*.73
  endx=shoulder+.198
  e=top-.255
  wz=base-.166
  lim('Sleeve',[((s*shoulder,.011,top-.033),upper,upper),((s*(shoulder+.063),.008,top-.119),upper*1.04,upper*.94),((s*(shoulder+.124),.001,e),fore,fore),((s*endx,-.025,wz+.018),fore*.73,fore*.83)],cloth)
  lim('Cuff',[((s*(endx-.014),-.018,wz+.054),fore*.86,fore*.89),((s*endx,-.025,wz+.012),fore*.84,fore*.90)],lining)
  ell('Faceted hand',(s*(endx+.017),-.028,wz-.042),(.038,.038,.071),skin)
  ell('Thumb',(s*(endx-.008),-.057,wz-.031),(.016,.017,.036),skin,1)
  lx=hip*.56
  ankle=lx+.031
  lr=hip*.45
  loft('Trouser leg',[(s*ankle,.012,.139,lr*.62,lr*.83),(s*(lx+.025),.017,base*.29,lr*.69,lr*.89),(s*(lx+.012),-.006,base*.55,lr*.83,lr*.99),(s*lx,.004,base-.105,lr,lr*1.09),(s*lx,.005,base-.057,lr*.99,lr*1.11)],pants,10)
  loft('Boot upper',[(s*ankle,-.022,.028,lr*.77,.122),(s*ankle,-.030,.064,lr*.78,.120),(s*ankle,.012,.109,lr*.65,.072),(s*ankle,.014,.176,lr*.66,.071)],hide,10)
  loft('Boot sole',[(s*ankle,-.028,0,lr*.83,.127),(s*ankle,-.029,.026,lr*.84,.129),(s*ankle,-.025,.035,lr*.81,.126)],sole,10)
  box('Boot wrap',(s*ankle,-.052,.124),(lr*1.28,.031,.023),lining,.004)
  if kind in ('tall','woman'):
   box('Field knee patch',(s*(lx+.012),-lr*.925,base*.55),(lr*1.28,.023,.115),lining,.013)
  if kind=='heavy':
   box('Work apron strap',(s*.109,-Y*.88,top-.137),(.048,.031,.23),lining,.009,s*.15)
   box('Strap rivet',(s*.113,-Y*.94,top-.214),(.023,.012,.023),brass,.004)
 if kind=='tall':
  ell('Ranger scarf',(0,-.042,top+.008),(.111,.083,.061),accent)
  box('Scarf tail',(.051,-Y*.79,top-.135),(.076,.021,.21),accent,.009,-.18)
  box('Field pouch',(.117,-Y*.90,base+.085),(.099,.056,.117),lining,.011)
 if kind=='heavy':
  box('Broad apron patch',(0,-Y*.91,base+.104),(.28,.058,.205),lining,.022)
  box('Apron pocket',(0,-Y- .012,base+.095),(.176,.022,.088),accent,.01)
 if kind=='regular':
  for s in (-1,1):
   box('Utility chest pocket',(s*.103,-Y*.83,top-.169),(.097,.036,.105),lining,.009)
   box('Pocket flap',(s*.103,-Y*.95,top-.132),(.103,.017,.034),accent,.005)
 if kind=='woman':
  ell('Shoulder capelet',(0,.057,top-.032),(chest*1.07,Y*.96,.112),lining)
  box('Diagonal satchel strap',(.011,-Y*.89,top-.18),(.036,.024,.37),hide,.006,-.53)
  box('Side satchel',(-hip*.76,-Y*.67,base+.028),(.126,.096,.142),lining,.018)
  box('Satchel clasp',(-hip*.76,-Y*.67-.053,base+.043),(.034,.009,.027),brass,.004)
  ell('Amber scarf clasp',(.069,-.086,top-.036),(.029,.012,.028),accent)
 for i in range(3):
  z=base+.075+i*.075
  if z<top-.057:ell('Jacket button',(0,-Y*.95,z),(.009,.008,.009),brass,1)
 return joined(id)
specs=[
 ('CH_Tall_Ranger',2.03,.224,.146,.148,.111,.515,.095,'tall',[(.62,.35,.20),(.125,.22,.124),(.075,.106,.066),(.080,.112,.094),(.082,.043,.027),(.59,.173,.060)]),
 ('CH_Broad_Craftsman',1.80,.285,.283,.226,.183,.464,.110,'heavy',[(.51,.255,.146),(.30,.119,.060),(.120,.201,.210),(.070,.089,.105),(.071,.040,.026),(.25,.36,.33)]),
 ('CH_Average_Traveler',1.84,.232,.173,.170,.122,.494,.101,'regular',[(.38,.194,.110),(.135,.233,.31),(.079,.134,.200),(.161,.136,.092),(.043,.027,.02),(.45,.30,.120)]),
 ('CH_Heroine_Scout',1.70,.181,.126,.159,.103,.515,.087,'woman',[(.67,.389,.24),(.238,.113,.288),(.114,.205,.211),(.104,.086,.129),(.20,.052,.025),(.66,.36,.101)])]
xs=[-1.52,-.54,.56,1.52];objects=[];counts={}
def select(o):
 bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
for args,xx in zip(specs,xs):
 o=make(*args); objects.append(o);select(o)
 o.data.calc_loop_triangles();counts[o.name]=len(o.data.loop_triangles)
 bpy.ops.export_scene.fbx(filepath=os.path.join(out,o.name+'.fbx'),use_selection=True,object_types={'MESH'},apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False,use_triangles=True)
 o.location.x=xx
 # Store each model in a named collection, separate from the others.
 group=bpy.data.collections.new(o.name);sc.collection.children.link(group)
 for c in list(o.users_collection):c.objects.unlink(o)
 group.objects.link(o)
select(objects[-1])
for area in bpy.context.screen.areas if bpy.context.screen else []:
 if area.type=='VIEW_3D':
  s=area.spaces.active;s.shading.color_type='MATERIAL';s.overlay.show_overlays=False;s.region_3d.view_distance=6.9;s.region_3d.view_location=(0,0,1.0);s.region_3d.view_rotation=(Vector((.35,-8,3.0))-Vector((0,0,1.0))).to_track_quat('Z','Y')
blend=os.path.join(out,'Pinewatch_Characters.blend')
bpy.ops.wm.save_as_mainfile(filepath=blend)
bpy.ops.mesh.primitive_plane_add(size=150,location=(0,0,-.005));bpy.context.object.data.materials.append(mat('Studio floor',(.17,.22,.211)))
bpy.ops.object.camera_add(location=(.39,-8,2.50));cam=bpy.context.object;cam.rotation_euler=(Vector((0,0,1.045))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=4.31;sc.camera=cam
sc.render.engine='BLENDER_WORKBENCH';sh=sc.display.shading;sh.light='STUDIO';sh.color_type='MATERIAL';sh.show_cavity=True;sh.cavity_type='BOTH';sh.show_shadows=True
sc.view_settings.view_transform='Standard'
sc.render.resolution_x=1500;sc.render.resolution_y=890;sc.render.resolution_percentage=100
preview=os.path.join(out,'Pinewatch_Lineup.png')
sc.render.filepath=preview;bpy.ops.render.render(write_still=True)
print('CAST_STATS',json.dumps(counts),flush=True)
for name,n in counts.items():
 bpy.ops.wm.read_factory_settings(use_empty=True)
 bpy.ops.import_scene.fbx(filepath=os.path.join(out,name+'.fbx'))
 obs=[o for o in bpy.context.scene.objects if o.type=='MESH'];assert len(obs)==1
 m=obs[0].data;m.calc_loop_triangles();assert len(m.loop_triangles)==n and len(m.uv_layers)==1
 print('ROUNDTRIP_OK',name,n,flush=True)
with zipfile.ZipFile(os.path.join(out,'Pinewatch_UE5_FBX.zip'),'w',zipfile.ZIP_DEFLATED) as z:
 for name in counts:z.write(os.path.join(out,name+'.fbx'),name+'.fbx')

