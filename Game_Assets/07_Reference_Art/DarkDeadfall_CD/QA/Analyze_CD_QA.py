"""Read-only actual CD replay, regression and performance comparison. No game launch."""
from pathlib import Path
import re,sys,json,math
P=Path(__file__).resolve().parent;root=P.parents[2];logs=root/'Saved/Logs';run=sys.argv[1] if len(sys.argv)>1 else '20261226';mode=sys.argv[2] if len(sys.argv)>2 else 'CaptureProof'
assert re.fullmatch(r'[A-Za-z0-9_-]+',run)and mode in ('CaptureProof','CaptureExtra','Regression','Perf','All')
OLD='/Game/Ravenwood/Materials/M_Bark_Spruce.M_Bark_Spruce'
NEW='/Game/Ravenwood/ReferenceArt/DarkDeadfall_CD/M_CD_WeatheredSplinteredBark.M_CD_WeatheredSplinteredBark'
TARGET='/Game/Ravenwood/ForestFloor/Meshes/SM_Fallen_Pine_Splintered.SM_Fallen_Pine_Splintered'
def read(name,seed,state):
 p=logs/f'Ravenwood_CD_{name}_{seed}_{state}_{run}.log';s=p.read_text(encoding='utf-8-sig',errors='replace')
 assert not re.search(r'Fatal error:|Assertion failed:|Ensure condition failed:|Failed to compile Material|Error compiling Material|LogShaderCompilers: Error:',s,re.I),p
 return s
def rows(s,marker):return [line.split(marker,1)[1].strip()for line in s.splitlines() if marker in line]
def kv(s):return dict(re.findall(r'(\w+)=([^\s]+)',s))
def one(s,marker):
 v=rows(s,marker);assert len(v)==1,(marker,v);return v[0]
def exact(a,b,marker):
 aa=rows(a,marker);bb=rows(b,marker);assert aa and bb and sorted(set(aa))==sorted(set(bb)),marker
 return len(set(aa))
def batches(s,state):
 out={}
 for line in rows(s,'RAVENWOOD_CD_BATCH '):
  a=kv(line);k=int(a['index']);assert k not in out and a['count']==a['read'] and re.fullmatch(r'[0-9a-f]{8}',a['actualCRC'])
  slots=a['slots'].split(',');is_target=k==1 and a['mesh']==TARGET
  assert a['applied']==str(int(is_target and state=='Candidate')),(k,a)
  if is_target:
   assert a['complex']=='1' and len(slots)==4 and slots[0]==('M_CD_WeatheredSplinteredBark'if state=='Candidate'else'M_Bark_Spruce') and slots[1:]==['M_Floor_SplitWood','M_Bark_Deadwood','M_Floor_Moss'],a
   slots[0]='<proven bark variant>'
  else:assert 'M_CD_WeatheredSplinteredBark' not in slots
  if k==0:assert 'M_Raven_Windthrow_RootSoil' in slots
  a['slots']=slots;a.pop('applied');out[k]=a
 assert set(out)=={0,1,2} and int(out[1]['count'])>0
 return out
def common(a,b,what):
 keys=a.keys()&b.keys();assert keys,what
 for k in keys:assert a[k]==b[k],(what,k,a[k],b[k])
 return dict(shared=len(keys),leftOnly=len(a.keys()-b.keys()),rightOnly=len(b.keys()-a.keys()))
def cover(s):
 out={}
 for line in rows(s,'RAVENWOOD_COVER_CRC '):
  a=kv(line);k=(a['low'],a['size'],a['fast']);assert a['registered']=='1'and a['collision']=='0'
  if k in out:assert out[k]==a
  out[k]=a
 assert out
 return out
def point(line,key):
 m=re.search(r'\b'+key+r'=X=([-\d.]+) Y=([-\d.]+) Z=([-\d.]+)',line);assert m,(key,line)
 return tuple(float(x)for x in m.groups())
def ray_table(s,state):
 assert one(s,'RAVENWOOD_CD_REPLAY_RESULT ')=='seed=271828 ready=1 hits=12 eligible=10 sameInstance=10 pass=1'
 rays=rows(s,'RAVENWOOD_CD_REPLAY_RAY ');assert len(rays)==12
 out={}
 for line in rays:
  d=kv(line);i=int(d['probe']);assert i not in out and d['hit']=='1'and d['deproject']=='1'
  if i<10:
   assert d['eligible']=='1'and d['mesh']==TARGET and d['item']=='8'and d['section']=='0'and d['slot']=='0'and d['slotMatches']=='1'and d['complex']=='1'and d['instance']=='1'
   assert d['mat']==(OLD if state=='Control'else NEW)
   assert point(line,'instanceLocation')==(-3675.172,-169.243,-7.610)
  else:assert d['eligible']=='0'and d['mesh']=='none'
  out[i]=(d,point(line,'hitPoint'))
 return out
def match_rays(a,b,old):
 tables=[ray_table(a,'Control'),ray_table(b,'Candidate'),ray_table(old,'Control')]
 for i in range(12):
  ref,refp=tables[2][i]
  for t in tables[:2]:
   d,p=t[i]
   # Exact physical triangle/section/instance identity; hit-point sub-cm tolerance
   # is only for settled camera floating-point/physics, not target selection.
   for k in ('probe','px','mesh','component','actor','item','face','section','slot','slotMatches','complex','instance','eligible'):assert d[k]==ref[k],(i,k,d[k],ref[k])
   assert math.dist(refp,p)<=1.,(i,refp,p)
 return 10
def perf(s):
 r=kv(one(s,'RAVENWOOD_FRAME_CAPTURE '));t=kv(one(s,'RAVENWOOD_PERF_TORCH samples='));assert t['unlit']=='0'
 return {x:r[x]for x in ('n','avgFPS','p99ms','over33','over50')}
report={}
for seed in (271828,314159):
 order=[]
 if (seed==271828 and mode in ('CaptureProof','All'))or(seed==314159 and mode in ('CaptureExtra','All')):order+=['Capture1']
 if mode in ('Regression','All'):order+=['Stream','Wet']+(['Wind','Contact']if seed==314159 else [])
 if mode in ('Perf','All'):order+=['Static','Route']
 for test in order:
  a=read(test,seed,'Control');b=read(test,seed,'Candidate');r={};key=f'{seed}_{test}'
  if test in ('Capture1','Stream','Wet'):
   aa=batches(a,'Control');bb=batches(b,'Candidate');assert aa==bb,(key,aa,bb);r['nearBatches']=aa
   for marker in ('RAVENWOOD_WINDTHROW_SURFACE ','RAVENWOOD_WINDTHROW_COUNTS ','RAVENWOOD_MUSHROOM_INITIAL ','RAVENWOOD_FOREST_FLOOR '):exact(a,b,marker)
  if test=='Capture1':
   pose=one(a,'RAVENWOOD_CAPTURE kind=1 pose=');assert pose==one(b,'RAVENWOOD_CAPTURE kind=1 pose=')
   for state in ('Control','Candidate'):
    for light in ('On','Off'):assert (P/f'Capture1_{seed}_{state}_{light}_{run}.png').is_file()
   r['pose']=pose
   if seed==271828:
    old=(logs/'Ravenwood_CD_Replay_271828_20261226.log').read_text(encoding='utf-8-sig',errors='replace')
    assert pose==one(old,'RAVENWOOD_CAPTURE kind=1 pose=')
    r['physicalMatchedRays']=match_rays(a,b,old)
    for s in (a,b,old):assert 'viewport=1920x1080' in one(s,'RAVENWOOD_CD_REPLAY_VIEW ')
    r['visualQualification']='Exact subject/section identity; manual actual pigment/texture appearance inspection required.'
   else:r['visualQualification']='Actual matched ordinary pose only, no target ray proof; do not assert visibility if subject absent.'
  elif test=='Stream':
   r['cover']=common(cover(a),cover(b),key+' cover')
   r['landmarkSummary']=exact(a,b,'RAVENWOOD_LANDMARK_QA_SUMMARY ')
   r['edgeChecks']=exact(a,b,'RAVENWOOD_EDGE_CHECK ');assert r['edgeChecks']>=6 and all(kv(x)['collision']=='1'for x in rows(a,'RAVENWOOD_EDGE_CHECK '))
  elif test=='Wet':r['wet']=exact(a,b,'RAVENWOOD_WET_STREAM_QA ')
  elif test=='Wind':
   for s in (a,b):
    v=[kv(x)for x in rows(s,'RAVENWOOD_WIND_QA ')];assert len(v)>=30 and all(x['enabled']=='1'and x['read']=='1'and float(x['error'])==0 for x in v);assert {'calm','rise','peak','release'}<=set(x['phase']for x in v)
   r['wind']='actual readback valid both'
  elif test=='Contact':
   for s in (a,b):
    v=rows(s,'RAVENWOOD_CONTACT_QA ');assert len(v)>=6 and all(float(kv(x).get('errorCm',kv(x).get('paramErrorCm','nan')))==0 for x in v)
    assert [kv(x)['on']for x in v if 'phase=' in x]==['1','0','1','0']
   r['contact']='actual parameter readbacks valid both'
  else:
   r['control']=perf(a);r['candidate']=perf(b)
   if test=='Route':r['routeMarkers']=[rows(a,'RAVENWOOD_ROUTE_CAPTURE '),rows(b,'RAVENWOOD_ROUTE_CAPTURE ')];assert all(r['routeMarkers'])
   r['performanceNote']='Review repeated routes of comparable distance and tiles; no automatic equivalence or gain claim.'
  report[key]=r
print(json.dumps(report,indent=2));print('CD_ANALYSIS_PASS requested logs; visual acceptance remains manual')
