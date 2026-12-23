import bpy,sys,os,math,json,re
from mathutils import Vector, Quaternion
from pathlib import Path
src=Path(sys.argv[sys.argv.index('--')+1]); out=Path(sys.argv[sys.argv.index('--')+2])
out.mkdir(parents=True,exist_ok=True)
sys.argv[sys.argv.index('--')+1]=str(out)
exec(compile(src.read_text(encoding="utf-8").split("xs=[")[0],str(src),'exec'))
out=Path(out)
sc=bpy.context.scene
sc.render.fps=24
rigs=[]
def configure(spec):
    global joined
    id,H,chest,belly,hip,depth,leg,hw,kind,palette=spec
    base=leg*H; top=H-.28; shoulder=chest*.92; endx=shoulder+.198; wristz=base-.166
    joints={'Root':((0,0,0),(0,0,.1),None),
      'Pelvis':((0,0,base-.09),(0,0,base+.05),'Root'),
      'Spine':((0,0,base+.05),(0,.014,top-.045),'Pelvis'),
      'Head':((0,.014,top-.025),(0,.017,H),'Spine')}
    for s,tag in [(-1,'L'),(1,'R')]:
        lx=hip*.56; ankle=lx+.031
        joints['UpperArm_'+tag]=((s*shoulder,.011,top-.033),(s*(shoulder+.124),.001,top-.255),'Spine')
        joints['Forearm_'+tag]=(joints['UpperArm_'+tag][1],(s*endx,-.025,wristz+.018),'UpperArm_'+tag)
        joints['Hand_'+tag]=(joints['Forearm_'+tag][1],(s*(endx+.017),-.028,wristz-.075),'Forearm_'+tag)
        joints['Thigh_'+tag]=((s*lx,.005,base-.075),(s*(lx+.012),-.006,base*.55),'Pelvis')
        joints['Shin_'+tag]=(joints['Thigh_'+tag][1],(s*ankle,.012,.139),'Thigh_'+tag)
        joints['Foot_'+tag]=(joints['Shin_'+tag][1],(s*ankle,-.12,.04),'Shin_'+tag)
    def join_rig(n):
        for p in parts:
            nm=re.sub(r'\.\d+$','',p.name)
            coords=[p.matrix_world@v.co for v in p.data.vertices]
            center=sum(coords,Vector())/len(coords)
            tag='L' if center.x<0 else 'R'
            groups={bone:p.vertex_groups.new(name=bone) for bone in joints if bone!='Root'}
            def add(i,name,w):
                if w>0.00001: groups[name].add([i],float(w),'REPLACE')
            def blend(i,lo,hi,z,cut,span):
                w= max(0,min(1,(z-cut+span)/(2*span)))
                add(i,lo,1-w);add(i,hi,w)
            for i,v in enumerate(coords):
                if nm.startswith('Sleeve'):
                    cut=top-.255
                    blend(i,'Forearm_'+tag,'UpperArm_'+tag,v.z,cut,.085)
                elif nm.startswith('Cuff') or nm in ('Faceted hand','Thumb'):
                    add(i,'Hand_'+tag,1)
                elif nm.startswith('Trouser leg') or nm=='Field knee patch':
                    blend(i,'Shin_'+tag,'Thigh_'+tag,v.z,base*.55,.10)
                elif nm.startswith('Boot'):
                    add(i,'Foot_'+tag,1)
                elif center.z > top+.023 or nm in ('Neck','Face','Ear','Upper eyelid','Eye','Iris','Eyebrow','Nose','Mouth','Full square beard','Moustache','Knitted cap','Cap turned hem','Faceted hair cap','Temple hair','Brush-up hair','Side-swept forelock','Sideburn'):
                    add(i,'Head',1)
                else:
                    blend(i,'Pelvis','Spine',v.z,base+.07,.11)
        bpy.ops.object.select_all(action='DESELECT')
        for p in parts:p.select_set(True)
        bpy.context.view_layer.objects.active=parts[0];bpy.ops.object.join()
        o=bpy.context.object;o.name=n;o.data.name=n+'_Mesh'
        bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
        for f in o.data.polygons: f.use_smooth=True
        bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.uv.smart_project(island_margin=.009);bpy.ops.object.mode_set(mode='OBJECT')
        return o
    joined=join_rig
    mesh=make(*spec)
    arm_data=bpy.data.armatures.new(id+'_Skeleton')
    arm=bpy.data.objects.new('Armature',arm_data);sc.collection.objects.link(arm)
    bpy.ops.object.select_all(action='DESELECT');arm.select_set(True);bpy.context.view_layer.objects.active=arm
    bpy.ops.object.mode_set(mode='EDIT')
    for name,(head,tail,parent) in joints.items():
        bone=arm_data.edit_bones.new(name);bone.head=head;bone.tail=tail
        if parent:bone.parent=arm_data.edit_bones[parent]
        bone.use_deform=name!='Root'
    bpy.ops.object.mode_set(mode='OBJECT')
    mesh.parent=arm
    mod=mesh.modifiers.new('Armature','ARMATURE');mod.object=arm;mod.use_deform_preserve_volume=True
    arm.show_in_front=True
    for p in arm.pose.bones:p.rotation_mode='QUATERNION'
    def select(mesh_on=True):
        bpy.ops.object.select_all(action='DESELECT');arm.select_set(True);mesh.select_set(mesh_on);bpy.context.view_layer.objects.active=arm
    def export(path,anim,mesh_on=True):
        select(mesh_on)
        bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={'ARMATURE','MESH'} if mesh_on else {'ARMATURE'},apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False,armature_nodetype='NULL',use_armature_deform_only=False,bake_anim=anim,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,bake_anim_force_startend_keying=True,bake_anim_simplify_factor=0)
    folder=out/id;folder.mkdir(exist_ok=True)
    export(folder/(id+'.fbx'),False)
    def q(name,axis,angle):
        pb=arm.pose.bones[name]
        local=pb.bone.matrix_local.to_quaternion().inverted() @ Vector(axis)
        pb.rotation_quaternion=Quaternion(local,math.radians(angle))
    def loc(name,world):
        pb=arm.pose.bones[name];pb.location=pb.bone.matrix_local.to_quaternion().inverted() @ Vector(world)
    def clear():
        for pb in arm.pose.bones:pb.rotation_quaternion=Quaternion();pb.location=(0,0,0)
    def anim(clip,frames):
        act=bpy.data.actions.new(id+'_'+clip);act.use_fake_user=True
        arm.animation_data_create();arm.animation_data.action=act
        sc.frame_start=1;sc.frame_end=frames
        for f in range(1,frames+1):
            t=(f-1)/(frames-1);phase=t*2*math.pi
            clear()
            if clip=='Idle':
                loc('Pelvis',(0,0,.004*math.sin(phase)))
                q('Spine',(1,0,0),1.2*math.sin(phase));q('Head',(0,0,1),2*math.sin(phase))
            elif clip in ('Walk','Run'):
                run=clip=='Run'
                stride=31 if run else 20
                loc('Pelvis',(0,0,(.025 if run else .012)*(1-math.cos(phase*2))-.016))
                q('Spine',(1,0,0),10 if run else 2)
                for tag,offset in [('L',0),('R',math.pi)]:
                    a=phase+offset
                    q('Thigh_'+tag,(1,0,0),stride*math.sin(a))
                    q('Shin_'+tag,(1,0,0),-max(0,-math.cos(a))*(65 if run else 38))
                    q('Foot_'+tag,(1,0,0),8*math.cos(a))
                    q('UpperArm_'+tag,(1,0,0),-(36 if run else 18)*math.sin(a))
                    q('Forearm_'+tag,(1,0,0),-44 if run else -14)
            elif clip=='Attack':
                # visible wind-up, strike, return
                wind=math.sin(math.pi*min(1,t/.35)) if t<=.35 else 0
                hit=max(0,1-abs(t-.42)/.24)
                q('Spine',(0,0,1),-13*wind+17*hit)
                q('Spine',(1,0,0),8*hit)
                q('UpperArm_R',(1,0,0),30*wind-83*hit)
                q('Forearm_R',(1,0,0),-35*wind-7*hit)
                q('UpperArm_L',(1,0,0),-18*hit)
                q('Thigh_L',(1,0,0),-9*hit)
                loc('Pelvis',(0,-.035*hit,-.01*hit))
            for pb in arm.pose.bones:
                pb.keyframe_insert(data_path='rotation_quaternion',frame=f,group=pb.name)
                pb.keyframe_insert(data_path='location',frame=f,group=pb.name)
        sc.frame_set(1)
        export(folder/(id+'_'+clip+'.fbx'),True,False)
        arm.animation_data.action=None;clear()
    for clip,frames in [('Idle',49),('Walk',25),('Run',19),('Attack',25)]:anim(clip,frames)
    colors={m.name:list(m.diffuse_color) for m in mesh.data.materials}
    (folder/'Materials.json').write_text(json.dumps(colors,indent=2))
    rigs.append((arm,mesh))
    print('RIG_OK',id,len(arm_data.bones),len(mesh.data.vertices),flush=True)
for spec in specs[:3]:configure(spec)
for i,(arm,mesh) in enumerate(rigs):
    arm.name=specs[i][0]+'_Rig';arm.location.x=(i-1)*1.5
sc.frame_start=1;sc.frame_end=49;sc.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Pinewatch_Male_Enemies_Rigged.blend'))
print('ALL_MALE_RIGS_READY',flush=True)

