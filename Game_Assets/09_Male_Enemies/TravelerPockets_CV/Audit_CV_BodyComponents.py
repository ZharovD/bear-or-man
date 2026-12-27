"""Read-only body and hand visual component audit of all three accepted NPC source meshes.
Run only after current UAT/build/game process exits. No live Unreal asset or Blender source edits.
"""
import bpy,sys,json,hashlib,collections
from pathlib import Path
from mathutils import Vector
ROOT=Path(sys.argv[sys.argv.index('--')+1]).resolve();P=ROOT/'Saved/CV_CharacterBody_Audit';BASE=ROOT/'Game_Assets/09_Male_Enemies'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
ITEMS={
 'CH_Tall_Ranger':('RangerHead_CR','23c7c3d7affc299dd10375aa96de6388f837d3c247900f006230a2e65a5fae2d'),
 'CH_Broad_Craftsman':('CraftsmanHead_CS','ab0aedbe06661e63cf0c0fdadf59cd809a4914e05bba0a716125847be9a76632'),
 'CH_Average_Traveler':('TravelerHead_CT','3b90ff234dbfdeaf908070b10b0e4d129b6f604224297221fdb4e6a84fc47f1e'),
}
out={}
for ident,(folder,livehash) in ITEMS.items():
 path=BASE/folder;manifests=list(path.glob('Candidate*/[A-Z][A-Z]_Head_Manifest.json'))
 assert len(manifests)==1,(ident,manifests)
 manifest=json.loads(manifests[0].read_text(encoding='utf-8'));blends=list(manifests[0].parent.glob('*.blend'));assert len(blends)==1
 blend=blends[0];assert sha(blend)==manifest['blend_sha256']
 live=ROOT/f'Content/Ravenwood/Enemies/{ident}/{ident}.uasset';assert sha(live)==livehash
 bpy.ops.wm.open_mainfile(filepath=str(blend));mesh=bpy.data.objects[ident];rig=bpy.data.objects[ident+'_Rig'];rig.data.pose_position='REST';bpy.context.view_layer.update()
 data=mesh.data;X=rig.matrix_world.inverted()@mesh.matrix_world;pts=[X@v.co for v in data.vertices];adj=[set()for _ in pts]
 for e in data.edges:a,b=e.vertices;adj[a].add(b);adj[b].add(a)
 unvisited=set(range(len(pts)));components=[]
 while unvisited:
  i=min(unvisited);unvisited.remove(i);todo=[i];ids={i}
  while todo:
   k=todo.pop()
   for v in adj[k]&unvisited:unvisited.remove(v);ids.add(v);todo.append(v)
  polys=[f for f in data.polygons if f.vertices[0] in ids];assert all(all(i in ids for i in f.vertices)for f in polys)
  groups=collections.Counter()
  for i in ids:
   for g in data.vertices[i].groups:
    if g.weight>1e-8:groups[mesh.vertex_groups[g.group].name]+=1
  mats=collections.Counter(data.materials[f.material_index].name for f in polys)
  b=[[min(pts[i][j]for i in ids)for j in range(3)],[max(pts[i][j]for i in ids)for j in range(3)]]
  c=sum((pts[i]for i in ids),Vector())/len(ids)
  components.append(dict(first=min(ids),vertices=len(ids),faces=len(polys),bounds=b,centroid=list(c),groups=dict(groups),materials=dict(mats),indices=sorted(ids)))
  print('CV_COMPONENT',ident,min(ids),len(ids),list(mats),list(groups),[round(x,4)for x in c],flush=True)
 out[ident]=dict(source=str(blend.relative_to(ROOT)),sha256=sha(blend),live_sha256=sha(live),rig_bones={b.name:dict(head=list(b.head_local),tail=list(b.tail_local),parent=b.parent.name if b.parent else None)for b in rig.data.bones},components=components)
 assert sha(blend)==manifest['blend_sha256'] and sha(live)==livehash
(P/'CV_BodyComponents.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print('CV_COMPONENTS_ALL_PASS',len(out),flush=True)
