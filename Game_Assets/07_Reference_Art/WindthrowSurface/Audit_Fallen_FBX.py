"""Read-only, stdlib-only audit of existing binary FBX deadfall geometry, no Blender/UE.
FBX coordinates are raw local mesh before Unreal axis/unit transform.
"""
import json, struct, zlib, hashlib, math
from pathlib import Path
import argparse
p=argparse.ArgumentParser()
p.add_argument('--project',type=Path,required=True)
p.add_argument('--out',type=Path,required=True)
a=p.parse_args()
assert (a.project.resolve()/'Saved'/'HorrorWindthrow_Audit') in a.out.resolve().parents
assert not a.out.exists()
files=[
 a.project/'Game_Assets/03_Forest_Floor/FBX/SM_Fallen_Spruce_Rootplate.fbx',
 a.project/'Game_Assets/03_Forest_Floor/FBX/SM_Fallen_Pine_Splintered.fbx',
 a.project/'Game_Assets/05_ScanModels/UE_FBX/SM_Scan_Fallen_01.fbx']
def decode(data):
    assert data.startswith(b'Kaydara FBX Binary')
    version=struct.unpack_from('<I',data,23)[0]
    assert version==7400,version
    def prop(i):
        typ=chr(data[i]);i+=1
        fmts={'Y':'h','C':'?','I':'i','F':'f','D':'d','L':'q'}
        if typ in fmts:
            f='<'+fmts[typ]; return struct.unpack_from(f,data,i)[0],i+struct.calcsize(f)
        if typ in ('S','R'):
            n=struct.unpack_from('<I',data,i)[0]; i+=4
            x=data[i:i+n]
            return x.decode('utf-8','replace') if typ=='S' else x,i+n
        arr={'f':'f','d':'d','i':'i','l':'q','b':'?','c':'b'}
        if typ in arr:
            n,enc,length=struct.unpack_from('<III',data,i);i+=12
            payload=data[i:i+length];r=zlib.decompress(payload) if enc else payload
            assert enc in (0,1)
            assert len(r)==n*struct.calcsize('<'+arr[typ])
            return list(struct.unpack('<'+str(n)+arr[typ],r)),i+length
        raise RuntimeError(typ)
    def node(i):
        end,nprop,propbytes,nlen=struct.unpack_from('<IIIB',data,i)
        if not end: return None,i+13
        assert end<=len(data)
        name=data[i+13:i+13+nlen].decode('utf-8');i+=13+nlen
        start=i; props=[]
        for _ in range(nprop):
            value,i=prop(i);props.append(value)
        assert i-start==propbytes,(name,i-start,propbytes)
        children=[]
        while i<end:
            ch,i=node(i)
            if ch is None:break
            children.append(ch)
        assert i==end,(name,i,end)
        return (name,props,children),end
    i=27; nodes=[]
    while i<len(data):
        nodeval,i=node(i)
        if nodeval is None:break
        nodes.append(nodeval)
    return nodes
def get(nodes,name):return next(x for x in nodes if x[0]==name)
def optional(nodes,name):return next((x for x in nodes if x[0]==name),None)
def parse(path):
    d=path.read_bytes(); tree=decode(d)
    objects=get(tree,'Objects')[2]
    gs=[n for n in objects if n[0]=='Geometry' and n[1][-1]=='Mesh']
    assert len(gs)==1
    geom=gs[0]
    verts=get(geom[2],'Vertices')[1][0]
    vs=[verts[i:i+3] for i in range(0,len(verts),3)]
    pvi=get(geom[2],'PolygonVertexIndex')[1][0]
    fs=[]; f=[]
    for i in pvi:
        if i<0:
            f.append(-i-1);fs.append(f);f=[]
        else:f.append(i)
    assert not f and all(len(f)>=3 and all(0<=idx<len(vs) for idx in f) for f in fs)
    mat=get(geom[2],'LayerElementMaterial')
    matmap=get(mat[2],'MappingInformationType')[1][0]
    mats=get(mat[2],'Materials')[1][0]
    uv=get(geom[2],'LayerElementUV')
    uvmap=get(uv[2],'MappingInformationType')[1][0]
    uvref=get(uv[2],'ReferenceInformationType')[1][0]
    vals=get(uv[2],'UV')[1][0]
    uvpairs=[vals[i:i+2] for i in range(0,len(vals),2)]
    uvix=optional(uv[2],'UVIndex')
    ids_uv=uvix[1][0] if uvix else list(range(len(uvpairs)))
    assert uvmap=='ByPolygonVertex' and len(ids_uv)==sum(len(f) for f in fs),(uvmap,uvref,len(ids_uv),sum(len(f) for f in fs))
    per_face_uv=[];offset=0
    for f in fs:
        per_face_uv.append([uvpairs[ids_uv[i]] for i in range(offset,offset+len(f))])
        offset+=len(f)
    if matmap=='AllSame':mats=mats*len(fs)
    assert len(mats)==len(fs)
    ids=[n[1][0] for n in objects if n[0]=='Model']
    assert len(ids)==1
    links=get(tree,'Connections')[2]
    matsbyid={n[1][0]:n[1][1].split('\0')[0] for n in objects if n[0]=='Material'}
    names=[matsbyid[n[1][1]] for n in links if n[0]=='C' and n[1][0]=='OO' and n[1][1] in matsbyid and n[1][2]==ids[0]]
    assert max(mats)<len(names),(matsbyid,names,max(mats))
    def bounds(ids):
        q=[vs[i] for i in ids]
        return [[min(p[k] for p in q) for k in range(3)],[max(p[k] for p in q) for k in range(3)]]
    allbounds=bounds(range(len(vs)))
    # Connected surface components via shared geometry vertices.
    parent=list(range(len(vs)))
    def find(i):
        while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
        return i
    def union(a,b):
        x,y=find(a),find(b)
        if x!=y:parent[y]=x
    for f in fs:
        for i in f[1:]:union(f[0],i)
    groups={}
    for i,f in enumerate(fs):
        g=find(f[0]);groups.setdefault(g,[]).append(i)
    parts=[]
    for inds in groups.values():
        idxs={j for i in inds for j in fs[i]}; mm=sorted({mats[i] for i in inds})
        b=bounds(idxs)
        parts.append({'faces':len(inds),'triangles':sum(len(fs[i])-2 for i in inds),'slots':[names[i] for i in mm], 'bounds_raw':b})
    parts.sort(key=lambda q:q['triangles'],reverse=True)
    stats=[]
    for k,n in enumerate(names):
        ids={j for i,f in enumerate(fs) if mats[i]==k for j in f}
        # Triangle UV area / actual 3D surface area (m^2); near 0 indicates collapsed projection.
        uvs=[]; densities=[]
        for i,f in enumerate(fs):
            if mats[i]!=k:continue
            uvs+=per_face_uv[i]
            p0=vs[f[0]]; t0=per_face_uv[i][0]
            for j in range(1,len(f)-1):
                q,r=vs[f[j]],vs[f[j+1]]
                x=[q[z]-p0[z] for z in range(3)]; y=[r[z]-p0[z] for z in range(3)]
                cross=(x[1]*y[2]-x[2]*y[1],x[2]*y[0]-x[0]*y[2],x[0]*y[1]-x[1]*y[0])
                area=math.sqrt(sum(v*v for v in cross))/2
                t1,t2=per_face_uv[i][j:j+2]
                uvarea=abs((t1[0]-t0[0])*(t2[1]-t0[1])-(t1[1]-t0[1])*(t2[0]-t0[0]))/2
                densities.append({'density':uvarea/area if area>1e-12 else 0,'surface_m2':area})
        total=sum(x['surface_m2'] for x in densities)
        uvbounds=[[min(t[j] for t in uvs) for j in range(2)],[max(t[j] for t in uvs) for j in range(2)]] if uvs else None
        stats.append({'slot':n,'index':k,'vertex_count':len(ids),'face_count':mats.count(k),'bounds_raw':bounds(ids) if ids else None,
            'uv_bounds':uvbounds,'uv_density_min':min(x['density'] for x in densities),'uv_density_max':max(x['density'] for x in densities),
            'uv_density_area_weighted':sum(x['surface_m2']*x['density'] for x in densities)/total,
            'stretched_area_pct':100*sum(x['surface_m2'] for x in densities if x['density']<0.015)/total})
    # Estimate distribution of cross-sectional height/width along long X for scan.
    slices=[];lo,hi=allbounds; width=(hi[0]-lo[0])/12
    for i in range(12):
        ids=[j for j,v in enumerate(vs) if lo[0]+width*i<=v[0]<=lo[0]+width*(i+1)]
        if ids:slices.append({'i':i,'n':len(ids),'bounds_raw':bounds(ids)})
    record={'file':str(path),'sha256':hashlib.sha256(d).hexdigest(),'vertices':len(vs),'faces':len(fs),
        'triangles':sum(len(f)-2 for f in fs),'bounds_raw':allbounds,'materials':stats,
        'part_count':len(parts),'largest_parts':parts[:12],'soil_components':[x for x in parts if any('loam' in s or 'soil' in s.lower() for s in x['slots'])],
        'x_slices':slices,'global_settings':[[x[1][0],x[1][-1]] for x in get(get(tree,'GlobalSettings')[2],'Properties70')[2] if x[1] and x[1][0] in ('UpAxis','UpAxisSign','FrontAxis','FrontAxisSign','CoordAxis','CoordAxisSign','UnitScaleFactor')]}
    return record
records=[parse(x) for x in files]
a.out.write_text(json.dumps(records,indent=2),encoding='utf-8')
for r in records:
    print(Path(r['file']).name,'verts',r['vertices'],'tris',r['triangles'],'bounds',r['bounds_raw'],'parts',r['part_count'])
    print('slots',r['materials'],'soilParts',r['soil_components'],'axes',r['global_settings'])
