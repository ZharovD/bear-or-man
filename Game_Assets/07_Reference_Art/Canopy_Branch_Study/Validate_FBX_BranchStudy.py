from pathlib import Path
import bpy, math, html, json
from mathutils import Vector
root=Path(r'G:\Bear_or_man_UE59\Game_Assets\07_Reference_Art')
out=root/'Canopy_Branch_Study'
names=['SM_Raven_Pine_01','SM_Shade_Spruce_01']
svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="630" viewBox="0 0 1000 630"><rect width="1000" height="630" fill="#121916"/>']
data=[]
for row,name in enumerate(names):
 for col,rev in enumerate([False,True]):
  path=(out if rev else root)/'FBX'/(name+('_Canopy_BranchStudy.fbx' if rev else '_Canopy.fbx'))
  bpy.ops.wm.read_factory_settings(use_empty=True)
  bpy.ops.import_scene.fbx(filepath=str(path),use_image_search=False)
  [obj]=[o for o in bpy.context.scene.objects if o.type=='MESH']
  assert obj.location.length<.001,(path,obj.location)
  obj.data.calc_loop_triangles()
  verts=[obj.matrix_world @ v.co for v in obj.data.vertices]
  zmin=min(v.z for v in verts);zmax=max(v.z for v in verts)
  assert zmin>-.5 and 29<zmax<38,(path,zmin,zmax)
  mats=[x.name for x in obj.data.materials]
  assert 'Bark' in mats[0] and 'Needles' in mats[1],mats
  info=dict(path=path.name,triangles=len(obj.data.loop_triangles),origin=[0,0,0],height=round(zmax,3),width=round(max(v.x for v in verts)-min(v.x for v in verts),3),slots=mats)
  data.append(info); print('FBX_VERIFIED',info,flush=True)
  cx=250+500*col; yb=285+300*row
  svg.append(f'<text x="{cx}" y="{32+300*row}" text-anchor="middle" fill="#e1e9df" font-family="sans-serif" font-size="16">{html.escape(name)} / {"BRANCH STUDY" if rev else "CURRENT"}</text>')
  group=[]
  for t in obj.data.loop_triangles:
   if t.material_index:continue
   vs=[verts[i] for i in t.vertices]
   # Wood geometry only. Needles deliberately not projected so branch topology can be compared.
   pts=' '.join(f'{cx + (v.x*.84-v.y*.543)*13:.1f},{yb-(v.z-10.0)*9.4:.1f}' for v in vs)
   group.append(f'<polygon points="{pts}"/>')
  svg.append(f'<defs><clipPath id="c{row}{col}"><rect x="{500*col}" y="{48+300*row}" width="500" height="237"/></clipPath></defs><g clip-path="url(#c{row}{col})" fill="#9eaa85">')
  svg.extend(group);svg.append('</g>')
svg.append('<text x="20" y="618" fill="#e1e9df" font-family="sans-serif" font-size="15">Actual FBX projection · woody geometry only · equal camera and scale for each pair</text></svg>')
(out/'Branch_Silhouettes_WoodGeometry.svg').write_text(''.join(svg),encoding='utf-8')
(out/'FBX_Validation.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
