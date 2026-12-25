"""Build a botanical hazel study from the existing Blender source, without modifying it.
Run with blender -b Ravenwood_Forest_Floor.blend -P Build_Hazel_Refinement.py.
Writes a separate FBX/Blend and an isolated same-scale old/new proof.
"""
import bpy, math, random, json, os
from pathlib import Path
from mathutils import Vector
from math import sin, cos, pi
ROOT=Path(os.environ.get("RAVENWOOD_PROJECT",r"G:\Bear_or_man_UE59"))
BASE=ROOT/"Game_Assets"/"03_Forest_Floor"
OUT=BASE/"Hazel_Refinement"
OUT.mkdir(exist_ok=True)
assert Path(bpy.data.filepath).resolve()==(BASE/"Ravenwood_Forest_Floor.blend").resolve()
old=bpy.data.objects["SM_Understory_Hazel"]
oldmesh=old.data
materials=list(oldmesh.materials)
assert len(materials)==6
bark=next(i for i,m in enumerate(materials) if m.name.startswith("M_Bark"))
vein=next(i for i,m in enumerate(materials) if "Soft veins" in m.name)
leafslots=[next(i for i,m in enumerate(materials) if label in m.name) for label in ("Lime tips","Forest green","Shade green","Autumn bronze")]
lo=Vector([min(v.co[k] for v in oldmesh.vertices) for k in range(3)])
hi=Vector([max(v.co[k] for v in oldmesh.vertices) for k in range(3)])
oldmesh.calc_loop_triangles()
assert len(oldmesh.loop_triangles)==24555
rng=random.Random(510129)
verts=[]; faces=[]; mids=[]; uvs=[]; leaf_count=0
def add(p):
    verts.append(Vector(p)); return len(verts)-1
def face(ids, mat, uv):
    faces.append(tuple(ids)); mids.append(mat); uvs.append(tuple(uv))
def tube(path, radii, sides, mat):
    rows=[]; previous=None; dist=0
    for i,p in enumerate(path):
        d=(path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
        if previous is None:
            a=d.cross(Vector((0,0,1)) if abs(d.z)<.88 else Vector((1,0,0))).normalized()
        else:
            a=(previous-d*previous.dot(d)).normalized()
        b=d.cross(a); previous=a; row=[]
        if i: dist+=(p-path[i-1]).length
        for j in range(sides):
            ang=j*2*pi/sides
            row.append(add(p+(a*cos(ang)+b*sin(ang))*radii[i]*(1+.07*sin(ang*3+i))))
        rows.append((row,dist))
    for (a,v0),(b,v1) in zip(rows,rows[1:]):
        for j in range(sides):
            k=(j+1)%sides
            face((a[j],a[k],b[k],b[j]),mat,((j/sides,v0/1.8),((j+1)/sides,v0/1.8),((j+1)/sides,v1/1.8),(j/sides,v1/1.8)))
def leaf(start, direction, length, halfwidth, mat):
    global leaf_count
    d=Vector(direction).normalized()
    right=d.cross(Vector((0,0,1))).normalized()
    if right.length<.05: right=Vector((1,0,0))
    n=right.cross(d).normalized()
    if n.z<0: n=-n
    roll=rng.uniform(-.48,.48)
    right=(right*cos(roll)+n*sin(roll)).normalized()
    n=right.cross(d).normalized()
    if n.z<0:n=-n
    bend=rng.uniform(-.28,.19)
    asym=rng.uniform(-.12,.12)
    twist=rng.uniform(-.18,.18)
    off=(leaf_count*7+3)%13
    leaf_count+=1
    base=add(start); tip=add(start+d*length+n*length*bend)
    rows=[]; local={base:(.5,off+.012),tip:(.5,off+.988)}
    # Broad, almost heart-shaped, toothed silhouette, pointed apex.
    for index,(t,w) in enumerate(((.13,.63),(.25,.96),(.40,1.0),(.55,.95),(.71,.74),(.86,.43))):
        spine=start+d*(length*t)+n*(length*bend*t*t)
        tooth=(1.03 if index%2 else .94)
        h=halfwidth*w*tooth
        l=add(spine+right*h*(1+asym)-n*h*(.13+twist*t))
        c=add(spine)
        r=add(spine-right*h*(1-asym)-n*h*(.18-twist*t))
        rows.append((l,c,r))
        for idx,u in zip((l,c,r),(0,.5,1)): local[idx]=(u,off+.012+.976*t)
    def membrane(ids):face(ids,mat,[local[i] for i in ids])
    l,c,r=rows[0]; membrane((base,c,l));membrane((base,r,c))
    for a,b in zip(rows,rows[1:]):
        membrane((a[0],a[1],b[1],b[0]));membrane((a[1],a[2],b[2],b[1]))
    l,c,r=rows[-1];membrane((l,c,tip));membrane((c,r,tip))
    # Occasional inconspicuous physical primary rib, not a second leaf surface.
    if leaf_count%9==0:
        q=add(start+n*.0006);m=add(start+d*length*.46+n*(length*bend*.46**2+.0008))
        t=add(start+d*length*.82+n*(length*bend*.82**2+.0007)+right*.0006)
        face((q,m,t),vein,((0,0),(.5,.46),(1,.82)))
def choose_leaf(): return rng.choices(leafslots,weights=(18,52,28,2))[0]
def sample(path,t):
    t=min(1.,max(0.,t));f=t*(len(path)-1);i=min(int(f),len(path)-2)
    return path[i].lerp(path[i+1],f-i)
# Multi-stem hazel with irregular outward arching shoots and distinct lobes,
# not a uniform radial ball. Several low stems fill gaps below the canopy.
for j in range(15):
    theta=j*2*pi/15+rng.uniform(-.34,.34)
    direction=Vector((cos(theta),sin(theta),0))
    perp=Vector((-sin(theta),cos(theta),0))
    height=rng.uniform(.66,1.24)*(1+.09*sin(theta*2+.4))
    lean=rng.uniform(.25,.54)*(1+.17*sin(theta+1.4))
    start=Vector((rng.uniform(-.09,.09),rng.uniform(-.09,.09),.018))
    path=[]
    for i in range(5):
        t=i/4
        path.append(start+direction*(lean*t**1.65)+perp*(.055*sin(pi*t))*rng.uniform(.65,1.2)+Vector((0,0,height*sin(t*pi/2)*.94)))
    tube(path,[.015,.010,.006,.0035,.0013],6,bark)
    count=rng.choice((5,6,6,7))
    for k in range(count):
        t=.24+(k/(count-1))*.72+rng.uniform(-.035,.035)
        p0=sample(path,t)
        side=-1 if k%2 else 1
        a=theta+side*rng.uniform(.52,1.75)
        horizontal=Vector((cos(a),sin(a),0))
        length=rng.uniform(.18,.36)*(1-.36*t)
        rise=rng.uniform(.07,.18)*(1-.35*t)
        p1=p0+horizontal*(length*.42)+Vector((0,0,rise*.52))
        p2=p0+horizontal*(length*.81)+Vector((0,0,rise))
        p3=p0+horizontal*length+Vector((0,0,rise+rng.uniform(-.035,.027)))
        twig=[p0,p1,p2,p3]
        tube(twig,[.0050,.0036,.0021,.0008],5,bark)
        # Hazel leaves alternate along each twig and fan in a mildly leaning group.
        for b in range(rng.choice((5,6,7))):
            y=(b+.85)/7.1
            base=sample(twig,y)
            side=-1 if b%2 else 1
            az=a+side*rng.uniform(.70,1.50)+rng.uniform(-.20,.20)
            d=Vector((cos(az),sin(az),rng.uniform(-.30,.42))).normalized()
            le=rng.uniform(.078,.142)*(1-.29*y)
            pet=base+d*rng.uniform(.012,.024)
            # Tiny stalk, merged in same mesh. Root meets branch, no floating blades.
            tube([base,pet],[.0016,.00085],3,bark)
            leaf(pet,d,le,le*rng.uniform(.40,.50),choose_leaf())
        d=(p3-p2).normalized()+Vector((0,0,.24))
        le=rng.uniform(.075,.105)
        leaf(p3,d,le,le*rng.uniform(.40,.48),choose_leaf())
    leaf(path[-1],direction+Vector((0,0,.45)),.09,.041,choose_leaf())
# Match original extrema exactly so the existing UE instance transform, pivot,
# placement and radius keep the same envelope. Report the scaling, not hide it.
newlo=Vector([min(v[k] for v in verts) for k in range(3)])
newhi=Vector([max(v[k] for v in verts) for k in range(3)])
scale=Vector([(hi[k]-lo[k])/(newhi[k]-newlo[k]) for k in range(3)])
assert all(.68<x<1.50 for x in scale),scale
verts=[tuple(lo[k]+(v[k]-newlo[k])*scale[k] for k in range(3)) for v in verts]
mesh=bpy.data.meshes.new("SM_Understory_Hazel_Refined")
mesh.from_pydata(verts,[],faces);mesh.update()
assert not mesh.validate(verbose=False)
for material in materials:mesh.materials.append(material)
uv=mesh.uv_layers.new(name="UVMap")
for p,m,coords in zip(mesh.polygons,mids,uvs):
    p.material_index=m;p.use_smooth=True
    for ix,c in zip(p.loop_indices,coords):uv.data[ix].uv=c
mesh.calc_loop_triangles()
ntri=len(mesh.loop_triangles)
print("RAVEN_HAZEL",json.dumps(dict(old=24555,new=ntri,leaves=leaf_count,scale=list(scale),old_lo=list(lo),old_hi=list(hi),slots=[m.name for m in materials])),flush=True)
assert 500<=leaf_count<=900 and ntri<=24555,(leaf_count,ntri)
assert all(any(p.material_index==i for p in mesh.polygons) for i in range(6))
obj=bpy.data.objects.new("SM_Understory_Hazel_Refined",mesh)
bpy.context.scene.collection.objects.link(obj)
bpy.ops.object.select_all(action="DESELECT");obj.select_set(True);bpy.context.view_layer.objects.active=obj
bpy.ops.export_scene.fbx(filepath=str(OUT/"SM_Understory_Hazel_Refined.fbx"),use_selection=True,object_types={"MESH"},apply_unit_scale=True,axis_forward="-Y",axis_up="Z",mesh_smooth_type="FACE",add_leaf_bones=False,bake_anim=False,path_mode="AUTO")
# New independent scene with new geometry, original reference comparison only in render.
s=bpy.data.scenes.new("Hazel refinement")
bpy.context.window.scene=s
s.collection.objects.link(obj)
for scene in list(bpy.data.scenes):
    if scene!=s:bpy.data.scenes.remove(scene)
# Remove other objects so the delivered blend is only candidate and its materials.
for o in list(bpy.data.objects):
    if o not in (obj,old):bpy.data.objects.remove(o,do_unlink=True)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"Hazel_Refined.blend"),compress=True)
# old was not linked to this scene; create a comparison object from source data.
prior=bpy.data.objects.new("Original",oldmesh);s.collection.objects.link(prior)
prior.location.x=-.94;obj.location.x=.94
s.render.engine="CYCLES";s.cycles.samples=24;s.cycles.use_denoising=True
s.render.resolution_x=1000;s.render.resolution_y=650;s.render.resolution_percentage=100
s.world=bpy.data.worlds.new("Neutral");s.world.color=(.20,.20,.20)
def area(name,loc,energy,size,target):
    d=bpy.data.lights.new(name,"AREA");d.energy=energy;d.shape="DISK";d.size=size
    o=bpy.data.objects.new(name,d);s.collection.objects.link(o);o.location=loc
    o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()
area("Key",(-2,-3,4),500,3,(0,0,.65));area("Fill",(3,-1,2.3),220,2.5,(0,0,.65));area("Rim",(0,2,3),370,3,(0,0,.7))
data=bpy.data.cameras.new("Camera");cam=bpy.data.objects.new("Camera",data);s.collection.objects.link(cam);s.camera=cam
cam.location=(0,-6,2.5);cam.rotation_euler=(Vector((0,0,.64))-cam.location).to_track_quat("-Z","Y").to_euler()
data.type="ORTHO";data.ortho_scale=3.55
s.render.image_settings.file_format="PNG"
s.render.filepath=str(ROOT/"Saved"/"Hazel_W_Compare.png")
bpy.ops.render.render(write_still=True)
print("RAVEN_HAZEL_READY",flush=True)
