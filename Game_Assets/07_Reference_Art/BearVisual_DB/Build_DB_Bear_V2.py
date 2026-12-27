"""DB bear art-only candidate from user-provided original FBX. No gameplay or live asset writes."""
import bpy,json,hashlib,math
from pathlib import Path
from mathutils import Vector
D=Path(__file__).parent;OUT=D/'CandidateV2';assert not OUT.exists();OUT.mkdir();mf=json.loads((D/'DB_Bear_Original.json').read_text());audit=json.loads((D/'DB_Blender_Inspect.json').read_text())[0];fbx=D/'DB_Bear_Original.fbx';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();assert sha(fbx)==mf['fbxSHA256'];bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.fbx(filepath=str(fbx));old=next(o for o in bpy.data.objects if o.type=='MESH');d=old.data;assert len(d.vertices)==audit['vertices']==2362 and len(d.materials)==8;d.calc_loop_triangles();assert len(d.loop_triangles)==4570
names=[s['label']for s in mf['slots']];assert len(names)==8;palette=[(.255,.105,.044),(.105,.038,.019),(.340,.150,.062),(.012,.006,.003),(.300,.120,.028),(.460,.248,.112),(.041,.019,.016),(.135,.090,.061)];mats=[]
for name,color in zip(names,palette):mat=bpy.data.materials.new(name);mat.diffuse_color=(*color,1.);mats.append(mat)
pts=[(old.matrix_world@v.co)*100.0 for v in d.vertices];bounds=lambda a:[[min(v[i]for v in a)for i in range(3)],[max(v[i]for v in a)for i in range(3)]];oldbounds=bounds(pts);uv=d.uv_layers.active;assert uv
comps=audit['components'];assert len(comps)==29 and sum(len(c['indices'])for c in comps)==len(pts);eyes={}
for sign in (-1,1):
 c=next(c for c in comps if c['materials']==[3] and sum(pts[i].x for i in c['indices'])*sign>0);eyes[sign]=sum((pts[i]for i in c['indices']),Vector())/len(c['indices'])
objects=[];records=[]
for idx,c in enumerate(comps):
 ids=c['indices'];lookup={i:j for j,i in enumerate(ids)};vs=[pts[i].copy()for i in ids];center=sum(vs,Vector())/len(vs);mset=set(c['materials']);type_='smooth_fur' if idx==0 else 'smooth_detail';sign=1 if center.x>0 else -1
 # Anatomically smaller eyes seated in the head, not floating cartoon pupils.
 if mset in ({3},{4}):
  pivot=eyes[sign];vs=[pivot+(v-pivot)*.78+Vector((0,.012,0))for v in vs];type_='recessed_eye'
 elif mset=={1} and center.y<-.94 and .92<center.z<1.08:
  # The oversized detached eyebrow group is narrowed and seated in the head.
  vs=[center+Vector(((v-center).x*.82,(v-center).y*.70,(v-center).z*.46))+Vector((0,.014,-.010))for v in vs];type_='subtle_brow'
 elif mset=={7}:type_='claws_preserved'
 target=bounds(vs);faces=[];tex=[];material=[]
 for f in d.polygons:
  if all(i in lookup for i in f.vertices):faces.append([lookup[i]for i in f.vertices]);tex.append([tuple(uv.data[l].uv)for l in f.loop_indices]);material.append(f.material_index)
 assert faces;me=bpy.data.meshes.new(f'DB_Component_{idx:02d}');me.from_pydata(vs,[],faces);me.update()
 for mat in mats:me.materials.append(mat)
 ou=me.uv_layers.new(name='UVMap')
 for f,uvs,mi in zip(me.polygons,tex,material,strict=True):f.material_index=mi;f.use_smooth=type_!='claws_preserved';
 for f,uvs in zip(me.polygons,tex,strict=True):
  for l,p in zip(f.loop_indices,uvs,strict=True):ou.data[l].uv=p
 o=bpy.data.objects.new(f'DB_Component_{idx:02d}',me);bpy.context.scene.collection.objects.link(o)
 if idx==0 or mset in ({5},{6}) or (mset in ({0},{1}) and center.y>-.95 and center.z>1.0):
  bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o;mod=o.modifiers.new('DB Organic smooth detail','SUBSURF');mod.subdivision_type='CATMULL_CLARK';mod.levels=1;mod.render_levels=1;bpy.ops.object.modifier_apply(modifier=mod.name);bpy.context.view_layer.update();newbox=bounds([v.co for v in o.data.vertices])
  # Bound-preserving softening, including same original body and foot envelope.
  for v in o.data.vertices:
   for ax in range(3):
    span=newbox[1][ax]-newbox[0][ax];assert span>1e-8;v.co[ax]=target[0][ax]+(v.co[ax]-newbox[0][ax])*(target[1][ax]-target[0][ax])/span
  for f in o.data.polygons:f.use_smooth=True
 o.data.update();o.data.calc_loop_triangles();records.append(dict(index=idx,role=type_,slots=sorted(mset),oldVerts=len(ids),newVerts=len(o.data.vertices),tris=len(o.data.loop_triangles),bounds=target));objects.append(o)
bpy.data.objects.remove(old,do_unlink=True);bpy.ops.object.select_all(action='DESELECT');[o.select_set(True)for o in objects];bpy.context.view_layer.objects.active=objects[0];bpy.ops.object.join();o=bpy.context.object;o.name='SM_BrownBear_DB';o.data.name='SM_BrownBear_DB';o.data.calc_loop_triangles();newbounds=bounds([v.co for v in o.data.vertices]);assert max(abs(newbounds[k][j]-oldbounds[k][j])for k in range(2)for j in range(3))<.003,(oldbounds,newbounds);print('DB_JOIN_DIAGNOSTIC',len(o.data.vertices),len(o.data.loop_triangles),[mat.name for mat in o.data.materials],len(o.data.uv_layers),flush=True);assert [mat.name for mat in o.data.materials]==names and len(o.data.uv_layers)==1;assert len(o.data.loop_triangles)<24000 and len(o.data.loop_triangles)>12000
# Render actual source at real metric scale. Export an isolated 1/100 visual copy so old UE actor scale stays exact.
sc=bpy.context.scene;sc.render.engine='BLENDER_WORKBENCH';s=sc.display.shading;s.light='STUDIO';s.color_type='MATERIAL';s.show_shadows=True;s.show_cavity=True;s.cavity_type='BOTH';s.cavity_ridge_factor=1.1;s.cavity_valley_factor=.7;s.show_specular_highlight=True;s.background_type='WORLD'
if sc.world is None:sc.world=bpy.data.worlds.new('DB_Compare')
sc.world.color=(.065,.075,.09);sc.render.resolution_x=1100;sc.render.resolution_y=760;sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG';sc.render.film_transparent=False
low,high=map(Vector,newbounds);target=(low+high)*.5;size=(high-low).length;camdata=bpy.data.cameras.new('DB_CandidateCam');cam=bpy.data.objects.new('DB_CandidateCam',camdata);sc.collection.objects.link(cam);sc.camera=cam;camdata.type='ORTHO';camdata.ortho_scale=size*1.14;camdata.clip_start=max(1e-6,size*.001);camdata.clip_end=max(10.,size*10)
for view,offset in [('Side',Vector((1,0,.14))),('QuarterPos',Vector((.85,1,.20))),('QuarterNeg',Vector((.85,-1,.20)))]:
 cam.location=target+offset*size*2;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();sc.render.filepath=str(OUT/f'DB_V2_{view}.png');bpy.ops.render.render(write_still=True)
bpy.data.objects.remove(cam,do_unlink=True);bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o;blend=OUT/'Ravenwood_Bear_DB_V2.blend';bpy.ops.wm.save_as_mainfile(filepath=str(blend));o.name='SM_BrownBear_DB_Source';exporto=o.copy();exporto.data=o.data.copy();sc.collection.objects.link(exporto);exporto.name='SM_BrownBear_DB'
for v in exporto.data.vertices:v.co*=.01
exporto.data.update();bpy.ops.object.select_all(action='DESELECT');exporto.select_set(True);bpy.context.view_layer.objects.active=exporto;f=OUT/'SM_BrownBear_DB.fbx';bpy.ops.export_scene.fbx(filepath=str(f),use_selection=True,object_types={'MESH'},apply_unit_scale=True,axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False,path_mode='AUTO',bake_anim=False)
json.dump(dict(sourceFBX=sha(fbx),originalAssetSHA256=mf['assetSHA256'],blendSHA256=sha(blend),fbxSHA256=sha(f),originalBoundsRealM=oldbounds,candidateBoundsRealM=newbounds,triangles=len(o.data.loop_triangles),vertices=len(o.data.vertices),slots=names,components=records,exportScale=.01),open(OUT/'DB_Manifest.json','w'),indent=2);print('DB_SOURCE_PASS',len(o.data.vertices),len(o.data.loop_triangles),oldbounds,newbounds,flush=True)
