"""Original broken dead-pine silhouette, executable in Blender background.

Generate a low-cost opaque standing snag alternative, not a second tree:
straight collision-conforming lower trunk, wind-broken jagged apex, twisted upper
stem, irregular snapped/lanky branches. Reuse existing deadwood bark and splitwood
materials. No external textures. Do not edit the production FBX/Blend.
Usage: G:\blender.exe -b -t 1 --python Build_Broken_Snag.py -- --out <new folder>
"""
import argparse, hashlib, json, math, sys
from pathlib import Path
import bpy
from mathutils import Vector

p=argparse.ArgumentParser()
p.add_argument('--out',type=Path,required=True)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
a.out.mkdir(parents=True,exist_ok=True)
name='SM_Dead_Snag_Broken_01'
for f in (a.out/(name+'.fbx'),a.out/(name+'.blend'),a.out/'manifest.json'):
    if f.exists():
        raise FileExistsError('Refusing to overwrite: '+str(f))
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=1.0

v=[]; faces=[]; uv=[]; mids=[]; smooth=[]
def add_face(seq, face_uv, slot=0, shaded=True):
    assert len(seq)==len(face_uv) and len(seq)>=3
    faces.append(tuple(seq)); uv.append(face_uv); mids.append(slot); smooth.append(shaded)

def tube(points, radii, sides, phase=0., bark=False, broken=True):
    """Closed taper with a jagged (not planar saw-cut) tip, UV0 and end grain cap."""
    points=list(map(Vector,points))
    assert len(points)==len(radii) and len(points)>=3
    ring=[]; lengths=[0.]
    for i in range(1,len(points)): lengths.append(lengths[-1]+(points[i]-points[i-1]).length)
    for i,(center,r) in enumerate(zip(points,radii)):
        if i==0: tangent=(points[1]-center).normalized()
        elif i==len(points)-1: tangent=(center-points[i-1]).normalized()
        else: tangent=(points[i+1]-points[i-1]).normalized()
        # Smooth trunk rings stay concentric through the entire gameplay collision height.
        ref=Vector((1,0,0)) if abs(tangent.x)<.8 else Vector((0,1,0))
        u=(ref-ref.dot(tangent)*tangent).normalized()
        w=tangent.cross(u).normalized()
        ring.append([])
        for j in range(sides):
            angle=2*math.pi*j/sides+phase
            flare=(1+.09*math.cos(3*angle+0.3)+.04*math.sin(5*angle+i*.82))
            # The entire lower 4.8 m of the trunk must fit the pre-existing 32 cm proxy.
            rad=r*flare
            if bark and center.z<4.8: rad=min(rad,0.314)
            q=center+rad*(u*math.cos(angle)+w*math.sin(angle))
            # Tip rings have irregular length, splitting along the grain.
            if i==len(points)-1 and broken:
                jitter=(.53*math.sin(3*angle+phase)+.28*math.cos(5*angle+0.42)) if bark else r*(2.2*math.sin(3*angle+phase)+1.15*math.cos(5*angle+.42))
                q=q+tangent*jitter
            ring[-1].append(len(v)); v.append(q)
    # Quads wound outward: angular direction cross tangent.
    for i in range(len(ring)-1):
        for j in range(sides):
            k=(j+1)%sides
            u0,u1=j/sides,(j+1)/sides
            v0,v1=lengths[i]/1.25,lengths[i+1]/1.25
            add_face((ring[i][j],ring[i][k],ring[i+1][k],ring[i+1][j]),((u0,v0),(u1,v0),(u1,v1),(u0,v1)))
    # Closed bottom: cap facing negative tangent. Bottom is normally buried by runtime.
    first=len(v); v.append(points[0])
    last=len(v)
    # Tip central split recess, varying broken splinter length around circumference.
    out=(points[-1]-points[-2]).normalized()
    v.append(points[-1]-out*(.23 if bark else radii[-1]*0.55))
    for j in range(sides):
        k=(j+1)%sides
        th0=2*math.pi*j/sides; th1=2*math.pi*k/sides
        q0=(.5+.45*math.cos(th0),.5+.45*math.sin(th0)); q1=(.5+.45*math.cos(th1),.5+.45*math.sin(th1))
        add_face((first,ring[0][k],ring[0][j]),((.5,.5),q1,q0),0,False)
        add_face((last,ring[-1][j],ring[-1][k]),((.5,.5),q0,q1),1 if broken else 0,False)
    return points

# The bark is physically narrower than the movement proxy in its first 4.8 m,
# and only bends above the established proxy. Upper branch starts > 5.2 m.
stem=[(0,0,-.10),(0,0,.08),(0,0,.38),(0,0,1.3),(0,0,2.4),(0,0,3.8),(0,0,5.05),(.04,-.04,5.8),(.09,-.09,6.6),(.18,-.21,7.6),(.25,-.28,8.4),(.45,-.22,9.7),(.50,-.04,10.8),(.66,.09,11.8),(.81,.17,12.85),(.90,.20,13.8),(.92,.10,14.7),(1.0,-.02,15.65),(1.19,-.17,16.3)]
radii=[.30,.305,.296,.285,.28,.266,.248,.232,.215,.206,.198,.188,.169,.158,.146,.136,.128,.120,.108]
tube(stem,radii,18,.12,True,True)
def c_at(z):
    for i in range(len(stem)-1):
        lo,hi=stem[i],stem[i+1]
        if lo[2]<=z<=hi[2]:
            t=(z-lo[2])/(hi[2]-lo[2])
            return Vector((lo[0]*(1-t)+hi[0]*t,lo[1]*(1-t)+hi[1]*t,z))
    raise ValueError(z)

def branch(z,angle,trace,radii,sides,phase):
    origin=c_at(z)
    d=Vector((math.cos(angle),math.sin(angle),0))
    s=Vector((-d.y,d.x,0))
    # Branch enters trunk before the first exposed ring, adding an organic collar.
    positions=[origin+d*x+s*y+Vector((0,0,h)) for x,y,h in trace]
    return tube(positions,radii,sides,phase,False,True)

# No regular whorl rings. A low bent broken bough plus scattered, snapped stubs.
b=branch(5.65,-0.52,[(0,0,0),(.27,.01,.03),(.83,.03,.20),(1.56,-.11,.16),(2.08,-.24,-.11),(2.54,-.22,-.35)], [.111,.113,.083,.061,.039,.020],10,.42)
# Dry fork from same bent bough, rooted inside the parent's intermediate ring.
tube([b[2],b[2]+Vector((.12,.17,.19)),b[2]+Vector((.28,.34,.64)),b[2]+Vector((.51,.59,.79))],[.043,.038,.023,.013],7,.61)
branch(6.1,2.42,[(0,0,0),(.27,0,.11),(.54,.05,.22),(.76,.11,.21)], [.119,.097,.073,.047],9,.66)
branch(7.85,3.65,[(0,0,0),(.26,0,.04),(.79,-.08,.22),(1.17,-.23,.56),(1.63,-.31,.84)], [.105,.092,.063,.039,.017],9,.31)
branch(8.42,1.13,[(0,0,0),(.24,.02,.06),(.50,-.01,-.02)], [.096,.073,.047],9,.88)
b=branch(9.63,-2.16,[(0,0,0),(.28,.03,.05),(.66,-.02,.37),(1.26,.08,.56),(1.91,.24,.62),(2.37,.35,.47)],[.104,.094,.069,.050,.033,.016],9,.32)
tube([b[3],b[3]+Vector((-.20,-.01,.22)),b[3]+Vector((-.43,.07,.63)),b[3]+Vector((-.53,.19,.81))],[.038,.033,.022,.012],7,.74)
branch(10.24,.42,[(0,0,0),(.27,0,.06),(.64,.02,.28),(.85,.08,.56)],[.084,.076,.049,.025],9,.52)
branch(11.57,2.71,[(0,0,0),(.25,.03,.08),(.81,.20,.27),(1.48,.27,.11),(1.76,.29,-.21)],[.088,.077,.055,.032,.018],8,.20)
branch(12.88,-.41,[(0,0,0),(.22,.03,.10),(.63,.09,.19),(.95,.12,.43)],[.073,.063,.038,.019],8,.75)
branch(13.49,1.97,[(0,0,0),(.19,.01,.11),(.60,-.03,.42),(.76,-.07,1.01),(1.01,-.17,1.43)],[.058,.053,.041,.026,.014],8,.36)
branch(14.55,-2.87,[(0,0,0),(.21,-.01,.08),(.42,-.01,.54)],[.054,.042,.024],7,.24)
branch(15.18,.88,[(0,0,0),(.18,.01,.17),(.37,.02,.43)],[.042,.033,.017],7,.17)

mesh=bpy.data.meshes.new(name)
mesh.from_pydata(v,[],faces); mesh.update()
assert not mesh.validate(verbose=True), 'mesh required topology correction'
uv_layer=mesh.uv_layers.new(name='UVMap')
mtls=[]
for title,diff in [('M_Bark_Deadwood',(.19,.17,.15,1)),('M_Floor_SplitWood',(.31,.22,.14,1))]:
    mat=bpy.data.materials.new(title); mat.diffuse_color=diff; mat.roughness=.92
    mesh.materials.append(mat); mtls.append(title)
for poly,u,mid,sm in zip(mesh.polygons,uv,mids,smooth):
    poly.material_index=mid; poly.use_smooth=sm
    for idx,coord in zip(poly.loop_indices,u): uv_layer.data[idx].uv=coord
# Directed edge cancellation: each tapered component is closed and correctly wound.
edges={}
for f in faces:
    for x,y in zip(f,f[1:]+f[:1]):
        k=tuple(sorted((x,y)))
        pair=edges.setdefault(k,[0,0]); pair[0]+=1; pair[1]+=1 if x<y else -1
assert all(count==2 and orient==0 for count,orient in edges.values()), 'not manifold/wound'
mesh.calc_loop_triangles()
assert len(mesh.loop_triangles)<2400
assert all(p.area>1e-10 for p in mesh.polygons)
lo=[min(q[i] for q in v) for i in range(3)]
hi=[max(q[i] for q in v) for i in range(3)]
# All geometry below 4.8m fits original nominal collision radius (32 cm).
assert max(math.hypot(q.x,q.y) for q in v if q.z<4.8)<.32
assert -0.16<lo[2]<-0.02 and 16.<hi[2]<17.5
assert max(hi[0]-lo[0],hi[1]-lo[1])<6.2
obj=bpy.data.objects.new(name,mesh); scene.collection.objects.link(obj)
bpy.context.view_layer.objects.active=obj; obj.select_set(True)
assert tuple(obj.location)==(0.,0.,0.) and tuple(obj.scale)==(1.,1.,1.)
bpy.ops.wm.save_as_mainfile(filepath=str(a.out/(name+'.blend')))
path=a.out/(name+'.fbx')
bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={'MESH'},
    apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',axis_forward='-Y',axis_up='Z',
    add_leaf_bones=False,mesh_smooth_type='FACE')
record=dict(name=name,triangles=len(mesh.loop_triangles),vertices=len(v),faces=len(faces),
    bounds_m=[lo,hi],material_slots=mtls,pivot=[0,0,0],lod_count=1,
    max_lower_radius_m=max(math.hypot(q.x,q.y) for q in v if q.z<4.8),collision=False,
    sha256=hashlib.sha256(path.read_bytes()).hexdigest())
(a.out/'manifest.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
print('RAVENWOOD_BROKEN_SNAG_SOURCE',json.dumps(record))
