"""Portable numerical check of the new weathered limb's exact profile/topology.
Not an UE render or actual terrain test; compare real section CRC in Capture13.
"""
import math, itertools, json, collections, pathlib
pi=math.pi
def make(length,radius,bend,phase,slope):
    base=max(4.7,min(6.6,radius*2.7)); verts=[]; tris=[]; centers=[]
    for k in range(5):
        t=k/4; x=t*length; y=bend*math.sin(t*pi)
        r=base*(1-.54*t)*(1+.11*math.sin(t*2*pi+phase))
        z=x*slope+r*.33; centers.append((x,y,z))
        for j in range(7):
            a=2*pi*(j%6)/6-.5*pi
            rib=1+.17*math.sin(3*a+phase)+.09*math.cos(2*a+t*4+phase)
            axial=r*.18*math.sin(2*a+phase) if k==0 else r*.72*math.sin(2*a+phase)+r*.32*math.cos(a+1.6*phase) if k==4 else 0
            verts.append((x+axial,y+r*rib*math.cos(a),z+r*rib*math.sin(a)))
            if k>0 and j<6:
                v=(k-1)*7+j;far=v+7
                tris.extend(((v,far,v+1),(v+1,far,far+1)))
    for cap in range(2):
        ring=0 if cap==0 else 4;basev=ring*7;mid=len(verts);verts.append(centers[ring])
        for j in range(6):
            tris.append((mid,basev+j,basev+j+1) if cap==0 else (mid,basev+j+1,basev+j))
    return verts,tris

def a2(a,b,c):
    u=[b[i]-a[i] for i in range(3)];v=[c[i]-a[i] for i in range(3)]
    cr=(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])
    return sum(x*x for x in cr)**.5/2
cases=0;minarea=1e10;maxheight=0;maxspan=0
for length,radius,bend,i,slope in itertools.product((90,105,121),(.85,1.8,2.65),(-6,0,6),range(64),(-.24,0,.24)):
    v,t=make(length,radius,bend,2*pi*i/63,slope)
    assert len(v)==37 and len(t)==60
    # Weld only exact repeated ring seams; they intentionally differ in UV.
    weld={}; ids=[weld.setdefault(tuple(round(a,9) for a in p),len(weld)) for p in v]
    assert len(weld)==32
    edges=collections.Counter()
    for tri in t:
        area=a2(*(v[j] for j in tri));minarea=min(minarea,area)
        assert area>0.02
        tri=[ids[j] for j in tri]
        assert len(set(tri))==3
        for a,b in zip(tri,tri[1:]+tri[:1]):
            edges[a,b]+=1
    assert all(n==1 and edges[b,a]==1 for (a,b),n in edges.items())
    # Terrain in the mirror is z=slope*x. Closed limb seats below ground;
    # all five cross-sections have an exposed top, not floating.
    for k in range(5):
        rel=[p[2]-slope*p[0] for p in v[k*7:k*7+6]]
        assert min(rel)<0 and max(rel)>0
        maxheight=max(maxheight,max(rel))
    maxspan=max(maxspan,max(p[0] for p in v)-min(p[0] for p in v)-length)
    cases+=1
result=dict(cases=cases,vertices=37,welded_vertices=32,triangles=60,closed_edges=True,minimum_triangle_area_cm2=minarea,maximum_planar_relief_cm=maxheight,maximum_axial_extension_cm=maxspan,max_extra_triangles=360,ue_test_pending=True)
print(json.dumps(result,indent=2))
pathlib.Path(__file__).with_name('PortableGeometryAudit.json').write_text(json.dumps(result,indent=2))
