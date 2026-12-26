"""Read-only actual UE render-LOD0 orientation and aperture audit, no map or actors.
ProceduralMeshComponent is enabled in the project; UKismetProceduralMeshLibrary
GetSectionFromStaticMesh reads FStaticMeshLODResources index/vertex buffers.
Run in full UE editor, after candidate import, not cooked/NullRHI.
"""
import unreal as u
import json,math
TARGET='/Game/Ravenwood/ReferenceArt/RareLandmarks/SM_Raven_AbandonedCabin_Open'
m=u.EditorAssetLibrary.load_asset(TARGET)
assert isinstance(m,u.StaticMesh) and m.get_path_name()==TARGET+'.SM_Raven_AbandonedCabin_Open',m
assert m.get_num_triangles(0)==6552 and m.get_num_sections(0)==6
assert callable(getattr(u.ProceduralMeshLibrary,'get_section_from_static_mesh',None))
tri=[]; verts_all=[]
for i in range(m.get_num_sections(0)):
    data=u.ProceduralMeshLibrary.get_section_from_static_mesh(m,0,i)
    assert len(data)==5,(i,type(data),len(data))
    verts,indices,normals,uvs,tangents=data
    vv=[(float(v.x),float(v.y),float(v.z)) for v in verts]
    assert vv and indices and len(indices)%3==0 and all(0<=j<len(vv) for j in indices),(i,len(vv),len(indices))
    assert all(math.isfinite(x) for v in vv for x in v)
    verts_all.extend(vv);tri.extend(tuple(vv[indices[j+k]] for k in range(3)) for j in range(0,len(indices),3))
    u.log(f'RAVEN_OPEN_CABIN_UE_SECTION section={i} vertices={len(vv)} triangles={len(indices)//3}')
assert len(tri)==6552,len(tri)
minv=tuple(min(v[k] for v in verts_all) for k in range(3)); maxv=tuple(max(v[k] for v in verts_all) for k in range(3))
b=m.get_bounds(); bmin=(b.origin.x-b.box_extent.x,b.origin.y-b.box_extent.y,b.origin.z-b.box_extent.z);bmax=(b.origin.x+b.box_extent.x,b.origin.y+b.box_extent.y,b.origin.z+b.box_extent.z)
assert all(abs(a-b)<.1 for a,b in zip(minv+maxv,bmin+bmax)),(minv,maxv,bmin,bmax)
u.log(f'RAVEN_OPEN_CABIN_UE_BOUNDS min={minv} max={maxv}')
# Segment/triangle Moller-Trumbore, two-sided. Uses real UE render vertices,
# not generated collision or Blender round-trip. Triangle AABBs speed traces.
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def mul(a,t):return tuple(x*t for x in a)
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
acc=[]
for v0,v1,v2 in tri:
    lo=tuple(min(v0[k],v1[k],v2[k]) for k in range(3));hi=tuple(max(v0[k],v1[k],v2[k]) for k in range(3))
    acc.append((v0,sub(v1,v0),sub(v2,v0),lo,hi))
def ray(a,b):
    d=sub(b,a); amin=tuple(min(x,y)-1e-5 for x,y in zip(a,b)); amax=tuple(max(x,y)+1e-5 for x,y in zip(a,b)); best=2.
    for v0,e1,e2,lo,hi in acc:
        if any(hi[k]<amin[k] or lo[k]>amax[k] for k in range(3)):continue
        h=cross(d,e2);det=dot(e1,h)
        if abs(det)<1e-8:continue
        inv=1./det;s=sub(a,v0);uu=inv*dot(s,h)
        if uu< -1e-7 or uu>1.0000001:continue
        q=cross(s,e1);vv=inv*dot(d,q)
        if vv< -1e-7 or uu+vv>1.0000001:continue
        t=inv*dot(e2,q)
        if 0<=t<=1 and t<best:best=t
    return add(a,mul(d,best)) if best<=1 else None

def evaluate(sx,sy,swap):
    def xf(p):
        x,y,z=p
        return (sy*y,sx*x,z) if swap else (sx*x,sy*y,z)
    checks=[]
    def check(label,a,b,expect,zrange=None):
        a,b=xf(a),xf(b);h=ray(a,b);ok=(h is not None)==expect
        if zrange is not None:ok=ok and h is not None and zrange[0]<=h[2]<=zrange[1]
        checks.append(dict(name=label,a=a,b=b,pass_=ok,hit=h))
    for x in (-110.,-75.,-40.):
        for z in (52.,110.,195.,218.):check('door',(x,-315.,z),(x,-170.,z),False)
    for x in (-165.,18.):check('front_wall',(x,-340.,115.),(x,-170.,115.),True)
    for x in (-225.,-75.,0.,100.,225.):
        for y in (-190.,-90.,10.,101.):check('floor',(x,y,100.),(x,y,0.),True,(44.7,45.3))
    for y,h in ((-281.,22.),(-243.,45.)):check('step',(-75.,y,80.),(-75.,y,0.),True,(h-.3,h+.3))
    check('back_wall',(0.,0.,120.),(0.,260.,120.),True)
    check('side_wall',(0.,0.,120.),(310.,0.,120.),True)
    return dict(sx=sx,sy=sy,swap=swap,portal_center=xf((-75.,-215.,0.)),approach=xf((-75.,-370.,0.)),inward=xf((0.,1.,0.)),passed=sum(x['pass_'] for x in checks),total=len(checks),checks=checks)
results=[evaluate(sx,sy,swap) for swap in (False,True) for sx in (-1,1) for sy in (-1,1)]
for result in results:
    u.log('RAVEN_OPEN_CABIN_UE_ORIENTATION '+json.dumps({k:v for k,v in result.items() if k!='checks'}))
winners=[r for r in results if r['passed']==r['total']]
assert len(winners)==1,[(r['sx'],r['sy'],r['swap'],r['passed'],r['total']) for r in results]
w=winners[0]
for check in w['checks']:u.log('RAVEN_OPEN_CABIN_UE_RAY '+json.dumps(check))
u.log('RAVEN_OPEN_CABIN_UE_ORIENTATION_READY '+json.dumps({k:v for k,v in w.items() if k!='checks'}))
