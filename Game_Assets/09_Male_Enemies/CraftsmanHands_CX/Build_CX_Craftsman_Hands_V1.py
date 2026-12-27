"""CW anatomical relaxed NPC hands from local pinned CC0 source. Nonfunctional cosmetic game art only."""
import bpy,bmesh,ast,sys,math,json,hashlib,subprocess,collections
from pathlib import Path
from mathutils import Vector
ROOT,OUT=map(Path,sys.argv[sys.argv.index('--')+1:sys.argv.index('--')+3]);ROOT=ROOT.resolve();OUT=OUT.resolve()
P=ROOT/'Saved/CX_CraftsmanHand_Audit';assert OUT.is_relative_to(P) and OUT!=P and not OUT.exists()
SOURCE=ROOT/'Game_Assets/09_Male_Enemies/CraftsmanHead_CS/CandidateV4/Pinewatch_Craftsman_CS_CC0_Head.blend';LIVE=ROOT/'Content/Ravenwood/Enemies/CH_Broad_Craftsman/CH_Broad_Craftsman.uasset';BB=ROOT/'Saved/BB_MaleVisual_Audit';CC0=ROOT/'Game_Assets/09_Male_Enemies/RangerHead_CR';OBJ=CC0/'base.obj'
helper_names={'require','sha','digest','weight','rotate_min','face_record','connected_components','component_mats','component_groups','body_faces','bbox','bone_state','update','select','export'}
tree=ast.parse((BB/'Build_BB_SleeveSilhouettes.py').read_text(encoding='utf-8')); helpers=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in helper_names];assert {n.name for n in helpers}==helper_names;exec(compile(ast.Module(body=helpers,type_ignores=[]),'BB functional helpers','exec'))
require(sha(SOURCE)=='e8ea2349aa8dd263f84d6a36058e57c2c9e817d1e9be134eb9ab479bf438f06f','accepted CS source');require(sha(LIVE)=='ab0aedbe06661e63cf0c0fdadf59cd809a4914e05bba0a716125847be9a76632','accepted CS live')
require(sha(OBJ)=='8e761e6624b8f54536409135d1636da63b32486a90d4897f84e121d144f6fb4c','CC0 source pinned')
protected={str(p.relative_to(ROOT)):sha(p)for p in (ROOT/'Content/Ravenwood/Enemies').rglob('*.uasset')};require(len(protected)==69,'protected 69 scope');require(subprocess.check_output(['git','-C',str(ROOT),'status','--porcelain'],text=True).strip()=='','dirty project')
bpy.ops.wm.open_mainfile(filepath=str(SOURCE));ident='CH_Broad_Craftsman';m=bpy.data.objects[ident];r=bpy.data.objects[ident+'_Rig'];d=m.data;require(len(d.vertices)==8317 and len(d.uv_layers)==1 and len(r.data.bones)==16,'source topology')
bones=bone_state(r);mats=[v.name for v in d.materials];skin=mats.index(ident+' skin');old_pose=r.data.pose_position;r.data.pose_position='REST';update();X=r.matrix_world.inverted()@m.matrix_world;inv=X.inverted();original=[v.co.copy()for v in d.vertices];pts=[X@v for v in original];weights=[weight(v)for v in d.vertices];bounds0=bbox(pts);uv0=d.uv_layers.active
cv=json.loads((ROOT/'Saved/CV_CharacterBody_Audit/CV_BodyComponents.json').read_text())[ident];assert cv['sha256']==sha(SOURCE) and cv['live_sha256']==sha(LIVE);oldcomps={str(c['first']):c['indices']for c in cv['components']};remove={i for k in ('690','732','996','1038')for i in oldcomps[k]};require(len(remove)==108,'old separate palm/thumb scope')
for i in remove:require({m.vertex_groups[g.group].name for g in d.vertices[i].groups}<= {'Hand_L','Hand_R'},('old hand weight',i))
keep=set(range(len(pts)))-remove;identity={i:i for i in keep};oldfaces={}
for f in d.polygons:
 if all(i in keep for i in f.vertices):k,v=face_record(f,uv0,identity);oldfaces[k]=v
 else:require(all(i in remove for i in f.vertices),'unexpected hand weld')
oldedges={tuple(sorted(e.vertices)):(bool(e.use_seam),bool(e.use_edge_sharp))for e in d.edges if all(i in keep for i in e.vertices)}
geom=digest({'verts':[(i,list(original[i]),weights[i])for i in sorted(keep)],'faces':sorted(oldfaces.items()),'edges':sorted(oldedges.items())});d.calc_loop_triangles();tris0=len(d.loop_triangles)
# Exact original source positions and UVs, no external content.
v=[];uv_obj=[];groups=collections.defaultdict(list);g=''
for l in OBJ.read_text().splitlines():
 a=l.split()
 if not a:continue
 if a[0]=='v':v.append(Vector(tuple(map(float,a[1:4]))))
 elif a[0]=='vt':uv_obj.append(tuple(map(float,a[1:3])))
 elif a[0]=='g':g=a[1]
 elif a[0]=='f':groups[g].append([tuple(int(i)-1 for i in x.split('/')[:2])for x in a[1:]])
joint=lambda k:sum((v[i]for i in {i for f in groups[k]for i,_ in f}),Vector())/len({i for f in groups[k]for i,_ in f})
def hand_source(side):
 s=1 if side=='r'else -1 # game's R is positive X, source r negative X
 source_sign=1 if side=='l'else -1
 tag=side.upper();bone=r.data.bones['Hand_'+tag];head=bone.head_local.copy();long=(bone.tail_local-head).normalized()
 w=joint(f'joint-{side}-hand');knuckles=[joint(f'joint-{side}-finger-{i}-1')for i in range(2,6)];u=(sum(knuckles,Vector())/4-w).normalized();wide=knuckles[0]-knuckles[-1];wide=(wide-u*wide.dot(u)).normalized();n=u.cross(wide).normalized()
 targetwide=Vector((-s*.76,-.65,0));targetwide=(targetwide-long*targetwide.dot(long)).normalized();targetnormal=long.cross(targetwide).normalized()
 fs=[f for f in groups['body']if all(source_sign*v[i].x>3.45 and (v[i]-w).dot(u)>-.2 for i,_ in f)];ids=sorted({i for f in fs for i,_ in f});require(len(ids)==1649 and len(fs)==1638,('CC0 hand region',side,len(ids),len(fs)))
 edges=collections.Counter(tuple(sorted((a[0],b[0])))for f in fs for a,b in zip(f,f[1:]+f[:1]));bd=[(a[0],b[0])for f in fs for a,b in zip(f,f[1:]+f[:1])if edges[tuple(sorted((a[0],b[0])))]==1];require(len(bd)==20,'wrist loop');nxt=dict(bd);require(len(nxt)==20 and len(set(nxt.values()))==20,'single closed loop')
 start=bd[0][0];order=[start]
 while nxt[order[-1]]!=start:order.append(nxt[order[-1]]);require(len(order)<=20,'wrist cycle')
 require(len(order)==20,'wrist cap');bdset=set(order);index={i:k for k,i in enumerate(ids)}
 positions=[]
 for i in ids:
  q=v[i]-w;a=q.dot(u);b=q.dot(wide);c=q.dot(n);a=-.20 if i in bdset else a
  positions.append(head+long*(a*.084)+targetwide*(b*.060)+targetnormal*(c*.056))
 polygons=[[index[i]for i,_ in f]for f in fs];tex=[[uv_obj[j]for i,j in f]for f in fs]
 polygons.append([index[i]for i in reversed(order)]);tex.append([(0.0,0.0)]*len(order))
 temp=bpy.data.meshes.new('CX_Temp_Hand_'+tag);temp.from_pydata(positions,[],polygons);temp.update();tuv=temp.uv_layers.new(name='UVMap')
 for f,uvs in zip(temp.polygons,tex):
  f.use_smooth=True
  for l,uvv in zip(f.loop_indices,uvs):tuv.data[l].uv=uvv
 ob=bpy.data.objects.new('CX_Temp_Hand_'+tag,temp);bpy.context.scene.collection.objects.link(ob);bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
 mod=ob.modifiers.new('CX_Preserve_Anatomy_Budget','DECIMATE');mod.decimate_type='COLLAPSE';mod.ratio=.55;mod.use_collapse_triangulate=True;bpy.ops.object.modifier_apply(modifier=mod.name);update();td=ob.data
 require(500<len(td.vertices)<1250,('hand decimation count',side,len(td.vertices)));co=[v.co.copy()for v in td.vertices]
 # Preserve original absolute X extent, wrist centre stays anchored. This
 # is purely artistic fit to the existing cuff/body/character bounds.
 desired=max(s*pts[i].x for i in remove if s*pts[i].x>0);amount=max(s*(q.x-head.x)for q in co);scale=(desired-s*head.x)/amount;require(.55<scale<1.6,('hand fit scale',side,scale))
 for q in co:q.x=head.x+(q.x-head.x)*scale
 faces1=[list(f.vertices)for f in td.polygons];uvs1=[[tuple(td.uv_layers.active.data[l].uv)for l in f.loop_indices]for f in td.polygons]
 result=dict(side=tag,originalRegionVertices=len(ids),originalRegionFaces=len(fs),vertices=len(co),faces=len(faces1),wristJoint=list(head),targetLong=list(long),targetWide=list(targetwide),scalingX=scale,bounds=bbox(co),desiredXExtent=desired)
 bpy.data.objects.remove(ob,do_unlink=True);return co,faces1,uvs1,result
hands=[hand_source(side)for side in ('l','r')]
bm=bmesh.new();bm.from_mesh(d);bm.verts.ensure_lookup_table();mark=bm.verts.layers.int.new('CX_old_id');deform=bm.verts.layers.deform.active;tuv=bm.loops.layers.uv.get(uv0.name);require(deform and tuv,'layers')
for p in bm.verts:p[mark]=p.index
bmesh.ops.delete(bm,geom=[bm.verts[i]for i in sorted(remove)],context='VERTS');new=[];newsets={}
for co,faces,uvs,record in hands:
 group=m.vertex_groups['Hand_'+record['side']].index;vm=[]
 for p in co:
  b=bm.verts.new(inv@p);b[mark]=-1;b[deform][group]=1.;vm.append(b);new.append(b)
 for f,coords in zip(faces,uvs,strict=True):
  p=bm.faces.new([vm[i]for i in f]);p.material_index=skin;p.smooth=True
  for l,uvv in zip(p.loops,coords,strict=True):l[tuv].uv=uvv
 newsets[record['side']]=vm
bm.verts.index_update();bm.verts.ensure_lookup_table();old_to_new={p[mark]:p.index for p in bm.verts if p[mark]>=0};require(set(old_to_new)==keep,'outside vertices lost');newids=[v.index for v in new];handindices={k:[v.index for v in a]for k,a in newsets.items()}
bm.verts.layers.int.remove(mark);bm.normal_update();bm.to_mesh(d);bm.free();d.update();update();rev={v:k for k,v in old_to_new.items()}
for i,k in old_to_new.items():p=d.vertices[k];require((p.co-original[i]).length<1e-7 and weight(p)==weights[i],('outside vertex changed',i))
afterfaces={}
for f in d.polygons:
 if all(i in rev for i in f.vertices):k,v=face_record(f,d.uv_layers.active,rev);afterfaces[k]=v
 else:require(all(i not in rev for i in f.vertices),'unexpected weld')
afteredges={tuple(sorted(rev[i]for i in e.vertices)):(bool(e.use_seam),bool(e.use_edge_sharp))for e in d.edges if all(i in rev for i in e.vertices)}
aftergeom=digest({'verts':[(i,list(d.vertices[old_to_new[i]].co),weight(d.vertices[old_to_new[i]]))for i in sorted(keep)],'faces':sorted(afterfaces.items()),'edges':sorted(afteredges.items())})
require(afterfaces==oldfaces and afteredges==oldedges and aftergeom==geom,'protected body/head geometry changed')
require(bone_state(r)==bones and [v.name for v in d.materials]==mats,'rig/material changed')
require(all(weight(d.vertices[i])==((m.vertex_groups['Hand_'+tag].index,1.0),)for tag,ids in handindices.items()for i in ids),'new rigid hand weights')
now=[X@p.co for p in d.vertices];bounds=bbox(now);require(max(abs(bounds[k][j]-bounds0[k][j])for k in range(2)for j in range(3))<1e-5,('global bounds changed',bounds0,bounds));d.calc_loop_triangles();tris1=len(d.loop_triangles);require(tris1-tris0<4500,('geometry budget',tris0,tris1))
OUT.mkdir(parents=True);r.data.pose_position=old_pose;update();fbx=OUT/'CH_Broad_Craftsman.fbx';export(m,r,fbx,'Armature.001');blend=OUT/'Pinewatch_Craftsman_CX_Hands.blend';bpy.ops.wm.save_as_mainfile(filepath=str(blend));require(all(sha(ROOT/f)==h for f,h in protected.items()),'live packages changed')
cuff_map={tag:[old_to_new[i]for i in oldcomps[k]]for tag,k in [('L','670'),('R','976')]};sleeve_map={tag:[old_to_new[i]for i in oldcomps[k]]for tag,k in [('L','630'),('R','3428')]}
manifest=dict(version='RAVENWOOD_CX_NPC_HANDS_V1',source_sha256=sha(SOURCE),source_path=str(SOURCE.relative_to(ROOT)),live_craftsman_sha256=sha(LIVE),cc0_revision='a8bc2d54ff0ac92e78ff71431b1023eda42bf482',cc0_source_sha256=sha(OBJ),old_vertices=len(original),new_vertices=len(d.vertices),old_triangles=tris0,new_triangles=tris1,removed_vertices=len(remove),new_hand_vertices=len(newids),new_hand_indices=handindices,protected_vertex_map=sorted(old_to_new.items()),old_hand_indices={tag:sorted(oldcomps[k1]+oldcomps[k2])for tag,k1,k2 in (("L","690","732"),("R","996","1038"))},cuff_indices=cuff_map,sleeve_indices=sleeve_map,hand_records=[h[3]for h in hands],original_bounds=bounds0,candidate_bounds=bounds,bone_rest_sha256=digest(bones),materials=mats,protected_geometry_sha256=geom,after_geometry_sha256=aftergeom,fbx_sha256=sha(fbx),blend_sha256=sha(blend),protected_packages_sha256=protected)
(OUT/'CX_Hands_Manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8');print('CX_SOURCE_PASS',len(original),len(d.vertices),tris0,tris1,geom,manifest['hand_records'],flush=True)
