"""Original candidate: juvenile Norway-spruce silhouette for Ravenwood. No game asset writes.
Uses existing authored in-project bark/needle materials; no new texture or collision.
"""
import bpy,ast,hashlib,math,random,json
from pathlib import Path
from mathutils import Vector
from math import sin,cos,pi
ROOT=next(p for p in Path(__file__).resolve().parents if (p/'Bear_or_man.uproject').is_file());OUT=ROOT/'Saved/DA_JuvenileSpruce_Audit/CandidateV2';assert not OUT.exists();OUT.mkdir()
SOURCE=ROOT/'Game_Assets/01_Ravenwood_Trees/Ravenwood_Trees.blend';HELP=ROOT/'Game_Assets/07_Reference_Art/Spruce02_Refinement/Build_Spruce02_Drooping.py';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
mod=ast.parse(HELP.read_text(encoding='utf-8'));model=next(n for n in mod.body if isinstance(n,ast.ClassDef)and n.name=='Model');exec(compile(ast.Module(body=[model],type_ignores=[]),'existing project mesh helper','exec'))
bpy.ops.wm.open_mainfile(filepath=str(SOURCE));old=bpy.data.objects['SM_Shade_Spruce_02'];mats=list(old.data.materials);assert len(mats)==2
col=bpy.data.collections.new('DA juvenile spruce');bpy.context.scene.collection.children.link(col);q=Model();rng=random.Random(920138);height=2.06;phase=.55
# Thin slightly bent leader, branch-bearing lower trunk and root collar, not miniaturized adult.
def stem(t):return Vector((.094*t*t+.029*sin(t*7.4)*t,.049*sin(t*4.8+.35)*t,height*t))
pts=[stem(i/16)for i in range(17)];rs=[.0015+.026*(1-i/16)**.80+.009*math.exp(-i*.8)for i in range(17)];q.tube(pts,rs,10,rng,.13)
# Short lower bare twigs and missing branches introduce irregular, non-conical outline.
for k in range(7):
 t=.12+k*.030;a=phase+k*2.399;u=Vector((cos(a),sin(a),0));p=stem(t);l=rng.uniform(.09,.22);q.tube([p,p+u*l*.50+Vector((0,0,-.015)),p+u*l+Vector((0,0,.025))],[.008,.004,.0015],5,rng,.15)
# Six uneven whorls. Broad low/middle sprays, thinning to a natural leader at top.
branches=0;cards=0
for ring in range(9):
 t=.21+.083*ring+rng.uniform(-.019,.019);n=5 if ring in (0,1,3) else 4 if ring in (2,4,5,6) else 3
 for j in range(n):
  if (ring,j) in ((0,2),(3,1),(6,2)):continue
  a=phase+ring*2.399+j*2*pi/n+rng.uniform(-.23,.23);d=Vector((cos(a),sin(a),0));side=Vector((-sin(a),cos(a),0));p=stem(t+rng.uniform(-.009,.009));L=(.69*(1-ring/10)**.90+.035)*rng.uniform(.72,1.16);p2=p+d*L*.4+Vector((0,0,-L*.055));end=p+d*L+side*L*rng.uniform(-.14,.14)+Vector((0,0,L*rng.uniform(-.07,.19)));r=.003+L*.013
  q.tube([p,p2,p2.lerp(end,.53),end],[r,r*.72,r*.4,.0014],6,rng,.10);branches+=1
  for k in range(5):
   x=.18+k*.15;r0=p.lerp(end,x)+Vector((0,0,-L*.035*sin(pi*x)));width=L*(1-x)*rng.uniform(.42,.68)
   for sign in (-1,1):
    final=r0+side*width*sign+d*L*rng.uniform(.17,.30)*(1-x*.5)+Vector((0,0,width*rng.uniform(-.35,.48)))
    if k==0:q.tube([r0,r0.lerp(final,.53),final],[r*.32,r*.12,.001],5,rng,.09)
    delta=final-r0
    for a0,b0 in ((.04,.68),(.44,1.07),(.22,.91)):
     q.card(r0+delta*a0,r0+delta*b0,delta.length*rng.uniform(.47,.73),rng.choice([-1,1])*rng.uniform(.68,1.42) if a0!=.22 else rng.uniform(-.55,.55));cards+=1
  delta=end-p
  for a0,b0 in ((.42,.84),(.7,1.06),(.47,.97)):
   q.card(p+delta*a0,p+delta*b0,L*.22,rng.choice([-1,1])*rng.uniform(.72,1.42));cards+=1
# Live top leader with distinctly shorter narrow bundles.
for i in range(9):
 t=.91+i*.009;start=stem(t);a=phase+i*2.399;d=Vector((cos(a),sin(a),0));end=start+d*rng.uniform(.045,.13)+Vector((0,0,rng.uniform(.06,.12)));q.card(start,end,(end-start).length*.85,rng.choice([-1,1])*rng.uniform(.62,1.4));cards+=1
obj=q.obj('SM_Raven_JuvenileSpruce_DA',mats,col);obj.location=(0,0,0);d=obj.data;d.calc_loop_triangles();tris=len(d.loop_triangles);coords=[v.co for v in d.vertices];bounds=[[min(v[i]for v in coords)for i in range(3)],[max(v[i]for v in coords)for i in range(3)]]
assert 1.98<bounds[1][2]<2.23 and abs(bounds[0][2])<.07 and 1.0<max(bounds[1][i]-bounds[0][i]for i in (0,1))<2.0 and 3000<tris<11000,(bounds,tris)
assert len(d.uv_layers)==1 and len(d.materials)==2 and all(p.area>1e-10 for p in d.polygons)
# Source collection only; existing source is not modified on disk.
bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
fbx=OUT/'SM_Raven_JuvenileSpruce_DA.fbx';bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={'MESH'},apply_unit_scale=True,axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',add_leaf_bones=False,path_mode='AUTO',bake_anim=False)
# Remove unrelated scene objects in this isolated copy, then save authored candidate Blender file.
for other in list(bpy.data.objects):
 if other!=obj:bpy.data.objects.remove(other,do_unlink=True)
blend=OUT/'Ravenwood_JuvenileSpruce_DA.blend';bpy.ops.wm.save_as_mainfile(filepath=str(blend));json.dump(dict(source=str(SOURCE.relative_to(ROOT)),sourceSHA256=sha(SOURCE),existingHelper=str(HELP.relative_to(ROOT)),helperSHA256=sha(HELP),triangles=tris,vertices=len(d.vertices),bounds=bounds,materials=[m.name for m in mats],branches=branches,cards=cards,fbxSHA256=sha(fbx),blendSHA256=sha(blend)),open(OUT/'DA_Manifest.json','w'),indent=2);print('DA_SOURCE_PASS',tris,len(d.vertices),bounds,branches,cards,flush=True)


