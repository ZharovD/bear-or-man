"""Read-only rig anatomy audit of exact accepted DB V5 bear source."""
import bpy,json,hashlib,collections,math
from pathlib import Path
from mathutils import Vector
D=Path(__file__).parent;R=next(p for p in D.parents if(p/'Bear_or_man.uproject').is_file());S=R/'Game_Assets/07_Reference_Art/BearVisual_DB/CandidateV5_Fur';m=json.loads((S/'DB_V5_Manifest.json').read_text());blend=S/'Ravenwood_Bear_DB_V5.blend';assert hashlib.sha256(blend.read_bytes()).hexdigest()==m['blendSHA256']
bpy.ops.wm.open_mainfile(filepath=str(blend));o=next(x for x in bpy.context.scene.objects if x.type=='MESH');mesh=o.data;mesh.calc_loop_triangles();assert len(mesh.loop_triangles)==22470 and len(mesh.vertices)==11312
# Use actual body-only section, not ear/eye/claw components, to estimate limb centres.
adj=collections.defaultdict(set)
for e in mesh.edges:
 a,b=e.vertices;adj[a].add(b);adj[b].add(a)
un=set(range(len(mesh.vertices)));comps=[]
while un:
 i=un.pop();c={i};todo=[i]
 while todo:
  for j in adj[todo.pop()]&un:un.remove(j);c.add(j);todo.append(j)
 comps.append(sorted(c))
comps.sort(key=len,reverse=True);assert len(comps)==29 and len(comps[0])==9302;body=[mesh.vertices[i].co for i in comps[0]]
def bounds(ps):return [[min(x[j]for x in ps)for j in range(3)],[max(x[j]for x in ps)for j in range(3)]]
rows=[]
for z in (.055,.13,.23,.33,.43,.53,.63,.73,.83,.93,1.03,1.13):
 for sign in (-1,1):
  for kind in ('front','hind'):
   pts=[v for v in body if abs(v.z-z)<.045 and sign*v.x>.07 and ((v.y<-.12)if kind=='front'else(v.y>=-.12))]
   if pts:
    avg=sum(pts,Vector())/len(pts);rows.append(dict(z=z,side=sign,kind=kind,count=len(pts),centroid=list(avg),bounds=bounds(pts)))
for r in rows:
 if r['side']==1:print('DD_RIG_SLICE',r['z'],r['kind'],r['count'],[round(x,4)for x in r['centroid']],[[round(x,4)for x in a]for a in r['bounds']],flush=True)
(D/'DD_Bear_Rig_Anatomy.json').write_text(json.dumps(dict(sourceSHA256=hashlib.sha256(blend.read_bytes()).hexdigest(),bodyVertices=len(body),components=comps,slices=rows,bounds=bounds([v.co for v in mesh.vertices]),triangles=len(mesh.loop_triangles),slots=[x.name for x in mesh.materials]),indent=2))
sc=bpy.context.scene;cam=sc.camera;cam.data.ortho_scale=2.7;sc.render.resolution_x=1100;sc.render.resolution_y=720;sc.cycles.samples=16
target=Vector((0,-.25,.65))
for name,offset in [('Side',Vector((1,0,0.02))),('Front',Vector((0,-1,.02))),('Rear',Vector((0,1,.02)))]:
 cam.location=target+offset*5;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();sc.render.filepath=str(D/f'DD_Bear_{name}.png');bpy.ops.render.render(write_still=True)
print('DD_RIG_ANATOMY_PASS',flush=True)
