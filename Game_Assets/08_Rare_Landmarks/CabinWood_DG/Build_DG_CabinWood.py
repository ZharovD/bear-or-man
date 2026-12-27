"""DG: original cabin UV direction and original aged end-grain maps; exact source geometry."""
import bpy, hashlib, json, math, random, struct, zlib
import numpy as np
from pathlib import Path
from mathutils import Vector
ROOT=Path(r"G:\Bear_or_man_UE59")
OUT=ROOT/"Saved"/"DG_CabinWood_Audit"
SRCROOT=ROOT/"Game_Assets"/"08_Rare_Landmarks"
TARGETS=[
 ("SM_Raven_AbandonedCabin",SRCROOT/"Timber_UV_Variants"/"Ravenwood_Rare_Landmarks.blend",6096),
 ("SM_Raven_AbandonedCabin_Open",SRCROOT/"OpenCabin"/"Ravenwood_OpenCabin.blend",6552)]
strips=[(.015,.052),(.070,.153),(.174,.266),(.289,.383),(.405,.495),(.518,.609),(.631,.721),(.746,.828),(.854,.940)]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def process(name,src,triangles):
    bpy.ops.wm.open_mainfile(filepath=str(src))
    o=bpy.data.objects[name];m=o.data
    assert o.type=="MESH" and m.uv_layers.active
    def geometry():
        h=hashlib.sha256()
        for v in m.vertices:h.update(struct.pack("<3d",*v.co))
        for p in m.polygons:h.update(struct.pack("<I",len(p.vertices)));h.update(struct.pack("<"+"I"*len(p.vertices),*p.vertices))
        return h.hexdigest()
    old_geom=geometry();m.calc_loop_triangles()
    assert len(m.loop_triangles)==triangles,(name,len(m.loop_triangles))
    old_dims=tuple(o.dimensions)
    uv=m.uv_layers.active.data;old_uv=[tuple(x.uv) for x in uv]
    old_slots=[p.material_index for p in m.polygons]
    names=[x.name for x in m.materials]
    assert names[:6]==["LM_Bark","LM_WeatheredWood","LM_EndGrain","LM_Roof","LM_Moss","LM_Void"],names
    parent=list(range(len(m.vertices)))
    def find(i):
        while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
        return i
    def union(a,b):
        a,b=find(a),find(b)
        if a!=b:parent[max(a,b)]=min(a,b)
    for e in m.edges:union(*e.vertices)
    by={}
    for v in m.vertices:by.setdefault(find(v.index),[]).append(v.index)
    faces={}
    for p in m.polygons:faces.setdefault(find(p.vertices[0]),[]).append(p)
    report=[];sides=0;caps=0;wood=0;logs=0;brace=0;skips={}
    for key,ids in sorted(by.items()):
        ids=sorted(ids);ps=faces[key];slots=set(p.material_index for p in ps)
        if slots in ({3},{4},{5}):
            k=str(next(iter(slots)));skips[k]=skips.get(k,0)+1;continue # roof, moss and shadow cards stay exact
        assert len(ids) in (8,20) and ids==list(range(ids[0],ids[-1]+1)),(name,key,len(ids),slots)
        n=len(ids)//2;first=set(ids[:n]);last=set(ids[n:])
        a=sum((m.vertices[i].co for i in first),Vector())/n
        b=sum((m.vertices[i].co for i in last),Vector())/n
        length=(b-a).length;islog=0 in slots
        assert islog or slots=={1} or slots=={2},(name,key,slots)
        isbrace=slots=={2} and len(ids)==8
        if islog:logs+=1
        elif isbrace:brace+=1
        else:wood+=1
        rng=random.Random(274203+key*31991+(0 if name.endswith("_Open") else 9127))
        phase=rng.random();cross=.18+rng.random()*.42
        side_faces=[];cap_faces=[]
        for p in ps:
            vp=set(p.vertices)
            if vp&first and vp&last:side_faces.append(p)
            else:cap_faces.append(p)
        assert len(side_faces)==n and len(cap_faces)==2,(name,key,len(side_faces),len(cap_faces))
        vmin=min(old_uv[i][1] for p in side_faces for i in p.loop_indices)
        for p in side_faces:
            orig=[old_uv[i] for i in p.loop_indices]
            us=[x[0] for x in orig];vs=[x[1] for x in orig]
            assert max(us)-min(us)>.015 and max(vs)-min(vs)>.015,(name,key,p.index)
            if isbrace:p.material_index=1 # diagonal board, threshold: long-grain wood sides
            if islog:
                for i,(u,v) in zip(p.loop_indices,orig):
                    uv[i].uv=((cross+(v-vmin)*.42)/.80,(phase+(u-min(us))*.74)/.93)
            else:
                lo,hi=rng.choice(strips)
                endedge=[m.vertices[i].co for i in p.vertices if i in first]
                width=(endedge[1]-endedge[0]).length
                span=min(hi-lo,max(.018,min(.085,width*.22)))
                start=lo+(hi-lo-span)*rng.random()
                v0=min(vs);vspan=max(vs)-v0;offset=(phase+rng.uniform(-.18,.18))%1.0
                for i,(u,v) in zip(p.loop_indices,orig):
                    uv[i].uv=(start+(v-v0)/vspan*span,offset+(u-min(us))*.92)
            sides+=1
        # Original log/cut end cap UV is centered at .5 with radial mapping.
        # Rotate and move the center slightly to avoid repeated identical log ends.
        for p in cap_faces:
            if p.material_index!=2:continue
            angle=rng.uniform(-math.pi,math.pi);c=math.cos(angle);s=math.sin(angle)
            scale=rng.uniform(.85,.96);dx=rng.uniform(-.035,.035);dy=rng.uniform(-.035,.035)
            for i in p.loop_indices:
                u,v=old_uv[i];x=u-.5;y=v-.5
                uv[i].uv=(.5+dx+scale*(c*x-s*y),.5+dy+scale*(s*x+c*y))
            caps+=1
        report.append(dict(component=key,kind="log" if islog else "brace" if isbrace else "plank",length_m=length,sides=n))
    assert logs>45 and wood>10 and brace>=1 and caps>=logs*2,(name,logs,wood,brace,caps)
    assert geometry()==old_geom
    for p in m.polygons:
        if old_slots[p.index] in (3,4,5):assert p.material_index==old_slots[p.index] and all(tuple(uv[i].uv)==old_uv[i] for i in p.loop_indices)
        assert p.material_index==old_slots[p.index] or (old_slots[p.index]==2 and p.material_index==1)
    assert all(math.isfinite(x) for l in uv for x in l.uv)
    for ob in list(bpy.data.objects):
        if ob!=o:bpy.data.objects.remove(ob,do_unlink=True)
    o.location=Vector((0,0,0));o.rotation_euler=(0,0,0);o.scale=(1,1,1);bpy.context.view_layer.update()
    assert all(abs(a-b)<1e-6 for a,b in zip(o.dimensions,old_dims))
    bpy.ops.object.select_all(action="DESELECT");o.select_set(True);bpy.context.view_layer.objects.active=o
    fbx=OUT/(name+".fbx")
    assert not fbx.exists()
    bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={"MESH"},apply_unit_scale=True,axis_forward="-Y",axis_up="Z",mesh_smooth_type="FACE",add_leaf_bones=False,bake_anim=False,path_mode="AUTO")
    bpy.ops.file.pack_all()
    blend=OUT/(name+"_DG.blend")
    assert not blend.exists()
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    return dict(name=name,geometry_sha256=old_geom,triangles=triangles,dimensions_m=list(o.dimensions),origin=list(o.location),side_faces_changed=sides,endcaps_changed=caps,logs=logs,planks=wood,brace_components=brace,unchanged_roof_moss_void=skips,original_materials=names,components=report,source_blend_sha256=sha(src),fbx_sha256=sha(fbx),blend_sha256=sha(blend))
def png(path,rgb):
    assert rgb.dtype==np.uint8 and rgb.ndim==3 and rgb.shape[2]==3
    h,w,_=rgb.shape
    def chunk(t,x):return struct.pack(">I",len(x))+t+x+struct.pack(">I",zlib.crc32(t+x)&0xffffffff)
    rows=b"".join(b"\0"+row.tobytes() for row in rgb)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(rows,7))+chunk(b"IEND",b""))
def maps():
    N=1024
    rng=np.random.default_rng(20261227)
    Y,X=np.mgrid[0:N,0:N].astype(np.float32);x=(X+.5)/N*2-1;y=(Y+.5)/N*2-1
    xx=(x+.08)*1.02;yy=(y-.035)*.95
    theta=np.arctan2(yy,xx);r=np.sqrt(xx*xx+yy*yy)
    # Irregular eccentric growth rings: monotonic radial growth with gentle
    # changes in latewood width and center. No perfect circular target pattern.
    warp=r*(.022*np.sin(theta*3+.4)+.011*np.sin(theta*7-1.6)+.010*np.sin(theta*11+r*8))
    phase=(r+warp)*36+1.6*np.sin(r*9.5)+.57*np.sin(r*38.0)+.19*np.sin(theta*5+r*9)
    f=np.mod(phase,1.)
    late=np.exp(-((f-.78)/(.125+.035*np.sin(r*13)))**2)
    soft=.5+.5*np.sin(phase*math.tau)
    fine=rng.normal(0,1,(N,N)).astype(np.float32)
    weather=.62*np.sin(x*11+y*7)+.40*np.sin(y*18-x*13+.8)+.22*np.sin(x*37+y*41)
    crack=np.zeros((N,N),np.float32)
    for j in range(13):
        ang=float(rng.uniform(-math.pi,math.pi));start=float(rng.uniform(.16,.76));wid=float(rng.uniform(.0015,.004))
        jitter=.012*np.sin(r*29+j)+.005*np.sin(r*97+j*2)
        d=np.abs(np.arctan2(np.sin(theta-ang-jitter),np.cos(theta-ang-jitter)))*np.maximum(r,.08)
        strength=np.exp(-(d/wid)**2)*np.clip((r-start)/.11,0,1)*np.clip((1.36-r)/.15,0,1)
        crack=np.maximum(crack,strength*float(rng.uniform(.58,1.0)))
    # Weathered, subdued gray/brown; dark latewood and old radial splits.
    lum=101+7*weather-19*late+4*soft-36*crack+1.8*fine
    albedo=np.stack((lum*1.04,lum*.95,lum*.84),axis=-1).clip(26,155).astype(np.uint8)
    height=-.012*late-.030*crack+.0011*fine+.002*weather
    dy,dx=np.gradient(height)
    nx=-dx*2.7;ny=dy*2.7;nz=np.ones_like(nx)
    norm=np.sqrt(nx*nx+ny*ny+nz*nz)
    normal=(np.stack((nx/norm,ny/norm,nz/norm),axis=-1)*127.5+127.5).clip(0,255).astype(np.uint8)
    rough=(215+13*late+15*crack-4*soft+1.3*fine).clip(190,251).astype(np.uint8)
    rough=np.repeat(rough[...,None],3,axis=-1)
    out={"T_DG_EndGrain_Color.png":albedo,"T_DG_EndGrain_NormalGL.png":normal,"T_DG_EndGrain_Roughness.png":rough}
    result={}
    for name,pixels in out.items():
        path=OUT/name;assert not path.exists();png(path,pixels);result[name]=dict(sha256=sha(path),size=path.stat().st_size,shape=list(pixels.shape))
    return result
for name,src,triangles in TARGETS:assert src.is_file(),src
records=[process(*target) for target in TARGETS]
textures=maps()
summary=dict(geometry=records,textures=textures,notes="Original procedural ring texture, OpenGL normal map, no external assets, no shared material mutation.")
(OUT/"DG_Source_Manifest.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
for record in records:print("DG_CABIN_SOURCE",json.dumps({k:v for k,v in record.items() if k!="components"}),flush=True)
print("DG_MAPS",json.dumps(textures),flush=True)
