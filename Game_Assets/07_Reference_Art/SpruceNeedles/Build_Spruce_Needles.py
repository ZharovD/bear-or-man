"""Original procedural spruce needle spray atlas, orthographic RGBA.
Run Blender background: blender -b -t 3 --python Build_Spruce_Needles.py
Outputs are candidates, not an Unreal asset replacement. No external textures.
"""
import bpy
import math
import random
import os
from mathutils import Vector
from pathlib import Path

OUT=Path(__file__).resolve().parent
OUT.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
rng=random.Random(74138)
verts, faces, colors=[],[],[]
def lin(x):
    x=x/255
    return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
def color(rgb, s=1.0): return tuple(lin(max(0,min(255,c*s))) for c in rgb)+(1.0,)
def basis(d):
    u=d.cross(Vector((0,0,1)))
    if u.length<1e-5: u=d.cross(Vector((1,0,0)))
    u.normalize()
    return u,d.cross(u).normalized()
def tube(points, widths, sides, rgb, shade=True):
    start=len(verts)
    for i,(p,w) in enumerate(zip(points,widths)):
        d=(points[min(i+1,len(points)-1)]-points[max(i-1,0)]).normalized()
        u,v=basis(d)
        # small root-to-tip colour variation, facet contrast avoids flat specks
        for j in range(sides):
            a=2*math.pi*j/sides
            verts.append(p+w*(math.cos(a)*u+math.sin(a)*v))
            light=0.90+0.16*(0.5+0.5*math.cos(a-0.8)) if shade else 1.0
            colors.append(color(rgb,light*(0.96+0.08*i/(len(points)-1))))
    for i in range(len(points)-1):
        for j in range(sides):
            a=start+i*sides+j; b=start+i*sides+(j+1)%sides
            faces.append((a,b,b+sides,a+sides))
    faces.append(tuple(start+j for j in range(sides-1,-1,-1)))
    faces.append(tuple(start+(len(points)-1)*sides+j for j in range(sides)))
def needle(p,d,L,R,rgb):
    d=d.normalized()
    # Spruce's short, pointed, slightly curved quadrangular needles.
    curve=Vector((0,0,0.008))*rng.uniform(-1,1)
    tube([p,p+d*(.22*L),p+d*(.66*L)+curve,p+d*L+curve*1.6],
         [R*.55,R,R*.75,max(R*.055,.00008)],4,rgb)
def branchlet(a,b,base_r,index):
    delta=b-a; L=delta.length; d=delta.normalized()
    u,v=basis(d)
    bend=Vector((0,0,rng.uniform(-.018,.018)))
    def point(t): return a+delta*t+bend*math.sin(math.pi*t)
    tube([point(t) for t in (0,.28,.61,1)],[base_r,base_r*.72,base_r*.40,.00045],6,
         (98,79,49))
    count=max(8,int(L/.010))
    for k in range(count):
        t=(k+.40)/count
        center=point(t)
        phase=k*2.399963+rng.uniform(-.17,.17)
        count_ring=5 if t<.86 else 4
        for j in range(count_ring):
            phi=phase+j*2*math.pi/count_ring
            radial=math.cos(phi)*u+math.sin(phi)*v
            forward=rng.uniform(.25,.68)
            direction=(radial*(1-forward)+d*forward).normalized()
            nlen=rng.uniform(.034,.061)*(1-.22*t)
            radius=rng.uniform(.00158,.00225)
            hues=((74,101,63),(79,109,70),(66,91,55),(93,118,74),(61,85,51))
            rgb=rng.choice(hues)
            needle(center+radial*(base_r*(1-.65*t)),direction,nlen,radius,rgb)
    # Visible fresh buds at some twig tips, very small
    if index%5==1:
        tube([point(.91),point(1),point(1)+d*.012],[.0024,.0030,.0007],5,(106,99,57))

main0=Vector((-.006,-.455,0))
main1=Vector((.008,.407,.012))
tube([main0.lerp(main1,t) for t in (0,.15,.4,.7,1)],
     [.007,.006,.0044,.003,.0007],7,(103,82,51))
# Overlapping lateral sprays, with unequal tiers and distinct tips, not a solid oval.
for k in range(19):
    t=(k+.6)/20
    a=main0.lerp(main1,t)
    width=(.174+.059*math.sin(t*math.pi))*(1-.59*t**1.6)
    for sgn in (-1,1):
        q=t+rng.uniform(-.014,.014)
        p=main0.lerp(main1,q)
        lateral=width*rng.uniform(.73,1.18)
        up=rng.uniform(.037,.135)*(1-.25*t)
        b=p+Vector((sgn*lateral,up,rng.uniform(-.036,.036)))
        branchlet(p,b,.0034*(1-.48*t),k*2+(sgn>0))
        # second order shoot leaves a fork, adds irregular depth
        if k%4!=3 and t<.83:
            f=p.lerp(b,rng.uniform(.36,.51))
            b2=f+Vector((sgn*lateral*rng.uniform(.25,.43),rng.uniform(.055,.105),rng.uniform(-.025,.025)))
            branchlet(f,b2,.0019,k*3)
    # radial needles directly on the central leader, shorter than lateral needles
    for j in range(8):
        theta=2*math.pi*j/8+k*.51
        d=Vector((math.cos(theta),rng.uniform(.25,.62),math.sin(theta))).normalized()
        needle(a,d,rng.uniform(.038,.063),rng.uniform(.00145,.0020),rng.choice(((71,96,55),(85,112,62),(68,90,52))))
# Narrow pointed apical spray, preserving the vertical UV orientation / apex.
branchlet(main0.lerp(main1,.83),Vector((.018,.431,.011)),.0025,78)
mesh=bpy.data.meshes.new("Spruce spray surface")
mesh.from_pydata(verts,[],faces);mesh.update()
obj=bpy.data.objects.new("Spruce spray - original needle geometry",mesh)
bpy.context.scene.collection.objects.link(obj)
attr=mesh.color_attributes.new(name="needle_pigment",type='FLOAT_COLOR',domain='POINT')
for i,c in enumerate(colors): attr.data[i].color=c
mat=bpy.data.materials.new('Spruce pigmentation under neutral atlas illumination')
mat.use_nodes=True
nodes=mat.node_tree.nodes; links=mat.node_tree.links; nodes.clear()
v=nodes.new('ShaderNodeVertexColor');v.layer_name=attr.name
emit=nodes.new('ShaderNodeEmission');emit.inputs['Strength'].default_value=1
out=nodes.new('ShaderNodeOutputMaterial')
links.new(v.outputs['Color'],emit.inputs['Color']);links.new(emit.outputs['Emission'],out.inputs['Surface'])
obj.data.materials.append(mat)
cam_data=bpy.data.cameras.new("Atlas orthographic camera")
cam=bpy.data.objects.new("Atlas camera",cam_data);bpy.context.scene.collection.objects.link(cam)
cam.location=(0,0,3);cam.rotation_euler=(0,0,0);cam_data.type='ORTHO';cam_data.ortho_scale=1.0
scene=bpy.context.scene;scene.camera=cam
scene.render.engine='BLENDER_EEVEE';scene.render.film_transparent=True
scene.render.resolution_x=896;scene.render.resolution_y=896;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA';scene.render.image_settings.color_depth='8'
scene.view_settings.view_transform='Standard'
scene.view_settings.look='None'
scene.view_settings.exposure=0;scene.view_settings.gamma=1
scene.render.filepath=str(OUT/'Spruce_Needles_RGBA.png')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'Spruce_Needles.blend'))
bpy.ops.render.render(write_still=True)
print('RAVENWOOD_AQ_ATLAS_RENDERED',len(verts),len(faces),scene.render.filepath,flush=True)
