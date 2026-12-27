"""Refine dark eyes, ear interiors and muzzle on cosmetic DB fur study."""
import bpy, json, hashlib, shutil
from pathlib import Path
from mathutils import Vector
D=Path(__file__).parent;src=D/'CandidateV3_Fur';O=D/'CandidateV4_Fur';assert not O.exists();O.mkdir()
sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest();m=json.loads((src/'DB_V3_Manifest.json').read_text());blend=src/'Ravenwood_Bear_DB_V3.blend';assert sha(blend)==m['blendSHA256']
for name in ('T_DB_FurTone.png','T_DB_FurNormal_GL.png'):shutil.copyfile(src/name,O/name)
bpy.ops.wm.open_mainfile(filepath=str(blend));sc=bpy.context.scene;o=next(x for x in sc.objects if x.type=='MESH');d=o.data;c=json.loads((D/'DB_V3_Components.json').read_text());assert len(c)==29 and len(d.vertices)==11312
# Recess the oversized flesh-colored eye socket; let the separate dark eyeball read naturally.
for idx in (9,11):
 ids=c[idx]['ids'];assert c[idx]['slots']==[0];p=sum((d.vertices[i].co for i in ids),Vector())/len(ids);sign=1 if p.x>0 else -1
 for i in ids:
  v=d.vertices[i];q=v.co-p;v.co=p+Vector((q.x*.84,q.y*.68,q.z*.68))+Vector((-sign*.023,.025,.004))
for idx in (7,8,15,16):
 ids=c[idx]['ids'];p=sum((d.vertices[i].co for i in ids),Vector())/len(ids);sign=1 if p.x>0 else -1
 assert c[idx]['slots'] in ([3],[4])
 for i in ids:
  v=d.vertices[i];q=v.co-p;v.co=p+q*(.74 if idx in (15,16) else 1.0)+Vector((sign*.008,-.010,0))
# Darker ear conchae, eyelids and lower mouth fold, all continuous per-vertex coloring.
attr=d.color_attributes['DBPigment'];which={i:idx for idx in (1,3,9,10,11,12,13,14) for i in c[idx]['ids']}
for j,l in enumerate(d.loops):
 idx=which.get(l.vertex_index)
 if idx is not None:
  old=attr.data[j].color;v={1:.59,3:.59,9:.64,11:.64,10:.79,13:.79,12:.65,14:.72}[idx];attr.data[j].color=(*[old[k]*v for k in range(3)],1)
for i in (0,1,2,5):
 mat=d.materials[i]
 for node in mat.node_tree.nodes:
  if node.type=='NORMAL_MAP':node.inputs['Strength'].default_value=.46
  if node.type=='VECT_MATH' and node.operation=='SCALE':node.inputs['Scale'].default_value=7.5 if i!=5 else 4.5
d.update();d.calc_loop_triangles();assert len(d.loop_triangles)==22470
sc.cycles.samples=20;sc.render.resolution_x=1100;sc.render.resolution_y=760
lo,hi=[Vector([m['bounds'][k][j]*100 for j in range(3)])for k in range(2)];target=(lo+hi)*.5;size=(hi-lo).length;cam=sc.camera
for view,offset in [('QuarterNeg',Vector((.85,-1,.20))),('Side',Vector((1,0,.14))),('Face',Vector((.28,-1,.08)))]:
 cam.location=target+offset*size*2;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
 if view=='Face':
  t=Vector((0,-.99,.96));cam.location=t+offset*size*2;cam.rotation_euler=(t-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=.95
 else:cam.data.ortho_scale=size*1.14
 sc.render.filepath=str(O/f'DB_V4_{view}.png');bpy.ops.render.render(write_still=True)
bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o;blend4=O/'Ravenwood_Bear_DB_V4.blend';bpy.ops.wm.save_as_mainfile(filepath=str(blend4));ex=o.copy();ex.data=o.data.copy();sc.collection.objects.link(ex);o.name='DB_Bear_Source';ex.name='SM_BrownBear_DB'
for v in ex.data.vertices:v.co*=.01
bpy.ops.object.select_all(action='DESELECT');ex.select_set(True);bpy.context.view_layer.objects.active=ex;fbx=O/'SM_BrownBear_DB.fbx';bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={'MESH'},apply_unit_scale=True,axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False,path_mode='AUTO',bake_anim=False)
bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.fbx(filepath=str(fbx));q=next(x for x in bpy.data.objects if x.type=='MESH');q.data.calc_loop_triangles();pts=[q.matrix_world@v.co for v in q.data.vertices];bd=[[min(v[i]for v in pts)for i in range(3)],[max(v[i]for v in pts)for i in range(3)]]
assert len(q.data.loop_triangles)==m['triangles'] and [x.name for x in q.data.materials]==m['slots'] and len(q.data.uv_layers)==1 and len(q.data.color_attributes)==1
assert all(abs(bd[k][j]-m['bounds'][k][j])<.00003 for k in range(2)for j in range(3));deg=sum(t.area<1e-14 for t in q.data.loop_triangles);assert deg==0
m.update(sourceSHA256=sha(blend),blendSHA256=sha(blend4),fbxSHA256=sha(fbx),bounds=bd,degenerate=deg,revision='V4 eye and ear refinement',furNormalStrength=.46,furUVRepeat=7.5,muzzleUVRepeat=4.5);(O/'DB_V4_Manifest.json').write_text(json.dumps(m,indent=2));print('DB_V4_FUR_ROUNDTRIP_PASS',len(q.data.loop_triangles),bd,deg,flush=True)
