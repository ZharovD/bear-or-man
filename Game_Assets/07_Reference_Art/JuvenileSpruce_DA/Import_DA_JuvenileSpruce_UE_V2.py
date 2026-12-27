"""Import exactly one cosmetic juvenile spruce candidate. Diagnostic by default, explicit save only."""
import hashlib,json,os,re
from pathlib import Path
import unreal as u
HERE=Path(__file__).resolve().parent;ROOT=next(p for p in HERE.parents if (p/'Bear_or_man.uproject').is_file());SRC=HERE/'CandidateV2';d=json.loads((SRC/'DA_Manifest.json').read_text(encoding='utf-8'));name='SM_Raven_JuvenileSpruce_DA';path=SRC/(name+'.fbx');base='/Game/Ravenwood/ReferenceArt/JuvenileSpruce_DA';target=base+'/'+name;SAVE=os.environ.get('RAVEN_DA_SAVE')=='1';lib=u.EditorAssetLibrary;sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
assert sm is not None,'full editor subsystem required'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(path)==d['fbxSHA256'] and sha(SRC/'Ravenwood_JuvenileSpruce_DA.blend')==d['blendSHA256'] and sha(ROOT/d['source'])==d['sourceSHA256'] and sha(ROOT/d['existingHelper'])==d['helperSHA256'];assert 3000<d['triangles']<11000 and len(d['materials'])==2
roundtrip=json.loads((SRC/'DA_FBX_Roundtrip.json').read_text());assert roundtrip['triangles']==d['triangles'] and roundtrip['vertices']==d['vertices'] and roundtrip['materials']==d['materials'] and roundtrip['degenerate']==0 and roundtrip['uvs']==1
pin={'/Game/Ravenwood/Materials/M_Bark_Spruce':'33e0f6afdd2b4d36176ae77658c496c81ca5ed6b8d3d0d969f03f95b26b324a3','/Game/Ravenwood/Materials/M_Needles_Spruce':'7419fb995cc5cf19cc3bb2f016031ef645cd110824fd4659b4fe5addfc9a18c9'}
content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()));file=lambda p:content/(p[6:]+'.uasset')
def guard(expected):
 actual={str(p.get_name())for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()};assert actual==expected and not u.EditorLoadingAndSavingUtils.get_dirty_map_packages(),(actual,expected)
def check_pin():assert all(sha(file(p))==h for p,h in pin.items())
check_pin();guard(set());assert not lib.does_asset_exist(target) and not file(target).exists()
mats={k:lib.load_asset(k)for k in pin};assert all(isinstance(x,u.MaterialInterface)for x in mats.values())
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0');assert u.SystemLibrary.get_console_variable_int_value('Interchange.FeatureFlags.Import.FBX')==0
opt=u.FbxImportUI()
for k,v in dict(automated_import_should_detect_type=False,mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH,import_mesh=True,import_materials=False,import_textures=False,import_as_skeletal=False).items():opt.set_editor_property(k,v)
data=opt.get_editor_property('static_mesh_import_data')
for k,v in dict(combine_meshes=True,auto_generate_collision=False,convert_scene=True,convert_scene_unit=True).items():data.set_editor_property(k,v)
task=u.AssetImportTask()
for k,v in dict(automated=True,save=False,replace_existing=False,filename=path.as_posix(),destination_path=base,destination_name=name,factory=u.FbxFactory(),options=opt).items():task.set_editor_property(k,v)
u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task]);guard({target});assert {str(x).split('.')[0]for x in task.get_editor_property('imported_object_paths')}=={target}
mesh=lib.load_asset(target);assert isinstance(mesh,u.StaticMesh) and mesh.get_path_name()==target+'.'+name
assert mesh.get_num_triangles(0)==d['triangles'] and mesh.get_num_sections(0)==2 and sm.get_lod_count(mesh)==1
slots=mesh.get_editor_property('static_materials');assert len(slots)==2;seen=set()
for i,slot in enumerate(slots):
 label=str(slot.get_editor_property('imported_material_slot_name')).lower();kind='M_Bark_Spruce' if 'bark' in label else 'M_Needles_Spruce' if 'needle' in label else '';assert kind and kind not in seen,label;seen.add(kind);mesh.set_material(i,mats['/Game/Ravenwood/Materials/'+kind])
opts=u.StaticMeshReductionOptions();opts.set_editor_property('auto_compute_lod_screen_size',False);levels=[]
for fraction,screen in ((1.,1.),(.52,.27),(.21,.108),(.075,.042)):
 level=u.StaticMeshReductionSettings();level.set_editor_property('percent_triangles',fraction);level.set_editor_property('screen_size',screen);levels.append(level)
opts.set_editor_property('reduction_settings',levels);assert sm.set_lods(mesh,opts)==4
tris=[mesh.get_num_triangles(i)for i in range(4)];assert tris[0]==d['triangles'] and all(0<b<a for a,b in zip(tris,tris[1:]));assert mesh.get_num_lods()==4
screens=[1.,.27,.108,.042];actual_screens=list(sm.get_lod_screen_sizes(mesh));if_wrong=any(abs(a-b)>0.0001 for a,b in zip(screens,actual_screens)) or len(actual_screens)!=4
if if_wrong:sm.set_lod_screen_sizes(mesh,screens)
actual_screens=list(sm.get_lod_screen_sizes(mesh));assert len(actual_screens)==4 and all(abs(a-b)<0.0001 for a,b in zip(screens,actual_screens)),actual_screens
for lod in range(4):
 for i in range(mesh.get_num_sections(lod)):
  sm.enable_section_collision(mesh,False,lod,i);assert not sm.is_section_collision_enabled(mesh,lod,i)
assert sm.get_simple_collision_count(mesh)==0 and mesh.get_editor_property('body_setup').get_editor_property('collision_trace_flag')!=u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
bound=mesh.get_bounds();lo,hi=d['bounds'];expected=[(hi[i]-lo[i])*50 for i in range(3)];actual=[bound.box_extent.x,bound.box_extent.y,bound.box_extent.z];assert all(abs(x-y)<2 for x,y in zip(sorted(actual[:2]),sorted(expected[:2])))and abs(actual[2]-expected[2])<2;assert abs(bound.origin.z-bound.box_extent.z-lo[2]*100)<1.0
assert {mesh.get_material(i).get_path_name().split('.')[0]for i in range(2)}==set(pin) and sm.get_num_uv_channels(mesh,0)>0
check_pin();guard({target});assert not file(target).exists()
u.log(f'RAVEN_DA_IMPORT_VERIFIED triangles={tris} screens={list(sm.get_lod_screen_sizes(mesh))} bounds={bound} materials=2 collision=0')
if SAVE:
 assert lib.save_loaded_asset(mesh,False) and file(target).is_file();guard(set());check_pin();u.log('RAVEN_DA_SAVE_VERIFIED '+sha(file(target)))
else:u.log('RAVEN_DA_UNSAVED_PASS')




