"""AZ: derive an explorable cabin from the verified timber source. No original overwrite."""
from pathlib import Path
import hashlib, json
root = Path(__file__).resolve().parents[3] if Path(__file__).resolve().parent.name == "OpenCabin" else Path(r"G:\Bear_or_man_UE59")
source = root / "Game_Assets/08_Rare_Landmarks/Build_Timber_UV_Variants.py"
import sys
out = Path(__file__).resolve().parent
if "--" in sys.argv:
    extra=sys.argv[sys.argv.index("--")+1:]
    assert len(extra)==1,"Pass one fresh output directory after --"
    out=Path(extra[0]).resolve()
assert not (out/"FBX/SM_Raven_AbandonedCabin_Open.fbx").exists()
assert not (out/"Ravenwood_OpenCabin.blend").exists()
out.mkdir(parents=True,exist_ok=True)
assert hashlib.sha256(source.read_bytes()).hexdigest().upper() == "1F017C8A503F66D5EE93AFF30DB364365157D7BC40F767833C3E5052B142C554"
s = source.read_text(encoding="utf-8-sig")
def one(old,new):
    global s
    assert s.count(old)==1, old
    s=s.replace(old,new,1)
one("P=Path(r'G:\\Bear_or_man_UE59\\Game_Assets\\08_Rare_Landmarks')/'Timber_UV_Variants'", "P=Path("+repr(str(out))+")")
one("maps=P.parent.parent/'04_Photoscans'", "maps=Path("+repr(str(root/"Game_Assets/04_Photoscans"))+")")
one("if side<0 and z<2.1:spans=", "if side<0 and z<2.55:spans=")
one("for i in range(7):\n x=-1.24+i*.154;bar(m,(x,-2.105,.10),(x+.024*sin(i),-2.105,2.13),.145,.080,1)", "# Door is missing; the ruined door planks lie against an interior rear wall.")
one("(-1.30,.08,2.27),(-.17,.08,2.27)", "(-1.30,.08,2.57),(-.17,.08,2.57)")
one("bar(m,(-1.33,-2.25,2.22),(-.13,-2.25,2.22),.15,.22,1)", "bar(m,(-1.33,-2.25,2.52),(-.13,-2.25,2.52),.15,.22,1)")
one("bar(m,(-1.46,-2.44,.18),(.05,-2.44,.17),.39,.18,2)", "# Two coherent entry treads at 22 and 45 cm; top tread meets floor.\nbar(m,(-1.43,-2.81,.15),(-.10,-2.81,.15),.40,.14,1)\nbar(m,(-1.43,-2.43,.38),(-.10,-2.43,.38),.40,.14,1)\n# Floor: individual aged boards, 45cm nominal walking surface.\nfor i in range(22):\n y=-2.10+i*.20; z=.39+.0015*sin(i*1.77)\n bar(m,(-2.70,y,z),(2.70,y,z),.199,.12,1)\n# Visible sleeper timbers beneath the raised wooden floor.\nfor x in (-2.45,0,2.45):bar(m,(x,-2.12,.20),(x,2.20,.20),.16,.24,1)\n# Narrow bench deep at rear right, no obstruction to the entry.\nbar(m,(1.05,1.66,.86),(2.48,1.66,.86),.44,.08,1)\nfor x in (1.13,2.38):\n for y in (1.51,1.81):bar(m,(x,y,.45),(x,y,.82),.075,.075,1)\n# Fallen door planks lean against the back wall, behind the bench.\nfor i in range(5):\n x=1.16+i*.18;bar(m,(x,1.91,.46),(x+.016*sin(i),2.02,1.75-.06*(i%2)),.145,.06,1)\n# Overhead rough tie beams; no full artificial ceiling.\nfor x in (-2.25,0,2.25):bar(m,(x,-2.1,2.95),(x,2.1,2.95),.12,.18,1)")
end="cabin,cc,mc=pack('SM_Raven_AbandonedCabin',m,[((0,0,1.46),(5.93,4.54,2.92))])"
assert s.count(end)==1
s=s[:s.index(end)]
s += '''
# No imported collision: runtime creates individual component boxes, never a solid cabin cube.
cabin,cc,mc=pack('SM_Raven_AbandonedCabin_Open',m,[])
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(P/'Ravenwood_OpenCabin.blend'))
(P/'OpenCabin.json').write_text(json.dumps(mc,indent=2),encoding='utf-8')
'''
exec(compile(s,str(source),"exec"))
