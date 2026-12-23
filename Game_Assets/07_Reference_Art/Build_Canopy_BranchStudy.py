
import bpy, math, random, json, re
from math import sin,cos,pi
from mathutils import Vector
from pathlib import Path
art=Path(r'G:\Bear_or_man_UE59\Game_Assets\07_Reference_Art')
art.mkdir(exist_ok=True)
art=art/'Canopy_Branch_Study'; art.mkdir(exist_ok=True)
fb=art/'FBX'
fb.mkdir(exist_ok=True)
source=Path(r'C:\Users\user\Documents\Ravenwood_Trees_20261215\build_ravenwood.py')
base=Path(r'G:\Bear_or_man_UE59\Game_Assets\01_Ravenwood_Trees\Ravenwood_Trees.blend')
bpy.ops.wm.open_mainfile(filepath=str(base))
specmeta={}
for n,k in [('SM_Raven_Pine_01','Pine'),('SM_Shade_Spruce_01','Spruce'),('SM_Shade_Fir_01','Fir'),('SM_Dead_Snag_01','Deadwood')]:
 choices=[o for o in bpy.data.objects if o.type=='MESH' and o.name==n]
 assert len(choices)==1,(n,choices)
 specmeta[k]=list(choices[0].data.materials)
bm={k:specmeta[k][0] for k in ('Pine','Spruce','Deadwood')}
fm={k:specmeta[k][1] for k in ('Pine','Spruce','Fir')}
bpy.ops.wm.read_factory_settings(use_empty=True) if False else None
original=source.read_text(encoding="utf-8")
code=original[original.index('class Model:'):original.index('assets=[]; stats=[]')]
def change(a,b):
 global code
 assert code.count(a)==1,a[:110]
 code=code.replace(a,b,1)
change("rings=37 if dense else (17 if dead else 21)","rings=30 if dense else (18 if dead else 20)")
change("base=.22 if dense else (.30 if dead else .59)","base=(.26 if kind=='Spruce' else .31) if dense else (.30 if dead else .55)")
change("a=j*2.4; dr=Vector((cos(a),sin(a),0)); length=rng.uniform(.75,2.05)","a=j*2.4+rng.uniform(-.26,.32); dr=Vector((cos(a),sin(a),0)); length=rng.uniform(.37,1.43)")
change("r=max(.031,length*rng.uniform(.016,.036))","r=max(.024,length*rng.uniform(.019,.032))")
change("twig_count=(8 if kind=='Fir' else 7) if green else 3","twig_count=(7 if kind=='Fir' else 6) if green else (4 if length>1.1 else 2)")
change("if k%2==0 or not green: q.tube([c,c.lerp(ex,.55)+Vector((0,0,-.085)),ex],[r*(1-u)*.40,r*.11,.007],5,rng)",r'''if k%2==0 or not green or (green and k < 2):
     q.tube([c,c.lerp(ex,.56)+Vector((0,0,-.075)),ex],[r*(1-u)*.53,r*.15,.006],5,rng)
    if k==1 and length>1.8:
     tip=c.lerp(ex,.6)
     fork=tip+radial*(length*rng.uniform(.068,.135))+Vector((0,0,rng.uniform(-.12,.18)*wh))
     q.tube([tip,tip.lerp(fork,.48),fork],[r*.24,r*.12,.005],5,rng)''')
change(r'''shift=ex-c; cap=ex+shift*.16+radial*.07
     q.card(c,cap,shift.length*rng.uniform(.80,1.34),rng.uniform(-.53,.65))
     if k%2==1 or kind=='Fir':
      m=c.lerp(cap,rng.uniform(.31,.53)); e=cap+Vector((0,0,shift.length*rng.uniform(.12,.48)))
      q.card(m,e,shift.length*.87,rng.uniform(.72,1.67)*rng.choice([-1,1]))''',r'''shift=ex-c
     for a0,b0 in ((.27,.64),(.55,1.04)):
      st=c+shift*(a0+rng.uniform(-.07,.06))
      cap=c+shift*(b0+rng.uniform(-.05,.08))+radial*rng.uniform(.04,.18)*shift.length
      q.card(st,cap,shift.length*rng.uniform(.36,.59),rng.uniform(-.86,.89))
     if (k%3==0 and kind!='Pine') or (kind=='Pine' and k in (3,5)):
      m=c.lerp(ex,rng.uniform(.49,.69)); e=ex+Vector((0,0,shift.length*rng.uniform(.08,.27)))
      q.card(m,e,shift.length*.40,rng.uniform(.72,1.52)*rng.choice([-1,1]))''')
change("for u in [.31,.59,.79]:","for u in [.50,.78]:")
change("q.card(c,e,length*(.53-u*.29),rng.uniform(-.48,.65))","q.card(c,e,length*(.28-u*.18),rng.uniform(-.72,.82))")
change("for i in range(14 if dense else 18):","for i in range(16 if dense else 20):")
change("count=(5 if i%4==0 else 4) if dense else (3 if i%3==0 else 2)","count=(4 if i%5 in (0,1) else 3) if dense else (3 if i%4==0 else 2)")
change("if dead or rng.random()>.031:\n    treebough(zt,a,L,not dead)","if dead or rng.random()>(.12 if dense else .09):\n    leaf=rng.random()>(.12 if dense else .18)\n    treebough(zt,a,L,not dead and leaf)")
# Preserve branch hierarchy but separate the needles into terminal sprays.
change("rings=30 if dense else (18 if dead else 20)", "rings=25 if dense else (18 if dead else 17)")
change("base=(.26 if kind=='Spruce' else .31) if dense else (.30 if dead else .55)", "base=(.30 if kind=='Spruce' else .31) if dense else (.30 if dead else .59)")
change("q.tube(b,[r,r*.71,r*.40,.009],7 if green else 6,rng)", '''q.tube(b,[r*1.12,r*.79,r*.48,.014],7 if green else 6,rng)
  if length>1.3:
   tail=end+radial*(length*.055)+Vector((0,0,length*(.048 if dense else .022)))
   q.tube([b[2].lerp(end,.61),end,tail],[r*.22,r*.105,max(.005,r*.036)],5,rng)''')
change("if k%2==0 or not green or (green and k < 2):","if green or not green:")
change("shift.length*rng.uniform(.36,.59)","shift.length*rng.uniform(.27,.44)")
change("shift.length*.40","shift.length*.31")
change("for u in [.50,.78]:","for u in [.72]:")
change("length*(.28-u*.18)","length*(.21-u*.15)")
change("if dead or rng.random()>(.12 if dense else .09):","if dead or rng.random()>(.17 if dense else .13):")
change("leaf=rng.random()>(.12 if dense else .18)","leaf=rng.random()>(.17 if dense else .24)")
change("t=base+(.973-base)*(i+.35)/rings","t=base+(.973-base)*(i+.35)/rings + .007*sin(i*1.13+phase)")
trees=bpy.data.collections.new('Canopies — detailed'); bpy.context.scene.collection.children.link(trees)
exec(code,globals())
old_objects=[o for o in bpy.context.scene.objects]
out=[]
for idx,spec in enumerate(specs):
 name=spec[0]
 if name not in ('SM_Raven_Pine_01','SM_Shade_Spruce_01'):continue
 o,count=tree(name+'__BranchStudy',*spec[1:])
 assert 12000<count<130000,(name,count)
 bpy.ops.object.select_all(action='DESELECT')
 o.select_set(True);bpy.context.view_layer.objects.active=o
 path=fb/(name+'_Canopy_BranchStudy.fbx')
 bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={'MESH'},
     apply_unit_scale=True,axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',
     add_leaf_bones=False,path_mode='AUTO',bake_anim=False)
 o.location.x=(idx-2)*12.0
 out.append(dict(original=name,variant=name+'_Canopy_BranchStudy',triangles=count,height_m=o['Height_m'],bounds_m=list(o.dimensions),slots=[m.name for m in o.data.materials],pivot=list(o.location)))
 print('CANOPY_ASSET',out[-1],flush=True)
for old in old_objects:
 old.hide_render=True
 old.hide_viewport=True
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(art/'Ravenwood_Canopy_BranchStudy.blend'))
(art/'Canopies.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
