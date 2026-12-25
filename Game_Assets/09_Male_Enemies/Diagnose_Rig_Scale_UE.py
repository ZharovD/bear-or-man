"""Read-only Unreal 5.9 diagnosis: compare mesh/skeleton reference bone
transforms against each NPC animation's stored tracks and runtime-equivalent
poses. Does not import, save or modify any asset, spawn a world actor or change
the skeleton. Run once in UnrealEditor-Cmd -run=pythonscript.
"""
import unreal as u
import json
import math
from pathlib import Path

ROOT='/Game/Ravenwood/Enemies'
IDS=('CH_Tall_Ranger','CH_Broad_Craftsman','CH_Average_Traveler')
CLIPS=('Idle','Walk','Run','Attack','Death')
LIB=u.EditorAssetLibrary
REP={}
ERRORS=[]
INTEREST=('Armature','Root','Pelvis','Thigh_L','Shin_L','Foot_L','Thigh_R','Shin_R','Foot_R','Head')
def log(kind,data):
    u.log('RAVEN_RIG_DIAG_'+kind+' '+json.dumps(data,ensure_ascii=True,separators=(',',':')))
def prop(obj,name,default=None):
    if obj is None:return default
    try:return obj.get_editor_property(name)
    except Exception:
        try:return getattr(obj,name)
        except Exception:return default
def method(obj,name,*args):
    if obj is None:return None
    try:return getattr(obj,name)(*args)
    except Exception:return None
def vector(v,quat=False):
    if v is None:return None
    try:
        return [float(getattr(v,k)) for k in ('x','y','z','w') if quat or k!='w']
    except Exception:return str(v)
def transform(t):
    if t is None:return None
    return dict(t=vector(prop(t,'translation')),s=vector(prop(t,'scale3d')),q=vector(prop(t,'rotation'),True))
def stats(arr,quat=False):
    if arr is None:return None
    vals=[vector(v,quat) for v in arr]
    if not vals:return dict(n=0)
    if not isinstance(vals[0],list):return dict(n=len(vals),first=vals[0],last=vals[-1])
    return dict(n=len(vals),first=vals[0],mid=vals[len(vals)//2],last=vals[-1],
                min=[min(x[i] for x in vals) for i in range(len(vals[0]))],
                max=[max(x[i] for x in vals) for i in range(len(vals[0]))])
def names(obj):
    out=[]
    for n in dir(obj):
        if any(s in n.lower() for s in ('data_model','track','bone_pose','ref_pose','controller')):
            out.append(n)
    return out
def asset(name,dest,typ):
    obj=LIB.load_asset(dest+'/'+name+'.'+name)
    if not isinstance(obj,typ):raise RuntimeError('missing '+dest+'/'+name)
    return obj
def import_settings(obj):
    d=prop(obj,'asset_import_data')
    report={}
    for k in ('convert_scene','convert_scene_unit','force_front_x_axis','import_uniform_scale',
              'import_translation','import_rotation','animation_length','preserve_local_transform',
              'use_default_sample_rate','custom_sample_rate'):
        v=prop(d,k)
        if v is not None:report[k]=str(v)
    f=method(d,'get_first_filename')
    if f: report['source_file']=str(f)
    return report
def model_for(anim):
    for pname in ('data_model_interface','data_model'):
        m=prop(anim,pname)
        if m is not None:return m,pname
    for mth in ('get_data_model_interface','get_data_model'):
        m=method(anim,mth)
        if m is not None:return m,mth
    return None,None
def raw_tracks(model):
    for mth in ('get_bone_animation_tracks','get_bone_tracks'):
        arr=method(model,mth)
        if arr is not None and len(arr):return list(arr),mth
    arr=prop(model,'bone_animation_tracks')
    if arr is not None and len(arr):return list(arr),'bone_animation_tracks'
    out=[]
    for name in method(model,'get_bone_track_names') or []:
        tr=method(model,'get_bone_track_by_name',name)
        if tr is not None:out.append(tr)
    return out,'get_bone_track_by_name'
def extension(ext,method_name,obj,*a):
    ret=method(ext,method_name,obj,*a)
    if ret is not None:return ret
    return method(obj,method_name,*a)
def poses(anim,mesh,kind,retarget,phases):
    ext=getattr(u,'AnimPoseExtensions',None)
    enums=getattr(u,'AnimDataEvalType',None)
    ev=getattr(enums,kind,None)
    if ev is None:return {'error':'missing eval enum '+kind}
    opts=u.AnimPoseEvaluationOptions()
    for k,v in dict(evaluation_type=ev,should_retarget=retarget,extract_root_motion=False,
                    incorporate_root_motion_into_pose=True,optional_skeletal_mesh=mesh,
                    retrieve_additive_as_full_pose=True,evaluate_curves=False).items():
        try:opts.set_editor_property(k,v)
        except Exception:pass
    spaces=getattr(u,'AnimPoseSpaces',None)
    local=getattr(spaces,'LOCAL',None)
    world=getattr(spaces,'WORLD',None)
    result=[]
    for phase in phases:
        time=min(anim.get_play_length(),max(0.,phase*anim.get_play_length()))
        pose=extension(ext,'get_anim_pose_at_time',anim,time,opts)
        if pose is None:return {'error':'pose evaluation unavailable','anim_methods':names(anim),'ext_methods':names(ext)}
        bn=extension(ext,'get_bone_names',pose)
        if bn is None:return {'error':'pose bone names unavailable','pose_methods':names(pose)}
        all_names=[str(n) for n in bn]
        report={'phase':phase,'time':time,'bones':{}}
        for n in all_names:
            if n not in INTEREST and n!=all_names[0]:continue
            tf=extension(ext,'get_bone_pose',pose,n,local) if local is not None else extension(ext,'get_bone_pose',pose,n)
            entry={'local':transform(tf)}
            if world is not None:entry['world']=transform(extension(ext,'get_bone_pose',pose,n,world))
            report['bones'][n]=entry
        result.append(report)
    return result
for ident in IDS:
    dest=ROOT+'/'+ident
    mesh=asset(ident,dest,u.SkeletalMesh)
    skel=asset(ident+'_Skeleton',dest,u.Skeleton)
    record={'mesh':mesh.get_path_name(),'skeleton':skel.get_path_name(),
            'mesh_import':import_settings(mesh),'mesh_ref':{},'skel_ref':{},'clips':{}}
    if prop(mesh,'skeleton') != skel:
        log('WARN',dict(id=ident,msg='mesh references a different skeleton'))
    # A transient unregistered component reads actual mesh reference transforms.
    # No world actor or package is created/saved.
    comp=None
    try:
        try:comp=u.SkeletalMeshComponent()
        except Exception:comp=u.new_object(u.SkeletalMeshComponent)
        comp.set_skeletal_mesh_asset(mesh)
        n=comp.get_num_bones()
        record['mesh_ref_count']=n
        for i in range(n):
            name=str(comp.get_bone_name(i))
            tf=comp.get_ref_pose_transform(i)
            record['mesh_ref'][name]={'index':i,'parent':str(comp.get_parent_bone(name)),**transform(tf)}
        log('MESH_REF',dict(id=ident,bones=record['mesh_ref'],import_settings=record['mesh_import']))
    except Exception as e:
        ERRORS.append((ident,'mesh ref',str(e)))
        log('WARN',dict(id=ident,mesh_ref_error=str(e),methods=names(comp)))
    # The Skeleton itself can differ from its mesh; query its reference pose.
    try:
        ext=getattr(u,'AnimPoseExtensions',None)
        pose=extension(ext,'get_reference_pose',skel)
        assert pose is not None
        bn=extension(ext,'get_bone_names',pose)
        assert bn is not None
        spaces=getattr(u,'AnimPoseSpaces',None)
        local=getattr(spaces,'LOCAL',None)
        world=getattr(spaces,'WORLD',None)
        for n in [str(x) for x in bn]:
            tf=extension(ext,'get_bone_pose',pose,n,local) if local is not None else extension(ext,'get_bone_pose',pose,n)
            e={'local':transform(tf)}
            if world is not None:e['world']=transform(extension(ext,'get_bone_pose',pose,n,world))
            record['skel_ref'][n]=e
        log('SKELETON_REF',dict(id=ident,bones=record['skel_ref']))
    except Exception as e:
        ERRORS.append((ident,'skeleton ref',str(e)))
        log('WARN',dict(id=ident,skeleton_ref_error=str(e),methods=names(skel)))
    for clip in CLIPS:
        anim=asset(ident+'_'+clip,dest,u.AnimSequence)
        c={'name':anim.get_path_name(),'length':anim.get_play_length(),
           'import':import_settings(anim),'raw':{},'poses':{}}
        model,pname=model_for(anim)
        c['model_property']=pname
        c['model_class']=str(method(model,'get_class')) if model is not None else None
        if model is not None:
            c['number_of_keys']=method(model,'get_number_of_keys')
            c['number_of_frames']=method(model,'get_number_of_frames')
            trs,mechanism=raw_tracks(model)
            c['raw_mechanism']=mechanism
            for tr in trs:
                name=str(prop(tr,'name'))
                raw=prop(tr,'internal_track_data')
                c['raw'][name]=dict(index=prop(tr,'bone_tree_index'),
                    pos=stats(prop(raw,'pos_keys')),scale=stats(prop(raw,'scale_keys')),
                    rot=stats(prop(raw,'rot_keys'),True))
            if not c['raw']:
                log('WARN',dict(id=ident,clip=clip,raw_track_methods=names(model)))
        else:
            log('WARN',dict(id=ident,clip=clip,anim_methods=names(anim)))
        log('TRACKS',dict(id=ident,clip=clip,length=c['length'],model=c['model_class'],
            settings=c['import'],raw=c['raw']))
        # Source versus compressed (runtime) poses, same actual skeletal mesh.
        # With retargeting off we see authored values; with retargeting on
        # and Compressed we see game-like result.
        for mode,retarget in (('SOURCE',False),('RAW',False),('COMPRESSED',True)):
            key=mode+('_RETARGET' if retarget else '')
            try:c['poses'][key]=poses(anim,mesh,mode,retarget,(0.,.5,.9))
            except Exception as e:c['poses'][key]={'error':str(e)}
        log('POSES',dict(id=ident,clip=clip,poses=c['poses']))
        record['clips'][clip]=c
    REP[ident]=record
out=Path(__file__).resolve().parent/'Rig_Diagnostic.json'
out.write_text(json.dumps({'variants':REP,'errors':ERRORS},indent=2),encoding='utf-8')
log('READY',dict(variants=len(REP),clips=sum(len(x['clips']) for x in REP.values()),errors=ERRORS,file=str(out)))
