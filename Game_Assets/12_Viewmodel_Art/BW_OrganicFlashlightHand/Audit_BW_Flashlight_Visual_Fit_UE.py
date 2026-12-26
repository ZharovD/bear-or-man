"""Read-only diagnostic of cosmetic hand surface vs actual existing R18 flashlight external render surface.
Only game view art, no world spawn, physics, collision or other item data. Does not save any asset.
The flashlight barrel's outside radial envelope is approximated by actual intersected triangle slices.
"""
from pathlib import Path
import math,hashlib,json
import unreal as u
P=Path(__file__).resolve().parent
content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
original='/Game/Ravenwood/Props/SM_R18_Flashlight';old='/Game/Ravenwood/ReferenceArt/HandsBS/SM_BS_Hands_Flashlight';candidate='/Game/Ravenwood/ReferenceArt/HandsBS/SM_BW_Hands_FlashlightOrganic'
receipt=json.loads((P/'UE_BW_FlashlightHand_Receipt.json').read_text(encoding='utf-8'))
assert receipt['new_hashes'][candidate]==sha(content/(candidate[6:]+'.uasset'))
assert receipt['protected_hashes'][original]==sha(content/(original[6:]+'.uasset'))=='be538043b19eb624dec8a65737416c4ec5df43b3887d777ff5f0510160301b34'
assert receipt['protected_hashes'][old]==sha(content/(old[6:]+'.uasset'))=='5efadda9b926d293d1873f40d4bec44c1c9bc9bbc7b23172495879f2502d8d4f'
prior=P.parent/'BS_Hands_Audit'/'BS_Flashlight_Visual_Fit.json';assert sha(prior)=='077eba5f2516f3e7f5e50c1954b0fe39cb6fdb5e574fee261573727be0032aaa'
prior_report=json.loads(prior.read_text())
assert sha(content.parent/'Source/Bear_or_man/Flashlight.cpp')=='c3131b94c309640b686a7feb414915ca4ad4a1958724f6e04ecb0176fedb183d'
def clean():assert not u.EditorLoadingAndSavingUtils.get_dirty_content_packages() and not u.EditorLoadingAndSavingUtils.get_dirty_map_packages()
clean()
r=u.EditorAssetLibrary.load_asset(original);h=u.EditorAssetLibrary.load_asset(candidate);o_mesh=u.EditorAssetLibrary.load_asset(old);assert all(isinstance(t,u.StaticMesh) for t in (r,h,o_mesh))
bounds=r.get_bounds();o,e=bounds.origin,bounds.box_extent
# Exactly the existing decorative component's yaw branch, no changes.
yaw=(-90 if o.y<=0 else 90) if e.y>e.x else 180 if o.x>0 else 0
a=math.radians(yaw);C=math.cos(a);S=math.sin(a)
def rotate(v):return (v.x*C-v.y*S,v.x*S+v.y*C,v.z)
tris=[]
for i in range(r.get_num_sections(0)):
    v,ind,*_=u.ProceduralMeshLibrary.get_section_from_static_mesh(r,0,i)
    assert v and ind
    vs=[rotate(x) for x in v]
    tris.extend(tuple(vs[k] for k in ind[j:j+3]) for j in range(0,len(ind),3))
# Plane slices only in the actual visible hand contact zone; no assumption on render radius.
xs=[-7.5+i*.25 for i in range(40)]
angles=[2*math.pi*i/72 for i in range(72)]
radii=[]
for x in xs:
    seg=[]
    for tri in tris:
        if min(p[0] for p in tri)>x or max(p[0] for p in tri)<x:continue
        hits=[]
        for a,b in zip(tri,tri[1:]+tri[:1]):
            if (a[0]-x)*(b[0]-x)>0 or abs(b[0]-a[0])<1e-8:continue
            t=(x-a[0])/(b[0]-a[0]);hits.append((a[1]+(b[1]-a[1])*t,a[2]+(b[2]-a[2])*t))
        if len(hits)>=2:seg.append((hits[0],hits[1]))
    row=[]
    for a in angles:
        dy,dz=math.cos(a),math.sin(a);rs=[]
        for p,q in seg:
            vy,vz=q[0]-p[0],q[1]-p[1];den=dy*vz-dz*vy
            if abs(den)<1e-8:continue
            s=(p[0]*vz-p[1]*vy)/den;t=(p[0]*dz-p[1]*dy)/den
            if s>=0 and -.0001<=t<=1.0001:rs.append(s)
        row.append(max(rs,default=None) if rs else None)
    radii.append(row)
ed=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
def measure(mesh):
    matnames=[str(s.get_editor_property('imported_material_slot_name')) for s in mesh.get_editor_property('static_materials')]
    skinidx=[i for i in range(mesh.get_num_sections(0)) if matnames[ed.get_lod_material_slot(mesh,0,i)]=='LM_BS_HandSkin']
    assert len(skinidx)==1
    v,ind,*_=u.ProceduralMeshLibrary.get_section_from_static_mesh(mesh,0,skinidx[0])
    pts=set((round(p.x,4),round(p.y,4),round(p.z,4)) for p in v)
    depth=[];near=0
    for x,y,z in pts:
        if x<xs[0] or x>xs[-1]:continue
        ix=min(len(xs)-1,max(0,round((x-xs[0])/.25)));ia=round((math.atan2(z,y)%(2*math.pi))/(2*math.pi)*72)%72
        outer=radii[ix][ia]
        if outer is None:continue
        rad=math.hypot(y,z)
        if abs(outer-rad)<1.:near+=1
        if rad<outer:depth.append(outer-rad)
    sorteddepth=sorted(depth)
    return dict(skin_vertex_count=len(pts),contact_near_surface=near,contact_fraction=near/len(pts),inside_outer_envelope=len(depth),inside_gt_0p5cm=sum(x>.5 for x in depth),inside_gt_0p8cm=sum(x>.8 for x in depth),max_depth_cm=max(depth,default=0),p95_depth_cm=sorteddepth[int((len(sorteddepth)-1)*.95)] if sorteddepth else 0)
baseline=measure(o_mesh);organic=measure(h)
# Independently re-prove the old measured control; identical R18 envelope and
# exact existing mesh, no new visual prop geometry or gameplay assumptions.
assert baseline['skin_vertex_count']==prior_report['skin_vertex_count'] and baseline['contact_near_surface']==prior_report['contact_near_surface']
assert abs(baseline['max_depth_cm']-prior_report['max_depth_cm'])<.005 and baseline['inside_gt_0p5cm']==prior_report['inside_gt_0p5cm']
passed=organic['inside_gt_0p5cm']==0 and organic['max_depth_cm']<=.50 and organic['p95_depth_cm']<=baseline['p95_depth_cm']+.10 and organic['contact_fraction']>=.25
audit=dict(version='BW_FLASHLIGHT_VISUAL_PROFILE_V1',actual_flashlight_yaw=yaw,triangles=len(tris),
  radii_minmax_cm=[min(x for row in radii for x in row if x is not None),max(x for row in radii for x in row if x is not None)],
  original_control=baseline,organic_candidate=organic,approximate_envelope_pass=bool(passed),
  note='Same actual flashlight outer art envelope, approximate visual surface sampling. No collision/physics or gameplay conclusion. Judge final actual stills for any visible clipping or floating.')
clean();(P/'BW_Flashlight_Visual_Fit.json').write_text(json.dumps(audit,indent=2));u.log('RAVENWOOD_BW_FLASHLIGHT_PROFILE '+json.dumps(audit))
assert passed,('BW approximate outer visual envelope',audit)
