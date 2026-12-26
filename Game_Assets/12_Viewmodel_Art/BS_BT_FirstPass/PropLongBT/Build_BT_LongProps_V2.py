"""Original fictional closed decorative exterior props for slots 1 and 3.
All coordinates are existing virtual artist-envelope units only; no real-world
model, functional apparatus, openings or internal/moving parts are authored.
Shared cosmetic material family: compact BT material IDs, distinct color palettes.
Audit without Blender: python Build_BT_LongProps.py --audit-only --out <Saved dir>
Author only when allowed: blender -b -t 2 --python-exit-code 1 --python this.py -- --out <Saved dir>
"""
from pathlib import Path
from dataclasses import dataclass
import argparse,hashlib,json,math,random,sys

SLOTS=('LM_BT_Graphite','LM_BT_DarkComposite','LM_BT_SatinEdge','LM_BT_DullBadge')
@dataclass(frozen=True)
class Box:
    name:str; center:tuple; span:tuple; bevel:float; mat:int; pitch:float=0.
@dataclass(frozen=True)
class Loft:
    name:str; rings:tuple; mat:int; bevel:float=.075

# Ring fields are artistic profile (x, half-width, bottom, top, corner-facet).
# All rings close into a solid decorative mesh, no geometric openings.
COMMON=[Box('Pose_grip_outer',(-6,0,-8),(4.5,4.0,10),.38,1,15),
        Box('Pose_grip_low_accent',(-7.20,0,-11.8),(3.25,3.72,1.05),.22,2,15)]
SLOT1=[
 Loft('Angular_olive_main_shell',((-13.7,1.85,-2.5,2.45,.60),(-12.4,2.58,-3.18,3.04,.54),(-8.6,2.65,-3.37,3.35,.48),(-1.5,2.64,-3.34,3.35,.46),(8.9,2.66,-3.30,3.34,.40),(12.4,2.54,-2.82,2.84,.49),(13.8,1.82,-2.20,2.24,.50)),0),
 Loft('Solid_front_extension',((13.2,1.36,-1.34,1.35,.32),(16.0,1.46,-1.45,1.45,.32),(26.5,1.30,-1.31,1.32,.37),(27.8,1.15,-1.18,1.16,.27)),0),
 Loft('Ornamental_rear_cap',((-13.92,1.45,-1.98,1.93,.44),(-13.53,1.81,-2.39,2.35,.55)),1,.055),
 Box('Rear_inset_plate',(-13.96,0,.15),(.10,2.16,2.75),.035,2),
 Box('Rear_mark',(-14.02,0,.25),(.08,1.35,.24),.029,3),
 Box('Upper_satin_facet',(-1.8,0,3.24),(12.5,2.7,.45),.12,2),
 Box('Upper_front_facet',(8.8,0,3.18),(5.4,2.55,.47),.13,1),
]
SLOT3=[
 Loft('Long_cold_main_shell',((-17.65,1.52,-2.20,2.1,.60),(-16.45,2.18,-2.65,2.55,.62),(-12.8,2.39,-2.80,2.8,.60),(-3.2,2.41,-2.92,2.9,.53),(8.8,2.43,-2.91,2.90,.43),(14.6,2.27,-2.68,2.62,.50),(17.65,1.62,-1.93,2.0,.41)),0),
 Loft('Long_solid_front_extension',((17.1,1.21,-1.20,1.25,.31),(21.2,1.24,-1.24,1.24,.31),(31.6,1.10,-1.12,1.10,.28),(33.75,1.02,-1.03,1.01,.26)),0),
 Loft('Tapered_rear_cap',((-17.92,1.24,-1.72,1.62,.40),(-17.54,1.48,-2.05,1.98,.49)),1,.052),
 Box('Rear_satin_facet',(-17.96,0,.11),(.10,1.73,2.22),.035,2),
 Box('Rear_quiet_badge',(-18.02,0,-.17),(.08,1.13,.21),.029,3),
 Box('Top_long_satin_facet',(-4.3,0,2.72),(16.2,2.38,.50),.15,2),
 Box('Top_forward_facet',(8.7,0,2.75),(6.1,2.28,.35),.12,1),
]
for side in (-1,1):
    s='L' if side<0 else 'R'
    # Texture and panel language only; no operating elements.
    SLOT1.extend([Box(f'Worn_side_panel_{s}',(-3.6,side*2.52,.25),(9.75,.15,2.30),.055,2),Box(f'Side_olive_accent_{s}',(-5.3,side*2.61,-.52),(4.4,.15,.46),.055,3),Box(f'Front_matte_panel_{s}',(8.15,side*2.55,.15),(5.10,.15,2.0),.055,1)])
    SLOT3.extend([Box(f'Long_cold_side_facet_{s}',(-5.6,side*2.30,.65),(14.3,.16,1.12),.061,2),Box(f'Quiet_side_mark_{s}',(-11.1,side*2.38,-.1),(2.3,.12,.43),.048,3),Box(f'Front_satin_shadow_{s}',(8.6,side*2.32,.15),(7.5,.14,1.70),.050,1)])
    for i in range(5):
        SLOT1.append(Box(f'Side_ornament_texture_{s}_{i}',(4.5+i*1.04,side*2.68,1.37),(.25,.12,.90),.045,2))
    for i in range(3):
        SLOT3.append(Box(f'Long_top_edge_texture_{s}_{i}',(-10.2+i*3.1,side*.95,2.97),(1.6,.15,.12),.045,1))
VARIANTS={
 'SM_BT_LongOliveProp_Solid':dict(slot=1,parts=SLOT1+COMMON,palette=((.085,.102,.069,1),(.038,.044,.035,1),(.115,.126,.094,1),(.15,.128,.071,1)),limits=((-14.15,-2.85,-13.6),(28.,2.85,3.60))),
 'SM_BT_LongColdProp_Solid':dict(slot=3,parts=SLOT3+COMMON,palette=((.066,.071,.077,1),(.029,.033,.039,1),(.115,.122,.133,1),(.085,.102,.107,1)),limits=((-18.15,-2.65,-13.6),(34.,2.65,3.10))),
}

def geometry(art):
    verts=[];faces=[]
    if isinstance(art,Loft):
        for x,w,lo,hi,c in art.rings:
            dz=min(c,(hi-lo)*.28);dy=min(c,w*.48)
            verts.extend((x,y,z) for y,z in ((-w+dy,lo),(w-dy,lo),(w,lo+dz),(w,hi-dz),(w-dy,hi),(-w+dy,hi),(-w,hi-dz),(-w,lo+dz)))
        faces.append(tuple(reversed(range(8))))
        for r in range(len(art.rings)-1):
            for i in range(8):j=(i+1)%8;faces.append((r*8+i,r*8+j,(r+1)*8+j,(r+1)*8+i))
        faces.append(tuple(range(len(verts)-8,len(verts))))
    else:
        cx,cy,cz=art.center;rx,ry,rz=[v/2 for v in art.span];c,s=math.cos(math.radians(art.pitch)),math.sin(math.radians(art.pitch))
        for x,y,z in ((-rx,-ry,-rz),(rx,-ry,-rz),(rx,ry,-rz),(-rx,ry,-rz),(-rx,-ry,rz),(rx,-ry,rz),(rx,ry,rz),(-rx,ry,rz)):
            verts.append((cx+c*x+s*z,cy+y,cz-s*x+c*z))
        faces=[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    return verts,faces

def audit():
    records={}
    for name,d in VARIANTS.items():
        v=[];f=0;assert len({p.name for p in d['parts']})==len(d['parts'])
        assert {p.mat for p in d['parts']}==set(range(4))
        for part in d['parts']:
            vv,ff=geometry(part);v.extend(vv);f+=sum(len(poly)-2 for poly in ff)
            edges={}
            for poly in ff:
                for i,k in enumerate(poly):e=tuple(sorted((k,poly[(i+1)%len(poly)])));edges[e]=edges.get(e,0)+1
            assert all(x==2 for x in edges.values()),part.name
            if isinstance(part,Box):assert part.bevel<min(part.span)/2,part.name
        lo=[min(p[i] for p in v)for i in range(3)];hi=[max(p[i] for p in v)for i in range(3)]
        assert all(lo[i]>=d['limits'][0][i] and hi[i]<=d['limits'][1][i] for i in range(3)),(name,lo,hi)
        assert next(p for p in d['parts'] if p.name=='Pose_grip_outer')==COMMON[0]
        records[name]=dict(slot=d['slot'],planned_art_bounds=[lo,hi],part_count=len(d['parts']),pre_bevel_triangles=f,solid_closed_parts=True,vertex_color_palette=d['palette'],existing_grip_envelope=True,collision=False,functional_components=False,material_slots=list(SLOTS))
    return {'version':'BT_LONG_COSMETIC_ART_V2','assets':records,'note':'Virtual source geometry only; actual source and Unreal held visual proof required.'}

def author(out):
    import bpy
    scene=bpy.context.scene;scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=1.0
    report=audit();all_objects=[]
    for index,(name,d) in enumerate(VARIANTS.items()):
        bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
        # Clean prior material datablocks so exact shared names export unchanged.
        for old in list(bpy.data.materials):
            if old.name in SLOTS and old.users==0:bpy.data.materials.remove(old)
        mats=[]
        for slot,col,metal,rough in zip(SLOTS,d['palette'],(.64,0,.28,.05),(.42,.76,.62,.73)):
            mat=bpy.data.materials.get(slot) or bpy.data.materials.new(slot);assert mat.name==slot;mat.diffuse_color=col;mat.use_nodes=True
            bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=col;bs.inputs['Metallic'].default_value=metal;bs.inputs['Roughness'].default_value=rough;mats.append(mat)
        objs=[]
        for n,part in enumerate(d['parts']):
            v,f=geometry(part);me=bpy.data.meshes.new(part.name);me.from_pydata([tuple(a*.01 for a in p)for p in v],[],f);me.update()
            o=bpy.data.objects.new(part.name,me);scene.collection.objects.link(o);o.data.materials.append(mats[part.mat]);objs.append(o)
            uv=me.uv_layers.new(name='UVMap')
            for poly in me.polygons:
                ax=max(range(3),key=lambda q:abs(poly.normal[q]));axes=[q for q in range(3) if q!=ax]
                for li in poly.loop_indices:
                    p=me.vertices[me.loops[li].vertex_index].co;uv.data[li].uv=(p[axes[0]]*8.,p[axes[1]]*8.)
            bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
            mod=o.modifiers.new('Cosmetic_soft_facets','BEVEL');mod.width=part.bevel*.01;mod.segments=2 if part.name in ('Rear_mark','Rear_quiet_badge') else 3;mod.limit_method='ANGLE';bpy.ops.object.modifier_apply(modifier=mod.name)
            attr=o.data.color_attributes.new(name='Color',type='FLOAT_COLOR',domain='CORNER');rng=random.Random(9217+index*500+n)
            for poly in o.data.polygons:
                col=d['palette'][part.mat]
                for li in poly.loop_indices:
                    shade=rng.uniform(.94,1.06);attr.data[li].color=tuple(min(1.,a*shade) for a in col[:3])+(1.,)
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs:o.select_set(True)
        bpy.context.view_layer.objects.active=objs[0];bpy.ops.object.join();o=bpy.context.object;o.name=name;o.data.name=name;assert o.location.length<1e-6 and len(o.data.uv_layers)==1
        assert len(o.data.materials)==4 and {m.name for m in o.data.materials}==set(SLOTS) and o.data.color_attributes.get('Color')
        # Explicit artist mesh triangulation avoids FBX triangulation choices.
        # V1 exactly eight rear ornamental microfaces were below UE's actual
        # FBX import cross-product squared SMALL_NUMBER test in cm art units.
        # Preserve envelope and colors; use two bevel segments on only those
        # two tiny decorative marks, not a relaxed importer setting.
        tri=o.modifiers.new('Explicit_export_triangles','TRIANGULATE');bpy.ops.object.modifier_apply(modifier=tri.name)
        edges={}
        for poly in o.data.polygons:
            for edge in poly.edge_keys:k=tuple(sorted(edge));edges[k]=edges.get(k,0)+1
        assert all(v==2 for v in edges.values())
        o.data.calc_loop_triangles();assert len(o.data.loop_triangles)<18000
        cross_sq=[]
        for face in o.data.loop_triangles:
            a,b,c=(o.data.vertices[i].co for i in face.vertices)
            # Blender source m to engine cm: square of cross area scales 100^4.
            cross_sq.append(float((b-a).cross(c-a).length_squared)*1e8)
        assert min(cross_sq)>1.15e-8,(name,'artist face too small for UE mesh importer',min(cross_sq))
        bpy.ops.wm.save_as_mainfile(filepath=str(out/(name+'.blend')))
        bpy.ops.export_scene.fbx(filepath=str(out/(name+'.fbx')),use_selection=True,object_types={'MESH'},apply_unit_scale=True,axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False)
        data=report['assets'][name];data.update(min_triangle_cross_sq_cm4=min(cross_sq),all_triangles_above_ue_threshold=True,actual_source_vertices=len(o.data.vertices),actual_source_triangles=len(o.data.loop_triangles),all_edges_manifold=True,uv_layers=1,vertex_color_attribute='Color',actual_material_slots=[m.name for m in o.data.materials],actual_source_bounds_cm=[[min(v.co[k] for v in o.data.vertices)*100 for k in range(3)],[max(v.co[k] for v in o.data.vertices)*100 for k in range(3)]],files={name+ext:hashlib.sha256((out/(name+ext)).read_bytes()).hexdigest() for ext in ('.blend','.fbx')})
    report['builder_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest();(out/'BT_Long_ActualSource.json').write_text(json.dumps(report,indent=2),encoding='utf-8')

def main():
    argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:];p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);p.add_argument('--audit-only',action='store_true');a=p.parse_args(argv);out=a.out.resolve()
    root=Path(r'G:\Bear_or_man_UE59\Saved\BT_LongArt_Audit').resolve();assert out==root or root in out.parents;out.mkdir(parents=True,exist_ok=True)
    result=audit();(out/'BT_Long_Planned.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,indent=2))
    if not a.audit_only:author(out)
if __name__=='__main__':main()