"""CE read-only capture evidence: strict runtime parameters and matched physical depth; visual acceptance remains manual."""
from pathlib import Path
import re,sys,hashlib,json
from PIL import Image,ImageStat
Q=Path(__file__).resolve().parent;root=Q.parents[2];logs=root/'Saved/Logs';run=sys.argv[1]
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def get(lines,tag):return [l.split(tag,1)[1] for l in lines if tag in l]
def one(lines,tag):
 a=get(lines,tag);assert len(a)==1,(tag,len(a));return a[0]
def kv(s):return dict(re.findall(r'(\w+)=([^\s]+)',s))
def check_beams(rows,candidate,life):
 assert rows
 for r in rows:
  for k,v in dict(intensity='350.0',units='1',radius='3200.0',inner='5.00',outer='31.50',volumetric='1.800',shadows='1',spillIntensity='1.80',spillRadius='65.0').items():assert r[k]==v,(k,r)
  assert r['requested']==str(int(candidate)),r
  if r['applied']=='1':
   assert candidate and r['held']==r['local']==r['registered']=='1' and r['material']=='M_CE_NearBeamSoft' and r['fade']=='350.0' and r['disabled']=='1.000',r
  else:assert r['material']=='None' and r['fade']=='100000.0' and r['disabled']=='0.500',r
 on=[r for r in rows if r['phase']=='on' and r['working']=='1']
 off=[r for r in rows if r['phase']=='off' and r['working']=='0' and r['held']=='1']
 assert on and off and all(r['applied']==str(int(candidate)) and r['visible']=='1' and r['on']=='1' for r in on)
 assert all(r['visible']=='0' and r['on']=='0' for r in off)
 if life:
  assert any(r['phase']=='unequip' and r['applied']=='0' and r['held']=='0' and r['working']=='0' for r in rows)
  assert len(on)>=2
def roi(im,x,y,r=8):return round(ImageStat.Stat(im.convert('L').crop((x-r,y-r,x+r+1,y+r+1))).mean[0],3)
summary=[]
gate=(len(sys.argv)>2 and sys.argv[2]=="NearGate")
for seed in ((314159,) if gate else (314159,271828)):
 for kind in ((13,) if gate else ((13,1,3,10) if seed==314159 else (13,1,3))):
  pair=[]
  for state in ('Control','Candidate'):
   label=f'Capture{kind}_{seed}_{state}';path=logs/f'Ravenwood_CE_{label}_{run}.log';lines=path.read_text(errors='replace').splitlines()
   assert not re.search(r'Fatal error:|Assertion failed:|Ensure condition failed:|Failed to compile Material|Error compiling Material|LogShaderCompilers: Error:', '\n'.join(lines))
   pose=one(lines,'RAVENWOOD_CAPTURE kind=');view=one(lines,'RAVENWOOD_CE_DEPTH_VIEW ')
   depth=get(lines,'RAVENWOOD_CE_DEPTH ');assert len(depth)==12 and len({kv(d)['probe'] for d in depth})==12
   check_beams([kv(r)for r in get(lines,'RAVENWOOD_CE_BEAM ')],state=='Candidate',kind==13)
   if kind==13:assert kv(one(lines,'RAVENWOOD_CE_LIFECYCLE '))['pass']=='1'
   imgs={k:Q/f'{label}_{k}_{run}.png' for k in ('On','Off')}
   for p in imgs.values():assert Image.open(p).size==(1920,1080)
   pair.append((pose,view,depth,imgs))
  a,b=pair;assert a[:3]==b[:3],(seed,kind,'Actual pose, view or depth identity differs; investigate rather than claim matched evidence')
  rows=[]
  for d in a[2]:
   v=kv(d)
   if v['hit']!='1':continue
   x,y=map(int,v['px'].split(','))
   row=dict(depth=v['cm'],band=v['band'],pixel=(x,y),component=v['component'],mesh=v['mesh'])
   for phase in ('On','Off'):
    c=roi(Image.open(a[3][phase]),x,y);n=roi(Image.open(b[3][phase]),x,y)
    row[phase]=dict(control=c,candidate=n,delta=round(n-c,3))
   rows.append(row)
  summary.append(dict(seed=seed,kind=kind,pose=a[0],view=a[1],physical_depth=rows,sha={f'{state}_{phase}':sha(pair[i][3][phase])for i,state in enumerate(('control','candidate'))for phase in ('On','Off')}))
  print(f'CE_MATCH seed={seed} kind={kind} near={sum(r["band"]=="near" for r in rows)} far={sum(r["band"]=="far" for r in rows)}')
print(json.dumps(summary,indent=2))
print(('CE_NEAR_GATE_ANALYSIS_PASS' if gate else 'CE_CAPTURE_ANALYSIS_PASS')+' runtime and physical match only; evaluate near ROI, far readability, distant haze, off and actual stills manually.')
