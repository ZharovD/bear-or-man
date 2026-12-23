from pathlib import Path
import bpy
R=Path(r'G:\Bear_or_man_UE59\Game_Assets\08_Rare_Landmarks')
def grab(path):
 bpy.ops.wm.open_mainfile(filepath=str(path))
 result={}
 for o in bpy.data.objects:
  if o.type!='MESH': continue
  m=o.data
  geo=(tuple(tuple(v.co) for v in m.vertices),
       tuple((tuple(f.vertices),f.material_index) for f in m.polygons),
       tuple(tuple(row) for row in o.matrix_world),
       tuple(x.name for x in m.materials))
  uv=tuple(tuple(v.uv) for v in m.uv_layers.active.data)
  result[o.name]=(geo,uv)
 return result
a=grab(R/'Ravenwood_Rare_Landmarks.blend')
b=grab(R/'Timber_UV_Variants'/'Ravenwood_Rare_Landmarks.blend')
assert a.keys()==b.keys()
for name in a:
 assert a[name][0]==b[name][0],name
 u,v=a[name][1],b[name][1]
 assert len(u)==len(v)
 count=sum(s!=t for s,t in zip(u,v))
 assert bool(count)==name.startswith('SM_'),name
 print('UV_ONLY',name,count,'of',len(u),flush=True)