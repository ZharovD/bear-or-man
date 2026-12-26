"""Original storm-hook broken dead-pine silhouette, executable in Blender background.

Generate a low-cost opaque standing snag alternative, not a second tree:
straight collision-conforming lower trunk, wind-broken jagged apex, twisted upper
stem, irregular snapped/lanky branches. Reuse existing deadwood bark and splitwood
materials. No external textures. Do not edit the production FBX/Blend.
Usage: G:\blender.exe -b -t 1 --python Build_Hooked_Snag.py -- --out <new folder>
"""
import argparse, hashlib, json, math, sys
from pathlib import Path
import bpy
from mathutils import Vector

p=argparse.ArgumentParser()
p.add_argument('--out',type=Path,required=True)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
a.out.mkdir(parents=True,exist_ok=True)
name='SM_Dead_Snag_Hook_01'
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
# Lower trunk EXACT AU rings/radii through 5.05 m, then a short storm-hook upper stem.
# Retain a dead standing stem, not a bent playable obstacle or hanging object.
stem=[(0,0,-.10),(0,0,.08),(0,0,.38),(0,0,1.3),(0,0,2.4),(0,0,3.8),(0,0,5.05),(.04,-.04,5.8),(.09,-.09,6.6),(.20,-.23,7.45),(.45,-.35,8.35),(.78,-.47,9.25),(1.18,-.51,10.15),(1.50,-.45,11.02),(1.68,-.32,11.78),(1.65,-.18,12.36)]
radii=[.30,.305,.296,.285,.28,.266,.248,.232,.215,.206,.198,.176,.151,.126,.112,.095]
tube(stem,radii,18,.12,True,True)
def c_at(z):
    for i in range(len(stem)-1):
        lo,hi=stem[i],stem[i+1]
        if lo[2]<=z<=hi[2]:
            t=(z-lo[2])/(hi[2]-lo[2])
            return Vector((lo[0]*(1-t)+hi[0]*t,lo[1]*(1-t)+hi[1]*t,z))
    raise ValueError(z)

def limb(z,offsets,radii,sides,phase):
    origin=c_at(z)
    return tube([origin+Vector(p) for p in offsets],radii,sides,phase,False,True)

# Three irregular genuine woody branches, not repeated symmetrical "arms".
# Lower broken limb points towards the opposite side to the higher broken leader.
limb(5.65,[(0,0,0),(.20,-.11,.03),(.61,-.34,.12),(1.04,-.55,.02),(1.36,-.67,-.23)], [.096,.089,.065,.044,.019],9,.42)
# Tall thinner opposing fork rises, bows and breaks; the asymmetric gap is readable from below.
branch=limb(7.45,[(0,0,0),(-.24,.015,.11),(-.61,.12,.43),(-.96,.28,.98),(-1.25,.42,1.71),(-1.38,.49,2.45),(-1.43,.57,2.96)], [.112,.103,.086,.068,.050,.034,.018],10,.23)
tube([branch[3],branch[3]+Vector((-.07,-.15,.22)),branch[3]+Vector((-.17,-.41,.63)),branch[3]+Vector((-.24,-.58,.91))],[.035,.030,.019,.011],7,.59)
# Upper narrow broken side bough, on same branch-led direction but shorter and lower.
limb(9.25,[(0,0,0),(.18,.14,.08),(.44,.30,.31),(.74,.50,.53),(.91,.67,.40)],[.068,.060,.047,.029,.016],8,.36)
# Two small bark-covered snapped remnant stubs; don't form another whorl.
limb(6.6,[(0,0,0),(-.18,-.03,.04),(-.43,-.12,.14)],[.078,.061,.035],8,.54)
limb(10.62,[(0,0,0),(-.14,-.12,.04),(-.27,-.23,.26)],[.053,.040,.021],7,.19)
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
assert len(mesh.loop_triangles)<=1620
assert all(p.area>1e-10 for p in mesh.polygons)
lo=[min(q[i] for q in v) for i in range(3)]
hi=[max(q[i] for q in v) for i in range(3)]
# All geometry below 4.8m fits original nominal collision radius (32 cm).
assert max(math.hypot(q.x,q.y) for q in v if q.z<4.8)<.32
assert -0.16<lo[2]<-0.02 and 12.<hi[2]<13.3
assert -1.4205<lo[0] and hi[0]<2.1686 and -2.4344<lo[1] and hi[1]<1.2057
assert max(math.hypot(q.x,q.y) for q in v)<2.45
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
    max_lower_radius_m=max(math.hypot(q.x,q.y) for q in v if q.z<4.8),collision=False,variant_of="SM_Dead_Snag_Broken_01",
    sha256=hashlib.sha256(path.read_bytes()).hexdigest())
(a.out/'manifest.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
print('RAVENWOOD_BROKEN_SNAG_SOURCE',json.dumps(record))
