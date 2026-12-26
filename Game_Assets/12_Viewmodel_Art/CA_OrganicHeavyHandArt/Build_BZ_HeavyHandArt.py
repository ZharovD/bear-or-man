"""BZ original organic artistic hands in the single existing Heavy-designated view-art pose.
No object/device changes, no gameplay/input/physics, no other pose. Purely existing game hand art.
Uses the exact accepted BS V6 pose source and exact accepted dual sleeve UV/faces.
Portable: python this.py --audit-only
Actual authoring later: blender -b -t 2 --python-exit-code 1 --python this.py -- --out <new Candidate>
"""
from pathlib import Path
import math,json,hashlib,importlib.util,sys,argparse,collections
P=Path(__file__).resolve().parent; OLD=P.parent/'BS_Hands_Audit'; OLD_DIR=OLD/'CandidateHeavyV6'; BW=P.parent/'BW_FlashlightHand_Audit'
def sha(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()
pins={
 OLD/'Build_BS_Hands_HeavyV6.py':'1863ad1ff04387ed46deeea6920325f9a19ec15a3386e6c319d6bf21ffbc139b',
 OLD_DIR/'Ravenwood_BS_Hands.blend':'5408f743f820c8f28ebaa4bec053990062b53749bcb2b5a84e5a6d80cbb14920',
 OLD_DIR/'SM_BS_Hands_Heavy.fbx':'9e46515ad6bd8fddb4a848017b7398f1c137f97fe5d2922b2c9efdbc4322dc71',
 OLD_DIR/'BS_Hands_Manifest.json':'3b49343d6f28a3e951f21c47bbce1222397ab7731fa9b68b45a19b7f5dd6236f',
 BW/'Build_BW_FlashlightHand.py':'5c11502a82902528bafda399ecb659fba90cd75dab4b62eb0e652557cd60c2f8',
 BW/'Candidate'/'BW_FlashlightHand_Manifest.json':'1a6cf3a5e8e4a96d23e366fb0bb10bea340e28333fd503f2b958aa859ef118b5',
 P.parent/'BX_LongHandArt_Audit'/'Build_BX_LongHandArt.py':'fde8f4a596840e35e28accd96af2c28892d3b3235b3be3b26dd7286aa9823dcd',
 P.parent/'BX_LongHandArt_Audit'/'Candidate'/'BX_LongHandArt_Manifest.json':'f596be1b2d6aa0f48bdb4bbd337748d83f514dd6a2767ac90f32a4754a431db2',
 P.parent/'BY_PistolHandArt_Audit'/'Build_BY_PistolHandArt.py':'d24e1b0c45c081c6b0ab24afa22bd7b7ee306e0827bbc34bb84aa013f581cfae',
 P.parent/'BY_PistolHandArt_Audit'/'Candidate'/'BY_PistolHandArt_Manifest.json':'45fd0899314d5e3a5dbdb57bb96191a971fad26cd8b82e30238f6c976be6799c'}
assert all(sha(f)==h for f,h in pins.items()),[(str(f),sha(f),h) for f,h in pins.items() if sha(f)!=h]
sp=importlib.util.spec_from_file_location('BS_exact_accepted_Heavy_V6',str(OLD/'Build_BS_Hands_HeavyV6.py'))
BS=importlib.util.module_from_spec(sp);sp.loader.exec_module(BS)
Raw=BS.Raw;add,sub,mul,dot,cross,norm,unit,lerp=BS.add,BS.sub,BS.mul,BS.dot,BS.cross,BS.norm,BS.unit,BS.lerp
PI=math.pi;bvec=BS.bvec;canonical=BS.canonical;SLOTS=BS.SLOTS
OLD_RECORD=json.loads((OLD_DIR/'BS_Hands_Manifest.json').read_text(encoding='utf-8'))['assets'][0]
assert OLD_RECORD['pose']=='Heavy' and OLD_RECORD['triangles']==13252 and OLD_RECORD['two_hand_skin_intersection_pairs']==0
N='SM_BZ_Hands_HeavyOrganic'
# EXACT accepted authoring anchor labels, visual only.
POSE=BS.POSES['Heavy'];assert len(POSE)==2
def stable_axis(points,ls,s):return unit(sub(BS.lookup(points,ls,min(ls[-1],s+.19)),BS.lookup(points,ls,max(0,s-.19))))
def perp(v,a):return sub(v,mul(a,dot(v,a)))
def profile(t,w,thumb):
    # Identical approved BW soft phalanx taper, no balloon/neck discontinuity.
    base=1.035-.155*t
    base+=.014*math.exp(-((t-.31)/.12)**2)+.012*math.exp(-((t-.54)/.13)**2)
    onset=.68 if thumb else .73
    cap=max(0.,(t-onset)/(1-onset))
    return w*base*math.sqrt(max(.0049,1-cap*cap))
def make_frames(pts,w,grip,thumb):
    points=BS.spline(pts);ls=BS.arc(points);L=ls[-1]
    n=max(32,math.ceil(L/.19));result=[];prev=None
    for j in range(n+1):
        t=j/n;s=L*t;q=BS.lookup(points,ls,s);axis=stable_axis(points,ls,s)
        # Reuse the accepted V6 artist's nominal local dorsal vector, but
        # transport it smoothly along this digit. NOT the flashlight-specific
        # axis field and not a new held-object contact pose.
        out=perp(sub(q,grip),axis)
        if norm(out)<.15:out=perp(prev if prev else (0,0,1),axis)
        if norm(out)<.1:out=BS.frame(axis)[2]
        out=unit(out)
        if prev is not None:
            transported=perp(prev,axis)
            if norm(transported)>.1:
                transported=unit(transported)
                if dot(transported,out)<0:out=transported
                else:out=unit(add(mul(transported,.26),mul(out,.74)))
                assert dot(out,transported)>.54
        side=unit(cross(out,axis));out=unit(cross(axis,side));prev=out
        r=profile(t,w,thumb)
        result.append(dict(s=s,p=q,axis=axis,side=side,out=out,width=r*(.94 if thumb else .97),outward=r*(.80 if thumb else .85),inward=r*.93))
    return result,points,ls
def frame_at(frames,points,ls,s):
    L=ls[-1];t=max(0,min(1,s/L))*(len(frames)-1)
    i=min(len(frames)-2,int(t));f=t-i;A,B=frames[i],frames[i+1]
    axis=stable_axis(points,ls,s);out=unit(perp(lerp(A['out'],B['out'],f),axis));side=unit(cross(out,axis));out=unit(cross(axis,side))
    return dict(p=BS.lookup(points,ls,s),axis=axis,out=out,side=side,width=A['width']*(1-f)+B['width']*f,outward=A['outward']*(1-f)+B['outward']*f,inward=A['inward']*(1-f)+B['inward']*f)
def digit(skin,plans,pts,w,grip,thumb=False):
    frames,points,ls=make_frames(pts,w*(.98 if thumb else 1.),grip,thumb)
    sides=24;ids=[]
    for d in frames:
        row=[]
        for k in range(sides):
            a=2*PI*k/sides;sc=math.sin(a);cc=math.cos(a)
            depth=d['outward'] if sc>=0 else d['inward']
            v=add(d['p'],add(mul(d['side'],d['width']*cc),mul(d['out'],depth*sc)))
            row.append(skin.point(v))
        ids.append(row)
    skin.face(ids[0][::-1])
    for lo,hi in zip(ids,ids[1:]):
        for i in range(sides):
            j=(i+1)%sides;skin.face((lo[i],lo[j],hi[j],hi[i]))
    skin.face(ids[-1])
    L=ls[-1];length=min(.95 if thumb else .86,L*.16);s1=L-.24;s0=s1-length
    rows=[]
    # Use the same anatomical outside-bend local skin field as prior accepted art.
    prev=unit(sub(pts[-2],pts[-3]));distal=unit(sub(pts[-1],pts[-2]))
    dorsal_ref=sub(prev,mul(distal,dot(prev,distal)))
    for j in range(7):
        t=j/6;s=s0+(s1-s0)*t;d=frame_at(frames,points,ls,s)
        anatomical=perp(dorsal_ref,d['axis'])
        anatomical=d['out'] if norm(anatomical)<.12 else unit(anatomical)
        extent=(.46 if thumb else .49)*(.72+.28*math.sin(PI*t))
        rows.append(dict(d,extent=extent,t=t,anatomical=anatomical))
    plans.append(dict(rows=rows,thumb=thumb,length_cm=length,path_cm=pts,centerline_length_cm=L))
def geometry():
    original=BS.finger;baseline=[];new=[]
    def record(skin,nails,pts,w,grip,thumb=False):
        baseline.append((tuple(pts),w,grip,thumb))
    def organic(skin,nails,pts,w,grip,thumb=False):
        new.append((tuple(pts),w,grip,thumb));digit(skin,nails,pts,w,grip,thumb)
    # Execute only the exact existing artistic Heavy-designated pose source. Prove the
    # input paths/widths/anchors are byte-for-byte identical across calls.
    try:
        BS.finger=record;BS.geometry('Heavy')
        BS.finger=organic;hands=BS.geometry('Heavy')
    finally:BS.finger=original
    assert len(baseline)==len(new)==10 and baseline==new
    assert len(hands)==2 and all(len(h[1])==5 for h in hands)
    assert [tuple(h[3]) for h in hands]==[tuple(h['wrist_cm']) for h in OLD_RECORD['hand_checks']]
    return hands,baseline
def pure():
    hands,paths=geometry();ret=[]
    for skin,plans,cloth,w in hands:
        ret.append(dict(raw_skin=skin.check(),raw_sleeve=cloth.check(),wrist_cm=w,digits=[dict(length_cm=p['centerline_length_cm'],nail_length_cm=p['length_cm']) for p in plans]))
    return dict(pose='Heavy',exact_original_digit_paths=True,digit_paths=paths,hands=ret,anchors=[list(x) for x in POSE],max_combined_triangles=3256+11000)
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
    def components(me,selected=None):
        polys=list(me.polygons) if selected is None else selected
        adj=collections.defaultdict(set)
        for p in polys:
            ids=tuple(p.vertices)
            for a,b in zip(ids,ids[1:]+ids[:1]):adj[a].add(b);adj[b].add(a)
        seen=set();parts=[]
        for i in adj:
            if i in seen:continue
            q=[i];seen.add(i);part={i}
            while q:
                j=q.pop()
                for k in adj[j]:
                    if k not in seen:seen.add(k);q.append(k);part.add(k)
            parts.append(part)
        return parts
    def topology(me):
        parts=components(me);assert len(parts)==1 and len(parts[0])==len(me.vertices),(me.name,'disconnected skin',[len(x) for x in parts],len(me.vertices))
        edges=collections.Counter()
        for p in me.polygons:
            ids=tuple(p.vertices);assert len(set(ids))==len(ids) and p.area>1e-12
            for a,b in zip(ids,ids[1:]+ids[:1]):edges[tuple(sorted((a,b)))]+=1
        assert all(v==2 for v in edges.values()),(me.name,'open nonmanifold skin')
        return dict(components=1,vertices=len(me.vertices),faces=len(me.polygons),closed_edges=len(edges))
    def clean_isolated_decimation_artifacts(obj):
        # V4/V5 Heavy actual had [2500,3,3] after decimate; V5 showed the
        # three-point islands were not single open triangle topology. Inspect
        # their actual edges/faces/area before considering an exact deletion.
        # A tiny disconnected three-point sheet/wire has no enclosed volume
        # even if duplicate opposite faces or collapsed wire edges survive.
        # Never discard a disconnected anatomical component; the complete
        # primary skin coordinates and topology must remain identical.
        def components(me):
            adj=[[] for _ in me.vertices]
            for e in me.edges:
                a,b=e.vertices;adj[a].append(b);adj[b].append(a)
            seen=set();result=[]
            for i in range(len(adj)):
                if i in seen:continue
                q=[i];seen.add(i);part={i}
                while q:
                    j=q.pop()
                    for k in adj[j]:
                        if k not in seen:seen.add(k);q.append(k);part.add(k)
                result.append(part)
            return sorted(result,key=len,reverse=True)
        def signature(me,ids):
            coords=lambda i:tuple(me.vertices[i].co)
            v=collections.Counter(coords(i) for i in ids)
            f=collections.Counter(tuple(sorted(coords(i) for i in p.vertices)) for p in me.polygons if all(i in ids for i in p.vertices))
            return v,f
        parts=components(obj.data);sizes=[len(s) for s in parts]
        removed=[];before=None
        if len(parts)>1:
            assert len(parts)<=3 and len(parts[0])>=2000,(obj.name,'not tiny artifacts',sizes)
            before=signature(obj.data,parts[0]);drop=set()
            for ids in parts[1:]:
                polys=[p for p in obj.data.polygons if any(i in ids for i in p.vertices)]
                edges=[e for e in obj.data.edges if any(i in ids for i in e.vertices)]
                points=[obj.data.vertices[i].co.copy() for i in sorted(ids)]
                areas=[p.area*10000. for p in polys]
                face_indices=[tuple(p.vertices) for p in polys]
                edge_indices=[tuple(e.vertices) for e in edges]
                unique_edges={tuple(sorted(e)) for e in edge_indices}
                diam_cm=max((a-b).length*100. for a in points for b in points)
                detail=dict(ids=sorted(ids),coordinates_cm=[canonical(v) for v in points],faces=face_indices,edges=edge_indices,areas_cm2=areas,diameter_cm=diam_cm)
                print('RAVENWOOD_BZ_HEAVY_ISLAND_DIAG',obj.name,json.dumps(detail),flush=True)
                # The only acceptable artifacts are physically tiny, isolated
                # three-point zero-volume facets or loose wires, including an
                # oppositely duplicated facet from a collapse. A real separate
                # fingertip/skin shell always exceeds this exact topology.
                assert len(ids)==3 and 0<=len(polys)<=2 and 2<=len(unique_edges)<=3 and len(edges)<=6,(obj.name,'not tiny three-point surface/wire artifact',detail,sizes)
                assert all(len(set(e))==2 and set(e)<=ids for e in edge_indices) and all(3<=len(f)<=3 and set(f)<=ids for f in face_indices),(obj.name,'artifact not isolated',detail)
                # All faces are restricted to these same three points, hence
                # coplanar and zero volume (duplicate face winding irrelevant).
                ref=points[0];volume=0.
                for f in face_indices:
                    a,b,c=(obj.data.vertices[i].co-ref for i in f)
                    volume+=a.dot(b.cross(c))/6.
                volume_cm3=abs(volume)*1000000.
                assert volume_cm3<1e-8 and max(areas,default=0.)<.08 and sum(areas)<.16 and diam_cm<.40,(obj.name,'artifact not tiny/zero-volume',detail,volume_cm3)
                kind='loose_wire' if not polys else 'open_or_degenerate_triangle' if len(polys)==1 else 'coplanar_duplicate_triangles'
                drop|=ids
                removed.append(dict(vertices=3,faces=len(polys),edges=len(edges),unique_edges=len(unique_edges),max_face_area_cm2=max(areas,default=0.),total_area_cm2=sum(areas),diameter_cm=diam_cm,zero_volume_cm3=volume_cm3,kind=kind,coordinates_cm=detail['coordinates_cm']))
            import bmesh
            bm=bmesh.new();bm.from_mesh(obj.data);bm.verts.ensure_lookup_table()
            bmesh.ops.delete(bm,geom=[bm.verts[i] for i in sorted(drop)],context='VERTS')
            bm.to_mesh(obj.data);bm.free();obj.data.update()
        parts=components(obj.data)
        assert len(parts)==1,(obj.name,'skin disconnected after exact cleanup',[len(s) for s in parts])
        if before is not None:
            assert signature(obj.data,parts[0])==before,(obj.name,'main skin coordinates or faces changed')
        # Validate closed topology of the retained real skin; no open edge,
        # non-manifold edge, zero-area polygon, or actual digit removed.
        edge_counts=collections.Counter()
        for p in obj.data.polygons:
            ids=tuple(p.vertices)
            assert len(set(ids))==len(ids) and p.area>1e-12,(obj.name,'degenerate retained polygon',p.index)
            for a,b in zip(ids,ids[1:]+ids[:1]):edge_counts[tuple(sorted((a,b)))]+=1
        invalid=[(edge,count) for edge,count in edge_counts.items() if count!=2]
        assert not invalid,(obj.name,'retained topology not closed',len(invalid),invalid[:10])
        assert len(parts[0])==sizes[0]
        audit=dict(before_components=sizes,removed=removed,retained_vertices=len(parts[0]),retained_faces=len(obj.data.polygons),closed_edges=len(edge_counts),main_surface_unchanged=True)
        print('RAVENWOOD_BZ_HEAVY_CLEANUP',obj.name,json.dumps(audit),flush=True)
        return len(parts[0]),audit
    def bound(me,ids=None):
        coords=[canonical(me.vertices[i].co) for i in (ids if ids is not None else range(len(me.vertices)))]
        return [[min(p[j] for p in coords),max(p[j] for p in coords)] for j in range(3)]
    def nail_actual(plan,tree,hand_index,digit_index):
        # Old accepted Heavy plates all succeeded nominally. Keep that
        # first choice on every digit; only if the new local skin needs it,
        # use the same bounded anatomical neighborhood as prior art.
        options=[('nominal',0),('anatomical',0),('anatomical',-20),('anatomical',20),('anatomical',-40),('anatomical',40),('anatomical',-60),('anatomical',60)]
        errors=[];valid=None
        for mode,angle_deg in options:
            raw=Raw();top=[];bottom=[];shifts=[];normal_min=1.;failure=None
            angle=math.radians(angle_deg)
            for j,d in enumerate(plan['rows']):
                base=d['out'] if mode=='nominal' else d['anatomical']
                dorsal=add(mul(base,math.cos(angle)),mul(cross(d['axis'],base),math.sin(angle)))
                across=unit(cross(d['axis'],dorsal));trow=[];brow=[]
                for k in range(7):
                    k1=2*k/6-1;a=k1*d['extent']
                    radial=add(mul(dorsal,math.cos(a)),mul(across,math.sin(a)))
                    sc=dot(radial,d['out']);cc=dot(radial,d['side']);depth=d['outward'] if sc>=0 else d['inward']
                    shell=1/math.sqrt((sc/depth)**2+(cc/d['width'])**2)
                    center=Vector(bvec(d['p']));dr=Vector(bvec(radial)).normalized();origin=center+dr*((shell+.36)/100.)
                    hit,n,face,dist=tree.ray_cast(origin,-dr,min(.0064,(shell+.36-.08)/100.))
                    if hit is None:
                        failure=dict(row=j,col=k,why='no_outside_distal_skin',center_cm=d['p'],radial=radial,expected_shell_cm=shell);break
                    observed=(hit-center).dot(dr)*100.;shift=observed-shell;alignment=n.dot(dr)
                    if alignment<=.45 or abs(shift)>=.25 or observed<=.08:
                        failure=dict(row=j,col=k,why='wrong_distal_skin',alignment=alignment,shift_cm=shift,expected_shell_cm=shell,actual_point_cm=canonical(hit),normal=tuple(n));break
                    shifts.append(shift);normal_min=min(normal_min,alignment)
                    dome_cm=.016+.018*(1-k1*k1)*math.sin(PI*d['t'])
                    trow.append(raw.point(canonical(hit+dr*(dome_cm/100.))))
                    brow.append(raw.point(canonical(hit-dr*.00065)))
                if failure:break
                top.append(trow);bottom.append(brow)
            if failure:errors.append(dict(mode=mode,angle=angle_deg,**failure));continue
            jumps=[]
            for j in range(7):
                for k in range(7):
                    i=j*7+k
                    if j:jumps.append(abs(shifts[i]-shifts[i-7]))
                    if k:jumps.append(abs(shifts[i]-shifts[i-1]))
            if max(jumps)>=.13:
                errors.append(dict(mode=mode,angle=angle_deg,why='surface_discontinuity_cm',maximum=max(jumps)));continue
            for j in range(6):
                for k in range(6):
                    raw.face((top[j][k],top[j+1][k],top[j+1][k+1],top[j][k+1]))
                    raw.face((bottom[j][k+1],bottom[j+1][k+1],bottom[j+1][k],bottom[j][k]))
            perimeter=top[0]+[r[-1] for r in top[1:]]+list(reversed(top[-1][:-1]))+[r[0] for r in reversed(top[1:-1])]
            bl={a:b for ar,br in zip(top,bottom) for a,b in zip(ar,br)}
            for a,b in zip(perimeter,perimeter[1:]+perimeter[:1]):raw.face((a,b,bl[b],bl[a]))
            raw.check()
            # Evaluate exact layer vertices against actual skin before making
            # an object. Same BW/BX exposed/embedded/flush guard, no invisible
            # plate inside the crowded existing pose.
            signed=[]
            for p in raw.v:
                v=Vector(bvec(p));hit,n,face,dist=tree.find_nearest(v);assert hit is not None
                signed.append((v-hit).dot(n)*100.)
            exposed=sum(x>.008 for x in signed);embedded=sum(x<-.008 for x in signed)
            if exposed<35 or embedded<45 or max(signed)>=.055 or min(signed)<=-.15:
                errors.append(dict(mode=mode,angle=angle_deg,why='flush_plate',exposed=exposed,embedded=embedded,range_cm=[min(signed),max(signed)]));continue
            valid=(raw,mode,angle_deg,shifts,normal_min,exposed,embedded,signed,max(jumps));break
        if valid is None:
            print('RAVENWOOD_BZ_DORSAL_ART_FAIL',hand_index,digit_index,json.dumps(errors),flush=True)
            raise AssertionError((hand_index,digit_index,'no actual anatomically seated plate',errors))
        raw,mode,angle_deg,shifts,normal_min,exposed,embedded,signed,jump=valid
        obj=rawobj(raw,f'BZ_short_nail_{hand_index}_{digit_index}',1);finish(obj)
        return obj,dict(exposed=exposed,embedded=embedded,range_cm=[min(signed),max(signed)],radial_shift_range_cm=[min(shifts),max(shifts)],normal_alignment_min=normal_min,orientation=mode,anatomical_angle_deg=angle_deg,max_neighbor_shift_cm=jump)
    hands,oldpaths=geometry();pieces=[];skinobjs=[];checks=[]
    for i,(raw,plans,cloth,wrist) in enumerate(hands):
        so=rawobj(raw,f'BZ_continuous_skin_{i}',0);select(so)
        so.data.remesh_voxel_size=.00065;so.data.remesh_voxel_adaptivity=0.0;bpy.ops.object.voxel_remesh()
        assert len(so.data.polygons)>0
        sm=so.modifiers.new('Organic relaxation','SMOOTH');sm.factor=.53;sm.iterations=6;bpy.ops.object.modifier_apply(modifier=sm.name)
        so.data.calc_loop_triangles();tris=len(so.data.loop_triangles)
        dec=so.modifiers.new('Two-hand fixed surface budget','DECIMATE');dec.decimate_type='COLLAPSE';dec.ratio=min(1.,5500/max(1,tris));dec.use_collapse_triangulate=True;bpy.ops.object.modifier_apply(modifier=dec.name)
        if not so.data.materials:so.data.materials.append(mats[0])
        else:so.data.materials[0]=mats[0]
        _,cleanup_proof=clean_isolated_decimation_artifacts(so)
        proof=topology(so.data);finish(so);tree=BVHTree.FromObject(so,bpy.context.evaluated_depsgraph_get())
        pieces.append(so);skinobjs.append(so);nc=[]
        for j,plan in enumerate(plans):
            no,ch=nail_actual(plan,tree,i,j);pieces.append(no);nc.append(ch)
        checks.append(dict(skin_topology=proof,skin_cleanup=cleanup_proof,nails=nc,wrist_cm=wrist,bounds_cm=bound(so.data)))
    overlap=len(BVHTree.FromObject(skinobjs[0],bpy.context.evaluated_depsgraph_get()).overlap(BVHTree.FromObject(skinobjs[1],bpy.context.evaluated_depsgraph_get())))
    assert overlap<=OLD_RECORD['two_hand_skin_intersection_pairs'],('new artistic skin intersection exceeds accepted old pose',overlap,OLD_RECORD['two_hand_skin_intersection_pairs'])
    with bpy.data.libraries.load(str(OLD_DIR/'Ravenwood_BS_Hands.blend'),link=False) as (data_from,data_to):
        assert 'SM_BS_Hands_Heavy' in data_from.objects;data_to.objects=['SM_BS_Hands_Heavy']
    old=data_to.objects[0];assert old and old.type=='MESH';old_mesh=old.data;old_uv=old_mesh.uv_layers.active;assert old_uv
    slots=[i for i,m in enumerate(old_mesh.materials) if m and m.name.split('.')[0]==SLOTS[2]];assert len(slots)==1
    skin_slots=[i for i,m in enumerate(old_mesh.materials) if m and m.name.split('.')[0]==SLOTS[0]];assert len(skin_slots)==1
    oldskinpolys=[p for p in old_mesh.polygons if p.material_index==skin_slots[0]]
    oldparts=components(old_mesh,oldskinpolys)
    assert len(oldparts)==2,('old skin components',[len(p) for p in oldparts])
    oldtrees=[]
    for ids in oldparts:
        faces=[tuple(p.vertices) for p in oldskinpolys if all(i in ids for i in p.vertices)]
        assert all(len(f)==3 for f in faces)
        oldtrees.append(BVHTree.FromPolygons([v.co.copy() for v in old_mesh.vertices],faces,all_triangles=True))
    old_overlap=len(oldtrees[0].overlap(oldtrees[1]))
    assert old_overlap==OLD_RECORD['two_hand_skin_intersection_pairs'] and overlap<=old_overlap,('actual accepted/new artistic overlap',old_overlap,overlap)
    print('RAVENWOOD_BZ_ART_OVERLAP',old_overlap,overlap,flush=True)
    oldbounds=[bound(old_mesh,ids) for ids in oldparts]
    # Match the two Old/new skin envelopes by minimal signed extents error.
    # No axis swaps or mirror guesses; each hand individually retained.
    def delta(a,b):return max(abs(x-y) for ra,rb in zip(a,b) for x,y in zip(ra,rb))
    d0=[delta(checks[i]['bounds_cm'],oldbounds[i]) for i in range(2)]
    d1=[delta(checks[i]['bounds_cm'],oldbounds[1-i]) for i in range(2)]
    if sum(d1)<sum(d0):oldbounds.reverse();d0=d1
    assert max(d0)<.45,(oldbounds,[c['bounds_cm'] for c in checks],d0,'individual visual envelope changed')
    polys=[p for p in old_mesh.polygons if p.material_index==slots[0]]
    used=sorted({vi for poly in polys for vi in poly.vertices});remap={i:j for j,i in enumerate(used)}
    co_me=bpy.data.meshes.new('BZ_exact_accepted_dual_sleeves_mesh');co_me.from_pydata([tuple(old_mesh.vertices[i].co) for i in used],[],[tuple(remap[vi] for vi in poly.vertices) for poly in polys]);co_me.update()
    co=bpy.data.objects.new('BZ_accepted_sleeves',co_me);sc.collection.objects.link(co);co_me.materials.append(mats[2])
    uv_layer=co_me.uv_layers.new(name=skinobjs[0].data.uv_layers.active.name)
    for op,np in zip(polys,co_me.polygons):
        assert len(op.loop_indices)==len(np.loop_indices);np.use_smooth=op.use_smooth
        for oi,ni in zip(op.loop_indices,np.loop_indices):uv_layer.data[ni].uv=old_uv.data[oi].uv
    co_me.calc_loop_triangles();assert len(co_me.loop_triangles)==1336
    def poly_uv_sig(me,polys,uv):
        return collections.Counter(tuple((tuple(me.vertices[me.loops[li].vertex_index].co),tuple(uv.data[li].uv)) for li in p.loop_indices) for p in polys)
    old_sig=poly_uv_sig(old_mesh,polys,old_uv);assert poly_uv_sig(co_me,list(co_me.polygons),uv_layer)==old_sig
    bpy.data.objects.remove(old,do_unlink=True);pieces.append(co)
    bpy.ops.object.select_all(action='DESELECT')
    for item in pieces:item.select_set(True)
    bpy.context.view_layer.objects.active=skinobjs[0];bpy.ops.object.join();obj=skinobjs[0]
    obj.name=N;obj.data.name=N+'_Geometry';obj.data.calc_loop_triangles()
    sec=collections.Counter(obj.data.materials[t.material_index].name for t in obj.data.loop_triangles)
    assert set(sec)==set(SLOTS) and sec[SLOTS[2]]==1336 and sec[SLOTS[1]]==1920 and len(obj.data.loop_triangles)<15000
    newcloth=[p for p in obj.data.polygons if obj.data.materials[p.material_index].name==SLOTS[2]]
    assert poly_uv_sig(obj.data,newcloth,obj.data.uv_layers.active)==old_sig
    expected=[canonical(v.co) for v in obj.data.vertices];bounds=[[min(q[j] for q in expected),max(q[j] for q in expected)] for j in range(3)]
    assert delta(bounds,OLD_RECORD['expected_ue_bounds_cm'])<.45,(bounds,OLD_RECORD['expected_ue_bounds_cm'])
    assert tuple(obj.location)==(0,0,0) and tuple(obj.scale)==(1,1,1) and len(obj.data.uv_layers)==1
    samples={}
    for slot in SLOTS:
        ids=sorted({vi for poly in obj.data.polygons if obj.data.materials[poly.material_index].name==slot for vi in poly.vertices})
        extreme={min(ids,key=lambda i:expected[i][ax]) for ax in range(3)}|{max(ids,key=lambda i:expected[i][ax]) for ax in range(3)}
        extreme|={ids[k*(len(ids)-1)//12] for k in range(13)}
        samples[slot]=[expected[k] for k in sorted(extreme)]
    select(obj);fbx=out/(N+'.fbx')
    bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={'MESH'},apply_unit_scale=True,axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=False,path_mode='AUTO')
    blend=out/'Ravenwood_BZ_HeavyOrganicHands.blend';bpy.ops.wm.save_as_mainfile(filepath=str(blend),compress=True)
    meta=dict(version='RAVENWOOD_BZ_HEAVY_HAND_ART_V1',builder_sha256=sha(__file__),original_pins={str(f.relative_to(P.parent)):h for f,h in pins.items()},name=N,fbx_sha256=sha(fbx),blend_sha256=sha(blend),triangles=len(obj.data.loop_triangles),section_triangles=dict(sec),expected_ue_bounds_cm=bounds,old_bs_bounds_cm=OLD_RECORD['expected_ue_bounds_cm'],old_individual_skin_bounds_cm=oldbounds,individual_max_delta_cm=d0,semantic_samples_cm=samples,hand_checks=checks,two_hand_skin_intersection_pairs=overlap,old_actual_skin_intersection_pairs=old_overlap,exact_old_cloth_uv_and_faces=True,exact_original_digit_paths=True,original_paths=oldpaths,old_bs_fallback='SM_BS_Hands_Heavy')
    (out/'BZ_HeavyHandArt_Manifest.json').write_text(json.dumps(meta,indent=2));print('RAVENWOOD_BZ_HEAVY_HAND_ART_READY',json.dumps(meta),flush=True)
if __name__=='__main__':
    audit=pure()
    if '--audit-only' in sys.argv:print(json.dumps(audit,indent=2))
    else:
        ap=argparse.ArgumentParser();ap.add_argument('--out',required=True,type=Path);args=ap.parse_args(sys.argv[sys.argv.index('--')+1:]);author(args.out.resolve())
