"""Original cosmetic adult female game hands. Coordinates are existing RavenHands local UE cm.
Blender source only, no game input/physics/weapon behavior, no external content.
Use --audit-only for the pure authoring geometry check; no Blender needed.
Actual authoring: blender -b -t 2 --python-exit-code 1 --python this.py -- --out <new Candidate> [--pose Flashlight]
"""
import math, json, hashlib, sys, argparse, collections
from pathlib import Path
PI=math.pi; P=Path(__file__).resolve().parent
SLOTS=('LM_BS_HandSkin','LM_BS_HandNail','LM_BS_HandCloth')
PALETTE=((.30,.155,.112,1),(.34,.181,.151,1),(.035,.050,.042,1))
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def mul(a,k):return tuple(x*k for x in a)
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def norm(a):return math.sqrt(dot(a,a))
def unit(a):
    s=norm(a);assert s>1e-8,a
    return mul(a,1/s)
def lerp(a,b,t):return add(a,mul(sub(b,a),t))
def bvec(p):return (p[0]/100.,-p[1]/100.,p[2]/100.)
def canonical(p):return (p[0]*100.,-p[1]*100.,p[2]*100.)
def sha(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()
def frame(axis):
    a=unit(axis); ref=(0,0,1)
    if abs(dot(a,ref))>.92:ref=(0,1,0) if abs(a[1])<.9 else (1,0,0)
    u=unit(cross(a,ref));w=unit(cross(a,u));return a,u,w

class Raw:
    def __init__(self):self.v=[];self.f=[]
    def point(self,p):self.v.append(tuple(p));return len(self.v)-1
    def face(self,ids):self.f.append(tuple(ids))
    def loft(self,rings,sides,phase=0,fold=0):
        """Closed variable elliptical organic loft. Ring radius in cm."""
        ids=[]
        for j,(p,rx,ry) in enumerate(rings):
            a,u,w=frame(sub(rings[min(j+1,len(rings)-1)][0],rings[max(0,j-1)][0]))
            r=[]
            for k in range(sides):
                q=2*PI*k/sides; m=1+fold*(.6*math.sin(3*q+phase+j*.56)+.4*math.cos(5*q-phase-j*.44))
                r.append(self.point(add(p,add(mul(u,rx*m*math.cos(q)),mul(w,ry*m*math.sin(q))))))
            ids.append(r)
        self.face(ids[0][::-1])
        for lo,hi in zip(ids,ids[1:]):
            for k in range(sides):
                j=(k+1)%sides;self.face((lo[k],lo[j],hi[j],hi[k]))
        self.face(ids[-1])
    def check(self):
        edges=collections.Counter()
        for face in self.f:
            assert len(set(face))==len(face)
            a,b,c=(self.v[i] for i in face[:3]);assert norm(cross(sub(b,a),sub(c,a)))>1e-8
            for i,j in zip(face,face[1:]+face[:1]):edges[i,j]+=1
        assert all(n==1 and edges[b,a]==1 for (a,b),n in edges.items())
        assert all(math.isfinite(x) for v in self.v for x in v)
        return len(self.v),sum(len(f)-2 for f in self.f)
def spline(points):
    """Centripetal-like restrained interpolation through the existing visual centers."""
    res=[]
    for i in range(len(points)-1):
        a,b,c,d=points[max(0,i-1)],points[i],points[i+1],points[min(len(points)-1,i+2)]
        # limited Hermite tangents, no gratuitous overshoot at bent segments
        m=mul(sub(c,a),.36);n=mul(sub(d,b),.36)
        for k in range(5):
            t=k/5
            res.append(add(add(mul(b,2*t**3-3*t*t+1),mul(m,t**3-2*t*t+t)),
                add(mul(c,-2*t**3+3*t*t),mul(n,t**3-t*t))))
    res.append(points[-1]);return res
def arc(points):
    lens=[0.]
    for a,b in zip(points,points[1:]):lens.append(lens[-1]+norm(sub(b,a)))
    return lens
def lookup(points,lens,s):
    s=max(0,min(s,lens[-1]))
    for i in range(len(points)-1):
        if s<=lens[i+1]+1e-7:
            t=(s-lens[i])/(lens[i+1]-lens[i]);return lerp(points[i],points[i+1],t)
    return points[-1]
def radius_at(t,w):
    # Subtle knuckle pads, rounded distal pad instead of pinched cone.
    knots=((0,1.08),(.20,1.00),(.32,1.035),(.45,.93),(.58,.98),(.70,.90),(.82,.83),(.90,.77),(.95,.60),(1,.10))
    for (a,b),(c,d) in zip(knots,knots[1:]):
        if t<=c:
            u=max(0,min(1,(t-a)/(c-a)));return w*(b*(1-u)+d*u)
    return .1*w
def finger(skin,nails,pts,w,grip,thumb=False):
    points=spline(pts);ls=arc(points);L=ls[-1];assert 3<L<23,(L,pts)
    # arc-length resampling avoids concentrated geometry at old angular corners
    seg=max(18,math.ceil(L/.28))
    rings=[]
    for k in range(seg+1):
        t=k/seg;r=radius_at(t,w)
        rings.append((lookup(points,ls,L*t),r,r*.90))
    skin.loft(rings,18,fold=.025)
    # Thin anatomical nail on the dorsal side of the final phalanx, rather than world -Z.
    # Nail length in normal short untreated adult proportion; top is domed and the base sits under skin.
    nail_length=min(1.05 if thumb else .92, L*.16)
    s0=L-.26-nail_length;s1=L-.26
    rows=7;cols=7;nail=Raw();top=[];bottom=[]
    # Stable anatomical outside of the terminal bend: opposite projected
    # curvature (not global Z, and not a radial vector toward a neighboring digit).
    prev=unit(sub(pts[-2],pts[-3]));distal=unit(sub(pts[-1],pts[-2]))
    dorsal_ref=sub(prev,mul(distal,dot(prev,distal)))
    nail.rows=[]
    for j in range(rows):
        t=j/(rows-1);s=s0+(s1-s0)*t
        center=lookup(points,ls,s);axis=unit(sub(lookup(points,ls,s+.13),lookup(points,ls,s-.13)))
        out=sub(center,grip);out=sub(out,mul(axis,dot(out,axis)))
        if norm(out)<.15:out=cross(axis,(0,0,1)) if abs(axis[2])<.92 else cross(axis,(1,0,0))
        dorsal=unit(out);around=unit(cross(axis,dorsal))
        _,u,waxis=frame(axis);r=radius_at(s/L,w);r2=r*.90
        extent=(.46 if thumb else .50)*(.72+.28*math.sin(PI*t))
        anatomical=sub(dorsal_ref,mul(axis,dot(dorsal_ref,axis)))
        if norm(anatomical)<.12:anatomical=dorsal
        else:anatomical=unit(anatomical)
        # Keep the original raw skin/digit geometry. Metadata is only for a
        # mis-seated plate's correction on the actual distal surface.
        nail.rows.append(dict(center=center,axis=axis,nominal=dorsal,anatomical=anatomical,u=u,w=waxis,r=r,r2=r2,extent=extent,t=t))
        trow=[];brow=[]
        for k in range(cols):
            k1=(2*k/(cols-1)-1);ang=k1*extent
            radial=add(mul(dorsal,math.cos(ang)),mul(around,math.sin(ang)))
            shell=1/math.sqrt((dot(radial,u)/r)**2+(dot(radial,waxis)/r2)**2)
            dome=.045+.040*(1-k1*k1)*math.sin(PI*t)
            # Tiny thickness, not a sharp or long artificial manicure.
            trow.append(nail.point(add(center,mul(radial,shell+dome))))
            brow.append(nail.point(add(center,mul(radial,shell-.11))))
        top.append(trow);bottom.append(brow)
    for j in range(rows-1):
        for k in range(cols-1):
            nail.face((top[j][k],top[j+1][k],top[j+1][k+1],top[j][k+1]))
            nail.face((bottom[j][k+1],bottom[j+1][k+1],bottom[j+1][k],bottom[j][k]))
    # Derive side winding from top boundary, so all edges weld manifold.
    perimeter=top[0]+[r[-1] for r in top[1:]]+list(reversed(top[-1][:-1]))+[r[0] for r in reversed(top[1:-1])]
    bottom_lookup={a:b for ar,br in zip(top,bottom) for a,b in zip(ar,br)}
    for a,b in zip(perimeter,perimeter[1:]+perimeter[:1]):
        nail.face((a,b,bottom_lookup[b],bottom_lookup[a]))
    nail.check();nails.append(nail)

def arm(skin,cloth,W,Elbow,phase):
    d=sub(Elbow,W)
    # Exposed wrist merges into palm; rest is covered by one realistic sleeve.
    skin.loft([(add(W,mul(d,t)),rx,ry) for t,rx,ry in
        ((-.035,1.90,1.35),(0,1.96,1.40),(.10,2.14,1.58),(.20,2.35,1.80),(.32,2.55,2.00),(.43,2.70,2.21))],22,fold=.025)
    cloth.loft([(add(W,mul(d,t)),rx,ry) for t,rx,ry in
        ((.19,2.58,2.05),(.205,2.70,2.12),(.23,2.72,2.15),(.255,2.61,2.08),(.31,2.85,2.30),
        (.35,2.78,2.20),(.43,3.18,2.50),(.51,3.05,2.40),(.64,3.55,2.72),(.76,3.43,2.68),(.88,3.82,2.92),(1,4.0,3.08))],28,phase,fold=.045)

def horizontal(P,E,side,R):
    skin=Raw();cloth=Raw();nails=[]
    F=lambda x,y,z:add(P,(x,side*y,z))
    W=F(-4.5,R+2.7,-4.1)
    skin.loft([(W,1.98,1.38),(F(-3.2,R+2.1,-3.0),2.34,1.56),
        (F(-2,R+1.4,-2.0),2.96,1.68),(F(.5,R+.4,-R-.9),3.12,1.66),
        (F(2.1,R+.25,-R-.70),2.35,1.28),(F(3.2,R+.1,-R-.60),1.69,.75)],24,fold=.025)
    # Low thenar mound between wrist and thumb, continuous after remesh.
    skin.loft([(F(-.5,R+1.6,-2.6),.84,.85),(F(1.0,R+1.9,-1.7),1.30,1.08),
        (F(2.7,R+1.20,-1.1),1.10,.86)],18)
    # Existing viewmodel grip anchors; unequal digit diameters and independent fingertips.
    for i,(r,xd,tail) in enumerate(zip((.67,.76,.81,.76),(-2.70,-.96,.79,2.48),(.27,.05,-.13,.14))):
        x=xd
        finger(skin,nails,[F(x,R+.45,-R-.4),F(x+.06,R*.44,-R-.94),
            F(x+.08,-(R+.65),-R*.55),F(x+.02,-(R+.70),R*.67),
            F(x+tail,-(R*.55),R+.55)],r,P)
    finger(skin,nails,[F(2.55,R+1.38,-1.25),F(4.0,R+.40,.4),F(3.4,R+.30,R+.75),F(1.7,R*.4,R+.85)],.94,P,True)
    arm(skin,cloth,W,E,.4 if side>0 else 1.8)
    return skin,nails,cloth,W
def vertical(P,E,side,Wd,D,support=False):
    skin=Raw();cloth=Raw();nails=[]
    F=lambda x,y,z:add(P,(x,side*y,z))
    W=F(-4.3,Wd+3.0,-5.0)
    # The old palm cross-section was broad in Y but too shallow across
    # its actual four finger roots along Z: the lower digit failed real voxel union.
    # Rotate the anatomical breadth into the finger-row plane, with a flatter
    # outer palm and natural webbing around ALL proximal roots. Preserve W/P/E
    # and every original V1 finger/nail path. The smaller second hand's row
    # had its roots .6 cm lower; align the palm with that same row.
    row_shift=-.60 if support else 0.
    skin.loft([(W,1.98,1.4),(F(-3.1,Wd+2.1,-2.9),2.26,1.49),
        (F(-2.2,Wd+1.6,-.5),1.72,2.40),(F(-.55,Wd+1.46,.13+row_shift),1.42,3.15),
        (F(.75,Wd+1.32,.19+row_shift),1.28,3.05),(F(2.,Wd+.80,.38+row_shift),.93,2.26)],24,fold=.024)
    skin.loft([(F(-2.5,Wd+2.,-.3),1.0,.83),(F(-2.15,Wd+1.8,1.25),1.40,1.05),(F(-2.0,Wd+1.4,1.8),1.06,.88)],18)
    for i,(r,z,tweak) in enumerate(zip((.77,.82,.79,.67),(2.8,1.14,-.50,-2.15),(.05,-.04,.01,.19))):
        if not support:
            pts=[F(.25,Wd+1.55,z),F(D+.9,Wd+1.05,z+.15),F(D+1.05,.4,z+.08),F(D+.50,-(Wd+.35),z-.26),F(D-.25,-(Wd+.55),z-.33+tweak)]
        else:
            # Cosmetic second hand avoids duplicating the opposite hand's core ring:
            # same anchor and elbow, but curled fingers remain on its own outer layer.
            pts=[F(.25,Wd+1.55,z-.6),F(D+1.1,Wd+1.56,z-.46),F(D+1.9,Wd+.94,z-.96),F(D+1.42,Wd+.56,z-1.28),F(D+.52,Wd+.62,z-1.53+tweak)]
        finger(skin,nails,pts,r,P)
    tpts=[F(-2.0,Wd+1.40,1.8),F(-D-.6,Wd+.8,3.7),F(-D-1.0,.45,3.6),F(-D-.65,-Wd*.75,2.65)] if not support else [F(-2.,Wd+1.4,1.8),F(-D-.7,Wd+1.55,3.1),F(-D-1.05,Wd+.70,3.34),F(-D-.1,Wd+.48,3.26)]
    finger(skin,nails,tpts,1.0,P,True)
    arm(skin,cloth,W,E,.7 if side>0 else 2.2)
    return skin,nails,cloth,W
# Existing source's attachment anchors only, no gameplay or item geometry.
POSES={
 'Flashlight':(('H',(-3,0,0),(-38,6,-23),1,1.85),),
 'Pistol':(('V',(-6,0,-8),(-35,9,-24),1,2.0,2.65),('S',(-3.2,-1.2,-8.8),(-33,-17,-26),-1,1.6,2.1)),
 'Long':(('V',(-6,0,-8),(-35,9,-24),1,2.,2.65),('H',(9,0,-.6),(-33,-18,-24),-1,2.85)),
 'Heavy':(('V',(-11,0,-5),(-53,9,-25),1,3.6,3.7),('H',(12.5,0,3.3),(-50,-18,-28),-1,4.4)),
}
def geometry(pose):
    ret=[]
    for typ,*spec in POSES[pose]:
        ret.append(horizontal(*spec) if typ=='H' else vertical(*spec,support=typ=='S'))
    return ret
def pure():
    result={}
    for pose in POSES:
        info=[]
        for skin,nails,cloth,w in geometry(pose):
            assert len(nails)==5
            info.append({'skin_raw':skin.check(),'nails':[n.check() for n in nails],'cloth':cloth.check(),'wrist_cm':w})
        result[pose]=info
    return result

def author(out,poses):
    import bpy
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    assert out.is_relative_to(P) and out!=P and not out.exists();out.mkdir(parents=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene;sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=1.0
    mats=[]
    for name,color,rough in zip(SLOTS,PALETTE,(.72,.59,.9)):
        m=bpy.data.materials.new(name);m.diffuse_color=color;m.roughness=rough;mats.append(m)
    def select(obj):
        bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
    def rawobj(raw,name,slot):
        me=bpy.data.meshes.new(name+'_mesh');me.from_pydata([bvec(v) for v in raw.v],[],[f[::-1] for f in raw.f]);me.update()
        assert not me.validate(verbose=False),name
        obj=bpy.data.objects.new(name,me);sc.collection.objects.link(obj)
        me.materials.append(mats[slot]);assert all(p.area>1e-12 for p in me.polygons),name
        return obj
    def weldskin(obj):
        select(obj)
        obj.data.remesh_voxel_size=.00070;obj.data.remesh_voxel_adaptivity=0.0
        bpy.ops.object.voxel_remesh()
        if len(obj.data.polygons)==0:raise RuntimeError('Empty remesh')
        sm=obj.modifiers.new('Organic relaxation','SMOOTH');sm.factor=.65;sm.iterations=4
        bpy.ops.object.modifier_apply(modifier=sm.name)
        obj.data.calc_loop_triangles();tris=len(obj.data.loop_triangles)
        dec=obj.modifiers.new('First-person surface budget','DECIMATE');dec.decimate_type='COLLAPSE';dec.ratio=min(1.,5000/max(1,tris));dec.use_collapse_triangulate=True
        bpy.ops.object.modifier_apply(modifier=dec.name)
        if not obj.data.materials:obj.data.materials.append(mats[0])
        else:obj.data.materials[0]=mats[0]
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
                print('RAVENWOOD_BS_HEAVY_ISLAND_DIAG',obj.name,json.dumps(detail),flush=True)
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
        print('RAVENWOOD_BS_HEAVY_CLEANUP',obj.name,json.dumps(audit),flush=True)
        return len(parts[0]),audit
    def finish(obj):
        select(obj);bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.normals_make_consistent(inside=False)
        bpy.ops.uv.smart_project(angle_limit=math.radians(65),island_margin=.019,area_weight=.20,correct_aspect=True,scale_to_bounds=True)
        bpy.ops.object.mode_set(mode='OBJECT')
        for p in obj.data.polygons:p.use_smooth=True
        obj.data.update();assert len(obj.data.uv_layers)==1
    def bvh(obj):return BVHTree.FromObject(obj,bpy.context.evaluated_depsgraph_get())
    def nail_signed(obj,tree):
        signed=[]
        for v in obj.data.vertices:
            hit,n,face,dist=tree.find_nearest(v.co)
            assert hit is not None
            signed.append((v.co-hit).dot(n)*100.)
        return signed
    def seat_dorsal_plate(obj,tree,raw):
        # The V3 failure had a negative normal alignment: the old nominal
        # radial line was inside skin or facing the opposite side of the bend.
        # Reconstruct the WHOLE short plate around the same distal centerline
        # from a coherent anatomical outside-bend direction. Sample only a
        # narrow angular neighborhood of that surface and use actual outward
        # skin ray normals; no arbitrary across-palm/other-digit projection.
        verts=obj.data.vertices;assert len(verts)==98 and len(raw.rows)==7
        errors=[];valid=[]
        # When mapped into Blender's reflected coordinate frame, do the
        # orientation math in canonical right-handed frame BEFORE converting.
        for angle_deg in (0,-20,20,-40,40,-60,60):
            shifts=[];plan=[];min_dot=1.;failure=None
            angle=math.radians(angle_deg)
            for row,data in enumerate(raw.rows):
                center=data['center'];axis=data['axis'];ad=data['anatomical']
                dorsal=add(mul(ad,math.cos(angle)),mul(cross(axis,ad),math.sin(angle)))
                around=unit(cross(axis,dorsal))
                for col in range(7):
                    k1=2*col/6-1;ang=k1*data['extent']
                    radial=add(mul(dorsal,math.cos(ang)),mul(around,math.sin(ang)))
                    shell=1/math.sqrt((dot(radial,data['u'])/data['r'])**2+(dot(radial,data['w'])/data['r2'])**2)
                    cv=Vector(bvec(center));dv=Vector(bvec(radial)).normalized()
                    # Start safely outside the expected *same digit* shell.
                    # Never trace through the distal center to an opposite side.
                    origin=cv+dv*((shell+.52)/100.)
                    hit,n,face,dist=tree.ray_cast(origin,-dv,min(.0086,(shell+.52-.10)/100.))
                    if hit is None:
                        failure=dict(row=row,col=col,why='no_outward_distal_hit',center_cm=center,dorsal=radial,expected_shell_cm=shell);break
                    observed=(hit-cv).dot(dv)*100.;alignment=n.dot(dv);shift=observed-shell
                    if alignment<.42 or abs(shift)>=.34 or observed<.10:
                        failure=dict(row=row,col=col,why='wrong_distal_surface',face=int(face),center_cm=center,point_cm=canonical(hit),normal=tuple(n),dorsal_blender=tuple(dv),expected_shell_cm=shell,actual_shell_cm=observed,alignment=alignment,shift_cm=shift);break
                    min_dot=min(min_dot,alignment);shifts.append(shift)
                    t=data['t'];dome=(.045+.040*(1-k1*k1)*math.sin(PI*t))/100.
                    plan.append((hit+dv*dome,hit-dv*.0011))
                if failure:break
            if failure:
                errors.append(dict(angle_deg=angle_deg,**failure));continue
            assert len(plan)==49
            slopes=[]
            for j in range(7):
                for k in range(7):
                    i=j*7+k
                    if j:slopes.append(abs(shifts[i]-shifts[i-7]))
                    if k:slopes.append(abs(shifts[i]-shifts[i-1]))
            if max(slopes)>=.17:
                errors.append(dict(angle_deg=angle_deg,why='surface_discontinuity',max_cm=max(slopes)));continue
            # Prefer the anatomical outside bend nearest angle zero and smallest
            # physical displacement from the same analytic distal shell.
            score=sum(abs(v) for v in shifts)/49+.0025*abs(angle_deg)+.12*(1-min_dot)
            valid.append((score,angle_deg,plan,shifts,min_dot,max(slopes)))
        if not valid:
            print('RAVENWOOD_BS_NAIL_LOCAL_FAIL',obj.name,json.dumps(errors),flush=True)
            raise AssertionError((obj.name,'no coherent anatomical dorsal patch',errors))
        score,angle_deg,plan,shifts,min_dot,continuity=min(valid,key=lambda q:q[0])
        for i,(top,bottom) in enumerate(plan):verts[2*i].co=top;verts[2*i+1].co=bottom
        obj.data.update();assert all(poly.area>1e-12 for poly in obj.data.polygons),(obj.name,'seated plate folded')
        return dict(shift_cm=[min(shifts),max(shifts)],min_normal_alignment=min_dot,radial_pairs=49,anatomical_angle_deg=angle_deg,max_neighbor_shift_cm=continuity)
    all_meta=[]
    for pose in poses:
        pieces=[];skinobjs=[];hand_checks=[]
        for i,(skin,nails,cloth,wrist) in enumerate(geometry(pose)):
            so=rawobj(skin,f'{pose}_skin_{i}',0);nvert,cleanup=weldskin(so);finish(so);pieces.append(so);skinobjs.append(so);tree=bvh(so)
            nc=[]
            for j,nail in enumerate(nails):
                no=rawobj(nail,f'{pose}_nail_{i}_{j}',1)
                signed=nail_signed(no,tree);initial=[sum(x>.008 for x in signed),sum(x<-.008 for x in signed)]
                seating=None
                # Preserve all already validated nail forms. Only a genuinely
                # mis-seated plate is re-seated on this actual local skin shell.
                if initial[0]<14 or initial[1]<10 or max(signed)>=.22:
                    seating=seat_dorsal_plate(no,tree,nail)
                finish(no)
                signed=nail_signed(no,tree)
                # Same original gates, plus corrected plates must seat both
                # physical layers across the full plate, not a few isolated vertices.
                exposed=sum(x>.008 for x in signed);embedded=sum(x<-.008 for x in signed)
                assert exposed>=14 and embedded>=10,(pose,i,j,'nail plate not seated',min(signed),max(signed),exposed,embedded)
                assert max(signed)<.22,(pose,i,j,'nail too proud',max(signed))
                if seating:
                    assert exposed>=42 and embedded>=42,(pose,i,j,'repaired dorsal plate still mis-seated',exposed,embedded)
                nc.append({'exposed':exposed,'embedded':embedded,'range_cm':[min(signed),max(signed)],'initial_counts':initial,'actual_dorsal_seating':seating});pieces.append(no)
            co=rawobj(cloth,f'{pose}_cloth_{i}',2);finish(co);pieces.append(co)
            hand_checks.append({'skin_connected_components':1,'skin_vertices':nvert,'skin_cleanup':cleanup,'nails':nc,'wrist_cm':wrist})
        # Quantitative intersection report for two-hand poses, not guessed invisible intersections.
        overlap=0
        if len(skinobjs)==2:
            overlap=len(bvh(skinobjs[0]).overlap(bvh(skinobjs[1])))
            # Actual first-person A/B must inspect any intersection. Reject big crossing.
            assert overlap<120,(pose,'hand skin overlap too large',overlap)
        bpy.ops.object.select_all(action='DESELECT')
        for item in pieces:item.select_set(True)
        bpy.context.view_layer.objects.active=pieces[0];bpy.ops.object.join();obj=pieces[0]
        name='SM_BS_Hands_'+pose;obj.name=name;obj.data.name=name+'_Geometry'
        obj.data.calc_loop_triangles()
        sec=collections.Counter(obj.data.materials[t.material_index].name for t in obj.data.loop_triangles)
        assert set(sec)==set(SLOTS) and len(obj.data.loop_triangles)<15000,(pose,sec)
        expected=[canonical(v.co) for v in obj.data.vertices]
        bounds=[[min(p[j] for p in expected),max(p[j] for p in expected)] for j in range(3)]
        samples={}
        for slot in SLOTS:
            ids=sorted({vi for poly in obj.data.polygons if obj.data.materials[poly.material_index].name==slot for vi in poly.vertices})
            assert ids
            extreme={min(ids,key=lambda i:expected[i][ax]) for ax in range(3)}|{max(ids,key=lambda i:expected[i][ax]) for ax in range(3)}
            extreme|={ids[k*(len(ids)-1)//12] for k in range(13)}
            samples[slot]=[expected[k] for k in sorted(extreme)]
        assert tuple(obj.location)==(0,0,0) and tuple(obj.scale)==(1,1,1) and len(obj.data.uv_layers)==1
        select(obj);fbx=out/(name+'.fbx')
        bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={'MESH'},apply_unit_scale=True,axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=False,path_mode='AUTO')
        all_meta.append(dict(name=name,pose=pose,fbx_sha256=sha(fbx),triangles=len(obj.data.loop_triangles),section_triangles=dict(sec),expected_ue_bounds_cm=bounds,semantic_samples_cm=samples,hand_checks=hand_checks,two_hand_skin_intersection_pairs=overlap))
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'Ravenwood_BS_Hands.blend'),compress=True)
    meta=dict(version='RAVENWOOD_BS_HANDS_V1',builder_sha256=sha(__file__),blend_sha256=sha(out/'Ravenwood_BS_Hands.blend'),assets=all_meta)
    (out/'BS_Hands_Manifest.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    print('RAVENWOOD_BS_HANDS_READY',json.dumps(meta),flush=True)

if __name__=='__main__':
    pure_audit=pure()
    if '--audit-only' in sys.argv:
        print(json.dumps(pure_audit,indent=2))
    else:
        ap=argparse.ArgumentParser();ap.add_argument('--out',required=True,type=Path);ap.add_argument('--pose',choices=tuple(POSES),action='append')
        args=ap.parse_args(sys.argv[sys.argv.index('--')+1:]);assert args.pose==['Heavy'], 'HeavyV6 only: --pose Heavy';author(args.out.resolve(),tuple(args.pose))
