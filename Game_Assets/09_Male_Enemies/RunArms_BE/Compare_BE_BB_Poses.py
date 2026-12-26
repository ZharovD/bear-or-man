"""BE actual BB mesh posed source clearance and identical stills. No live edits."""
import bpy,sys,json,math,hashlib
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
P,C=map(Path,sys.argv[sys.argv.index('--')+1:sys.argv.index('--')+3])
m=json.loads((C/'BE_Run_Manifest.json').read_text())
bb=P/'Saved'/'BB_MaleVisual_Audit'/'CandidateV2'
bm=json.loads((bb/'BB_Sleeve_Manifest.json').read_text())
source=bb/'Pinewatch_Male_Enemies_RoundedSleeves_BB.blend'
candidate=C/'Pinewatch_Male_Enemies_RunArms_BE.blend'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(source)==bm['editable_candidate_sha256'] and sha(candidate)==m['editable_candidate_sha256']
bpy.ops.wm.open_mainfile(filepath=str(source));sc=bpy.context.scene
IDS=tuple(m['variants'])
names=tuple(m['variants'][i][k] for i in IDS for k in ('source_action','candidate_action'))
with bpy.data.libraries.load(str(candidate),link=False) as (fr,to):
    assert all(n in fr.actions for n in names)
    to.actions=list(names)
actions=dict(zip(names,to.actions))
camdata=bpy.data.cameras.new('BE_Camera');cam=bpy.data.objects.new('BE_Camera',camdata);sc.collection.objects.link(cam);sc.camera=cam
camdata.type='ORTHO';camdata.ortho_scale=1.60
sc.render.engine='BLENDER_WORKBENCH';s=sc.display.shading
s.light='STUDIO';s.color_type='MATERIAL';s.show_shadows=True;s.show_cavity=True;s.cavity_type='BOTH';s.cavity_ridge_factor=1.0;s.cavity_valley_factor=.7;s.show_specular_highlight=True;s.background_type='WORLD'
if not sc.world:sc.world=bpy.data.worlds.new('BE_Compare')
sc.world.color=(.065,.075,.09)
sc.render.resolution_x=512;sc.render.resolution_y=512;sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG';sc.render.film_transparent=False
report={}
for ident in IDS:
    rig=bpy.data.objects[ident+'_Rig'];mesh=bpy.data.objects[ident];data=mesh.data
    d=bm['variants'][ident];assert len(data.vertices)==d['candidate_vertices']
    transform=rig.matrix_world.inverted()@mesh.matrix_world
    rest=[transform@v.co for v in data.vertices]
    torso_set=set(d['torso_indices']);torso_faces=[tuple(p.vertices) for p in data.polygons if all(i in torso_set for i in p.vertices)]
    assert torso_faces
    distal={}
    for side in ('L','R'):
        shoulder=rig.data.bones['UpperArm_'+side].head_local
        groups={mesh.vertex_groups[p+'_'+side].index for p in ('UpperArm','Forearm','Hand')}
        distal[side]=[i for i,v in enumerate(data.vertices) if sum(g.weight for g in v.groups if g.group in groups)>.95 and (rest[i]-shoulder).length>.17]
        assert len(distal[side])>50,(ident,side,len(distal[side]))
    def clearance(tree,p):
        loc,n,idx,d=tree.find_nearest(p);assert loc is not None
        return float((p-loc).dot(n))
    runs={}
    for label,key in [('Before','source_action'),('After','candidate_action')]:
        act=actions[m['variants'][ident][key]]
        rig.animation_data_create();rig.animation_data.action=act;rig.animation_data.action_slot=act.slots[0];rig.data.pose_position='POSE'
        a,b=act.frame_range;samples=[]
        for i in range(round((b-a)*4)+1):
            t=a+i*.25;sc.frame_set(int(t),subframe=t-int(t));bpy.context.view_layer.update()
            e=mesh.evaluated_get(bpy.context.evaluated_depsgraph_get());tmp=e.to_mesh()
            try:
                posed=[transform@v.co for v in tmp.vertices]
                tree=BVHTree.FromPolygons(posed,torso_faces,all_triangles=False)
                vals={side:[clearance(tree,posed[k]) for k in inds] for side,inds in distal.items()}
                samples.append({'phase':(t-a)/(b-a),'min_signed_cm':{side:100*min(v) for side,v in vals.items()},'inside_counts':{side:sum(d<-.001 for d in v) for side,v in vals.items()},'world_feet':{side:list(rig.matrix_world@rig.pose.bones['Foot_'+side].head) for side in ('L','R')}})
            finally:e.to_mesh_clear()
        runs[label]=samples
        for phase in (0.,.5):
            t=a+(b-a)*phase;sc.frame_set(int(t),subframe=t-int(t));bpy.context.view_layer.update()
            for obj in sc.objects:
                if obj.type=='MESH':obj.hide_render=obj.name!=ident
            target=rig.matrix_world@Vector((0,-.045,rig.data.bones['Spine'].tail_local.z-.20))
            cam.location=target+Vector((1.1,-.28,.07));cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
            sc.render.filepath=str(C/f'BE_{ident}_{label}_Phase{int(phase*100):02}.png')
            bpy.ops.render.render(write_still=True)
    assert len(runs['Before'])==len(runs['After'])
    worst={label:min(x for row in samples for x in row['min_signed_cm'].values()) for label,samples in runs.items()}
    inside={label:sum(x for row in samples for x in row['inside_counts'].values()) for label,samples in runs.items()}
    footerr=max((Vector(a['world_feet'][side])-Vector(b['world_feet'][side])).length for a,b in zip(runs['Before'],runs['After']) for side in ('L','R'))
    report[ident]={'worst_distal_signed_cm':worst,'distal_inside_samples':inside,'world_foot_max_error_m':footerr,'sample_count':len(runs['Before']),'distal_vertex_counts':{s:len(v) for s,v in distal.items()},'runs':runs}
    print('RAVEN_BE_BB_POSES',ident,json.dumps({k:v for k,v in report[ident].items() if k!='runs'}),flush=True)
(C/'BE_BB_Pose_QA.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
assert all(v['world_foot_max_error_m']<1e-6 and v['distal_inside_samples']['After']==0 for v in report.values()),'actual BB distal torso intersection'
assert sha(source)==bm['editable_candidate_sha256'] and sha(candidate)==m['editable_candidate_sha256']
print('RAVEN_BE_BB_POSE_PASS',flush=True)
