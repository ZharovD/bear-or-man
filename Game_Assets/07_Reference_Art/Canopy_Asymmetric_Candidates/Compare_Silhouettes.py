from pathlib import Path
import bpy, math, struct
from mathutils import Vector
r=Path(r'G:\Bear_or_man_UE59\Game_Assets\07_Reference_Art')
out=r/'Canopy_Asymmetric_Candidates'
w,h=900,595
p=bytearray(bytes((27,23,20))*w*h)
palette=((171,184,194),(101,143,113))
def fill(poly,color):
 t=max(0,math.ceil(min(y for x,y in poly))); b=min(h,math.ceil(max(y for x,y in poly)))
 for y in range(t,b):
  xs=[]
  for (x1,y1),(x2,y2) in zip(poly,poly[1:]+poly[:1]):
   if min(y1,y2)<=y<max(y1,y2): xs.append(x1+(y-y1)*(x2-x1)/(y2-y1))
  xs.sort()
  for a,c in zip(xs[::2],xs[1::2]):
   a=max(0,math.ceil(a)); c=min(w,math.ceil(c))
   if c>a: p[(y*w+a)*3:(y*w+c)*3]=bytes(color)*(c-a)
names=('SM_Raven_Pine_01','SM_Shade_Spruce_01','SM_Dead_Snag_01')
for col,name in enumerate(names):
 old=(r/'Canopy_Branch_Study'/'FBX'/(name+'_Canopy_BranchStudy.fbx') if col<2 else
      Path(r'C:\Users\user\Documents\Ravenwood_Trees_20261215')/'FBX'/(name+'.fbx'))
 new=out/'FBX'/(name+'_Canopy_BranchStudy.fbx')
 for row,path in enumerate((old,new)):
  assert path.is_file(),path
  bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
  bpy.ops.import_scene.fbx(filepath=str(path))
  o=max([x for x in bpy.context.scene.objects if x.type=='MESH'],key=lambda x:len(x.data.polygons))
  xyz=[o.matrix_world@v.co for v in o.data.vertices]; top=max(v.z for v in xyz); base=min(v.z for v in xyz)
  for angle,offset in ((20,0),(110,146)):
   a=math.radians(angle); ca=math.cos(a); sa=math.sin(a)
   scale=267/(36*(100 if top>200 else 1))
   uv=[(col*300+offset+75+(v.x*ca+v.y*sa)*scale,
         row*296+284-v.z*scale) for v in xyz]
   for idx in (1,0):
    for f in o.data.polygons:
     if bool(f.material_index)==bool(idx): fill([uv[j] for j in f.vertices],palette[idx])
row_stride=(w*3+3)&~3
head=struct.pack('<2sIHHI',b'BM',54+row_stride*h,0,0,54)+struct.pack('<IiiHHIIiiII',40,w,-h,1,24,0,row_stride*h,2835,2835,0,0)
(out/'Silhouette_Candidates.bmp').write_bytes(head+b''.join(p[y*w*3:(y+1)*w*3]+b'\0'*(row_stride-w*3) for y in range(h)))
