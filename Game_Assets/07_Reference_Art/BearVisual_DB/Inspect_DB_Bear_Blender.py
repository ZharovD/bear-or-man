import bpy,json,hashlib,collections,math
from pathlib import Path
from mathutils import Vector
D=Path(__file__).parent;m=json.loads((D/'DB_Bear_Original.json').read_text());fbx=D/'DB_Bear_Original.fbx';assert hashlib.sha256(fbx.read_bytes()).hexdigest()==m['fbxSHA256'];bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.fbx(filepath=str(fbx));meshes=[o for o in bpy.data.objects if o.type=='MESH'];print('DB_IMPORTED',[(o.name,len(o.data.vertices),len(o.data.materials),list(o.dimensions))for o in meshes],flush=True);assert meshes
report=[]
for o in meshes:
 d=o.data;d.calc_loop_triangles();bpy.context.view_layer.update();pts=[o.matrix_world@v.co for v in d.vertices];b=[[min(v[i]for v in pts)for i in range(3)],[max(v[i]for v in pts)for i in range(3)]];names=[mat.name for mat in d.materials];print('DB_MESH',o.name,'triangles',len(d.loop_triangles),'bounds',b,'slots',names,flush=True)
 # geom-position connectivity even where import split normals/UV seams.
 key={i:tuple(round(float(x),8)for x in v)for i,v in enumerate(pts)};adj=collections.defaultdict(set);vertsBy=collections.defaultdict(list);matsBy=collections.defaultdict(set)
 for i,k in key.items():vertsBy[k].append(i)
 for f in d.polygons:
  ks=[key[i]for i in f.vertices]
  for a,b0 in zip(ks,ks[1:]+ks[:1]):adj[a].add(b0);adj[b0].add(a);matsBy[a].add(f.material_index);matsBy[b0].add(f.material_index)
 unused=set(key.values());comps=[]
 while unused:
  seed=unused.pop();todo=[seed];used={seed}
  while todo:
   k=todo.pop()
   for z in adj[k]&unused:unused.remove(z);used.add(z);todo.append(z)
  ids=sorted(i for k in used for i in vertsBy[k]);p=[pts[i]for i in ids];bbox=[[min(v[i]for v in p)for i in range(3)],[max(v[i]for v in p)for i in range(3)]];mat=sorted(set.union(*(matsBy[k] for k in used))) if used else []
  comps.append(dict(vertices=len(ids),unique=len(used),indices=ids,bounds=bbox,materials=mat))
 comps.sort(key=lambda c:-c['vertices']);report.append(dict(object=o.name,vertices=len(pts),triangles=len(d.loop_triangles),bounds=b,slots=names,components=comps));print('DB_COMPONENTS',len(comps),[(c['vertices'],c['materials'],c['bounds'])for c in comps[:35]],flush=True)
(D/'DB_Blender_Inspect.json').write_text(json.dumps(report,indent=2));assert sum(r['triangles']for r in report)==m['lods'][0]
# neutral workbench view of the existing geometry; no source write.
sc=bpy.context.scene;sc.render.engine='BLENDER_WORKBENCH';s=sc.display.shading;s.light='STUDIO';s.color_type='MATERIAL';s.show_shadows=True;s.show_cavity=True;s.cavity_type='BOTH';s.cavity_ridge_factor=1.1;s.cavity_valley_factor=.7;s.show_specular_highlight=True;s.background_type='WORLD'
if sc.world is None:sc.world=bpy.data.worlds.new('DB_Compare')
sc.world.color=(.065,.075,.09);sc.render.resolution_x=1100;sc.render.resolution_y=760;sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG';sc.render.film_transparent=False
palette=[(.255,.105,.044),(.105,.038,.019),(.340,.150,.062),(.012,.006,.003),(.300,.120,.028),(.460,.248,.112),(.041,.019,.016),(.135,.090,.061)]
for o in meshes:
 for i,slot in enumerate(o.material_slots):
  material=bpy.data.materials.new('DB_Preview_'+str(i));material.diffuse_color=(*palette[min(i,7)],1.);slot.material=material
allpts=[o.matrix_world@v.co for o in meshes for v in o.data.vertices];low=Vector([min(p[i]for p in allpts)for i in range(3)]);high=Vector([max(p[i]for p in allpts)for i in range(3)]);target=(low+high)*.5;size=(high-low).length;camdata=bpy.data.cameras.new('DB_OriginalCam');cam=bpy.data.objects.new('DB_OriginalCam',camdata);sc.collection.objects.link(cam);sc.camera=cam;camdata.type='ORTHO';camdata.ortho_scale=size*1.14;camdata.clip_start=max(1e-6,size*.001);camdata.clip_end=max(10.,size*10)
for view,offset in [('Side',Vector((1,0,.14))),('QuarterPos',Vector((.85,1,.20))),('QuarterNeg',Vector((.85,-1,.20)))]:
 cam.location=target+offset*size*2;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();sc.render.filepath=str(D/f'DB_Original_{view}.png');bpy.ops.render.render(write_still=True)
print('DB_BLENDER_INSPECT_PASS',flush=True)
