"""Guarded repair for the PROVEN 100x Ranger FBX root unit mismatch.

UE legacy FBX removed the exact Blender 'Armature' parent for this one mesh.
The 16-bone Ranger mesh reference Root.scale=100, child translations in
meters; all five actual animation SOURCE and COMPRESSED Root scales=1.
The other two variants retain their Armature_00x parent and are not edited.

Rebuild ONLY the existing Root track, sampling exact source frame keys;
preserve root rotation, scale root translations by the proven unit factor
(Death's animated lifted Root is meter-local, unlike standalone UE root),
replace scale keys with the original mesh reference scale. Do not edit
skeleton, mesh, other tracks, settings, other variants or unrelated assets.
Validate all source-bone local poses and source/COMPRESSED world poses before
saving all five exact existing AnimSequence packages. Run once in otherwise
clean UnrealEditor-Cmd; aborts without saving if live preconditions fail.
"""
import unreal as u
import math
import json
from pathlib import Path

ID='CH_Tall_Ranger'
DEST='/Game/Ravenwood/Enemies/'+ID
CLIPS=('Idle','Walk','Run','Attack','Death')
LIB=u.EditorAssetLibrary
EXT=u.AnimPoseExtensions
LOCAL=u.AnimPoseSpaces.LOCAL
WORLD=u.AnimPoseSpaces.WORLD
FACTOR=100.0
EXPECTED={'Idle':49,'Walk':24,'Run':16,'Attack':25,'Death':28}
SEQ_KEYS=('rate_scale','interpolation','additive_anim_type','ref_pose_type',
    'ref_frame_index','ref_pose_seq','enable_root_motion','root_motion_root_lock',
    'force_root_lock','use_normalized_root_motion_scale','bone_compression_settings',
    'curve_compression_settings','variable_frame_stripping_settings','retarget_source',
    'retarget_source_asset','enable_retargeting','asset_import_data')
MISSING=object()

def check(ok,details):
    if not ok: raise RuntimeError('RAVEN_RANGER_ROOT_REPAIR_ABORT '+str(details))
def prop(o,k,default=MISSING):
    try:return o.get_editor_property(k)
    except Exception:
        try:return getattr(o,k)
        except Exception:return default
def method(o,k,*a):
    try:return getattr(o,k)(*a)
    except Exception:return None
def val(v):
    if v is MISSING:return '<unexposed>'
    if hasattr(v,'get_path_name'):return v.get_path_name()
    if isinstance(v,(str,int,float,bool,type(None))):return v
    try:return v.export_text()
    except Exception:return str(v)
def snapshot(o):
    return {k:val(prop(o,k)) for k in SEQ_KEYS}
def path(o):return o.get_path_name()
def load(n,ty):
    p=DEST+'/'+n+'.'+n
    o=LIB.load_asset(p)
    check(isinstance(o,ty) and path(o)==p,('exact asset',p,o))
    return o
def tup(v,q=False):return tuple(float(getattr(v,k)) for k in ('x','y','z','w') if q or k!='w')
def tr(t):
    return dict(t=tup(prop(t,'translation')),s=tup(prop(t,'scale3d')),q=tup(prop(t,'rotation'),True))
def norm(x):return math.sqrt(sum(v*v for v in x))
def dist(a,b):return norm(tuple(x-y for x,y in zip(a,b)))
def mul(a,f):return tuple(x*f for x in a)
def quatdiff(a,b):
    # q and -q represent the same orientation.
    return min(dist(a,b),dist(a,tuple(-x for x in b)))
def df(d):
    try:return {p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
    except Exception:return None
def pose(anim,mesh,time,mode,retarget):
    opts=u.AnimPoseEvaluationOptions()
    for k,v in dict(evaluation_type=getattr(u.AnimDataEvalType,mode),
        should_retarget=retarget,extract_root_motion=False,
        incorporate_root_motion_into_pose=True,optional_skeletal_mesh=mesh,
        retrieve_additive_as_full_pose=True,evaluate_curves=False).items():
        opts.set_editor_property(k,v)
    p=EXT.get_anim_pose_at_time(anim,time,opts)
    names=[str(n) for n in EXT.get_bone_names(p)]
    check(len(names)==16 and 'Root' in names and 'Head' in names,('pose bones',anim.get_name(),time,names))
    return {n:dict(local=tr(EXT.get_bone_pose(p,n,LOCAL)),
                   world=tr(EXT.get_bone_pose(p,n,WORLD))) for n in names}
def frame_rate(m):
    r=m.get_frame_rate()
    n=prop(r,'numerator');d=prop(r,'denominator')
    check(n is not MISSING and d is not MISSING and n>0 and d>0,('frame rate',r))
    return int(n),int(d)
def vec(t):return u.Vector(float(t[0]),float(t[1]),float(t[2]))
def quat(t):return u.Quat(float(t[0]),float(t[1]),float(t[2]),float(t[3]))
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def verify_local(o,n,where):
    check(dist(o['t'],n['t'])<.00012 and dist(o['s'],n['s'])<.00012 and
          quatdiff(o['q'],n['q'])<.00012,('child local changed',where,o,n))
def verify_source(old,new,where):
    max_world=0.
    for b in old:
        o,n=old[b],new[b]
        if b=='Root':
            check(dist(n['local']['s'],(FACTOR,FACTOR,FACTOR))<.003 and
                  dist(n['local']['t'],mul(o['local']['t'],FACTOR))<.015 and
                  quatdiff(o['local']['q'],n['local']['q'])<.00012,
                  ('root key mismatch',where,o['local'],n['local']))
        else:verify_local(o['local'],n['local'],(where,b))
        e=dist(n['world']['t'],mul(o['world']['t'],FACTOR))
        max_world=max(max_world,e)
        check(e<.12 and dist(n['world']['s'],mul(o['world']['s'],FACTOR))<.08 and
              quatdiff(o['world']['q'],n['world']['q'])<.00020,
              ('source world mismatch',where,b,e,o['world'],n['world']))
    return max_world
def verify_compressed(source,comp,where):
    max_error=0.
    for b in source:
        s=source[b]['world'];c=comp[b]['world']
        e=dist(s['t'],c['t']);max_error=max(max_error,e)
        check(e<4.0 and dist(s['s'],c['s'])<1.6 and quatdiff(s['q'],c['q'])<.035,
              ('compressed pose mismatch',where,b,e,s,c))
    check(dist(comp['Root']['local']['s'],(FACTOR,FACTOR,FACTOR))<.8,
          ('compressed root scale not restored',where,comp['Root']['local']))
    return max_error
def head_foot_height(p):
    return abs(p['Head']['world']['t'][2]-p['Foot_L']['world']['t'][2])

mesh=load(ID,u.SkeletalMesh)
skel=load(ID+'_Skeleton',u.Skeleton)
check(path(prop(mesh,'skeleton'))==path(skel),'mesh-skeleton reference changed')
# Actual live mesh local Root ref must match the measured diagnosis.
comp=u.SkeletalMeshComponent()
comp.set_skeletal_mesh_asset(mesh)
check(comp.get_num_bones()==16 and str(comp.get_bone_name(0))=='Root' and
      str(comp.get_parent_bone('Root'))=='None','unexpected Ranger hierarchy')
ref=tr(comp.get_ref_pose_transform(0))
check(dist(ref['s'],(100.,100.,100.))<1e-5 and norm(ref['t'])<1e-5,
      ('reference Root mismatch',ref))
pelvis=tr(comp.get_ref_pose_transform(comp.get_bone_index('Pelvis')))
shin=tr(comp.get_ref_pose_transform(comp.get_bone_index('Shin_L')))
foot=tr(comp.get_ref_pose_transform(comp.get_bone_index('Foot_L')))
check(.90<norm(pelvis['t'])<1.01 and .38<norm(shin['t'])<.41 and .42<norm(foot['t'])<.46,
      ('meter-local children expected',pelvis,shin,foot))
# Preserve exact real reference scale, rather than a guessed avatar scale.
ref_scale=ref['s']
allowed={DEST+'/'+ID+'_'+c for c in CLIPS}
plans=[];report={}
for c in CLIPS:
    anim=load(ID+'_'+c,u.AnimSequence)
    check(path(prop(anim,'skeleton'))==path(skel),(c,'skeleton mismatch'))
    model=prop(anim,'data_model_interface')
    ctrl=prop(anim,'controller')
    check(model is not MISSING and model is not None, (c,'no data model'))
    check(ctrl is not MISSING and ctrl is not None and
          callable(getattr(ctrl,'set_bone_track_keys',None)),(c,'controller unavailable'))
    names=[str(n) for n in model.get_bone_track_names()]
    check('root' in [name.lower() for name in names],(c,'existing root track missing',names))
    n=int(model.get_number_of_keys());nf=int(model.get_number_of_frames())
    rate=frame_rate(model)
    check(n==EXPECTED[c] and nf==n-1,(c,'key count unexpected',n,nf))
    length=float(anim.get_play_length())
    check(abs(nf*rate[1]/rate[0]-length)<.00001,(c,'frame/time mismatch',n,nf,rate,length))
    meta=snapshot(anim)
    check(meta.get('enable_root_motion',False)==False,(c,'unexpected enabled root motion'))
    notifies=prop(anim,'notifies')
    notify_count=len(notifies) if notifies is not MISSING and notifies is not None else None
    samples=[];positions=[];rotations=[];scales=[];prev_q=None
    for i in range(n):
        t=min(length,i*rate[1]/rate[0])
        b=pose(anim,mesh,t,'SOURCE',False)
        root=b['Root']['local']
        check(dist(root['s'],(1.,1.,1.))<.0001,(c,i,'root already repaired or unexpected scale',root))
        check(abs(norm(root['q'])-1)<.0001,(c,i,'invalid root quaternion',root))
        check(norm(b['Pelvis']['local']['t'])<1.05 and
              .35<norm(b['Shin_L']['local']['t'])<.45 and
              .42<norm(b['Foot_L']['local']['t'])<.46,(c,i,'child translations incompatible'))
        if c!='Death':check(norm(root['t'])<.0001,(c,i,'unexpected non-death root translation',root))
        else:check(abs(root['t'][0])<.001 and abs(root['t'][1])<.001 and
                   -.001<root['t'][2]<.7,(c,i,'unexpected death root floor motion',root))
        q0=root['q']
        if prev_q is not None and dot(prev_q,q0)<0:q0=tuple(-v for v in q0)
        prev_q=q0
        positions.append(vec(mul(root['t'],FACTOR)));rotations.append(quat(q0));scales.append(vec(ref_scale))
        samples.append((t,b))
    # Verify live compressed mismatch too; prevents correcting an already-normal
    # asset whose source/track data has been changed by a different workflow.
    old_compressed=pose(anim,mesh,0.,'COMPRESSED',True)
    check(dist(old_compressed['Root']['local']['s'],(1.,1.,1.))<.001,
          (c,'compressed root not the diagnosed value',old_compressed['Root']['local']))
    check(1.0<dist(samples[0][1]['Head']['world']['t'],samples[0][1]['Foot_L']['world']['t'])<2.1,
          (c,'old pose is not the measured tiny character'))
    plan=dict(c=c,anim=anim,model=model,ctrl=ctrl,names=names,n=n,nf=nf,rate=rate,
              length=length,meta=meta,notify_count=notify_count,samples=samples,
              pos=positions,rot=rotations,scale=scales)
    plans.append(plan)
    report[c]=dict(keys=n,length=length,frame_rate=rate,old_root_scale=(1,1,1),new_root_scale=ref_scale,
                   old_root_translation_first=samples[0][1]['Root']['local']['t'],
                   old_root_translation_last=samples[-1][1]['Root']['local']['t'])
    u.log('RAVEN_RANGER_ROOT_PREFLIGHT '+c+' '+json.dumps(report[c]))

check(len(plans)==5,'all five Ranger clips required')
dirty0=df(None)
if dirty0 is not None:check(not (dirty0 & allowed),'target clips already dirty before repair')
# No saves until the entire batch has passed all live checks.
for plan in plans:
    c,anim,model,ctrl=(plan[k] for k in ('c','anim','model','ctrl'))
    opened=False
    try:
        ctrl.open_bracket('Repair proven Blender Root cm conversion only',False);opened=True
        ok=ctrl.set_bone_track_keys(next(name for name in plan['names'] if name.lower()=='root'),plan['pos'],plan['rot'],plan['scale'],False)
        check(bool(ok),(c,'set_bone_track_keys failed'))
    finally:
        if opened:ctrl.close_bracket(False)
    # Exact same source key counts, clip duration, track list and settings.
    check(int(model.get_number_of_keys())==plan['n'] and int(model.get_number_of_frames())==plan['nf']
          and frame_rate(model)==plan['rate'] and abs(anim.get_play_length()-plan['length'])<1e-6,
          (c,'timing changed'))
    check([str(n) for n in model.get_bone_track_names()]==plan['names'],(c,'track list changed'))
    check(snapshot(anim)==plan['meta'] and path(prop(anim,'skeleton'))==path(skel),(c,'sequence settings changed'))
    notifies=prop(anim,'notifies')
    if plan['notify_count'] is not None:check(len(notifies)==plan['notify_count'],(c,'notifies changed'))
    max_world=0.;source_after=[]
    for i,(time,old) in enumerate(plan['samples']):
        new=pose(anim,mesh,time,'SOURCE',False)
        max_world=max(max_world,verify_source(old,new,(c,i)))
        source_after.append(new)
    # Runtime-equivalent compressed evaluation on the actual mesh.
    # UE may complete compression lazily during evaluation; the check aborts
    # instead of saving if any of these live poses still collapse to size 1.
    max_comp=0.
    for i in sorted({0,plan['n']//4,plan['n']//2,plan['n']*3//4,plan['n']-1}):
        time=plan['samples'][i][0]
        cached=pose(anim,mesh,time,'COMPRESSED',True)
        max_comp=max(max_comp,verify_compressed(source_after[i],cached,(c,i)))
    start_height=head_foot_height(source_after[0])
    check(115.<start_height<195.,(c,'rest/initial body height incorrect',start_height))
    if c=='Death':
        final=source_after[-1]
        check(head_foot_height(final)<85. and
              dist(final['Head']['world']['t'],final['Foot_L']['world']['t'])>100.,
              ('corpse final pose does not represent a full-size lying body',final))
    report[c].update(source_max_world_error_cm=max_world,compressed_max_world_error_cm=max_comp,
         initial_head_foot_z_cm=start_height,final_head_foot_z_cm=head_foot_height(source_after[-1]))
    u.log('RAVEN_RANGER_ROOT_VALIDATED '+c+' '+json.dumps(report[c]))

dirty1=df(None)
if dirty0 is not None and dirty1 is not None:
    unexpected=(dirty1-dirty0)-allowed
    check(not unexpected,('unintended packages modified',sorted(unexpected)))
check({path(p['anim']).split('.')[0] for p in plans}==allowed,'save scope mismatch')
for p in plans:check(LIB.save_loaded_asset(p['anim'],False),('save failed',path(p['anim'])))
(Path(__file__).resolve().parent/'Ranger_Root_Repair_QA.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
u.log('RAVEN_RANGER_ROOT_REPAIR_READY clips=5 root_scale=100 exact_skeleton=16')
