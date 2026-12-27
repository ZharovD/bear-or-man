"""Seat eyes on the real surface, preserve bear visual envelope and all semantic slots."""
import bpy, json, hashlib, shutil
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
D=Path(__file__).parent;src=D/'CandidateV4_Fur';O=D/'CandidateV5_Fur';assert not O.exists();O.mkdir();sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest();m=json.loads((src/'DB_V4_Manifest.json').read_text());blend=src/'Ravenwood_Bear_DB_V4.blend';assert sha(blend)==m['blendSHA256']
for name in ('T_DB_FurTone.png','T_DB_FurNormal_GL.png'):shutil.copyfile(src/name,O/name)
bpy.ops.wm.open_mainfile(filepath=str(blend));sc=bpy.context.scene;o=next(x for x in sc.objects if x.type=='MESH');d=o.data;c=json.loads((D/'DB_V3_Components.json').read_text());assert len(d.vertices)==11312
body=set(c[0]['ids']);bvh=BVHTree.FromPolygons([v.co for v in d.vertices],[tuple(f.vertices)for f in d.polygons if all(i in body for i in f.vertices)],all_triangles=False)
def center(ids): return sum((d.vertices[i].co for i in ids),Vector())/len(ids)
def fit(ids,target,h,v,n,width,height,depth):
 p=center(ids);q=[d.vertices[i].co-p for i in ids]
 spans=[max(abs(x.dot(a))for x in q)for a in (h,v,n)];assert min(spans)>1e-5
 for i,x in zip(ids,q):d.vertices[i].co=target+h*(x.dot(h)/spans[0]*width)+v*(x.dot(v)/spans[1]*height)+n*(x.dot(n)/spans[2]*depth)
placements=[]
for eye,iris,brow,socket in [(7,15,10,11),(8,16,13,9)]:
 ids=c[eye]['ids'];p=center(ids);sign=1 if p.x>0 else -1;direction=Vector((.65*sign,-.76,.02)).normalized()
 hit,n,_,dist=bvh.ray_cast(p+direction*.3,-direction,1.0);assert hit is not None
 if n.dot(direction)<0:n=-n
 h=Vector((0,0,1)).cross(n).normalized();v=n.cross(h).normalized()
 # Slightly almond-shaped dark eye, flattened and seated along measured actual head normal.
 eye_center=hit+n*.0015;fit(ids,eye_center,h,v,n,.023,.013,.008)
 iris_dir=h if h.y<0 else -h
 fit(c[iris]['ids'],eye_center+n*.008+iris_dir*.002,h,v,n,.010,.009,.0023)
 # The existing eyelid/brow pieces become slender edges embedded at the head surface.
 ptop=hit+v*.014;loc,nn,_,_=bvh.ray_cast(ptop+n*.15,-n,.4)
 if loc is not None:
  fit(c[brow]['ids'],loc+nn*.0008,h,v,n,.029,.007,.004)
 pbot=hit-v*.012;loc2,nn2,_,_=bvh.ray_cast(pbot+n*.15,-n,.4)
 if loc2 is not None:fit(c[socket]['ids'],loc2-nn2*.001,h,v,n,.026,.008,.004)
 placements.append(dict(sign=sign,surface=list(hit),normal=list(n),eyeCenter=list(eye_center)))
# Inner ears read as inset velvet rather than protruding buttons.
for idx in (1,3):
 ids=c[idx]['ids'];p=center(ids)
 for i in ids:
  q=d.vertices[i].co-p;d.vertices[i].co=p+Vector((q.x*.88,q.y*.58,q.z*.86))+Vector((0,.019,0))
for i in (3,4):
 mat=d.materials[i]
 for node in mat.node_tree.nodes:
  if node.type=='BSDF_PRINCIPLED':
   node.inputs['Roughness'].default_value=.55;node.inputs['Specular IOR Level'].default_value=.32
   if i==4:node.inputs['Base Color'].default_value=(.052,.030,.014,1)
d.update();d.calc_loop_triangles();assert len(d.loop_triangles)==22470
sc.cycles.samples=20;sc.render.resolution_x=1100;sc.render.resolution_y=760;lo,hi=[Vector([m['bounds'][k][j]*100 for j in range(3)])for k in range(2)];target=(lo+hi)*.5;size=(hi-lo).length;cam=sc.camera
for view,offset in [('QuarterNeg',Vector((.85,-1,.20))),('Face',Vector((.28,-1,.08)))]:
 cam.location=target+offset*size*2;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
 if view=='Face':
  t=Vector((0,-.99,.96));cam.location=t+offset*size*2;cam.rotation_euler=(t-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=.95
 else:cam.data.ortho_scale=size*1.14
 sc.render.filepath=str(O/f'DB_V5_{view}.png');bpy.ops.render.render(write_still=True)
bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o;blend5=O/'Ravenwood_Bear_DB_V5.blend';bpy.ops.wm.save_as_mainfile(filepath=str(blend5));ex=o.copy();ex.data=o.data.copy();sc.collection.objects.link(ex);o.name='DB_Bear_Source';ex.name='SM_BrownBear_DB'
for v in ex.data.vertices:v.co*=.01
bpy.ops.object.select_all(action='DESELECT');ex.select_set(True);bpy.context.view_layer.objects.active=ex;fbx=O/'SM_BrownBear_DB.fbx';bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={'MESH'},apply_unit_scale=True,axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False,path_mode='AUTO',bake_anim=False)
bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.fbx(filepath=str(fbx));q=next(x for x in bpy.data.objects if x.type=='MESH');q.data.calc_loop_triangles();pts=[q.matrix_world@v.co for v in q.data.vertices];bd=[[min(v[i]for v in pts)for i in range(3)],[max(v[i]for v in pts)for i in range(3)]]
assert len(q.data.loop_triangles)==m['triangles'] and [x.name for x in q.data.materials]==m['slots'] and len(q.data.uv_layers)==1 and len(q.data.color_attributes)==1
assert all(abs(bd[k][j]-m['bounds'][k][j])<.00003 for k in range(2)for j in range(3));deg=sum(t.area<1e-14 for t in q.data.loop_triangles);assert deg==0
m['colors'][4]=[.052,.030,.014];m.update(sourceSHA256=sha(blend),blendSHA256=sha(blend5),fbxSHA256=sha(fbx),bounds=bd,degenerate=deg,revision='V5 surface-seated eyes',eyePlacement=placements);(O/'DB_V5_Manifest.json').write_text(json.dumps(m,indent=2));print('DB_V5_FUR_ROUNDTRIP_PASS',len(q.data.loop_triangles),bd,deg,placements,flush=True)
