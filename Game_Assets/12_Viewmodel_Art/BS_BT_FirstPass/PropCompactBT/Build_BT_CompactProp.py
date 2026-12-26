"""Original cosmetic compact game prop shell. Source only; no functional device.
All geometry is solid ornamental polygons in existing game-local viewmodel art
coordinates. No internals, moving mechanism, openings, real-product dimensions,
engineering tolerances or functional components. No gameplay code or collision.
Audit: python Build_BT_CompactProp.py --audit-only --out <Saved-only dir>
Author: blender -b -t 2 --python-exit-code 1 --python this.py -- --out <Saved-only dir>
"""
from dataclasses import dataclass
from pathlib import Path
import argparse, hashlib, json, math, random, struct, zlib, sys

@dataclass(frozen=True)
class Part:
    name:str; center:tuple; span:tuple; bevel:float; mat:int; pitch:float=0.

# Cosmetic reference envelope is copied from the old virtual art placeholder,
# in artist scene units only. Grip pose envelope intentionally unchanged.
# Generic sealed shell with subdued broad panels, edge highlights and badges.
PARTS=[
 Part('Main_shell',(-.3,0,.0),(15.4,4.90,5.75),.43,0),
 Part('Upper_shell_facet',(-.15,0,2.44),(15.0,4.35,.96),.28,0),
 Part('Lower_shell_facet',(-.15,0,-2.36),(14.6,4.55,.70),.18,1),
 Part('Solid_forward_shell',(11.9,0,.0),(9.7,2.86,2.88),.48,0),
 Part('Solid_front_cap',(16.58,0,.0),(.72,2.80,2.75),.23,1),
 Part('Decorative_separator',(7.70,0,.0),(.60,4.6,4.4),.15,1),
 Part('Pose_grip_outer',(-6.,0,-8.),(4.5,4.,10.),.38,1,15.),
 Part('Pose_grip_base',(-7.20,0,-11.8),(3.25,3.72,1.05),.22,2,15.),
]
for side in [-1,1]:
    label='L' if side<0 else 'R'
    PARTS += [
      Part(f'Side_inset_{label}',(-1.75,side*2.39,.14),(9.9,.18,2.75),.08,2),
      Part(f'Side_facet_{label}',(.1,side*2.45,1.28),(7.7,.12,.43),.055,0),
      Part(f'Side_badge_{label}',(-4.65,side*2.48,.06),(1.6,.12,.6),.055,3),
      Part(f'Grip_accent_{label}',(-6.,side*1.98,-8.0),(2.6,.11,6.1),.05,2,15.),
    ]
    # Cosmetic pressed-in texture ribs, deliberately not operational parts.
    for i in range(4):
        PARTS.append(Part(f'Panel_texture_{label}_{i}',(2.4+i*.72,side*2.50,.02),(.20,.11,1.02),.045,1))
PALETTE=[('LM_BT_Graphite',(.080,.088,.085,1),.64,.42),('LM_BT_DarkComposite',(.036,.039,.037,1),0,.76),('LM_BT_SatinEdge',(.125,.133,.125,1),.28,.62),('LM_BT_DullBadge',(.16,.125,.071,1),.05,.73)]
ASSET='SM_BT_CompactProp_Solid'

def bounds(part):
    cx,cy,cz=part.center; sx,sy,sz=[v/2 for v in part.span];q=math.radians(part.pitch);c,s=math.cos(q),math.sin(q)
    ex=abs(c)*sx+abs(s)*sz;ez=abs(s)*sx+abs(c)*sz
    return ((cx-ex,cy-sy,cz-ez),(cx+ex,cy+sy,cz+ez))

def audit():
    bb=[bounds(p)for p in PARTS];lo=[min(b[0][i] for b in bb)for i in range(3)];hi=[max(b[1][i] for b in bb)for i in range(3)]
    assert len({p.name for p in PARTS})==len(PARTS)
    assert all(min(p.span)>0 and 0<p.bevel<min(p.span)/2 for p in PARTS)
    assert all(-9.8 <=lo[0]<=-7.5 and -2.75<=lo[1] and -14.0<=lo[2] and hi[0]<=17.2 and hi[1]<=2.75 and hi[2]<=3.2 for _ in [0])
    g=next(p for p in PARTS if p.name=='Pose_grip_outer');assert g.center==(-6.,0,-8.) and g.span==(4.5,4.,10.) and g.pitch==15.
    return {'version':'BT_COMPACT_SOLID_PROP_V1','asset':ASSET,'part_count':len(PARTS),'source_art_bounds':[lo,hi],'axis':'Blender +X front; verify FBX orientation in actual Unreal; same viewmodel pivot, no scale changes','material_slots':[p[0]for p in PALETTE],'source_art_only':True,'solid_ornamental_shell':True,'collision':False,'functional_components':False,'grip_envelope_unchanged':True,'qualification':'planned bounds only, actual Blender and Unreal visual proof still required'}

def detail_png(path, size=512):
    # Original generic age/grain map. R roughness variation, G diffuse modulation,
    # B sparse wear mask, A opaque. No imagery or real manufacturer markings.
    rng=random.Random(920413);pixels=[]
    scratches=[]
    for _ in range(105):
        scratches.append((rng.randrange(size),rng.randrange(size),rng.randrange(4,27),rng.choice((-1,1))))
    wear=set()
    for x,y,n,d in scratches:
        for k in range(n):wear.add(((x+k)%size,(y+d*(k//5))%size))
    for y in range(size):
        row=bytearray([0])
        for x in range(size):
            v=rng.randrange(-15,16);w=90+rng.randrange(0,55) if (x,y) in wear else rng.randrange(0,12)
            row.extend((max(0,min(255,154+v+w//5)),max(0,min(255,204+v//2+w//7)),w,255))
        pixels.append(row)
    def chunk(tag,data):return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data)&0xffffffff)
    raw=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',size,size,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(pixels),9))+chunk(b'IEND',b'')
    path.write_bytes(raw)

def author(out):
    import bpy
    from mathutils import Vector
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    scene=bpy.context.scene;scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=1.0
    mats=[]
    for name,color,metal,rough in PALETTE:
        mat=bpy.data.materials.new(name);mat.diffuse_color=color;mat.use_nodes=True
        bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=color;bs.inputs['Metallic'].default_value=metal;bs.inputs['Roughness'].default_value=rough;mats.append(mat)
    objs=[]
    for i,p in enumerate(PARTS):
        bpy.ops.mesh.primitive_cube_add(size=1,location=tuple(v*.01 for v in p.center));o=bpy.context.object;o.name=p.name;o.dimensions=tuple(v*.01 for v in p.span);bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        mod=o.modifiers.new('Cosmetic_soft_edges','BEVEL');mod.width=p.bevel*.01;mod.segments=3;mod.limit_method='ANGLE';bpy.ops.object.modifier_apply(modifier=mod.name)
        o.rotation_euler[1]=math.radians(p.pitch);o.data.materials.append(mats[p.mat]);objs.append(o)
        # Original fine vertex variation is tied to mesh, not a random global stream.
        attr=o.data.color_attributes.new(name='Color',type='FLOAT_COLOR',domain='CORNER');rng=random.Random(8417+i)
        for poly in o.data.polygons:
            col=PALETTE[p.mat][1];edge=1.12 if len(poly.vertices)!=4 else 1.0
            for loop in poly.loop_indices:
                n=rng.uniform(.91,1.08);attr.data[loop].color=tuple(min(1.,v*edge*n) for v in col[:3])+(1.,)
    # Join simple closed decorative solids, preserve origin at existing viewmodel pivot.
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:o.select_set(True)
    bpy.context.view_layer.objects.active=objs[0];bpy.ops.object.join();o=bpy.context.object;o.name=ASSET;o.data.name=ASSET
    scene.cursor.location=(0,0,0);bpy.ops.object.origin_set(type='ORIGIN_CURSOR',center='MEDIAN');bpy.ops.object.transform_apply(location=False,rotation=True,scale=True)
    assert o.location.length<1e-6 and o.scale.x==1 and o.scale.y==1 and o.scale.z==1
    o.data.calc_loop_triangles();assert len(o.data.loop_triangles)<12000
    # Verify each undirected edge is used exactly twice; all artistic surfaces closed.
    edges={}
    for poly in o.data.polygons:
        for e in poly.edge_keys:k=tuple(sorted(e));edges[k]=edges.get(k,0)+1
    assert all(v==2 for v in edges.values()),'decorative solids must be closed'
    assert len(o.data.uv_layers)==1
    assert len(o.data.materials)==4 and {m.name for m in o.data.materials}=={p[0] for p in PALETTE}
    assert o.data.color_attributes.get('Color') is not None
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(ASSET+'.blend')))
    bpy.ops.export_scene.fbx(filepath=str(out/(ASSET+'.fbx')),use_selection=True,object_types={'MESH'},apply_unit_scale=True,axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False)
    detail_png(out/'T_BT_PropWear_RGBA.png')
    report=audit();report.update({'builder_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'actual_material_slots':[m.name for m in o.data.materials],'vertex_color_attribute':'Color','actual_source_vertices':len(o.data.vertices),'actual_source_triangles':len(o.data.loop_triangles),'all_edges_manifold':True,'uv_layers':len(o.data.uv_layers),'actual_source_bounds_cm':[[min(v.co[k] for v in o.data.vertices)*100 for k in range(3)],[max(v.co[k] for v in o.data.vertices)*100 for k in range(3)]],'files':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.suffix in ('.blend','.fbx','.png')}})
    (out/'BT_ActualSource.json').write_text(json.dumps(report,indent=2),encoding='utf-8')

def main():
    argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);p.add_argument('--audit-only',action='store_true');a=p.parse_args(argv);out=a.out.resolve()
    # Only the isolated source audit subtree is authorized.
    root=Path(r'G:\Bear_or_man_UE59\Saved\BT_WeaponArt_Audit').resolve();assert out==root or root in out.parents
    out.mkdir(parents=True,exist_ok=True)
    result=audit();(out/'BT_PlannedArt.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,indent=2))
    if not a.audit_only:author(out)
if __name__=='__main__':main()