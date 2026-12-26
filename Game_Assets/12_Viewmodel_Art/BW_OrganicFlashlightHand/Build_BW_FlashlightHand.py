"""BW original organic adult female flashlight hand only, visual art.
No weapon pose, gameplay/input/physics, no external content.
Uses exact accepted BS utility source and sleeve from the accepted Flashlight blend.
Actual authoring: blender -b -t 2 --python-exit-code 1 --python this.py -- --out <new Candidate>
Pure portable check: Python this.py --audit-only
"""
from pathlib import Path
import math, json, hashlib, importlib.util, sys, argparse, collections
P=Path(__file__).resolve().parent
OLD=P.parent/'BS_Hands_Audit'; OLD_DIR=OLD/'CandidateFlashlight'
def sha(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()
pins={
 OLD/'Build_BS_Hands.py':'6d5a2add31e19aef623907fdfee9bb4249d78faa94fc6ff502f2cec6302dd62b',
 OLD_DIR/'Ravenwood_BS_Hands.blend':'2f0d7aa9cf9b790cb5e4c232eccaed3f1410483d15a44ccf7e86a850989111d4',
 OLD_DIR/'SM_BS_Hands_Flashlight.fbx':'c9db325048d28e97a3a6702b2bbc35640510bef23b583926777e219338b4bc32',
 OLD_DIR/'BS_Hands_Manifest.json':'24af814eefa899870662c8fc0714be7cca4219e9a1b4d2254ace47ab76187d78',
}
# Hash the exact accepted authored source; do not generate or modify old poses.
assert all(sha(f)==h for f,h in pins.items()),[(str(f),sha(f),h) for f,h in pins.items() if sha(f)!=h]
sp=importlib.util.spec_from_file_location('BS_exact_accepted_authoring',str(OLD/'Build_BS_Hands.py'))
BS=importlib.util.module_from_spec(sp);sp.loader.exec_module(BS)
Raw=BS.Raw;add,sub,mul,dot,cross,norm,unit,lerp=BS.add,BS.sub,BS.mul,BS.dot,BS.cross,BS.norm,BS.unit,BS.lerp
PI=math.pi; bvec=BS.bvec;canonical=BS.canonical
SLOTS=BS.SLOTS
OLD_RECORD=json.loads((OLD_DIR/'BS_Hands_Manifest.json').read_text(encoding='utf-8'))['assets'][0]
assert OLD_RECORD['pose']=='Flashlight' and OLD_RECORD['triangles']==6628
N='SM_BW_Hands_FlashlightOrganic'
# Existing visual anchors only; no movement or gameplay change.
PIVOT=(-3,0,0); ELBOW=(-38,6,-23); R=1.85
F=lambda x,y,z:add(PIVOT,(x,y,z))
WRIST=F(-4.5,R+2.7,-4.1)
def stable_axis(points,ls,s):
    return unit(sub(BS.lookup(points,ls,min(ls[-1],s+.19)),BS.lookup(points,ls,max(0,s-.19))))
def perp(v,a):return sub(v,mul(a,dot(v,a)))
def smoothstep(t):t=max(0,min(1,t));return t*t*(3-2*t)
def profile(t,w,thumb):
    # One uninterrupted gently tapered phalanx profile, subtle knuckle
    # volume only. Long smooth rounded cap rather than a ball and neck.
    base=1.035-.155*t
    base+=.014*math.exp(-((t-.31)/.12)**2)+.012*math.exp(-((t-.54)/.13)**2)
    onset=.68 if thumb else .73
    cap=max(0.,(t-onset)/(1-onset))
    shape=math.sqrt(max(.0049,1-cap*cap))
    return w*base*shape
def make_frames(pts,w,thumb):
    points=BS.spline(pts);ls=BS.arc(points);L=ls[-1]
    n=max(32,math.ceil(L/.19));result=[];prev=None
    for j in range(n+1):
        t=j/n;s=L*t;q=BS.lookup(points,ls,s);axis=stable_axis(points,ls,s)
        # For this flashlight only, radial outer direction relative to the
        # visual body's X axis is smooth as the fingertip curls around it.
        radial=(0,q[1]-PIVOT[1],q[2]-PIVOT[2])
        out=perp(radial,axis)
        if norm(out)<.15:
            out=perp(prev if prev else (0,0,1),axis)
        if norm(out)<.1:out=BS.frame(axis)[2]
        out=unit(out)
        if prev is not None:
            transported=perp(prev,axis)
            if norm(transported)>.1:
                transported=unit(transported)
                # No arbitrary up-vector threshold switch. Continue a coherent
                # field and slowly follow the outside of the existing pose.
                if dot(transported,out)<0:out=transported
                else:out=unit(add(mul(transported,.26),mul(out,.74)))
                assert dot(out,transported)>.54
        side=unit(cross(out,axis));out=unit(cross(axis,side));prev=out
        r=profile(t,w,thumb)
        # Anatomical compressed pad: less outward balloon, preserve contact-side
        # depth close to BS. The centerline and the visual grip anchors don't move.
        width=r*(.94 if thumb else .97)
        outward=r*(.80 if thumb else .85)
        inward=r*.93
        result.append(dict(s=s,p=q,axis=axis,side=side,out=out,width=width,outward=outward,inward=inward))
    return result,points,ls
def frame_at(frames,points,ls,s):
    L=ls[-1];t=max(0,min(1,s/L))*(len(frames)-1)
    i=min(len(frames)-2,int(t));f=t-i;A,B=frames[i],frames[i+1]
    axis=stable_axis(points,ls,s);out=unit(perp(lerp(A['out'],B['out'],f),axis));side=unit(cross(out,axis));out=unit(cross(axis,side))
    return dict(p=BS.lookup(points,ls,s),axis=axis,out=out,side=side,width=A['width']*(1-f)+B['width']*f,outward=A['outward']*(1-f)+B['outward']*f,inward=A['inward']*(1-f)+B['inward']*f)
def digit(skin,plans,pts,w,thumb=False):
    frames,points,ls=make_frames(pts,w,thumb)
    sides=24;ids=[]
    for j,d in enumerate(frames):
        row=[]
        for k in range(sides):
            a=2*PI*k/sides;sc=math.sin(a);cc=math.cos(a)
            # Smooth ellipse with the actual inner pad gently flatter rather
            # than isolated round beads; no rings intrude beyond radial budget.
            depth=d['outward'] if sc>=0 else d['inward']
            v=add(d['p'],add(mul(d['side'],d['width']*cc),mul(d['out'],depth*sc)))
            row.append(skin.point(v))
        ids.append(row)
    skin.face(ids[0][::-1])
    for lo,hi in zip(ids,ids[1:]):
        for i in range(sides):
            j=(i+1)%sides;skin.face((lo[i],lo[j],hi[j],hi[i]))
    skin.face(ids[-1])
    # Exact existing digit endpoints and length; shorter close-fitting natural
    # nail. Dorsal radial rows are rebuilt as a single shallow plate from the
    # actual remeshed skin, not from a guessed fixed height.
    L=ls[-1];length=min(.95 if thumb else .86,L*.16);s1=L-.24;s0=s1-length
    rows=[]
    for j in range(7):
        t=j/6;s=s0+(s1-s0)*t;d=frame_at(frames,points,ls,s)
        extent=(.46 if thumb else .49)*(.72+.28*math.sin(PI*t))
        rows.append(dict(d,extent=extent,t=t))
    plans.append(dict(rows=rows,thumb=thumb,length_cm=length,path_cm=pts,centerline_length_cm=L))
def geometry():
    skin=Raw();plans=[]
    # Accepted BS palm and thenar shape retained: make a more continuous digit
    # transition instead of changing the hand's actual position.
    skin.loft([(WRIST,1.98,1.38),(F(-3.2,R+2.1,-3.0),2.34,1.56),
        (F(-2,R+1.4,-2.0),2.96,1.68),(F(.5,R+.4,-R-.9),3.12,1.66),
        (F(2.1,R+.25,-R-.70),2.35,1.28),(F(3.2,R+.1,-R-.60),1.69,.75)],24,fold=.025)
    skin.loft([(F(-.5,R+1.6,-2.6),.84,.85),(F(1.0,R+1.9,-1.7),1.30,1.08),(F(2.7,R+1.20,-1.1),1.10,.86)],18)
    for r,x,tail in zip((.67,.76,.81,.76),(-2.70,-.96,.79,2.48),(.27,.05,-.13,.14)):
        pts=[F(x,R+.45,-R-.4),F(x+.06,R*.44,-R-.94),F(x+.08,-(R+.65),-R*.55),F(x+.02,-(R+.70),R*.67),F(x+tail,-(R*.55),R+.55)]
        digit(skin,plans,pts,r)
    digit(skin,plans,[F(2.55,R+1.38,-1.25),F(4.0,R+.40,.4),F(3.4,R+.30,R+.75),F(1.7,R*.4,R+.85)],.92,True)
    discarded_cloth=Raw()
    BS.arm(skin,discarded_cloth,WRIST,ELBOW,.4)
    # Sleeve itself copied from exactly accepted blend below, not regenerated.
    assert len(plans)==5
    return skin,plans
def pure():
    skin,plans=geometry();v,tris=skin.check()
    return dict(raw_skin_vertices=v,raw_skin_triangles=tris,anchors_cm=[PIVOT,WRIST,ELBOW],digits=[dict(length_cm=p['centerline_length_cm'],nail_length_cm=p['length_cm'],path_cm=p['path_cm']) for p in plans])
def author(out):
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    assert out.is_relative_to(P) and out!=P and not out.exists();out.mkdir(parents=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene;sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=1.0
    mats=[]
    for n,c,rough in zip(SLOTS,BS.PALETTE,(.72,.59,.9)):
        m=bpy.data.materials.new(n);m.diffuse_color=c;m.roughness=rough;mats.append(m)
    def select(obj):
        bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
    def rawobj(raw,n,slot):
        me=bpy.data.meshes.new(n+'_mesh');me.from_pydata([bvec(v) for v in raw.v],[],[f[::-1] for f in raw.f]);me.update()
        assert not me.validate(verbose=False)
        obj=bpy.data.objects.new(n,me);sc.collection.objects.link(obj);me.materials.append(mats[slot])
        assert all(p.area>1e-12 for p in me.polygons),n
        return obj
    def finish(obj):
        select(obj);bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.normals_make_consistent(inside=False)
        bpy.ops.uv.smart_project(angle_limit=math.radians(65),island_margin=.019,area_weight=.20,correct_aspect=True,scale_to_bounds=True)
        bpy.ops.object.mode_set(mode='OBJECT')
        for p in obj.data.polygons:p.use_smooth=True
        obj.data.update();assert len(obj.data.uv_layers)==1
    def skin_topology(me):
        adj=[[] for _ in me.vertices]
        for e in me.edges:a,b=e.vertices;adj[a].append(b);adj[b].append(a)
        seen=set();sizes=[]
        for i in range(len(adj)):
            if i in seen:continue
            q=[i];seen.add(i);sz=0
            while q:
                j=q.pop();sz+=1
                for k in adj[j]:
                    if k not in seen:seen.add(k);q.append(k)
            sizes.append(sz)
        assert len(sizes)==1,(me.name,'disconnected skin',sizes)
        edges=collections.Counter()
        for p in me.polygons:
            ids=tuple(p.vertices);assert len(set(ids))==len(ids) and p.area>1e-12,(me.name,p.index)
            for a,b in zip(ids,ids[1:]+ids[:1]):edges[tuple(sorted((a,b)))]+=1
        assert all(v==2 for v in edges.values()),(me.name,'open nonmanifold skin')
        return dict(components=1,vertices=len(me.vertices),faces=len(me.polygons),closed_edges=len(edges))
    def nail_actual(plan,tree,digit_index):
        raw=Raw();top=[];bottom=[];shifts=[];normal_min=1.
        for j,d in enumerate(plan['rows']):
            trow=[];brow=[]
            for k in range(7):
                k1=2*k/6-1;a=k1*d['extent']
                radial=add(mul(d['out'],math.cos(a)),mul(d['side'],math.sin(a)))
                shell=1/math.sqrt((math.cos(a)/d['outward'])**2+(math.sin(a)/d['width'])**2)
                center=Vector(bvec(d['p']));dr=Vector(bvec(radial)).normalized()
                origin=center+dr*((shell+.36)/100.)
                hit,n,face,dist=tree.ray_cast(origin,-dr,min(.0064,(shell+.36-.08)/100.))
                assert hit is not None,(digit_index,j,k,'no distal dorsal hit')
                observed=(hit-center).dot(dr)*100.;shift=observed-shell;alignment=n.dot(dr)
                assert alignment>.45 and abs(shift)<.25 and observed>.08,(digit_index,j,k,'wrong distal skin shell',alignment,shift,canonical(hit),tuple(n),shell)
                shifts.append(shift);normal_min=min(normal_min,alignment)
                # A shallow natural plate, ~0.16-0.34mm proud; outer skin
                # seam is nearly flush, embedded underside never floats.
                dome_cm=.016+.018*(1-k1*k1)*math.sin(PI*d['t'])
                trow.append(raw.point(canonical(hit+dr*(dome_cm/100.))))
                brow.append(raw.point(canonical(hit-dr*.00065)))
            top.append(trow);bottom.append(brow)
        for j in range(7):
            for k in range(7):
                i=j*7+k
                if j:assert abs(shifts[i]-shifts[i-7])<.13,(digit_index,i,'nail discontinuity')
                if k:assert abs(shifts[i]-shifts[i-1])<.13,(digit_index,i,'nail discontinuity')
        for j in range(6):
            for k in range(6):
                raw.face((top[j][k],top[j+1][k],top[j+1][k+1],top[j][k+1]))
                raw.face((bottom[j][k+1],bottom[j+1][k+1],bottom[j+1][k],bottom[j][k]))
        perimeter=top[0]+[r[-1] for r in top[1:]]+list(reversed(top[-1][:-1]))+[r[0] for r in reversed(top[1:-1])]
        bl={a:b for ar,br in zip(top,bottom) for a,b in zip(ar,br)}
        for a,b in zip(perimeter,perimeter[1:]+perimeter[:1]):raw.face((a,b,bl[b],bl[a]))
        raw.check();obj=rawobj(raw,f'BW_short_nail_{digit_index}',1);finish(obj)
        signed=[]
        for v in obj.data.vertices:
            hit,n,face,dist=tree.find_nearest(v.co);assert hit is not None
            signed.append((v.co-hit).dot(n)*100.)
        exposed=sum(x>.008 for x in signed);embedded=sum(x<-.008 for x in signed)
        assert exposed>=35 and embedded>=45 and max(signed)<.055 and min(signed)>-.15,(digit_index,'plate flush proof',exposed,embedded,min(signed),max(signed))
        return obj,dict(exposed=exposed,embedded=embedded,range_cm=[min(signed),max(signed)],radial_shift_range_cm=[min(shifts),max(shifts)],normal_alignment_min=normal_min)
    raw,plans=geometry();so=rawobj(raw,'BW_continuous_skin',0);select(so)
    so.data.remesh_voxel_size=.00060;so.data.remesh_voxel_adaptivity=0.0;bpy.ops.object.voxel_remesh()
    assert len(so.data.polygons)>0
    sm=so.modifiers.new('Organic relaxation','SMOOTH');sm.factor=.53;sm.iterations=6;bpy.ops.object.modifier_apply(modifier=sm.name)
    so.data.calc_loop_triangles();tris=len(so.data.loop_triangles)
    dec=so.modifiers.new('Organic hand surface budget','DECIMATE');dec.decimate_type='COLLAPSE';dec.ratio=min(1.,7600/max(1,tris));dec.use_collapse_triangulate=True;bpy.ops.object.modifier_apply(modifier=dec.name)
    if not so.data.materials:so.data.materials.append(mats[0])
    else:so.data.materials[0]=mats[0]
    topology=skin_topology(so.data);finish(so);tree=BVHTree.FromObject(so,bpy.context.evaluated_depsgraph_get())
    pieces=[so];nail_checks=[]
    for i,plan in enumerate(plans):
        no,proof=nail_actual(plan,tree,i);pieces.append(no);nail_checks.append(proof)
    # Copy accepted sleeve faces and exact UV from original editable .blend.
    # No regeneration/reprojection or new cloth seam. Original file read only.
    with bpy.data.libraries.load(str(OLD_DIR/'Ravenwood_BS_Hands.blend'),link=False) as (data_from,data_to):
        assert 'SM_BS_Hands_Flashlight' in data_from.objects;data_to.objects=['SM_BS_Hands_Flashlight']
    old=data_to.objects[0];assert old and old.type=='MESH'
    old_mesh=old.data;old_uv=old_mesh.uv_layers.active;assert old_uv
    slots=[i for i,m in enumerate(old_mesh.materials) if m and m.name.split('.')[0]==SLOTS[2]];assert len(slots)==1
    polys=[p for p in old_mesh.polygons if p.material_index==slots[0]]
    used=sorted({vi for poly in polys for vi in poly.vertices});remap={i:j for j,i in enumerate(used)}
    co_me=bpy.data.meshes.new('BW_accepted_sleeve_mesh');co_me.from_pydata([tuple(old_mesh.vertices[i].co) for i in used],[],[tuple(remap[vi] for vi in poly.vertices) for poly in polys]);co_me.update()
    co=bpy.data.objects.new('BW_accepted_sleeve',co_me);sc.collection.objects.link(co);co_me.materials.append(mats[2])
    uv_layer=co_me.uv_layers.new(name=so.data.uv_layers.active.name)
    for op,np in zip(polys,co_me.polygons):
        assert len(op.loop_indices)==len(np.loop_indices)
        np.use_smooth=op.use_smooth
        for oi,ni in zip(op.loop_indices,np.loop_indices):uv_layer.data[ni].uv=old_uv.data[oi].uv
    co_me.calc_loop_triangles();assert len(co_me.loop_triangles)==668
    def poly_uv_sig(me,polys,uv):
        return collections.Counter(tuple((tuple(me.vertices[me.loops[li].vertex_index].co),tuple(uv.data[li].uv)) for li in p.loop_indices) for p in polys)
    old_sig=poly_uv_sig(old_mesh,polys,old_uv)
    assert poly_uv_sig(co_me,list(co_me.polygons),uv_layer)==old_sig
    bpy.data.objects.remove(old,do_unlink=True);pieces.append(co)
    bpy.ops.object.select_all(action='DESELECT')
    for item in pieces:item.select_set(True)
    bpy.context.view_layer.objects.active=so;bpy.ops.object.join();obj=so
    obj.name=N;obj.data.name=N+'_Geometry';obj.data.calc_loop_triangles()
    sec=collections.Counter(obj.data.materials[t.material_index].name for t in obj.data.loop_triangles)
    assert set(sec)==set(SLOTS) and sec[SLOTS[2]]==668 and len(obj.data.loop_triangles)<9600
    newcloth=[p for p in obj.data.polygons if obj.data.materials[p.material_index].name==SLOTS[2]]
    assert poly_uv_sig(obj.data,newcloth,obj.data.uv_layers.active)==old_sig
    expected=[canonical(v.co) for v in obj.data.vertices]
    bounds=[[min(q[j] for q in expected),max(q[j] for q in expected)] for j in range(3)]
    old_bounds=OLD_RECORD['expected_ue_bounds_cm']
    assert max(abs(a-b) for xa,xb in zip(bounds,old_bounds) for a,b in zip(xa,xb))<.45,(bounds,old_bounds,'visible envelope changed')
    assert tuple(obj.location)==(0,0,0) and tuple(obj.scale)==(1,1,1) and len(obj.data.uv_layers)==1
    samples={}
    for slot in SLOTS:
        ids=sorted({vi for poly in obj.data.polygons if obj.data.materials[poly.material_index].name==slot for vi in poly.vertices})
        extreme={min(ids,key=lambda i:expected[i][ax]) for ax in range(3)}|{max(ids,key=lambda i:expected[i][ax]) for ax in range(3)}
        extreme|={ids[k*(len(ids)-1)//12] for k in range(13)}
        samples[slot]=[expected[k] for k in sorted(extreme)]
    select(obj);fbx=out/(N+'.fbx')
    bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={'MESH'},apply_unit_scale=True,axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=False,path_mode='AUTO')
    blend=out/'Ravenwood_BW_OrganicFlashlightHand.blend';bpy.ops.wm.save_as_mainfile(filepath=str(blend),compress=True)
    rec=dict(version='RAVENWOOD_BW_FLASHLIGHT_ORGANIC_V1',builder_sha256=sha(__file__),original_pins={str(f.relative_to(P.parent)):h for f,h in pins.items()},name=N,fbx_sha256=sha(fbx),blend_sha256=sha(blend),triangles=len(obj.data.loop_triangles),section_triangles=dict(sec),expected_ue_bounds_cm=bounds,old_bs_bounds_cm=old_bounds,semantic_samples_cm=samples,skin_topology=topology,nail_checks=nail_checks,exact_old_cloth_uv_and_faces=True,anchors_cm=[PIVOT,WRIST,ELBOW],old_bs_fallback='SM_BS_Hands_Flashlight')
    (out/'BW_FlashlightHand_Manifest.json').write_text(json.dumps(rec,indent=2));print('RAVENWOOD_BW_FLASHLIGHT_READY',json.dumps(rec),flush=True)
if __name__=='__main__':
    audit=pure()
    if '--audit-only' in sys.argv:print(json.dumps(audit,indent=2))
    else:
        ap=argparse.ArgumentParser();ap.add_argument('--out',required=True,type=Path);args=ap.parse_args(sys.argv[sys.argv.index('--')+1:]);author(args.out.resolve())
