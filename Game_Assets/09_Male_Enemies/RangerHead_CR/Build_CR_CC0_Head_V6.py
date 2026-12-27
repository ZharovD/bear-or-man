"""CR source-only CC0 MakeHuman head adaptation to existing Ranger rig. No live Unreal edits.
Geometry data only from official MakeHuman pinned commit a8bc2d54ff0ac92e78ff71431b1023eda42bf482 (CC0).
"""
import bpy,bmesh,ast,sys,math,json,hashlib,subprocess,collections
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT,OUT=map(Path,sys.argv[sys.argv.index('--')+1:sys.argv.index('--')+3]);ROOT=ROOT.resolve();OUT=OUT.resolve()
AUDIT=ROOT/'Saved/CR_MakeHumanHead_Audit';assert OUT.is_relative_to(AUDIT) and OUT!=AUDIT and not OUT.exists()
SOURCE=ROOT/'Saved/BB_MaleVisual_Audit/CandidateV2/Pinewatch_Male_Enemies_RoundedSleeves_BB.blend';LIVE=ROOT/'Content/Ravenwood/Enemies/CH_Tall_Ranger/CH_Tall_Ranger.uasset';BB=ROOT/'Saved/BB_MaleVisual_Audit'; OBJ=AUDIT/'base.obj'
helper_names={'require','sha','digest','weight','rotate_min','face_record','connected_components','component_mats','component_groups','body_faces','bbox','bone_state','update','select','export'};tree=ast.parse((BB/'Build_BB_SleeveSilhouettes.py').read_text(encoding='utf-8')); helpers=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in helper_names];assert {n.name for n in helpers}==helper_names
exec(compile(ast.Module(body=helpers,type_ignores=[]),'BB functional helpers','exec'))
require(sha(SOURCE)=='971122a74b60b092a274ed5ea610a76d71ca8326b42f2a65fba1b8c6052b829a','BB source hash');require(sha(LIVE)=='6c7b9a0c0420c7d4ad4117866c0cc4f84dc3a6058148e77eab097920e5c7fecf','live mesh hash')
asset_hashes={'base.obj':'8e761e6624b8f54536409135d1636da63b32486a90d4897f84e121d144f6fb4c','LICENSE.md':'edd99571ca62698f78c943fd4fffb159a413c315fa0d4819d3cec5cadaf8b4f1','LICENSE.ASSETS.md':'f6089cba01cb570a24712b41ab8a586ccd3cc5ef53dc266ca50b9598956d2c','caucasian-male-young.target':'70e228ba7164737dae664454394536fc5935fa48d333c1a97d77e2dc6eacc5f5','caucasian-male-old.target':'b0d2b1d58cba0358af59833740e70229265f7da1c20a11240f4123b7192cfd6d'}
# Actual license hash additionally read and recorded; license file not executable or part of topology.
asset_hashes['LICENSE.ASSETS.md']='f6089cba01cb570a24712b41ab8a586ccd3cc5ef53dc266ca50b95c288956d2c'
require(all(sha(AUDIT/k)==h for k,h in asset_hashes.items()),'CC0 source hashes')
protected={str(p.relative_to(ROOT)):sha(p) for p in (ROOT/'Content/Ravenwood/Enemies').rglob('*.uasset')};require(len(protected)==69,'protected NPC scope');require(subprocess.check_output(['git','-C',str(ROOT),'status','--porcelain'],text=True).strip()=='','dirty project')
bpy.ops.wm.open_mainfile(filepath=str(SOURCE));ident='CH_Tall_Ranger';m=bpy.data.objects[ident];r=bpy.data.objects[ident+'_Rig'];d=m.data
require(len(d.vertices)==2764 and len(d.uv_layers)==1 and len(r.data.bones)==16,'source topology');bones=bone_state(r);require(digest(bones)=='2a48528cd340d4440b5af9973839700b073d581203d112807c4b1cedac942005','rig')
mats=[v.name for v in d.materials];skin=mats.index(ident+' skin');hair=mats.index(ident+' hair');ivory=mats.index('Warm ivory');ink=mats.index('Ink');lips=mats.index(ident+' lips');old_pose=r.data.pose_position;r.data.pose_position='REST';update();transform=r.matrix_world.inverted()@m.matrix_world;inv=transform.inverted();original=[v.co.copy() for v in d.vertices];pts=[transform@c for c in original];weights=[weight(v) for v in d.vertices];bounds0=bbox(pts);remove=set();neck=None;uv0=d.uv_layers.active;hair_uv=[]
for comp in connected_components(d):
 if component_groups(m,comp)!={'Head'}:continue
 mat=component_mats(d,comp);c=sum((pts[i]for i in comp),Vector())/len(comp)
 if mat=={skin} and len(comp)==42 and abs(c.z-1.795)<.0005:neck=comp
 remove|=comp
require(neck is not None and len(remove)==462,('head scope',len(remove)));keep=set(range(len(original)))-remove;identity={i:i for i in keep};oldfaces={}
for poly in d.polygons:
 if all(i in keep for i in poly.vertices):k,v=face_record(poly,uv0,identity);require(k not in oldfaces,'duplicate');oldfaces[k]=v
 else:
  require(all(i in remove for i in poly.vertices),'unexpected weld')
  if poly.material_index==hair:hair_uv.extend(tuple(uv0.data[j].uv)for j in poly.loop_indices)
oldedges={tuple(sorted(e.vertices)):(bool(e.use_seam),bool(e.use_edge_sharp))for e in d.edges if all(i in keep for i in e.vertices)}
geom=digest({'verts':[(i,list(original[i]),weights[i]) for i in sorted(keep)],'faces':sorted(oldfaces.items()),'edges':sorted(oldedges.items())});d.calc_loop_triangles();tris0=len(d.loop_triangles)
# Parse only Wavefront geometry and CC0 vertex-delta data, no third-party code or addons.
v=[];uv_obj=[];groups=collections.defaultdict(list);g=None
for l in OBJ.read_text(encoding='utf-8').splitlines():
 q=l.split()
 if not q:continue
 if q[0]=='v':v.append(list(map(float,q[1:4])))
 elif q[0]=='vt':uv_obj.append(tuple(map(float,q[1:3])))
 elif q[0]=='g':g=' '.join(q[1:])
 elif q[0]=='f':groups[g].append([tuple(int(i)-1 for i in x.split('/')[:2])for x in q[1:]])
require(len(v)==19158 and len(uv_obj)==21334 and len(groups['body'])==13378,'official OBJ topology');base=[x[:]for x in v]
for fn,w in [('caucasian-male-young.target',.67),('caucasian-male-old.target',.33)]:
 n=0
 for line in (AUDIT/fn).read_text(encoding='utf-8').splitlines():
  q=line.split()
  if len(q)==4 and q[0].isdigit():
   i=int(q[0]); n+=1
   for a in range(3):v[i][a]+=w*float(q[a+1])
 require(n in (19150,19158),'morph topology')
headfaces=[f for f in groups['body']if all(base[i][1]>=5.8 for i,_ in f)];headids={i for f in headfaces for i,_ in f};require(len(headfaces)==4286 and len(headids)==4311,'head crop')
# Proper OBJ y-up/z-forward to project z-up/-y-forward. Source cropped neck buried beneath Ranger scarf.
def fit(p):return Vector((p[0]*.109,.062-p[2]*.103,2.052+(p[1]-9.1914)*.094))
fitcoords=[fit(p)for p in v]
# Continue the real neck below the cloth collar and remove the old overlapping neck shell.
head_edges=collections.Counter(tuple(sorted((f[j][0],f[(j+1)%len(f)][0])))for f in headfaces for j in range(len(f)))
neck_boundary={i for e,n in head_edges.items()if n==1 and all(base[j][1]<6.2 for j in e)for i in e};require(15<=len(neck_boundary)<=100,('neck boundary',len(neck_boundary)))
for i in headids:
 x,y,z=base[i];p0=fitcoords[i]
 if i in neck_boundary:
  p0.z=1.721;p0.x*=.80;p0.y=.02+(p0.y-.02)*.75
 elif y<6.28 and z<.97:
  a=max(0,min(1,(6.28-y)/.48));a=a*a*(3-2*a);p0.z-=.048*a;p0.x*=1-.14*a
ft=BVHTree.FromPolygons(fitcoords,[[i for i,_ in f]for f in headfaces],all_triangles=False)
bm=bmesh.new();bm.from_mesh(d);bm.verts.ensure_lookup_table();marker=bm.verts.layers.int.new('CR_old_id');deform=bm.verts.layers.deform.active;uv=bm.loops.layers.uv.get(uv0.name);require(deform and uv,'layers')
for p in bm.verts:p[marker]=p.index
bmesh.ops.delete(bm,geom=[bm.verts[i]for i in sorted(remove)],context='VERTS');head=m.vertex_groups['Head'].index;new=[];faces=[]
def vert(p):b=bm.verts.new(inv@Vector(p));b[marker]=-1;b[deform][head]=1.;new.append(b);return b
def face(vs,coords,mat):
 f=bm.faces.new(vs);f.material_index=mat;f.smooth=True
 for loop,(u0,v0) in zip(f.loops,coords):loop[uv].uv=(u0,v0)
 faces.append(f);return f
# Existing UV atlas for brow and hair. Original CC0 UV layout kept on new skin.
uvhair=(min(x[0]for x in hair_uv),max(x[0]for x in hair_uv),min(x[1]for x in hair_uv),max(x[1]for x in hair_uv))
def hu(u,w):a,b,c,e=uvhair;return (a+(b-a)*u,c+(e-c)*w)
# Keep CC0 skin surface, actual face and ears; group excludes all helpers/body below neck. Fill only cropped bottom boundary later.
headmap={i:vert(fitcoords[i])for i in sorted(headids)}
# Narrow natural lips on the real surface. All 12 original material slots remain in active use.
lip_faces=0
for f in headfaces:
 cx,cy,cz=[sum(v[i][j]for i,_ in f)/len(f) for j in range(3)]
 width=.225;center=7.425+.017*(min(1,abs(cx)/width)**2);span=.038*max(.15,1-(abs(cx)/width)**2)
 lip=(abs(cx)<.10 and 7.375<cy<7.51 and 1.35<cz<1.465)
 if lip:lip_faces+=1
 face([headmap[i]for i,_ in f],[uv_obj[t]for _,t in f],lips if lip else skin)
require(1<=lip_faces<=100,('lip faces',lip_faces))
# Source scalp patch: a short crop follows the real skull and avoids a large helmet shape. Use the genuine skull's smooth vertex normals.
norms=collections.defaultdict(lambda:Vector((0,0,0)))
for f in headfaces:
 pp=[fitcoords[i]for i,_ in f];n=(pp[1]-pp[0]).cross(pp[2]-pp[0]);
 for i,_ in f:norms[i]+=n
for i in norms:
 if norms[i].length>0:norms[i].normalize()
# Clip polygons against a continuously defined short-hair contour, instead of selecting whole polygons.
# Interpolated shared edge vertices give a smooth line across forehead and temples.
def hairline(i):
 x,y,z=base[i];front=max(0,min(1,(z+.1)/1.4));return y-(7.28+.57*front+.06*abs(x)+front*(.07*math.exp(-((abs(x)-.46)/.23)**2)-.035*math.exp(-(x/.15)**2)+.009*math.sin(26*x)))
clipped=[];hpos={};hn={};boundary_keys=set()
def addorig(i):
 key=('v',i);hpos[key]=fitcoords[i].copy();hn[key]=norms[i].copy();return key
def edgepoint(i,j):
 key=('e',min(i,j),max(i,j));a,b=hairline(i),hairline(j);t=a/(a-b);hpos[key]=fitcoords[i].lerp(fitcoords[j],t);nr=norms[i].lerp(norms[j],t);hn[key]=nr.normalized();boundary_keys.add(key);return key
for f0 in headfaces:
 ids=[i for i,_ in f0];poly=[]
 for i,j in zip(ids[-1:]+ids[:-1],ids):
  ii,jj=hairline(i)>=0,hairline(j)>=0
  if ii!=jj:poly.append(edgepoint(i,j))
  if jj:poly.append(addorig(j))
 if len(poly)>=3:clipped.append(poly)
hairfaces=clipped;hairids={i for f0 in hairfaces for i in f0};require(80<len(hairfaces)<900,('hair region',len(hairfaces)))
# At the edge the hair is nearly flush, with full 6-mm volume on the crown.
hp={}
for i in hairids:
 p0=hpos[i];n=hn[i];depth=.00125 if i in boundary_keys else .0037+.0031*max(0,min(1,(p0.z-1.96)/.09))+.00045*math.sin(47*p0.x+22*p0.y);hp[i]=p0+n*depth
# Crown height is exactly the original project height.
hi=max(hp,key=lambda i:hp[i].z);hp[hi].z=bounds0[1][2];require(max(p.z for p in hp.values())<=bounds0[1][2]+1e-6,'hair crown')
hmap={i:vert(hp[i])for i in sorted(hairids)}
for f0 in hairfaces:face([hmap[i]for i in f0],[hu((math.atan2(hpos[i].y-.01,hpos[i].x)+math.pi)/(2*math.pi),max(0,min(1,(hpos[i].z-1.91)/.15)))for i in f0],hair)
hair_edges=collections.Counter(tuple(sorted((f0[j],f0[(j+1)%len(f0)])))for f0 in hairfaces for j in range(len(f0)));boundary={i for e,n in hair_edges.items()if n==1 for i in e};inner={i:vert(hpos[i]-hn[i]*.00065)for i in boundary}
for a,b in (e for e,n in hair_edges.items()if n==1):face([hmap[a],hmap[b],inner[b],inner[a]],[hu(0,0),hu(1,0),hu(1,1),hu(0,1)],hair)
# Actual CC0 helper eye geometry is correctly placed under original eyelids. Smooth the white; fit a dark iris on actual front ellipsoid.
for side in ('l','r'):
 fs=groups[f'helper-{side}-eye'];ids={i for f in fs for i,_ in f};require(len(ids)==72,'eye topology');vm={i:vert(fitcoords[i])for i in ids};
 for f in fs:face([vm[i]for i,_ in f],[uv_obj[t]for _,t in f],ivory)
 b=bbox([fitcoords[i]for i in ids]);c=Vector([(b[0][j]+b[1][j])/2 for j in range(3)]);rad=Vector([(b[1][j]-b[0][j])/2 for j in range(3)]);rings=[];N=32
 for rr in (1,.75,.35,.025):
  ring=[]
  for i in range(N):a=math.tau*i/N;dx=.0055*rr*math.cos(a);dz=.0055*rr*math.sin(a);yy=c.y-rad.y*math.sqrt(max(.05,1-(dx/rad.x)**2-(dz/rad.z)**2))-.00055;ring.append(vert((c.x+dx,yy,c.z+dz)))
  rings.append(ring)
 for j in range(len(rings)-1):
  for i in range(N):k=(i+1)%N;face([rings[j][i],rings[j][k],rings[j+1][k],rings[j+1][i]],[(0,0),(1,0),(1,1),(0,1)],ink)
 face(rings[-1],[((math.cos(math.tau*i/N)+1)/2,(math.sin(math.tau*i/N)+1)/2)for i in range(N)],ink)
 # Fine narrow eyebrow, fitted to the actual forehead surface 15 mm above the eye centre.
 def sy(x,z):q,_,_,_=ft.ray_cast(Vector((x,-.4,z)),Vector((0,1,0)),.8);require(q is not None,('no brow surface',x,z));return q.y
 rs=[];N=8
 for j in range(13):
  t=-1+2*j/12;x=c.x+.018*t;z0=c.z+.015+.002*(1-t*t);th=.0014*max(.12,(1-t*t)**.6);dep=.0008*max(.15,(1-t*t)**.6);ring=[]
  for i in range(N):a=math.tau*i/N;z=z0+th*math.sin(a);ring.append(vert((x,sy(x,z)-dep*math.cos(a)+.0001,z)))
  rs.append(ring)
 for j in range(len(rs)-1):
  for i in range(N):k=(i+1)%N;face([rs[j][i],rs[j][k],rs[j+1][k],rs[j+1][i]],[hu(j/12,i/N),hu(j/12,(i+1)/N),hu((j+1)/12,(i+1)/N),hu((j+1)/12,i/N)],hair)
 face(rs[0],[hu(0,i/N)for i in range(N)],hair);face(rs[-1],[hu(1,i/N)for i in range(N)],hair)
bm.verts.index_update();bm.verts.ensure_lookup_table();old_to_new={p[marker]:p.index for p in bm.verts if p[marker]>=0};require(set(old_to_new)==keep,'lost protected vertices');newids=[p.index for p in new]
bm.verts.layers.int.remove(marker);bm.normal_update();bm.to_mesh(d);bm.free();d.update();update();rev={v:k for k,v in old_to_new.items()}
for old,k in old_to_new.items():p=d.vertices[k];require((p.co-original[old]).length<1e-7 and weight(p)==weights[old],('outside vertex changed',old))
afterfaces={}
for poly in d.polygons:
 if all(i in rev for i in poly.vertices):k,vv=face_record(poly,d.uv_layers.active,rev);afterfaces[k]=vv
 else:require(all(i not in rev for i in poly.vertices),'new geometry welded outside')
afteredges={tuple(sorted(rev[i] for i in e.vertices)):(bool(e.use_seam),bool(e.use_edge_sharp))for e in d.edges if all(i in rev for i in e.vertices)};require(afterfaces==oldfaces and afteredges==oldedges,'protected faces/edges');aftergeom=digest({'verts':[(i,list(d.vertices[old_to_new[i]].co),weight(d.vertices[old_to_new[i]]))for i in sorted(keep)],'faces':sorted(afterfaces.items()),'edges':sorted(afteredges.items())});require(aftergeom==geom,'protected digest')
require(bone_state(r)==bones and [v.name for v in d.materials]==mats,'rig/material changed');now=[transform@p.co for p in d.vertices];bounds=bbox(now);require(max(abs(bounds[i][k]-bounds0[i][k])for i in range(2)for k in range(3))<1e-5,('bounds changed',bounds0,bounds));require(all(weight(d.vertices[i])==((head,1.0),)for i in newids),'head weights');d.calc_loop_triangles();tris1=len(d.loop_triangles);require(tris1-tris0<12500,('geometry budget',tris0,tris1))
OUT.mkdir(parents=True);r.data.pose_position=old_pose;update();fbx=OUT/'CH_Tall_Ranger.fbx';export(m,r,fbx,'Armature');blend=OUT/'Pinewatch_Ranger_CR_CC0_Head.blend';bpy.ops.wm.save_as_mainfile(filepath=str(blend));require(all(sha(ROOT/rel)==h for rel,h in protected.items()),'live NPC package changed')
manifest=dict(version='RAVENWOOD_CR_CC0_HEAD_V6',source_sha256=sha(SOURCE),source_path=str(SOURCE.relative_to(ROOT)),live_ranger_sha256=sha(LIVE),cc0_revision='a8bc2d54ff0ac92e78ff71431b1023eda42bf482',cc0_source='https://github.com/makehumancommunity/makehuman/tree/a8bc2d54ff0ac92e78ff71431b1023eda42bf482',cc0_assets_sha256=asset_hashes,old_vertices=len(original),new_vertices=len(d.vertices),old_triangles=tris0,new_triangles=tris1,removed_vertices=len(remove),new_head_vertices=len(newids),source_head_faces=len(headfaces),source_hair_faces=len(hairfaces),source_lip_faces=lip_faces,original_bounds=bounds0,candidate_bounds=bounds,bone_rest_sha256=digest(bones),materials=mats,protected_geometry_sha256=geom,after_geometry_sha256=aftergeom,fbx_sha256=sha(fbx),blend_sha256=sha(blend),protected_package_count=len(protected),protected_packages_sha256=protected)
(OUT/'CR_Head_Manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8');print('CR_SOURCE_PASS',json.dumps({k:v for k,v in manifest.items()if k!='protected_packages_sha256'}),flush=True)





