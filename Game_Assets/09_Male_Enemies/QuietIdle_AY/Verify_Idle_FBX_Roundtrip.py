"""Blender-only roundtrip of AY FBX animation outputs (never opens UE)."""
import bpy
import sys
import json
import hashlib
from pathlib import Path
src=Path(sys.argv[sys.argv.index('--')+1]).resolve()
m=json.loads((src/'Idle_QA_Manifest.json').read_text(encoding='utf-8'))
report={}
for ident,q in m['variants'].items():
    f=src/q['fbx_relpath']
    assert hashlib.sha256(f.read_bytes()).hexdigest()==q['fbx_sha256']
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(f),use_anim=True)
    rigs=[o for o in bpy.data.objects if o.type=='ARMATURE']
    assert len(rigs)==1 and not [o for o in bpy.data.objects if o.type=='MESH'],(ident,'animation-only expected')
    rig=rigs[0]
    bones=set(rig.pose.bones.keys())
    essential={'Root','Pelvis','Spine','Head'}|{p+'_'+s for p in ('UpperArm','Forearm','Hand','Thigh','Shin','Foot') for s in ('L','R')}
    assert bones==essential,(ident,bones)
    act=rig.animation_data.action if rig.animation_data else None
    assert act,(ident,'no active imported action')
    start,end=act.frame_range
    assert abs((end-start)/24.-q['duration_sec'])<.045,(ident,start,end,q['duration_sec'])
    scene=bpy.context.scene
    first=None;last=None;max_drift=0.
    # Measure imported animation in world scale; Blender FBX may use different object
    # scale than source, so normalize distance using first head-to-foot height.
    times=[start+(end-start)*i/16 for i in range(17)]
    for i,t in enumerate(times):
        scene.frame_set(int(t),subframe=t-int(t));bpy.context.view_layer.update()
        p={n:rig.matrix_world@rig.pose.bones[n].head for n in ('Head','Foot_L','Foot_R','Root')}
        if i==0:
            first={k:v.copy() for k,v in p.items()}
            height=abs(p['Head'].z-p['Foot_L'].z)
            # Blender import world often uses actual meters; invariant normalized drift.
            assert height>1e-4,(ident,'collapsed')
        max_drift=max(max_drift,max((p['Foot_'+s]-first['Foot_'+s]).length for s in ('L','R')))
        last=p
    normalized_drift=max_drift/height
    loop=max((last[k]-first[k]).length for k in first)/height
    assert normalized_drift<.003 and loop<.003,(ident,'roundtrip foot drift/loop',normalized_drift,loop)
    report[ident]=dict(animation=act.name,rig=rig.name,bones=len(bones),meshes=0,
                       frame_span=[float(start),float(end)],head_foot_height=height,
                       relative_foot_drift=normalized_drift,relative_loop_position_error=loop)
    print('RAVEN_AY_FBX_ROUNDTRIP',ident,json.dumps(report[ident]),flush=True)
(src/'FBX_Roundtrip_QA.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print('RAVEN_AY_FBX_ROUNDTRIP_ALL_PASS',len(report),flush=True)
