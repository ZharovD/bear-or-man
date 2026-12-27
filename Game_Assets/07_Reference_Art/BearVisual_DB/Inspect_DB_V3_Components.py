import bpy,collections,json
from pathlib import Path
D=Path(__file__).parent;bpy.ops.wm.open_mainfile(filepath=str(D/'CandidateV3_Fur'/'Ravenwood_Bear_DB_V3.blend'));o=next(x for x in bpy.context.scene.objects if x.type=='MESH');d=o.data
adj=collections.defaultdict(set)
for e in d.edges:
 a,b=e.vertices;adj[a].add(b);adj[b].add(a)
un=set(range(len(d.vertices)));ms=collections.defaultdict(set)
for f in d.polygons:
 for i in f.vertices:ms[i].add(f.material_index)
components=[]
while un:
 a=un.pop();c={a};todo=[a]
 while todo:
  for b in adj[todo.pop()]&un:un.remove(b);c.add(b);todo.append(b)
 v=[d.vertices[i].co for i in c];bd=[[min(x[j] for x in v)for j in range(3)],[max(x[j]for x in v)for j in range(3)]]
 components.append(dict(ids=sorted(c),slots=sorted(set.union(*(ms[i]for i in c))),bounds=bd))
components.sort(key=lambda c:-len(c['ids']))
for n,c in enumerate(components):print(n,len(c['ids']),c['slots'],[[round(x,3)for x in a]for a in c['bounds']],flush=True)
(D/'DB_V3_Components.json').write_text(json.dumps(components))
