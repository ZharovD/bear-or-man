"""Read-only rendered editor showcase of exact old/new visual bear assets; no gameplay or saved map changes."""
import unreal as u, json, time, hashlib, traceback
from pathlib import Path
D=Path(__file__).parent;R=next(p for p in D.parents if(p/'Bear_or_man.uproject').is_file());S=D/'DB_STUDIO_V3';assert not S.exists();S.mkdir()
q=json.loads((D/'DB_UE_Import_Receipt.json').read_text());m=json.loads((D/'CandidateV5_Fur'/'DB_V5_Manifest.json').read_text());C=R/'Content';L=u.EditorAssetLibrary
sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest();assert sha(C/'Models/Bear/SM_BrownBear.uasset')==q['originalAssetSHA256'];assert all(sha(C/(p[6:]+'.uasset'))==h for p,h in q['assets'].items())
A=u.get_editor_subsystem(u.EditorActorSubsystem);assert A;old=L.load_asset('/Game/Models/Bear/SM_BrownBear');new=L.load_asset('/Game/Ravenwood/ReferenceArt/BearVisual_DB/SM_BrownBear_DB');basic=L.load_asset('/Engine/BasicShapes/BasicShapeMaterial');cube=L.load_asset('/Engine/BasicShapes/Cube')
assert all((old,new,basic,cube));V=u.Vector;Rot=u.Rotator;origin=V(0,0,120000);spawn=lambda cls,p,r=Rot(): A.spawn_actor_from_class(cls,p,r,True)
def mesh_actor(mesh,pos,scale,rot=Rot()):
 a=spawn(u.StaticMeshActor,pos,rot);assert a;comp=a.get_editor_property('static_mesh_component');comp.set_mobility(u.ComponentMobility.MOVABLE);assert comp.set_static_mesh(mesh);a.set_actor_scale3d(scale);comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION);return a,comp
# Transient neutral stage above the existing map. No map save/overwrite.
for a in A.get_all_level_actors():
 if isinstance(a,(u.DirectionalLight,u.ExponentialHeightFog,u.SkyAtmosphere,u.SkyLight)):
  for comp in a.get_components_by_class(u.SceneComponent):comp.set_visibility(False,True)
for pos,scale,col in [(origin+V(0,0,-13),V(35,35,.25),(.055,.058,.065)),(origin+V(0,-360,250),V(35,.25,9),(.048,.055,.065))]:
 a,c=mesh_actor(cube,pos,scale);mi=c.create_dynamic_material_instance(0,basic);assert mi;mi.set_vector_parameter_value('Color',u.LinearColor(*col,1))
def light(loc,energy,color):
 a=spawn(u.PointLight,origin+V(*loc));assert a;lc=a.light_component;lc.set_mobility(u.ComponentMobility.MOVABLE);lc.set_intensity(energy);lc.set_light_color(u.LinearColor(*color,1));lc.set_attenuation_radius(1500);lc.set_editor_property('source_radius',70.)
light((380,480,450),320,(1,.92,.82));light((-320,280,280),190,(.79,.88,1));light((100,-320,400),260,(.91,.95,1))
old_palette=[(.255,.105,.044),(.105,.038,.019),(.340,.150,.062),(.012,.006,.003),(.300,.120,.028),(.460,.248,.112),(.041,.019,.016),(.135,.090,.061)]
actors=[]
for candidate,asset,palette in [(0,old,old_palette),(1,new,m['colors'])]:
 a,c=mesh_actor(asset,origin,V(100,100,100));a.set_actor_label('DB_ReadOnly_Candidate' if candidate else 'DB_ReadOnly_Control')
 slots=asset.get_editor_property('static_materials');assert len(slots)==8
 for i,s in enumerate(slots):
  slot=str(s.get_editor_property('material_slot_name'));index=m['slots'].index(slot);parent=asset.get_material(i)if candidate else basic;mi=c.create_dynamic_material_instance(i,parent);assert mi;mi.set_vector_parameter_value('Color',u.LinearColor(*palette[index],1))
 c.set_visibility(candidate==0,True);actors.append((a,c))
cam=spawn(u.CameraActor,origin+V(290,350,145),u.MathLibrary.find_look_at_rotation(origin+V(290,350,145),origin+V(0,15,65)));assert cam;cc=cam.camera_component;cc.set_editor_property('field_of_view',42.);cc.set_editor_property('constrain_aspect_ratio',False);cc.set_editor_property('post_process_blend_weight',1.)
pp=cc.get_editor_property('post_process_settings')
for k,v in dict(override_auto_exposure_method=True,auto_exposure_method=u.AutoExposureMethod.AEM_MANUAL,override_auto_exposure_apply_physical_camera_exposure=True,auto_exposure_apply_physical_camera_exposure=False,override_auto_exposure_bias=True,auto_exposure_bias=.45,override_motion_blur_amount=True,motion_blur_amount=0.,override_bloom_intensity=True,bloom_intensity=0.,override_vignette_intensity=True,vignette_intensity=0.).items():pp.set_editor_property(k,v)
cc.set_editor_property('post_process_settings',pp)
u.SystemLibrary.execute_console_command(None,'r.Fog 0');u.SystemLibrary.execute_console_command(None,'r.VolumetricFog 0');u.SystemLibrary.execute_console_command(None,'r.Atmosphere 0')
u.EditorPythonScripting.set_keep_python_script_alive(True)
phase=0;task=None;deadline=time.monotonic()+3;began=time.monotonic();files=[]
def finish(ok):
 global cb
 u.unregister_slate_post_tick_callback(cb)
 if ok:
  assert all(sha(C/(p[6:]+'.uasset'))==h for p,h in q['assets'].items()) and sha(C/'Models/Bear/SM_BrownBear.uasset')==q['originalAssetSHA256']
  (S/'DB_Studio_Receipt.json').write_text(json.dumps(dict(files=[str(x) for x in files],hashes=[sha(x)for x in files],oldAsset=q['originalAssetSHA256'],candidateAsset=q['assets']['/Game/Ravenwood/ReferenceArt/BearVisual_DB/SM_BrownBear_DB'],sameCamera=True,neutralLight=True,noSave=True),indent=2));u.log('RAVEN_DB_STUDIO_PASS two actual UE screenshots')
 u.EditorPythonScripting.set_keep_python_script_alive(False)
def tick(dt):
 global phase,task,deadline
 try:
  now=time.monotonic()
  if now-began>90:raise RuntimeError('Studio capture timeout')
  if now<deadline:return
  if task is None:
   filename=S/('DB_Control_UE.png' if phase==0 else 'DB_Candidate_UE.png')
   task=u.AutomationLibrary.take_high_res_screenshot(1600,1000,str(filename),cam,delay=1.0);assert task and task.is_valid_task();deadline=now+1.5
  else:
   if not task.is_task_done():return
   filename=S/('DB_Control_UE.png' if phase==0 else 'DB_Candidate_UE.png')
   if not filename.exists() or filename.stat().st_size<10000:return
   files.append(filename);u.log('RAVEN_DB_STUDIO_CAPTURE '+str(filename));task=None
   if phase==1:finish(True);return
   phase=1;actors[0][1].set_visibility(False,True);actors[1][1].set_visibility(True,True);deadline=now+3
 except Exception:
  u.log_error(traceback.format_exc());finish(False)
cb=u.register_slate_post_tick_callback(tick)
