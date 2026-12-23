"""Stage new tree silhouettes only; never writes game FBX or UAssets."""
from pathlib import Path
import ast

ROOT = Path(__file__).resolve().parent
study = (ROOT / 'Build_Canopy_BranchStudy.py').read_text(encoding='utf-8-sig')

def swap(text, old, new):
    assert text.count(old) == 1, old[:100]
    return text.replace(old, new, 1)

study = swap(study, "art=art/'Canopy_Branch_Study'", "art=art/'Canopy_Asymmetric_Candidates'")
study = swap(study, "('SM_Raven_Pine_01','SM_Shade_Spruce_01'):continue",
             "('SM_Raven_Pine_01','SM_Shade_Spruce_01','SM_Dead_Snag_01'):continue")
study = swap(study, "assert 12000<count<130000,(name,count)",
             """assert 800<count<125000,(name,count)
 assert o.location.length < .00001, (name, o.location)
 original = bpy.data.objects[name]
 assert [m.name for m in o.data.materials] == [m.name for m in original.data.materials], (name, "slot mismatch")
 assert 0.96 < o.dimensions.z/original.dimensions.z < 1.05, (name, "height mismatch")
 orig_xy = max(original.dimensions.x, original.dimensions.y)
 assert max(o.dimensions.x,o.dimensions.y) < orig_xy*1.50, (name, "bounds")""")
study = swap(study, " o.location.x=(idx-2)*12.0\n out.append", " out.append")
study = swap(study, " print('CANOPY_ASSET',out[-1],flush=True)", " print('CANOPY_ASSET',out[-1],flush=True)\n o.location.x=(idx-2)*14.0")

patch = r'''
change("return Vector((lean*t*t+.36*sin(t*7.1+phase)*t,.65*sin(t*4.7+phase)*t,h*t))", r"""crook = (1.14 if kind=='Pine' else .43 if kind=='Spruce' else .77) * sin(t*5.2) * t
  return Vector((lean*t*t+.36*sin(t*7.1+phase)*t+crook*cos(phase),
                 .65*sin(t*4.7+phase)*t+crook*sin(phase),h*t))""")
change("count=rng.choice([1,1,2]); shape=(1-t)*1.45", "count=rng.choice([1,1,1,2]); shape=(1-t)*1.35")
change("a=phase+i*2.399+j*2*pi/count+rng.uniform(-.22,.22)", r"""fan = .68*sin(i*.86+phase) + .29*sin(i*2.33)
   a=phase+i*2.399+j*2*pi/count+fan+rng.uniform(-.42,.42)
   # Split pine into several unequal fans; preserve alternating empty vertical bands.
   if kind=='Pine' and (i in (2,3,7,8,12) or (j>0 and i in (0,5,10,14))):
    continue
   # Two irregular openings in the spruce skirt, not a uniform spiral.
   if kind=='Spruce' and i < 13 and cos(a-phase-.65) < -.47 and i not in (2,6,9,12):
    continue
   if dead and i in (1,2,6,10,11,15):
    continue""")
change("L=spread*shape*rng.uniform(.76,1.24)*(1+.14*cos(a-phase))", r"""sun = cos(a-phase-.44-.32*sin(i*.44))
   bias = (1.0+.37*sun) if kind=='Pine' else (1.0+.28*sun if dense else .86+.28*sun)
   if kind=='Spruce' and i < 6 and sun>.18:
    bias *= 1.12
   L=spread*shape*rng.uniform(.72,1.19)*bias""")
'''
key="trees=bpy.data.collections.new"
study=swap(study,key,patch+"\n"+key)
ast.parse(study, filename="expanded_asymmetric_candidate.py")
exec(compile(study, str(ROOT / 'Expanded_Asymmetric_Candidate.py'), 'exec'))
