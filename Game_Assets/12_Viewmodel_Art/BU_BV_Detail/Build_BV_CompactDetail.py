"""BV original fictional compact decorative shell refinement, visual art only.
Changes only the three broad exterior solids and adds a closed ornamental rear
panel. Existing grip and other original art parts remain unchanged. No real
reference, functional mechanism, opening, moving/internal part or gameplay.
Audit: python Build_BV_CompactDetail.py --audit-only --out <Saved dir>
Author only when approved: blender -b -t 2 --python-exit-code 1 --python this.py -- --out <Saved dir>
"""
from pathlib import Path
from dataclasses import dataclass
import argparse,hashlib,json,math,random,runpy,sys
P=Path(__file__).resolve().parent;OLD=P.parent/'BT_WeaponArt_Audit'/'Build_BT_CompactProp.py'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(OLD)=='3ffe5ed02a57a79e0a529fdc4d65b269bd658c2d48341890315a92fd4d8187c8'
old=runpy.run_path(str(OLD));OLDPARTS=old['PARTS'];PALETTE=old['PALETTE'];ASSET='SM_BV_CompactProp_Solid'
# Existing artistic grip envelope and every other old ornament are retained.
assert [p.name for p in OLDPARTS[:3]]==['Main_shell','Upper_shell_facet','Lower_shell_facet']
@dataclass(frozen=True)
class Loft:
    name:str; rings:tuple; mat:int; smooth:bool=True
# Ring fields are only virtual art profile (x, half-width, lower/upper z,
# corner radius). A continuous solid rounded profile replaces flat slab faces.
# The rear (nearest the player's view) is narrower and has curved shoulders.
REPLACEMENTS=[
 Loft('BV_Sculpted_closed_main_shell',((-7.86,1.52,-2.14,2.13,.53),(-7.12,2.12,-2.53,2.56,.63),(-5.65,2.43,-2.82,2.79,.58),(-2.2,2.44,-2.83,2.83,.48),(2.5,2.43,-2.72,2.81,.50),(6.1,2.29,-2.51,2.61,.62),(7.40,1.82,-2.13,2.20,.50)),0),
 Loft('BV_Rounded_upper_crown',((-7.42,1.28,1.77,2.25,.20),(-6.60,1.76,2.08,2.79,.29),(-4.20,2.02,2.35,2.89,.24),(2.30,2.00,2.43,2.91,.22),(6.30,1.61,2.20,2.60,.18),(7.35,1.18,1.88,2.27,.17)),0),
 Loft('BV_Contoured_lower_facet',((-7.30,1.32,-2.48,-1.80,.24),(-6.0,2.00,-2.83,-2.10,.28),(-2.2,2.16,-2.81,-2.02,.29),(2.6,2.12,-2.70,-1.99,.27),(6.60,1.55,-2.34,-1.73,.23)),1),
]
# Three low-depth closed ornament layers, visually recessed-looking contrast,
# no hollow structure or functional element; never extend overall old envelope.
REAR=[
 Loft('BV_Rear_soft_surround',((-8.10,1.46,-1.92,1.92,.52),(-7.83,1.62,-2.11,2.11,.55),(-7.58,1.72,-2.20,2.20,.55)),1,True),
 Loft('BV_Rear_subdued_inset',((-8.19,1.14,-1.48,1.48,.46),(-8.04,1.28,-1.64,1.66,.47)),0,True),
 Loft('BV_Quiet_asymmetric_inlay',((-8.22,.25,-.60,.68,.18),(-8.12,.29,-.73,.78,.20)),3,False),
]
PARTS=REPLACEMENTS+OLDPARTS[3:]+REAR

def geometry(art):
    v=[];f=[]
    for x,w,lo,hi,r in art.rings:
        assert 0<r<min(w,(hi-lo)/2)
        corners=((w-r,lo+r,-math.pi/2),(w-r,hi-r,0),(-w+r,hi-r,math.pi/2),(-w+r,lo+r,math.pi))
        for yc,zc,ang in corners:
            for k in range(4):
                theta=ang+k*(math.pi/6);v.append((x,yc+r*math.cos(theta),zc+r*math.sin(theta)))
    q=16;f.append(tuple(reversed(range(q))))
    for ring in range(len(art.rings)-1):
        for i in range(q):j=(i+1)%q;f.append((ring*q+i,ring*q+j,(ring+1)*q+j,(ring+1)*q+i))
    f.append(tuple(range(len(v)-q,len(v))))
    # Original ornament on rear is deliberately offset left of visual center.
    if art.name=='BV_Quiet_asymmetric_inlay':v=[(x,y+.43,z-.24) for x,y,z in v]
    return v,f

def audit():
    lo=[];hi=[];allbounds=[];oldbounds=[old['bounds'](p)for p in OLDPARTS];oldlo=[min(b[0][i]for b in oldbounds)for i in range(3)];oldhi=[max(b[1][i]for b in oldbounds)for i in range(3)]
    for art in PARTS:
        if isinstance(art,Loft):
            v,f=geometry(art);edges={}
            for poly in f:
                for i,k in enumerate(poly):e=tuple(sorted((k,poly[(i+1)%len(poly)])));edges[e]=edges.get(e,0)+1
            assert all(x==2 for x in edges.values()),art.name
            allbounds.append(([min(q[i]for q in v)for i in range(3)],[max(q[i]for q in v)for i in range(3)]))
        else:allbounds.append(old['bounds'](art))
    lo=[min(b[0][i]for b in allbounds)for i in range(3)];hi=[max(b[1][i]for b in allbounds)for i in range(3)]
    assert all(lo[i]>=oldlo[i]-1e-6 and hi[i]<=oldhi[i]+1e-6 for i in range(3)),(lo,hi,oldlo,oldhi)
    assert PARTS[3:len(OLDPARTS)]==OLDPARTS[3:] and next(p for p in PARTS if p.name=='Pose_grip_outer')==next(p for p in OLDPARTS if p.name=='Pose_grip_outer')
    return dict(version='BV_COMPACT_EXTERNAL_SCULPT_V1',asset=ASSET,old_builder_sha256=sha(OLD),artist_bounds=[lo,hi],old_artist_bounds=[oldlo,oldhi],unchanged_old_parts=len(OLDPARTS)-3,replaced_broad_solids=3,new_closed_rear_ornaments=3,original_grip_envelope=True,all_art_closed=True,material_slots=[p[0]for p in PALETTE],collision=False,functional_components=False,qualification='Portable planned geometry only. Actual source and UE held visual proof required.')

def author(out):
    import bpy
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False);scene=bpy.context.scene;scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=1.0
    mats=[]
    for name,color,metal,rough in PALETTE:
        m=bpy.data.materials.new(name);m.diffuse_color=color;m.use_nodes=True;bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=color;bs.inputs['Metallic'].default_value=metal;bs.inputs['Roughness'].default_value=rough;mats.append(m)
    objs=[]
    for i,art in enumerate(PARTS):
        if isinstance(art,Loft):
            v,f=geometry(art);me=bpy.data.meshes.new(art.name);me.from_pydata([tuple(a*.01 for a in p)for p in v],[],f);me.update();o=bpy.data.objects.new(art.name,me);scene.collection.objects.link(o)
            uv=me.uv_layers.new(name='UVMap')
            for poly in me.polygons:
                poly.use_smooth=art.smooth and len(poly.vertices)==4
                ax=max(range(3),key=lambda q:abs(poly.normal[q]));axes=[q for q in range(3)if q!=ax]
                for li in poly.loop_indices:
                    p=me.vertices[me.loops[li].vertex_index].co;uv.data[li].uv=(p[axes[0]]*8.,p[axes[1]]*8.)
        else:
            # Exact original BT box recipe, same part index and random color seed.
            bpy.ops.mesh.primitive_cube_add(size=1,location=tuple(v*.01 for v in art.center));o=bpy.context.object;o.name=art.name;o.dimensions=tuple(v*.01 for v in art.span);bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
            mod=o.modifiers.new('Cosmetic_soft_edges','BEVEL');mod.width=art.bevel*.01;mod.segments=3;mod.limit_method='ANGLE';bpy.ops.object.modifier_apply(modifier=mod.name);o.rotation_euler[1]=math.radians(art.pitch)
        o.data.materials.append(mats[art.mat]);objs.append(o);attr=o.data.color_attributes.new(name='Color',type='FLOAT_COLOR',domain='CORNER');rng=random.Random(8417+i)
        for poly in o.data.polygons:
            col=PALETTE[art.mat][1];edge=1.12 if len(poly.vertices)!=4 else 1.0
            for li in poly.loop_indices:
                n=rng.uniform(.91,1.08);attr.data[li].color=tuple(min(1.,v*edge*n)for v in col[:3])+(1.,)
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:o.select_set(True)
    bpy.context.view_layer.objects.active=objs[0];bpy.ops.object.join();o=bpy.context.object;o.name=ASSET;o.data.name=ASSET;scene.cursor.location=(0,0,0);bpy.ops.object.origin_set(type='ORIGIN_CURSOR',center='MEDIAN');bpy.ops.object.transform_apply(location=False,rotation=True,scale=True)
    assert o.location.length<1e-6 and len(o.data.uv_layers)==1 and len(o.data.materials)==4 and {m.name for m in o.data.materials}=={p[0]for p in PALETTE} and o.data.color_attributes.get('Color')
    # Proven prior long FBX lesson: triangulate explicitly, reject microfaces
    # below UE import area threshold instead of relaxing its exact count.
    mod=o.modifiers.new('Explicit_export_triangles','TRIANGULATE');bpy.ops.object.modifier_apply(modifier=mod.name);o.data.calc_loop_triangles();assert len(o.data.loop_triangles)<14000
    edges={};areas=[]
    for poly in o.data.polygons:
        for e in poly.edge_keys:k=tuple(sorted(e));edges[k]=edges.get(k,0)+1
    assert all(v==2 for v in edges.values())
    for f in o.data.loop_triangles:
        a,b,c=(o.data.vertices[i].co for i in f.vertices);areas.append(float((b-a).cross(c-a).length_squared)*1e8)
    assert min(areas)>1.15e-8,('artist microface',min(areas))
    report=audit();actual=[[min(v.co[k]for v in o.data.vertices)*100 for k in range(3)],[max(v.co[k]for v in o.data.vertices)*100 for k in range(3)]];assert all(actual[0][i]>=report['old_artist_bounds'][0][i]-.01 and actual[1][i]<=report['old_artist_bounds'][1][i]+.01 for i in range(3))
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(ASSET+'.blend')));bpy.ops.export_scene.fbx(filepath=str(out/(ASSET+'.fbx')),use_selection=True,object_types={'MESH'},apply_unit_scale=True,axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False)
    report.update(builder_sha256=sha(Path(__file__)),actual_source_bounds_cm=actual,actual_source_vertices=len(o.data.vertices),actual_source_triangles=len(o.data.loop_triangles),all_edges_manifold=True,min_triangle_cross_sq_cm4=min(areas),all_triangles_above_ue_threshold=True,uv_layers=1,vertex_color_attribute='Color',actual_material_slots=[m.name for m in o.data.materials],files={ASSET+ext:sha(out/(ASSET+ext))for ext in ('.blend','.fbx')})
    (out/'BV_ActualSource.json').write_text(json.dumps(report,indent=2),encoding='utf-8')

def main():
    argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:];p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);p.add_argument('--audit-only',action='store_true');a=p.parse_args(argv);out=a.out.resolve();assert out==P or P in out.parents;out.mkdir(parents=True,exist_ok=True)
    r=audit();(out/'BV_PlannedArt.json').write_text(json.dumps(r,indent=2),encoding='utf-8');print(json.dumps(r,indent=2))
    if not a.audit_only:author(out)
if __name__=='__main__':main()