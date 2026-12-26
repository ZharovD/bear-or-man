import bpy, json, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from pathlib import Path
p=Path(__file__).resolve().parent
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(p/'FBX/SM_Raven_AbandonedCabin_Open.fbx'))
obs=[o for o in bpy.context.scene.objects if o.type=='MESH']
assert len(obs)==1,obs
o=obs[0]; mesh=o.data; mesh.calc_loop_triangles()
verts=[o.matrix_world@v.co for v in mesh.vertices]
tris=[tuple(t.vertices) for t in mesh.loop_triangles]
bvh=BVHTree.FromPolygons(verts,tris,all_triangles=True)
checks=[]
def ray(name,a,b,expect,range_=None):
 a,b=Vector(a),Vector(b);delta=b-a
 hit,n,idx,d=bvh.ray_cast(a,delta.normalized(),delta.length)
 ok=(hit is not None)==expect
 if range_ is not None:
  ok=ok and range_[0]<=hit.z<=range_[1]
 checks.append(dict(name=name,a=list(a),b=list(b),pass_=ok,hit=list(hit) if hit is not None else None))
 if not ok: print("QA_FAIL", checks[-1])
# Door aperture: enough horizontal space, floor to head centre.
for x in (-1.10,-.75,-.4):
 for z in (.52,1.10,1.95,2.18):
  ray('door', (x,-3.15,z),(x,-1.7,z),False)
# Check walls flank existing opening instead of false portal.
for x in (-1.65,.18):
 ray('front_wall',(x,-3.4,1.15),(x,-1.7,1.15),True)
# Floor, entry treads measured from below upper surfaces, not roof.
for x in (-2.25,-.75,0,1.0,2.25):
 for y in (-1.90,-.90,.10,1.01):
  ray('floor',(x,y,1.0),(x,y,.0),True,(.447,.453))
for y,h in ((-2.81,.22),(-2.43,.45)):
 ray('step',(-.75,y,.8),(-.75,y,.0),True,(h-.003,h+.003))
# Interior depth and exterior wall geometry.
ray('back_wall',(0,.0,1.2),(0,2.6,1.2),True)
ray('side_wall',(0,.0,1.2),(3.1,.0,1.2),True)
assert len(tris)==6552, len(tris)
(p/'OpenCabin_GeometryQA.json').write_text(json.dumps({'triangles':len(tris),'checks':checks,'passed':sum(c['pass_'] for c in checks)},indent=2))
print('OPEN_CABIN_GEOMETRY_QA',len(checks),sum(c['pass_'] for c in checks)); assert all(c['pass_'] for c in checks)
