"""CV Traveler jacket body prototype. Replace only two chest pocket panels, preserving original coat cage after rejecting torso candidates. No live Unreal changes."""
import bpy,bmesh,ast,sys,math,json,hashlib,subprocess,collections
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT,OUT=map(Path,sys.argv[sys.argv.index('--')+1:sys.argv.index('--')+3]);ROOT=ROOT.resolve();OUT=OUT.resolve()
P=ROOT/'Saved/CV_CharacterBody_Audit';assert OUT.is_relative_to(P) and OUT!=P and not OUT.exists()
SOURCE=ROOT/'Game_Assets/09_Male_Enemies/TravelerHead_CT/CandidateV1/Pinewatch_Traveler_CT_CC0_Head.blend';LIVE=ROOT/'Content/Ravenwood/Enemies/CH_Average_Traveler/CH_Average_Traveler.uasset';BB=ROOT/'Saved/BB_MaleVisual_Audit'
helpers={'require','sha','digest','weight','rotate_min','face_record','connected_components','component_mats','component_groups','body_faces','bbox','bone_state','update','select','export'}
tree=ast.parse((BB/'Build_BB_SleeveSilhouettes.py').read_text(encoding='utf-8'));nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in helpers];assert {n.name for n in nodes}==helpers;exec(compile(ast.Module(body=nodes,type_ignores=[]),'BB helpers','exec'))
require(sha(SOURCE)=='220fcf67b3386c9831aa5d6fbc6a2afea8201ceb8bbad4accc55dd6352de8d4c','accepted CT source');require(sha(LIVE)=='3b90ff234dbfdeaf908070b10b0e4d129b6f604224297221fdb4e6a84fc47f1e','accepted CT live')
protected={str(p.relative_to(ROOT)):sha(p) for p in (ROOT/'Content/Ravenwood/Enemies').rglob('*.uasset')};require(len(protected)==69,'protected 69 scope');require(subprocess.check_output(['git','-C',str(ROOT),'status','--porcelain'],text=True).strip()=='','dirty project')
bpy.ops.wm.open_mainfile(filepath=str(SOURCE));ident='CH_Average_Traveler';m=bpy.data.objects[ident];r=bpy.data.objects[ident+'_Rig'];d=m.data;require(len(d.vertices)==7437 and len(d.uv_layers)==1 and len(r.data.bones)==16,'source topology')
bones=bone_state(r);mats=[v.name for v in d.materials];jacket=mats.index(ident+' jacket');old_pose=r.data.pose_position;r.data.pose_position='REST';update();X=r.matrix_world.inverted()@m.matrix_world;inv=X.inverted();original=[v.co.copy()for v in d.vertices];pts=[X@v for v in original];weights=[weight(v)for v in d.vertices];bounds0=bbox(pts);uv0=d.uv_layers.active;torso=set(range(60));audit=json.loads((P/'CV_BodyComponents.json').read_text(encoding='utf-8'))[ident]['components'];pockets=[a for a in audit if a['first'] in (1200,1224,1248,1272)];require(len(pockets)==4 and all(c['vertices']==24 and c['groups']=={'Spine':24} for c in pockets),'pocket identity');remove={i for c in pockets for i in c['indices']};keep=set(range(len(pts)))-remove
require(torso in [set(c)for c in connected_components(d)] and component_mats(d,torso)=={jacket} and component_groups(m,torso)=={'Pelvis','Spine'} and len(remove)==96,'torso/pocket component identity')
oldfaces={};torso_faces={}
for f in d.polygons:
 if all(i in keep for i in f.vertices):k,v=face_record(f,uv0,{i:i for i in keep});oldfaces[k]=v
 else:
  require(all(i in remove for i in f.vertices),'unexpected torso weld')
  if all(i in torso for i in f.vertices):torso_faces[frozenset(f.vertices)]={i:tuple(uv0.data[l].uv)for i,l in zip(f.vertices,f.loop_indices)}
oldedges={tuple(sorted(e.vertices)):(bool(e.use_seam),bool(e.use_edge_sharp))for e in d.edges if all(i in keep for i in e.vertices)}
geom=digest({'verts':[(i,list(original[i]),weights[i]) for i in sorted(keep)],'faces':sorted(oldfaces.items()),'edges':sorted(oldedges.items())});d.calc_loop_triangles();tris0=len(d.loop_triangles)
ring=[]
for k in range(5):
 q=pts[k*12:(k+1)*12];z=sum(v.z for v in q)/12;require(max(abs(v.z-z)for v in q)<1e-6,'ring flat')
 ry=(max(v.y for v in q)-min(v.y for v in q))*.5;cy=(max(v.y for v in q)+min(v.y for v in q))*.5;rx=max(v.x for v in q)
 require(all(weights[k*12+i]==weights[k*12]for i in range(12)),'ring weights uniform')
 ring.append((z,rx,ry,cy,dict(weights[k*12])))
require(len(torso_faces)==0,'original torso is protected');torso_polygons=[tuple(f.vertices)for f in d.polygons if all(i in torso for i in f.vertices)];require(len(torso_polygons)==50,'exact original torso')
bm=bmesh.new();bm.from_mesh(d);bm.verts.ensure_lookup_table();mark=bm.verts.layers.int.new('CV_old_id');deform=bm.verts.layers.deform.active;uv=bm.loops.layers.uv.get(uv0.name);require(deform and uv,'layers')
for v in bm.verts:v[mark]=v.index
bmesh.ops.delete(bm,geom=[bm.verts[i]for i in sorted(remove)],context='VERTS')
def lerp(a,b,t):return a+(b-a)*t
def smoothstep(a,b,x):
 t=max(0.,min(1.,(x-a)/(b-a)));return t*t*(3-2*t)
N=36;sub=[3,20,3,3];spec=[(k,i/n)for k,n in enumerate(sub)for i in range(n)]+[(3,1.)];new=[]
def uv2(a,b,t):return (lerp(a[0],b[0],t),lerp(a[1],b[1],t))
def shape(k,t,u):
 z,rx,ry,cy=[lerp(ring[k][i],ring[k+1][i],t)for i in range(4)]
 a=math.tau*u/N;sector=(u%N)/(N/12);j=int(sector);s=sector-j
 old0=pts[k*12+j].lerp(pts[k*12+(j+1)%12],s);old1=pts[(k+1)*12+j].lerp(pts[(k+1)*12+(j+1)%12],s);old=old0.lerp(old1,t)
 radial=Vector((math.sin(a),-math.cos(a),0)); ell=Vector((rx*math.sin(a),cy-ry*math.cos(a),z))
 # Preserve attachment surface near shoulder, collar and lower hem; smoothly
 # round the long faceted coat sides, not chest pockets/buttons.
 env=smoothstep(.90,1.02,z)*(1-smoothstep(1.38,1.51,z))
 front=max(0.,math.cos(a));side=abs(math.sin(a));back=max(0.,-math.cos(a))
 roundmix=.68*env*(.35+.65*max(side,back));q=old.lerp(ell,roundmix)
 # Shallow, unequal cloth folds: waist compression, diagonal flank gathers,
 # broad fabric drape. Nothing near high collar/hood or fixed front hardware.
 frontmask=1-front*.88
 fold=(.0060*math.exp(-((z-(1.031+.020*math.sin(a*2+.55)))/.024)**2)-.0037*math.exp(-((z-(1.064+.021*math.sin(a*2+.55)))/.022)**2)+.0045*math.exp(-((z-(1.155-.038*math.sin(a+.3)))/.033)**2)-.0031*math.exp(-((z-(1.205-.028*math.sin(a+.3)))/.037)**2))
 fold=env*frontmask*fold + .0027*env*side*math.sin(a*3+z*10.0)
 q+=radial*fold
 return q,dict((g,lerp(ring[k][4].get(g,0.),ring[k+1][4].get(g,0.),t))for g in set(ring[k][4])|set(ring[k+1][4]))
def vtx(q,w):
 v=bm.verts.new(inv@Vector(q));v[mark]=-1;new.append(v)
 for g,x in w.items():
  if x>1e-8:v[deform][g]=x
 return v
def face(vs,coords,smooth=True):
 f=bm.faces.new(vs);f.material_index=jacket;f.smooth=smooth
 for l,v in zip(f.loops,coords):l[uv].uv=v
 return f
torso_count=0;surface=BVHTree.FromPolygons(pts,torso_polygons)
def front_y(x,z):
 q,n,i,dist=surface.ray_cast(Vector((x,-.55,z)),Vector((0,1,0)),.55)
 require(q is not None,('no torso surface',x,z));return q.y
trim=mats.index(ident+' trim');brass=mats.index('Old brass');spine=m.vertex_groups['Spine'].index
# Reuse UV chart range from actual original pocket materials. This is
# decorative cloth and seams only, with no new materials or rig.
uvranges={}
for mid in (trim,jacket,brass):
 coords=[tuple(uv0.data[l].uv)for f in d.polygons if f.material_index==mid and (all(i in remove for i in f.vertices) or mid in (brass,jacket))for l in f.loop_indices]
 require(coords,('missing cloth chart',mid))
 uvranges[mid]=(min(v[0]for v in coords),max(v[0]for v in coords),min(v[1]for v in coords),max(v[1]for v in coords))
def cloth_uv(mid,x,z,cx,cz,w,h):
 a,b,c,e=uvranges[mid];return (lerp(a,b,(x-cx)/w+.5),lerp(c,e,(z-cz)/h+.5))
def attachment_weights(z):
 # Exact same z-dependent Pelvis/Spine interpolation as the garment
 # surface. A cloth pocket is attached to the coat, not a rigid object
 # floating on a different skinning transform during running.
 k=next((k for k in range(4) if ring[k][0]<=z<=ring[k+1][0]),None);require(k is not None,('attachment z',z))
 t=(z-ring[k][0])/(ring[k+1][0]-ring[k][0])
 return {g:lerp(ring[k][4].get(g,0.),ring[k+1][4].get(g,0.),t)for g in set(ring[k][4])|set(ring[k+1][4])}
def panel(cx,cz,w,h,mid,depth,flap=False):
 # Rounded square parametrization and mostly even thickness avoid a
 # radial fan/diamond highlight. Sewn cloth rim stays buried in the coat.
 M=12;grid=[];tex=[]
 for j in range(M+1):
  v=-1+2*j/M;rr=[];uvlist=[]
  for i in range(M+1):
   u=-1+2*i/M
   x0=u*math.sqrt(1-.16*v*v)*w*.5*(1-.07*max(0.,-v));z0=v*math.sqrt(1-.13*u*u)*h*.5
   x=cx+x0+.0004*v;z=cz+z0
   fill=max(0.,(1-u*u)*(1-v*v));envelope=smoothstep(0,.42,fill)
   offset=-.0012+(depth+.0012)*envelope
   wrinkle=.00055*envelope*math.sin(5.2*u+3.1*v+cx*9)
   y=front_y(x,z)-offset-wrinkle
   if flap:y-=.0058
   rr.append(vtx((x,y,z),attachment_weights(z)));uvlist.append(cloth_uv(mid,x,z,cx,cz,w,h))
  grid.append(rr);tex.append(uvlist)
 for j in range(M):
  for i in range(M):
   f=face([grid[j][i],grid[j][i+1],grid[j+1][i+1],grid[j+1][i]],[tex[j][i],tex[j][i+1],tex[j+1][i+1],tex[j+1][i]]);f.material_index=mid
 border=[(0,i)for i in range(M+1)]+[(j,M)for j in range(1,M+1)]+[(M,i)for i in range(M-1,-1,-1)]+[(j,0)for j in range(M-1,0,-1)]
 f=face([grid[j][i]for j,i in reversed(border)],[tex[j][i]for j,i in reversed(border)],False);f.material_index=mid
def snap(cx,cz):
 M=16;rs=[];q=[]
 for radius,off in ((.0048,.012),(.0045,.014),(.0032,.015)):
  rr=[];uu=[]
  for i in range(M):
   a=math.tau*i/M;x=cx+radius*math.cos(a);z=cz+radius*math.sin(a);rr.append(vtx((x,front_y(x,z)-off,z),attachment_weights(z)));uu.append(cloth_uv(brass,x,z,cx,cz,.010,.010))
  rs.append(rr);q.append(uu)
 for j in range(len(rs)-1):
  for i in range(M):
   k=(i+1)%M;f=face([rs[j][i],rs[j][k],rs[j+1][k],rs[j+1][i]],[q[j][i],q[j][k],q[j+1][k],q[j+1][i]]);f.material_index=brass
 f=face(rs[-1],q[-1]);f.material_index=brass
 f=face(list(reversed(rs[0])),list(reversed(q[0])),False);f.material_index=brass
for cx in (-.103,.103):
 panel(cx,1.389,.091,.100,trim,.008)
 panel(cx,1.428,.094,.032,jacket,.0042,True)
 snap(cx,1.423)
pocket_count=len(new)-torso_count
bm.verts.index_update();bm.verts.ensure_lookup_table();old_to_new={v[mark]:v.index for v in bm.verts if v[mark]>=0};require(set(old_to_new)==keep,'outside vertices lost');newids=[v.index for v in new]
bm.verts.layers.int.remove(mark);bm.normal_update();bm.to_mesh(d);bm.free();d.update();update();rev={v:k for k,v in old_to_new.items()}
for i,k in old_to_new.items():v=d.vertices[k];require((v.co-original[i]).length<1e-7 and weight(v)==weights[i],('outside vertex changed',i))
afterfaces={}
for f in d.polygons:
 if all(i in rev for i in f.vertices):k,v=face_record(f,d.uv_layers.active,rev);afterfaces[k]=v
 else:require(all(i not in rev for i in f.vertices),'unexpected weld')
afteredges={tuple(sorted(rev[i]for i in e.vertices)):(bool(e.use_seam),bool(e.use_edge_sharp))for e in d.edges if all(i in rev for i in e.vertices)}
aftergeom=digest({'verts':[(i,list(d.vertices[old_to_new[i]].co),weight(d.vertices[old_to_new[i]]))for i in sorted(keep)],'faces':sorted(afterfaces.items()),'edges':sorted(afteredges.items())})
require(afterfaces==oldfaces and afteredges==oldedges and aftergeom==geom,'protected body/head geometry changed')
require(bone_state(r)==bones and [v.name for v in d.materials]==mats,'rig/material changed')
require(all(abs(sum(g.weight for g in d.vertices[i].groups)-1)<1e-5 for i in newids),'weights normalized')
now=[X@v.co for v in d.vertices];bounds=bbox(now);require(max(abs(bounds[k][j]-bounds0[k][j])for k in range(2)for j in range(3))<1e-5,'global bounds changed');d.calc_loop_triangles();tris1=len(d.loop_triangles);require(tris1-tris0<1800,('geometry budget',tris0,tris1))
OUT.mkdir(parents=True);r.data.pose_position=old_pose;update();fbx=OUT/'CH_Average_Traveler.fbx';export(m,r,fbx,'Armature.002');blend=OUT/'Pinewatch_Traveler_CV_Jacket.blend';bpy.ops.wm.save_as_mainfile(filepath=str(blend));require(all(sha(ROOT/f)==h for f,h in protected.items()),'live packages changed')
audit=json.loads((P/'CV_BodyComponents.json').read_text(encoding='utf-8'))[ident]['components'];mapped={str(c['first']):[old_to_new[i]for i in c['indices']]for c in audit if c['first'] not in (1200,1224,1248,1272)}
manifest=dict(version='RAVENWOOD_CV_JACKET_POCKETS_V5',source_sha256=sha(SOURCE),source_path=str(SOURCE.relative_to(ROOT)),live_traveler_sha256=sha(LIVE),old_vertices=len(original),new_vertices=len(d.vertices),old_triangles=tris0,new_triangles=tris1,removed_vertices=len(remove),jacket_vertices=60,jacket_indices=[old_to_new[i]for i in range(60)],pocket_vertices=pocket_count,pocket_indices=newids[torso_count:],protected_component_indices=mapped,original_bounds=bounds0,candidate_bounds=bounds,bone_rest_sha256=digest(bones),materials=mats,protected_geometry_sha256=geom,after_geometry_sha256=aftergeom,fbx_sha256=sha(fbx),blend_sha256=sha(blend),protected_packages_sha256=protected)
(OUT/'CV_Jacket_Manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8');print('CV_JACKET_SOURCE_PASS',len(original),len(d.vertices),tris0,tris1,geom,flush=True)
