"""BB quick, isolated Blender comparison + accepted pose source QA.
No live writes, no Unreal, no video. Run after permitted window, -t 2.
"""
import bpy,sys,json,hashlib,math
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
PROJECT,CAND=map(Path,sys.argv[sys.argv.index('--')+1:sys.argv.index('--')+3])
m=json.loads((CAND/'BB_Sleeve_Manifest.json').read_text(encoding='utf-8'))
source=PROJECT/m['source_blend']
candidate=CAND/'Pinewatch_Male_Enemies_RoundedSleeves_BB.blend'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(source)==m['source_blend_sha256'] and sha(candidate)==m['editable_candidate_sha256']
IDS=tuple(m['variants'])
base=PROJECT/'Game_Assets'/'09_Male_Enemies'
idle=base/'QuietIdle_AY'/'Pinewatch_Male_Enemies_QuietIdle_AY.blend'
gait=base/'Pinewatch_Male_Enemies_PlantedGait.blend'
assert idle.is_file() and gait.is_file()

def compare_render(blend,label):
    bpy.ops.wm.open_mainfile(filepath=str(blend))
    sc=bpy.context.scene
    for ident in IDS:
        rig=bpy.data.objects[ident+'_Rig']
        rig.data.pose_position='REST'
    for obj in sc.objects:
        obj.hide_render=obj.name not in IDS and obj.type=='MESH'
    bpy.context.view_layer.update()
    cam_data=bpy.data.cameras.new('BB_ComparisonCamera')
    cam=bpy.data.objects.new('BB_ComparisonCamera',cam_data);sc.collection.objects.link(cam)
    cam.location=(-.58,-7.5,1.45)
    cam.rotation_euler=(Vector((0,0,1.45))-cam.location).to_track_quat('-Z','Y').to_euler()
    cam_data.type='ORTHO';cam_data.ortho_scale=4.45;sc.camera=cam
    sc.render.engine='BLENDER_WORKBENCH'
    shading=sc.display.shading
    shading.light='STUDIO';shading.color_type='MATERIAL'
    shading.show_shadows=True;shading.show_cavity=True
    shading.cavity_type='BOTH';shading.cavity_ridge_factor=1.1;shading.cavity_valley_factor=.8
    shading.show_specular_highlight=True
    shading.background_type='WORLD'
    if sc.world is None:sc.world=bpy.data.worlds.new('BB_ComparisonWorld')
    sc.world.color=(.065,.075,.09)
    sc.render.resolution_x=1440;sc.render.resolution_y=650;sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG';sc.render.film_transparent=False
    sc.render.filepath=str(CAND/('BB_Geometry_'+label+'.png'))
    bpy.ops.render.render(write_still=True)
    print('RAVEN_BB_COMPARE',label,sc.render.filepath,flush=True)

# Render both from deliberately identical camera/shading/rest conditions. These
# are geometry-color source renders, not Unreal screenshots or runtime proof.
compare_render(source,'Before')
compare_render(candidate,'After')
bpy.ops.wm.open_mainfile(filepath=str(candidate))
sc=bpy.context.scene

# Append only accepted animation datablocks into this unsaved QA scene. Do not
# overwrite/delete original action objects, change an asset, export animations or
# save the candidate .blend again.
def import_actions(path,names):
    with bpy.data.libraries.load(str(path),link=False) as (fr,to):
        assert all(n in fr.actions for n in names),(path,list(fr.actions))
        to.actions=list(names)
    return dict(zip(names,to.actions))
idles=import_actions(idle,[i+'_Idle' for i in IDS])
gaits=import_actions(gait,[i+'_'+c for i in IDS for c in ('Walk','Run')])
report={}
for ident in IDS:
    rig=bpy.data.objects[ident+'_Rig'];mesh=bpy.data.objects[ident]
    d=m['variants'][ident];data=mesh.data
    source_rest=rig.matrix_world.inverted()@mesh.matrix_world
    rest=[source_rest@v.co for v in data.vertices]
    cap=d['candidate_cap_indices']
    torso_set=set(d['torso_indices'])
    torso_faces=[tuple(p.vertices) for p in data.polygons if all(i in torso_set for i in p.vertices)]
    assert len(torso_faces)>0
    sleeve_set=set(d['candidate_sleeve_indices']['L']+d['candidate_sleeve_indices']['R'])
    sleeve_edges=[(tuple(e.vertices),(rest[e.vertices[0]]-rest[e.vertices[1]]).length) for e in data.edges if all(i in sleeve_set for i in e.vertices)]
    assert all(l>1e-5 for _,l in sleeve_edges)
    info={}
    for clip,act in [('Idle',idles[ident+'_Idle']),('Walk',gaits[ident+'_Walk']),('Run',gaits[ident+'_Run'])]:
        rig.animation_data_create();rig.data.pose_position='POSE';rig.animation_data.action=act
        if hasattr(act,'slots') and len(act.slots)==1:rig.animation_data.action_slot=act.slots[0]
        a,b=act.frame_range;samples=[]
        for i in range(9):
            phase=i/8;t=a+(b-a)*phase;sc.frame_set(int(t),subframe=t-int(t));bpy.context.view_layer.update()
            e=mesh.evaluated_get(bpy.context.evaluated_depsgraph_get());tmp=e.to_mesh()
            try:
                assert len(tmp.vertices)==len(data.vertices)
                posed=[source_rest@v.co for v in tmp.vertices]
                tree=BVHTree.FromPolygons(posed,torso_faces,all_triangles=False)
                distances=[]
                for ids in cap.values():
                    for j in ids:
                        x,n,fi,dr=tree.find_nearest(posed[j]);assert x is not None
                        distances.append((posed[j]-x).dot(n))
                strain=[(posed[k]-posed[l]).length/r for (k,l),r in sleeve_edges]
                worst=max(distances)
                assert worst<.025,(ident,clip,phase,'cap escaped torso',worst)
                assert min(strain)>.075 and max(strain)<3.5,(ident,clip,phase,'deformation edge strain',min(strain),max(strain))
                samples.append(dict(phase=phase,max_signed_cap_cm=worst*100,min_edge_ratio=min(strain),max_edge_ratio=max(strain)))
            finally:e.to_mesh_clear()
        info[clip]=dict(duration_sec=(b-a)/24.,frame_span=[float(a),float(b)],
                        max_signed_cap_cm=max(x['max_signed_cap_cm'] for x in samples),
                        min_edge_ratio=min(x['min_edge_ratio'] for x in samples),
                        max_edge_ratio=max(x['max_edge_ratio'] for x in samples),samples=samples)
    report[ident]=info
    print('RAVEN_BB_ACCEPTED_POSES',ident,json.dumps({k:{a:b for a,b in v.items() if a!='samples'} for k,v in info.items()}),flush=True)
(CAND/'BB_AcceptedPose_QA.json').write_text(json.dumps(dict(idle_source=str(idle.relative_to(PROJECT)),idle_sha256=sha(idle),
    gait_source=str(gait.relative_to(PROJECT)),gait_sha256=sha(gait),variants=report),indent=2)+'\n',encoding='utf-8')
assert sha(source)==m['source_blend_sha256'] and sha(candidate)==m['editable_candidate_sha256']
print('RAVEN_BB_COMPARE_AND_ACCEPTED_POSES_PASS',len(report),flush=True)
