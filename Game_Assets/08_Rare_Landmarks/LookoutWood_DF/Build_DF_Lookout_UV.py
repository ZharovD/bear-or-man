"""DF: original tower's grain direction only. Geometry, pivot, pose, roof and all collision unchanged."""
import bpy, hashlib, json, math, random, struct
from pathlib import Path
from mathutils import Vector
ROOT=Path(r"G:\Bear_or_man_UE59")
OUT=ROOT/"Saved"/"DF_Lookout_Audit"
SRC=ROOT/"Game_Assets"/"08_Rare_Landmarks"/"Timber_UV_Variants"/"Ravenwood_Rare_Landmarks.blend"
NAME="SM_Raven_HunterWatchtower"
bpy.ops.wm.open_mainfile(filepath=str(SRC))
o=bpy.data.objects[NAME]
assert o.type=="MESH" and o.data.uv_layers.active
m=o.data
def geometry():
    h=hashlib.sha256()
    for v in m.vertices:h.update(struct.pack("<3d",*v.co))
    for p in m.polygons:h.update(struct.pack("<I",len(p.vertices)));h.update(struct.pack("<"+"I"*len(p.vertices),*p.vertices))
    return h.hexdigest()
old_geom=geometry();m.calc_loop_triangles()
assert len(m.loop_triangles)==1104, len(m.loop_triangles)
old_dims=tuple(o.dimensions)
uv=m.uv_layers.active.data
old_uv=[tuple(x.uv) for x in uv]
old_slots=[p.material_index for p in m.polygons]
names=[x.name for x in m.materials]
assert names[:4]==["LM_Bark","LM_WeatheredWood","LM_EndGrain","LM_Roof"], names
# Original member generator builds each discrete piece using two ordered endpoint rings.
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
report=[];count=0;rungs=0;roof=0;logs=0;planks=0
# Source scan boards run in the V/image-height direction, not U. Use only the
# central face area of one real scanned plank, never a repeated transverse seam.
# Bounds correspond to visible board edges in the checked 2K Poly Haven scan.
strips=[(.015,.052),(.070,.153),(.174,.266),(.289,.383),(.405,.495),(.518,.609),(.631,.721),(.746,.828),(.854,.940)]
for key,ids in sorted(by.items()):
    ids=sorted(ids);ps=faces[key];slots=set(p.material_index for p in ps)
    if slots=={3}:
        roof+=1;continue # roof is not in this scope
    assert len(ids) in (8,20) and ids==list(range(ids[0],ids[-1]+1)), (key,len(ids))
    n=len(ids)//2;first=set(ids[:n]);last=set(ids[n:])
    a=sum((m.vertices[i].co for i in first),Vector())/n
    b=sum((m.vertices[i].co for i in last),Vector())/n
    axis=(b-a).normalized();length=(b-a).length
    log=0 in slots
    rung=slots=={2} and len(ids)==8 and abs(axis.x)>.98 and .70<length<.90 and max(a.z,b.z)<5.5 and min(a.y,b.y)<-1.10
    assert log or rung or slots=={1}, (key,slots,tuple(a),tuple(b))
    if log:logs+=1
    elif rung:rungs+=1
    else:planks+=1
    rng=random.Random(274203+key*31991)
    phase=rng.random()
    log_cross=.18+rng.random()*.42
    side_count=0;uv_spans=[]
    for p in ps:
        ids_p=set(p.vertices)
        side=bool(ids_p & first) and bool(ids_p & last)
        if not side:continue
        side_count+=1
        # The old source assigns U along the member and V around the cross-section.
        orig=[old_uv[i] for i in p.loop_indices]
        us=[x[0] for x in orig];vs=[x[1] for x in orig]
        assert max(us)-min(us)>.015 and max(vs)-min(vs)>.015, (key,p.index)
        if rung:p.material_index=1 # muted sawn wood sides, retain original end caps
        if log:
            # Existing UE log material multiplies UV by (.8,.93). Compensate so its
            # actual sample has a direction and physical scale consistent with source wood.
            vmin=min(old_uv[i][1] for face in ps if (set(face.vertices)&first and set(face.vertices)&last) for i in face.loop_indices)
            for i,(u,v) in zip(p.loop_indices,orig):
                uv[i].uv=((log_cross+(v-vmin)*.42)/.80,(phase+(u-min(us))*.74)/.93)
        else:
            lo,hi=rng.choice(strips)
            # Narrow side faces use a narrower span within a single scanned board.
            endedge=[m.vertices[i].co for i in p.vertices if i in first]
            width=(endedge[1]-endedge[0]).length
            span=min(hi-lo,max(.018,min(.085,width*.22)))
            start=lo+(hi-lo-span)*rng.random()
            v0=min(vs);vspan=max(vs)-v0
            offset=(phase+rng.uniform(-.18,.18))%1.0
            for i,(u,v) in zip(p.loop_indices,orig):
                uv[i].uv=(start+(v-v0)/vspan*span,offset+(u-min(us))*.92)
            uv_spans.append([float(start),float(start+span)])
        count+=1
    assert side_count==n,(key,side_count,n)
    report.append(dict(component=key,kind="log" if log else "rung" if rung else "plank",length_m=length,sides=side_count,board_uv_spans=uv_spans))
assert rungs==15 and logs==8 and roof==13, (rungs,logs,roof,planks)
assert geometry()==old_geom
m.calc_loop_triangles();assert len(m.loop_triangles)==1104
# Candidate is exported from the immutable source mesh, with the original origin.
# Existing source .blend is never overwritten; only a new tower-only Blender source is saved.
for ob in list(bpy.data.objects):
    if ob!=o:bpy.data.objects.remove(ob,do_unlink=True)
o.location=Vector((0,0,0));o.rotation_euler=(0,0,0);o.scale=(1,1,1)
bpy.context.view_layer.update()
assert all(abs(a-b)<1e-6 for a,b in zip(o.dimensions,old_dims))
assert all(math.isfinite(x) for l in uv for x in l.uv)
assert all(old_slots[p.index]==p.material_index for p in m.polygons if old_slots[p.index]!=2 or p.material_index!=1)
for p in m.polygons:
    if p.material_index==3:assert all(tuple(uv[i].uv)==old_uv[i] for i in p.loop_indices)
bpy.ops.object.select_all(action="DESELECT");o.select_set(True);bpy.context.view_layer.objects.active=o
fbx=OUT/(NAME+".fbx")
assert not fbx.exists()
bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={"MESH"},apply_unit_scale=True,axis_forward="-Y",axis_up="Z",mesh_smooth_type="FACE",add_leaf_bones=False,bake_anim=False,path_mode="AUTO")
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"Ravenwood_DF_Lookout.blend"))
summary=dict(geometry_sha256=old_geom,triangles=1104,dimensions_m=list(o.dimensions),origin=list(o.location),side_faces_changed=count,rungs=rungs,logs=logs,planks=planks,roof_components_unchanged=roof,original_materials=names,components=report,source_blend_sha256=hashlib.sha256(SRC.read_bytes()).hexdigest(),fbx_sha256=hashlib.sha256(fbx.read_bytes()).hexdigest())
(OUT/"DF_UV_Manifest.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
print("DF_UV_CANDIDATE",json.dumps({k:v for k,v in summary.items() if k!="components"}),flush=True)
