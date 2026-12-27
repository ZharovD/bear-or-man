"""Original cosmetic fur study on existing DB V2; no live game asset writes."""
import bpy, math, mathutils, numpy as np, struct,zlib,hashlib,json
from mathutils import Vector
from pathlib import Path
D=Path(__file__).parent; V2=D/'CandidateV2'; O=D/'CandidateV3_Fur'; assert not O.exists(); O.mkdir()
source=V2/'Ravenwood_Bear_DB_V2.blend'; m=json.loads((V2/'DB_Manifest.json').read_text()); sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest(); assert sha(source)==m['blendSHA256']
bpy.ops.wm.open_mainfile(filepath=str(source)); o=next(x for x in bpy.context.scene.objects if x.type=='MESH'); d=o.data; d.calc_loop_triangles(); assert len(d.loop_triangles)==22470 and [x.name for x in d.materials]==m['slots']
# Independent tileable anisotropic short-fur microtextures. No source photograph.
N=1024; rng=np.random.default_rng(763419); yy,xx=np.mgrid[0:N,0:N].astype(np.float32)/N
def field(nx,ny,x=xx,y=yy):
    grid=rng.normal(0,1,(ny,nx)).astype(np.float32)
    u=x*nx; v=y*ny; ix=np.floor(u).astype(int); iy=np.floor(v).astype(int)
    a=u-ix; b=v-iy; a=a*a*(3-2*a); b=b*b*(3-2*b)
    return ((1-a)*(1-b)*grid[iy%ny,ix%nx]+a*(1-b)*grid[iy%ny,(ix+1)%nx]+(1-a)*b*grid[(iy+1)%ny,ix%nx]+a*b*grid[(iy+1)%ny,(ix+1)%nx])
warp=.013*field(12,13)+.005*field(31,35)
u=xx+warp+.008*np.sin(yy*math.tau*3)
fine=field(370,88,u,yy); mids=field(180,39,u,yy); tuft=field(56,24,xx+.4*warp,yy); under=field(20,20)
h=(.39*fine+.31*mids+.21*tuft+.09*under)
al=np.clip(.76+.085*fine+.10*mids+.075*tuft+.045*under,.40,.98)
# Fine normals, restrained rather than leather scratches. Tangent-space OpenGL.
dx=(np.roll(h,-1,axis=1)-np.roll(h,1,axis=1))*.37
dy=(np.roll(h,-1,axis=0)-np.roll(h,1,axis=0))*.37
den=np.sqrt(1+dx*dx+dy*dy); norm=np.stack([.5-.5*dx/den,.5+.5*dy/den,.5+.5/den],axis=-1)
def png(path,im):
    a=np.clip(np.round(im*255),0,255).astype(np.uint8); assert a.shape==(N,N,3)
    def chunk(t,x):return struct.pack('!I',len(x))+t+x+struct.pack('!I',zlib.crc32(t+x)&0xffffffff)
    data=b''.join(b'\x00'+row.tobytes() for row in a)
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',N,N,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(data,7))+chunk(b'IEND',b''))
png(O/'T_DB_FurTone.png',np.repeat(al[:,:,None],3,axis=-1)); png(O/'T_DB_FurNormal_GL.png',norm)
def smooth(a,b,z): t=max(0,min(1,(z-a)/(b-a)));return t*t*(3-2*t)
# A single continuous pigment field across the previous sharp fur material boundaries.
col=d.color_attributes.new(name='DBPigment',type='BYTE_COLOR',domain='CORNER')
for li,l in enumerate(d.loops):
    x,y,z=d.vertices[l.vertex_index].co
    top=smooth(.52,1.18,z); feet=1-smooth(.16,.42,z); head=1-smooth(-1.32,-.96,y)
    side=smooth(.075,.35,abs(x)); mott=.035*math.sin(13*y+5*z)*math.sin(8*x-11*z)+.045*math.sin(4*y+7*z)
    v=max(.47,min(1.,.72+.22*top-.14*feet+.04*head-.055*side+mott))
    col.data[li].color=(v, v*.99, v*.98, 1)
d.color_attributes.active_color=col
# Real UV islands, same material/geometry semantic slots. Texture repeat provides fine grain.
bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o;bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.uv.smart_project(angle_limit=math.radians(62),island_margin=.018);bpy.ops.object.mode_set(mode='OBJECT')
assert len(d.uv_layers)==1 and len(d.color_attributes)==1
tone=bpy.data.images.load(str(O/'T_DB_FurTone.png')); tone.colorspace_settings.name='Non-Color';tone.pack()
normal=bpy.data.images.load(str(O/'T_DB_FurNormal_GL.png')); normal.colorspace_settings.name='Non-Color';normal.pack()
palette=[(.118,.074,.044),(.118,.074,.044),(.118,.074,.044),(.009,.006,.004),(.095,.051,.022),(.145,.097,.063),(.025,.018,.016),(.078,.060,.045)]
for i,mat in enumerate(d.materials):
    mat.use_nodes=True;mat.diffuse_color=(*palette[i],1);nodes=mat.node_tree.nodes;links=mat.node_tree.links;nodes.clear()
    out=nodes.new('ShaderNodeOutputMaterial');bs=nodes.new('ShaderNodeBsdfPrincipled');links.new(bs.outputs['BSDF'],out.inputs['Surface'])
    bs.inputs['Base Color'].default_value=(*palette[i],1);bs.inputs['Roughness'].default_value=(.85 if i in (0,1,2,5) else .43 if i in (3,4,6) else .63)
    if i in (0,1,2,5):
        uv=nodes.new('ShaderNodeTexCoord');scale=nodes.new('ShaderNodeVectorMath');scale.operation='SCALE';scale.inputs['Scale'].default_value=6 if i!=5 else 3.5;links.new(uv.outputs['UV'],scale.inputs[0])
        t=nodes.new('ShaderNodeTexImage');t.image=tone;links.new(scale.outputs[0],t.inputs['Vector']);n=nodes.new('ShaderNodeTexImage');n.image=normal;links.new(scale.outputs[0],n.inputs['Vector'])
        attr=nodes.new('ShaderNodeVertexColor');attr.layer_name='DBPigment';mul=nodes.new('ShaderNodeMixRGB');mul.blend_type='MULTIPLY';mul.inputs[0].default_value=1;links.new(t.outputs['Color'],mul.inputs[1]);links.new(attr.outputs['Color'],mul.inputs[2])
        pig=nodes.new('ShaderNodeMixRGB');pig.blend_type='MULTIPLY';pig.inputs[0].default_value=1;pig.inputs[1].default_value=(*palette[i],1);links.new(mul.outputs[0],pig.inputs[2]);links.new(pig.outputs[0],bs.inputs['Base Color'])
        nrm=nodes.new('ShaderNodeNormalMap');nrm.inputs['Strength'].default_value=.65;links.new(n.outputs['Color'],nrm.inputs['Color']);links.new(nrm.outputs['Normal'],bs.inputs['Normal'])
# Render real textured appearance rather than workbench flat palette.
sc=bpy.context.scene;sc.render.engine='CYCLES';sc.cycles.samples=16;sc.cycles.use_denoising=True;sc.render.resolution_x=1100;sc.render.resolution_y=760;sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG';sc.render.film_transparent=False
sc.view_settings.view_transform='AgX';world=bpy.data.worlds.new('DB_Fur_Studio');sc.world=world;world.use_nodes=True;world.node_tree.nodes['Background'].inputs[0].default_value=(.16,.19,.23,1);world.node_tree.nodes['Background'].inputs[1].default_value=.28
def area(name,loc,energy,size,color):
    l=bpy.data.lights.new(name,'AREA');l.energy=energy;l.shape='DISK';l.size=size;l.color=color;ob=bpy.data.objects.new(name,l);sc.collection.objects.link(ob);ob.location=loc;ob.rotation_euler=(Vector((0,-.2,.65))-ob.location).to_track_quat('-Z','Y').to_euler()
area('DB_Key',(3,-4,4),330,3,(1,.91,.80));area('DB_Fill',(-3,-2,2),150,3,(.78,.85,1));area('DB_Rim',(1,3,3),260,2,(.87,.93,1))
b=m['candidateBoundsRealM'];lo,hi=map(Vector,b);target=(lo+hi)*.5;size=(hi-lo).length;camdata=bpy.data.cameras.new('DB_FurCam');cam=bpy.data.objects.new('DB_FurCam',camdata);sc.collection.objects.link(cam);sc.camera=cam;camdata.type='ORTHO';camdata.ortho_scale=size*1.14
for view,offset in [('QuarterNeg',Vector((.85,-1,.20))),('Side',Vector((1,0,.14)))]:
    cam.location=target+offset*size*2;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();sc.render.filepath=str(O/f'DB_V3_{view}.png');bpy.ops.render.render(write_still=True)
bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o;blend=O/'Ravenwood_Bear_DB_V3.blend';bpy.ops.wm.save_as_mainfile(filepath=str(blend))
ex=o.copy();ex.data=o.data.copy();sc.collection.objects.link(ex);o.name='DB_Bear_Source';ex.name='SM_BrownBear_DB';[setattr(v,'co',v.co*.01) for v in ex.data.vertices];bpy.ops.object.select_all(action='DESELECT');ex.select_set(True);bpy.context.view_layer.objects.active=ex;fbx=O/'SM_BrownBear_DB.fbx';bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={'MESH'},apply_unit_scale=True,axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False,path_mode='AUTO',bake_anim=False)
# Fresh import verifies exported geometry, one UV, semantic slots and vertex colors.
bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.fbx(filepath=str(fbx));q=next(x for x in bpy.data.objects if x.type=='MESH');q.data.calc_loop_triangles();pts=[q.matrix_world@v.co for v in q.data.vertices];bounds=[[min(v[i]for v in pts)for i in range(3)],[max(v[i]for v in pts)for i in range(3)]]
assert len(q.data.loop_triangles)==22470 and [x.name for x in q.data.materials]==m['slots'] and len(q.data.uv_layers)==1 and len(q.data.color_attributes)==1
assert all(abs(bounds[k][j]-.01*b[k][j])<.00003 for k in range(2)for j in range(3));deg=sum(t.area<1e-14 for t in q.data.loop_triangles);assert deg==0,deg
json.dump(dict(sourceSHA256=sha(source),originalAssetSHA256=m['originalAssetSHA256'],blendSHA256=sha(blend),fbxSHA256=sha(fbx),toneSHA256=sha(O/'T_DB_FurTone.png'),normalSHA256=sha(O/'T_DB_FurNormal_GL.png'),triangles=22470,slots=m['slots'],uvs=1,vertexColors=1,bounds=bounds,degenerate=deg,colors=palette),open(O/'DB_V3_Manifest.json','w'),indent=2);print('DB_V3_FUR_ROUNDTRIP_PASS',len(q.data.loop_triangles),bounds,deg,flush=True)
