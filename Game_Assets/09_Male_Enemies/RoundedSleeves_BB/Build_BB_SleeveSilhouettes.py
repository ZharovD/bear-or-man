"""BB source-only garment silhouette pass: replace ONLY the two original 4x10
sleeve tubes per man with rounded, embedded shoulder transitions and tapered cloth.

Run (only after the user/parent permits Blender time):
  G:\blender.exe -b -t 2 --python Build_BB_SleeveSilhouettes.py -- <project> <fresh audit output>
No live files, UE, materials, bone/rest transforms, animation assets, cuff/hand or other mesh edits.
"""
import bpy
import bmesh
import ast
import sys
import math
import json
import hashlib
import subprocess
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree

PROJECT, OUT=map(Path,sys.argv[sys.argv.index('--')+1:sys.argv.index('--')+3])
PROJECT,OUT=PROJECT.resolve(),OUT.resolve()
AUDIT=(PROJECT/'Saved'/'BB_MaleVisual_Audit').resolve()
assert OUT.is_relative_to(AUDIT) and OUT!=AUDIT and not OUT.exists(),OUT
BASE_COMMIT=subprocess.check_output(['git','-C',str(PROJECT),'rev-parse','HEAD'],text=True).strip()
BASE_TREE=subprocess.check_output(['git','-C',str(PROJECT),'rev-parse','HEAD^{tree}'],text=True).strip()
ORIG=PROJECT/'Game_Assets'/'09_Male_Enemies'
SOURCE=ORIG/'Male_Visual'/'GeometryV2'/'Pinewatch_Male_Enemies_Refined.blend'
IDS=('CH_Tall_Ranger','CH_Broad_Craftsman','CH_Average_Traveler')
BONES={'Root','Pelvis','Spine','Head'}|{p+'_'+s for p in ('UpperArm','Forearm','Hand','Thigh','Shin','Foot') for s in ('L','R')}
N=16
def require(ok,msg):
    if not ok: raise RuntimeError('RAVEN_BB_SLEEVE_ABORT '+str(msg))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(obj):return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def clamp(x,a=0.,b=1.):return min(b,max(a,x))
def mix(a,b,x):return (1-x)*a+x*b
def update():bpy.context.view_layer.update()
def bone_state(rig):
    return {b.name:(b.parent.name if b.parent else None,bool(b.use_deform),tuple(float(x) for row in b.matrix_local for x in row))
            for b in rig.data.bones}
def weight(v):return tuple(sorted((g.group,round(float(g.weight),8)) for g in v.groups if g.weight>1e-8))
def rotate_min(indices,uv):
    k=min(range(len(indices)),key=lambda i:indices[i])
    return tuple(indices[k:]+indices[:k]),tuple(uv[k:]+uv[:k])
def face_record(poly,uvlayer,ids):
    indices=[ids[v] for v in poly.vertices]
    uv=[tuple(round(float(x),8) for x in uvlayer.data[i].uv) for i in poly.loop_indices]
    key,values=rotate_min(indices,uv)
    return key,(values,poly.material_index,bool(poly.use_smooth))
def connected_components(data):
    adjacent=[[] for _ in data.vertices]
    for e in data.edges:
        a,b=e.vertices;adjacent[a].append(b);adjacent[b].append(a)
    seen=set(); comps=[]
    for i in range(len(adjacent)):
        if i in seen:continue
        todo=[i];seen.add(i);vs=[]
        while todo:
            k=todo.pop();vs.append(k)
            for j in adjacent[k]:
                if j not in seen:seen.add(j);todo.append(j)
        comps.append(set(vs))
    return comps
def component_mats(data,comp):
    return {p.material_index for p in data.polygons if p.vertices and p.vertices[0] in comp}
def component_groups(mesh,comp):
    return {mesh.vertex_groups[g.group].name for i in comp for g in mesh.data.vertices[i].groups if g.weight>1e-7}
def body_faces(data,comp):
    return [tuple(p.vertices) for p in data.polygons if p.vertices and p.vertices[0] in comp]
def bbox(points):
    return [[min(p[k] for p in points) for k in range(3)],[max(p[k] for p in points) for k in range(3)]]
def sign_distance(tree,p):
    loc,n,idx,d=tree.find_nearest(p)
    require(loc is not None,('no torso surface',p))
    return (p-loc).dot(n)
def select(mesh,rig):
    bpy.ops.object.select_all(action='DESELECT')
    mesh.select_set(True);rig.select_set(True);bpy.context.view_layer.objects.active=rig
def export(mesh,rig,path,root_name):
    saved_name=rig.name;saved_loc=rig.location.copy();saved_pose=rig.data.pose_position
    act=rig.animation_data.action if rig.animation_data else None
    require(bpy.data.objects.get(root_name) in (None,rig),('FBX root occupied',root_name))
    rig.name=root_name;rig.location=(0,0,0);rig.data.pose_position='REST'
    if rig.animation_data:rig.animation_data.action=None
    update();select(mesh,rig)
    try:
        # Exact same export convention as the validated GeometryV2 source.
        bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={'ARMATURE','MESH'},
            apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',axis_forward='-Y',axis_up='Z',
            mesh_smooth_type='FACE',add_leaf_bones=False,armature_nodetype='NULL',use_armature_deform_only=False,
            bake_anim=False,use_triangles=False)
        require(path.is_file() and path.stat().st_size>10000,path)
    finally:
        rig.name=saved_name;rig.location=saved_loc;rig.data.pose_position=saved_pose
        if rig.animation_data:rig.animation_data.action=act
        update()

spec_nodes=ast.parse((ORIG/'Original_Build_Cast.py').read_text(encoding='utf-8')).body
table=next(ast.literal_eval(n.value) for n in spec_nodes if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='specs' for t in n.targets))
SPECS={row[0]:row for row in table if row[0] in IDS}
require(set(SPECS)==set(IDS),'source specs')
OUT.mkdir(parents=True)
source_hash=sha(SOURCE)
protected={}
replacements={}
for ident in IDS:
    root=PROJECT/'Content'/'Ravenwood'/'Enemies'/ident
    for clip in ('Idle','Walk','Run','Attack','Death'):
        f=root/(ident+'_'+clip+'.uasset')
        protected[str(f.relative_to(PROJECT))]=sha(f)
    f=root/(ident+'_Skeleton.uasset')
    protected[str(f.relative_to(PROJECT))]=sha(f)
    f=root/(ident+'.uasset')
    replacements[str(f.relative_to(PROJECT))]=sha(f)
    f=ORIG/'Male_Visual'/'GeometryV2'/ident/(ident+'.fbx')
    protected[str(f.relative_to(PROJECT))]=sha(f)
screens={}
for p in (PROJECT/'Saved'/'Screenshots'/'WindowsEditor').glob('Raven_Male_Showcase_AY_Final*'):
    if p.is_file():screens[str(p.relative_to(PROJECT))]=sha(p)
require(len(screens)>=3,'missing actual AY screenshots')

bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
sc=bpy.context.scene
original_actions={a.name:a.as_pointer() for a in bpy.data.actions}
results={}

def build_sleeve(bm,uvlayer,deform,idlayer,ident,spec,side,mesh_from_rig,jacket_idx,groups):
    _,H,chest,belly,hip,depth,leg,hw,kind,palette=spec
    base=leg*H;top=H-.28;shoulder=chest*.92;s=-1 if side=='L' else 1
    upper=chest*(.27 if kind=='heavy' else .28);fore=upper*.73
    elbow=Vector((s*(shoulder+.124),.001,top-.255))
    wrist=Vector((s*(shoulder+.198),-.025,base-.148))
    # First ring is a concealed seam inside the old torso. The second and third
    # create a rounded deltoid instead of the original flat, exposed top cap.
    rows=[
        (Vector((s*(shoulder-.067),.010,top-.066)),upper*.38,upper*.50,1.0),
        (Vector((s*(shoulder-.037),.011,top-.051)),upper*.65,upper*.80,.78),
        (Vector((s*(shoulder-.004),.010,top-.054)),upper*.88,upper*.98,.42),
        (Vector((s*(shoulder+.033),.010,top-.083)),upper*1.01,upper*.98,.08),
        (Vector((s*(shoulder+.064),.008,top-.129)),upper*.99,upper*.94,0.0),
        (Vector((s*(shoulder+.093),.004,top-.186)),upper*.89,upper*.88,0.0),
        (Vector((s*(shoulder+.115),.002,top-.234)),fore*1.09,fore*1.01,0.0),
        (elbow,fore*1.00,fore*1.04,0.0),
        (elbow.lerp(wrist,.14),fore*.98,fore*.98,0.0),
        (elbow.lerp(wrist,.46),fore*.89,fore*.94,0.0),
        (elbow.lerp(wrist,.78),fore*.80,fore*.88,0.0),
        (wrist,fore*.73,fore*.83,0.0)]
    vertices=[];rings=[];new_faces=[]
    for j,(center,rx,ry,spine) in enumerate(rows):
        tangent=rows[min(j+1,len(rows)-1)][0]-rows[max(j-1,0)][0]
        require(tangent.length>1e-6,(ident,side,'zero tangent',j))
        q=tangent.to_track_quat('Z','Y')
        ring=[]
        for i in range(N):
            a=math.tau*i/N
            # Mild cloth drape between elbow and lower forearm, synchronized to
            # no animation: millimeters of irregular cross-section, no bubbles.
            envelope=math.sin(math.pi*j/(len(rows)-1))**2
            wrinkle=0.0016*envelope*math.sin(3*a+j*.9)*math.sin(j*.83)
            p=center+q@Vector(((rx+wrinkle)*math.cos(a),(ry+wrinkle*.7)*math.sin(a),0))
            v=bm.verts.new(mesh_from_rig@p);v[idlayer]=-1
            d=v[deform]
            # Preserve the existing arm/forearm blend at the elbow. Only the new
            # proximal shoulder rings introduce a smooth seam blend to Spine.
            upper_w=clamp((p.z-(top-.255)+.085)/.17)
            weights={'Spine':spine, 'UpperArm_'+side:(1-spine)*upper_w,
                     'Forearm_'+side:(1-spine)*(1-upper_w)}
            for name,w in weights.items():
                if w>1e-8:d[groups[name]]=float(w)
            require(abs(sum(d.values())-1.)<1e-5,(ident,side,'new weight normalization'))
            ring.append(v);vertices.append(v)
        rings.append(ring)
    # Face orientation consistent with old lim() and new UV0 seam around back.
    # No extra material slots; the only jacket material already exists on the mesh.
    def face(vs,uvs):
        f=bm.faces.new(vs);f.material_index=jacket_idx;f.smooth=True
        for loop,uv in zip(f.loops,uvs):loop[uvlayer].uv=uv
        new_faces.append(f)
    cap_uv=lambda i,cy:(.867+.07*math.cos(math.tau*i/N),cy+.07*math.sin(math.tau*i/N))
    face(list(reversed(rings[0])),[cap_uv(i,.14) for i in reversed(range(N))])
    cumulative=[0.]
    for j in range(len(rows)-1):cumulative.append(cumulative[-1]+(rows[j+1][0]-rows[j][0]).length)
    for j in range(len(rows)-1):
        v0=.025+.95*cumulative[j]/cumulative[-1];v1=.025+.95*cumulative[j+1]/cumulative[-1]
        for i in range(N):
            k=(i+1)%N;u0=.08+.64*i/N;u1=.08+.64*(i+1)/N
            face([rings[j][i],rings[j][k],rings[j+1][k],rings[j+1][i]],
                 [(u0,v0),(u1,v0),(u1,v1),(u0,v1)])
    face(rings[-1],[cap_uv(i,.35) for i in range(N)])
    bmesh.ops.recalc_face_normals(bm,faces=new_faces)
    vertex_set=set(vertices)
    for v in vertices:
        for e in v.link_edges:
            require(all(x in vertex_set for x in e.verts) and len(e.link_faces)==2,
                    (ident,side,'open/nonmanifold sleeve edge'))
    return vertices,rings[0],new_faces

for idx,ident in enumerate(IDS):
    rig=bpy.data.objects.get(ident+'_Rig');mesh=bpy.data.objects.get(ident)
    require(rig and rig.type=='ARMATURE' and mesh and mesh.type=='MESH',ident)
    require(set(rig.pose.bones.keys())==BONES,(ident,'bone list'))
    before_bones=bone_state(rig)
    rig_data_pose=rig.data.pose_position
    rig.data.pose_position='REST';update()
    data=mesh.data
    require(len(data.uv_layers)==1 and data.uv_layers.active,(ident,'expected UV0 unchanged'))
    require(data.shape_keys is None,(ident,'unexpected shape keys'))
    materials=[m.name for m in data.materials]
    require(len(materials)==12,(ident,'slot count'))
    jacket_idx=materials.index(ident+' jacket')
    comps=connected_components(data)
    sleeves={}
    torso=None
    verts_before=[v.co.copy() for v in data.vertices]
    weights_before=[weight(v) for v in data.vertices]
    polys_before=len(data.polygons)
    data.calc_loop_triangles();tris_before=len(data.loop_triangles)
    rig_from_mesh=rig.matrix_world.inverted()@mesh.matrix_world
    mesh_from_rig=rig_from_mesh.inverted()
    arm_points=[rig_from_mesh@v for v in verts_before]
    bounds_before=bbox(arm_points)
    for comp in comps:
        if component_mats(data,comp)!={jacket_idx}:continue
        gs=component_groups(mesh,comp)
        if len(comp)==40:
            for side in ('L','R'):
                if gs=={'UpperArm_'+side,'Forearm_'+side}:
                    require(side not in sleeves,(ident,'ambiguous original sleeve',side))
                    sleeves[side]=comp
        if len(comp)==60 and gs<= {'Spine','Pelvis'}:
            # Several refined garment pieces also have sixty vertices; match
            # the exact original fitted-jacket loft from Original_Build_Cast.
            _,H,chest,belly,hip,depth,leg,hw,kind,palette=SPECS[ident]
            base=leg*H;top=H-.28
            rows=((0,0,base-.034,hip*.97,depth*.91),(0,0,base+.050,belly,depth),
                  (0,.006,top-.10,chest,depth*.86),(0,.012,top-.037,chest*.92,depth*.80),
                  (0,.014,top+.011,.104,.085))
            expected=[Vector((x+rx*math.sin(math.tau*i/12),y-ry*math.cos(math.tau*i/12),z))
                      for x,y,z,rx,ry in rows for i in range(12)]
            error=max(min((arm_points[k]-v).length for k in comp) for v in expected)
            if error<.0002:
                require(torso is None,(ident,'ambiguous exact fitted jacket'))
                torso=comp
    require(set(sleeves)=={'L','R'} and torso is not None,(ident,'original components missing',[(k,len(v)) for k,v in sleeves.items()]))
    remove=sleeves['L']|sleeves['R']
    keep=set(range(len(verts_before)))-remove
    # Baseline exposed top cap of the original sleeve (rest only).
    torso_polys=body_faces(data,torso)
    tree=BVHTree.FromPolygons(arm_points,torso_polys,all_triangles=False)
    exposed_before={}
    for side,comp in sleeves.items():
        spec=SPECS[ident];_,H,chest,belly,hip,depth,leg,hw,kind,palette=spec
        s=-1 if side=='L' else 1;shoulder=chest*.92;top=H-.28
        p0=Vector((s*shoulder,.011,top-.033))
        p1=Vector((s*(shoulder+.063),.008,top-.119))
        radius=chest*(.27 if kind=='heavy' else .28)
        q=(p1-p0).to_track_quat('Z','Y')
        cap=[]
        for i in range(10):
            a=math.tau*i/10
            goal=p0+q@Vector((radius*math.cos(a),radius*math.sin(a),0))
            nearest=min(comp,key=lambda k:(arm_points[k]-goal).length)
            require((arm_points[nearest]-goal).length<.001,(ident,side,'original cap reconstruction mismatch'))
            cap.append(nearest)
        require(len(set(cap))==10,(ident,side,'original cap duplicate'))
        distances=[sign_distance(tree,arm_points[i]) for i in cap]
        exposed_before[side]=dict(positive_count=sum(d>0.001 for d in distances),max_exposed_cm=max(distances)*100)
    # Preserve the exact semantic geometry of every unaffected face/weight/UV.
    oldfaces={}
    identity={i:i for i in keep}
    olduv=data.uv_layers.active
    for poly in data.polygons:
        if all(i in keep for i in poly.vertices):
            k,rec=face_record(poly,olduv,identity)
            require(k not in oldfaces,(ident,'duplicate polygon',k));oldfaces[k]=rec
        else:require(all(i in remove for i in poly.vertices),(ident,'sleeve connected to outside topology'))
    oldedges={tuple(sorted(e.vertices)):(bool(e.use_seam),bool(e.use_edge_sharp)) for e in data.edges if all(i in keep for i in e.vertices)}
    geom_before_hash=digest({'verts':[(i,list(verts_before[i]),weights_before[i]) for i in sorted(keep)],
                            'faces':sorted(oldfaces.items()),'edges':sorted(oldedges.items())})
    bm=bmesh.new();bm.from_mesh(data);bm.verts.ensure_lookup_table()
    marker=bm.verts.layers.int.new('BB_original_vertex_id')
    deform=bm.verts.layers.deform.active
    uvname=olduv.name
    uv=bm.loops.layers.uv.get(uvname)
    require(deform and uv,(ident,'expected skin/UV layers'))
    for v in bm.verts:v[marker]=v.index
    bmesh.ops.delete(bm,geom=[bm.verts[i] for i in sorted(remove)],context='VERTS')
    groups={g.name:g.index for g in mesh.vertex_groups}
    new={}
    for side in ('L','R'):
        new[side]=build_sleeve(bm,uv,deform,marker,ident,SPECS[ident],side,mesh_from_rig,jacket_idx,groups)
    bm.verts.index_update();bm.verts.ensure_lookup_table()
    old_to_new={v[marker]:v.index for v in bm.verts if v[marker]>=0}
    require(set(old_to_new)==keep,(ident,'unaffected vertex identity compromised'))
    caps={s:[v.index for v in new[s][1]] for s in new}
    new_ids={s:[v.index for v in new[s][0]] for s in new}
    bm.verts.layers.int.remove(marker)
    bm.normal_update();bm.to_mesh(data);bm.free();data.update();update()
    require([m.name for m in data.materials]==materials and len(data.uv_layers)==1 and data.uv_layers.active.name==uvname,
            (ident,'material/UV changed'))
    require(bone_state(rig)==before_bones,(ident,'rest skeleton changed'))
    inverse={v:k for k,v in old_to_new.items()}
    for old,newi in old_to_new.items():
        v=data.vertices[newi]
        require((v.co-verts_before[old]).length<1e-7 and weight(v)==weights_before[old],(ident,'unaffected vertex/weight changed',old))
    afterfaces={}
    for poly in data.polygons:
        if all(i in inverse for i in poly.vertices):
            k,rec=face_record(poly,data.uv_layers.active,inverse);afterfaces[k]=rec
        else:require(all(i not in inverse for i in poly.vertices),(ident,'sleeve topology welded elsewhere'))
    require(afterfaces==oldfaces,(ident,'unaffected face material/UV changed'))
    afteredges={tuple(sorted(inverse[i] for i in e.vertices)):(bool(e.use_seam),bool(e.use_edge_sharp))
                for e in data.edges if all(i in inverse for i in e.vertices)}
    require(afteredges==oldedges,(ident,'unaffected edge seam changed'))
    after_hash=digest({'verts':[(i,list(data.vertices[old_to_new[i]].co),weight(data.vertices[old_to_new[i]])) for i in sorted(keep)],
                       'faces':sorted(afterfaces.items()),'edges':sorted(afteredges.items())})
    require(after_hash==geom_before_hash,(ident,'unaffected fingerprint changed'))
    now=[rig_from_mesh@v.co for v in data.vertices];bounds_after=bbox(now)
    require(max(abs(bounds_before[i][k]-bounds_after[i][k]) for i in range(2) for k in range(3))<.015,
            (ident,'mesh bounds unexpectedly drifted',bounds_before,bounds_after))
    new_torso=[tuple(old_to_new[i] for i in face) for face in torso_polys]
    tree=BVHTree.FromPolygons(now,new_torso,all_triangles=False)
    cap_report={}
    for side,vs in caps.items():
        d=[sign_distance(tree,now[i]) for i in vs]
        require(max(d)<.006 and sum(x<.001 for x in d)>=N-2,(ident,side,'shoulder cap not concealed in torso',d))
        cap_report[side]=dict(positive_count=sum(x>.001 for x in d),max_signed_cm=max(d)*100)
    # Test the seam anchor against original authored pose clips, plus accepted
    # gait/idle source poses when explicitly supplied via the separate QA helper.
    # All cap vertices are Spine bound, so the torso overlap should remain.
    pose_checks={}
    action=rig.animation_data.action if rig.animation_data else None
    rig.animation_data_create()
    original_frame=sc.frame_current
    for clip in ('Idle','Walk','Run','Attack','Death'):
        act=bpy.data.actions.get(ident+'_'+clip)
        if act is None:continue
        rig.data.pose_position='POSE';rig.animation_data.action=act
        a,b=act.frame_range;samples=[]
        for q in (0.,.25,.5,.75,1.):
            t=a+(b-a)*q;sc.frame_set(int(t),subframe=t-int(t));update()
            evaluated=mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
            tmp=evaluated.to_mesh()
            try:
                require(len(tmp.vertices)==len(data.vertices),(ident,clip,'unexpected deformation topology'))
                posed=[rig_from_mesh@v.co for v in tmp.vertices]
                body=BVHTree.FromPolygons(posed,new_torso,all_triangles=False)
                worst=max(sign_distance(body,posed[i]) for ids in caps.values() for i in ids)
                require(worst<.025,(ident,clip,q,'seam cap escaped torso',worst))
                samples.append(dict(phase=q,max_cap_signed_cm=worst*100))
            finally:evaluated.to_mesh_clear()
        pose_checks[clip]=samples
    rig.animation_data.action=action;rig.data.pose_position=rig_data_pose;sc.frame_set(original_frame);update()
    data.calc_loop_triangles();after_tris=len(data.loop_triangles)
    require(after_tris-tris_before<1000,(ident,'triangle budget',tris_before,after_tris))
    fbx=OUT/ident/(ident+'.fbx');fbx.parent.mkdir()
    export(mesh,rig,fbx,('Armature' if idx==0 else f'Armature.{idx:03}'))
    results[ident]=dict(original_vertices=len(verts_before),candidate_vertices=len(data.vertices),
                       original_triangles=tris_before,candidate_triangles=after_tris,
                       removed_sleeve_vertices=80,new_sleeve_vertices=sum(len(x) for x in new_ids.values()),
                       original_bounds=bounds_before,candidate_bounds=bounds_after,bone_count=len(before_bones),
                       bone_rest_sha256=digest(before_bones),unaffected_geometry_sha256=geom_before_hash,
                       after_unaffected_geometry_sha256=after_hash,materials=materials,
                       baseline_exposed_cap=exposed_before,candidate_embedded_cap=cap_report,
                       legacy_source_pose_cap_checks=pose_checks,
                       torso_indices=sorted(old_to_new[i] for i in torso),
                       candidate_cap_indices=caps,candidate_sleeve_indices=new_ids,
                       fbx_armature_object=('Armature' if idx==0 else f'Armature.{idx:03}'),
                       fbx_sha256=sha(fbx),fbx_relpath=str(fbx.relative_to(OUT)))
    print('RAVEN_BB_SLEEVE',ident,json.dumps({k:v for k,v in results[ident].items() if k not in ('legacy_source_pose_cap_checks','torso_indices','candidate_cap_indices','candidate_sleeve_indices')}),flush=True)

for name,ptr in original_actions.items():
    require(bpy.data.actions.get(name) and bpy.data.actions[name].as_pointer()==ptr,('unexpected action mutation',name))
blend=OUT/'Pinewatch_Male_Enemies_RoundedSleeves_BB.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(blend))
require(sha(SOURCE)==source_hash,'source blend changed')
for path,h in {**protected,**replacements}.items():require(sha(PROJECT/path)==h,('production asset changed during run',path))
manifest=dict(version='RAVENWOOD_BB_SLEEVE_V1',base_commit=BASE_COMMIT,base_tree=BASE_TREE,source_blend=str(SOURCE.relative_to(PROJECT)),
              source_blend_sha256=source_hash,editable_candidate_sha256=sha(blend),actual_ay_screenshot_sha256=screens,
              protected_paths_sha256=protected,replaced_mesh_base_sha256=replacements,variants=results)
(OUT/'BB_Sleeve_Manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
print('RAVEN_BB_SLEEVE_ALL_READY',len(results),flush=True)
