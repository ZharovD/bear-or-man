"""Original asymmetric senescent woodland fern; existing approved scan atlas.
Run Blender background --threads 2 --python this.py after route finishes. No render.
Only outputs here; no production files changed.
"""
import bpy,math,random,json,hashlib
from mathutils import Vector
from pathlib import Path
P=Path(__file__).resolve().parent
ROOT=Path(r'G:\Bear_or_man_UE59')
TEX=ROOT/'Game_Assets/05_ScanModels/fern_02/textures'
maskfile=TEX/'fern_mask.png'
assert hashlib.sha256(maskfile.read_bytes()).hexdigest()=='ea3c64284c7ebdeedf484d2d816eae92825ec526140c3bb83859ddc7a64001f9'
bpy.ops.wm.read_factory_settings(use_empty=True)
mask=bpy.data.images.load(str(maskfile));mask.colorspace_settings.name='Non-Color'
width,height=mask.size[:];assert width==height==1024
pixels=list(mask.pixels)
def px(x,y):return pixels[4*((height-1-y)*width+x)]
# Actual photo mask has five disparate cutout fronds. Crop rectangles locked
# to the existing atlas, all in top-left pixel coordinates. They include stems.
CROPS=[(84,108,243,976),(320,20,478,795),(510,20,682,516),(486,516,656,997),(714,106,867,930)]
# Lengths and arc angles deliberately different; one badly broken/drooped frond.
# yaw, horizontal reach m, peak m, final z m, twist rad, crop
FRONDS=[(-15,.70,.40,.09,.38,0),(50,.51,.36,.15,-.52,2),(135,.64,.27,.055,.67,1),(218,.49,.32,.115,-.64,4),(288,.77,.30,.045,.58,3)]
randomizer=random.Random(384169)
verts=[];faces=[];uvs=[];frond_meta=[]
for idx,(yaw,reach,peak,end_z,twist,crop_id) in enumerate(FRONDS):
    x0,y0,x1,y1=CROPS[crop_id]
    angle=math.radians(yaw); along=Vector((math.cos(angle),math.sin(angle),0)); side=Vector((-along.y,along.x,0))
    rows=14; cols=3; first=len(verts)
    # Atlas bottom to top = root to tip. Tighten this strip to footprint of
    # all mask pixels in surrounding y bands, never clipping actual leaflets.
    yrows=[y1-(y1-y0)*t/(rows-1) for t in range(rows)]
    full_center=(x0+x1)/2
    for k,Y in enumerate(yrows):
        t=k/(rows-1)
        near=[yrows[j] for j in (max(0,k-1),k,min(rows-1,k+1))]
        ymin=max(y0,int(min(near))-2); ymax=min(y1,int(max(near))+2)
        xs=[x for y in range(ymin,ymax+1) for x in range(x0,x1+1) if px(x,y)>.45]
        lo=max(x0,(min(xs)-4) if xs else int(full_center-7));hi=min(x1,(max(xs)+4) if xs else int(full_center+7))
        # Preserve consistent atlas width/length ratio. Row edges are translated
        # around centerline, not rescaled independently, so leaflets remain natural.
        longitudinal=0.035+reach*t*(0.78+0.22*t)
        z=.018+peak*math.sin(math.pi*t)**1.15+end_z*t
        curvature=math.sin(t*math.pi)*(.05+.03*math.sin(idx*2.7))
        center=along*longitudinal + side*curvature+Vector((0,0,z))
        spread=(reach*.88+.20)/(y1-y0)*.91
        roll=twist*math.sin(math.pi*t*.82)+.18*math.sin(t*3*math.pi+idx)
        local_side=side*math.cos(roll)+Vector((0,0,1))*math.sin(roll)
        for j in range(cols):
            u=j/(cols-1);X=lo+(hi-lo)*u
            lateral=(X-full_center)*spread
            cup=(1-(2*u-1)**2)*.017*math.sin(math.pi*t)
            pos=center+local_side*lateral+Vector((0,0,cup))
            verts.append(tuple(pos));uvs.append((X/width,1-Y/height))
        if k:
            for j in range(cols-1):
                a=first+(k-1)*cols+j;b=a+cols
                faces += [(a,b,a+1),(a+1,b,b+1)]
    frond_meta.append(dict(atlas_crop=[x0,y0,x1,y1],yaw=yaw,reach=reach,peak=peak,tip=end_z))
me=bpy.data.meshes.new('Raven_SenescentFern_Geometry');me.from_pydata(verts,[],faces);me.update()
obj=bpy.data.objects.new('SM_Raven_SenescentFern_01',me);bpy.context.scene.collection.objects.link(obj)
uv=me.uv_layers.new(name='SurfaceUV')
for poly in me.polygons:
    poly.use_smooth=True
    for li in poly.loop_indices:uv.data[li].uv=uvs[me.loops[li].vertex_index]
mat=bpy.data.materials.new('LM_SenescentFern');mat.use_nodes=True;mat.surface_render_method='DITHERED';me.materials.append(mat)
ns=mat.node_tree.nodes;links=mat.node_tree.links;bs=ns.get('Principled BSDF')
color=ns.new('ShaderNodeTexImage');color.image=bpy.data.images.load(str(TEX/'fern_02_diff_1k.jpg'))
bw=ns.new('ShaderNodeRGBToBW');links.new(color.outputs['Color'],bw.inputs['Color'])
tint=ns.new('ShaderNodeMixRGB');tint.blend_type='MULTIPLY';tint.inputs[0].default_value=1;tint.inputs[2].default_value=(.43,.30,.17,1)
links.new(bw.outputs[0],tint.inputs[1]);links.new(tint.outputs[0],bs.inputs['Base Color'])
alpha=ns.new('ShaderNodeTexImage');alpha.image=mask;links.new(alpha.outputs['Color'],bs.inputs['Alpha'])
bs.inputs['Roughness'].default_value=.92
# Morphology and topology checks: zero origin, one material, UV0, no collision.
assert not me.validate(verbose=False), 'Invalid geometry repaired unexpectedly'
me.calc_loop_triangles();bpy.context.view_layer.update()
assert len(me.loop_triangles)==260 and all(p.area>1e-8 for p in me.polygons)
assert len(me.uv_layers)==1 and len(me.materials)==1 and obj.location.length==0 and obj.rotation_euler.to_quaternion().angle<1e-6
bounds=[[min(v[i] for v in verts),max(v[i] for v in verts)] for i in range(3)]
assert bounds[2][0]>=0 and bounds[2][1]<.53 and max(bounds[0][1]-bounds[0][0],bounds[1][1]-bounds[1][0])<1.6,bounds
bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
name=obj.name;out=P/(name+'.fbx')
bpy.ops.export_scene.fbx(filepath=str(out),use_selection=True,object_types={'MESH'},apply_unit_scale=True,axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=False,path_mode='AUTO')
bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(P/'Ravenwood_SenescentFern.blend'),compress=True)
meta=dict(name=name,triangles=len(me.loop_triangles),vertices=len(verts),bounds_m=bounds,fronds=frond_meta,material='LM_SenescentFern',uv='SurfaceUV',collision='none',fbx_sha256=hashlib.sha256(out.read_bytes()).hexdigest(),source_atlas=str(maskfile.relative_to(ROOT)),atlas_sha256=hashlib.sha256(maskfile.read_bytes()).hexdigest())
(P/'SenescentFern_Manifest.json').write_text(json.dumps(meta,indent=2));print('RAVENWOOD_SENESCENT_FERN_READY',json.dumps(meta))
