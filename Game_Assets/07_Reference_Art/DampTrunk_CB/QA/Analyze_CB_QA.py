"""Read-only logs analyzer. Captures/stream/wet compare exact measured evidence.
This never asserts that an ordinary screenshot proves a selected tree.
"""
from pathlib import Path
import re,sys,json
P=Path(__file__).resolve().parent;root=P.parents[2];logs=root/'Saved/Logs';run=sys.argv[1] if len(sys.argv)>1 else '20261226';mode=sys.argv[2] if len(sys.argv)>2 else 'Capture'
assert re.fullmatch(r'[A-Za-z0-9_-]+',run)and mode in ('Capture','Regression','Perf','All')
def read(name,seed,state):
 p=logs/f'Ravenwood_CB_{name}_{seed}_{state}_{run}.log';s=p.read_text(encoding='utf-8-sig',errors='replace')
 assert not re.search(r'Fatal error:|Assertion failed:|Ensure condition failed:|Failed to compile Material|Error compiling Material|LogShaderCompilers: Error:',s,re.I),p
 return s
def rows(s,marker):
 return [line.split(marker,1)[1].strip()for line in s.splitlines() if marker in line]
def kv(s):return dict(re.findall(r'(\w+)=([^\s]+)',s))
def ledger(s,state):
 out={}
 for line in rows(s,'RAVENWOOD_CB_TRUNK_BATCH '):
  a=kv(line);key=(a['near'],a['tile'],a['species'])
  assert a['count']==a['actual']and re.fullmatch(r'[0-9a-f]{8}',a['sourceCRC'])and re.fullmatch(r'[0-9a-f]{8}',a['actualCRC'])and a['noCollision']=='1'and a['partsDelta']=='1'and a['needleExact']=='1',(key,a)
  elig=a['asset'].split('.')[-1] in ('SM_Shade_Spruce_01_Canopy','SM_Shade_Fir_01_Canopy') and '/CanopiesLOD/' in a['asset']
  assert a['eligible']==str(int(elig)) and a['applied']==str(int(elig and state=='Candidate')),(key,a)
  if a['applied']=='1':assert a['material']=='M_CB_DampTrunk'
  if not elig or state=='Control':assert a['material']!='M_CB_DampTrunk'
  a.pop('applied');a.pop('material')
  if key in out:assert out[key]==a,('reload changed',key)
  out[key]=a
 assert out and any(k[0]=='1' and v['eligible']=='1'for k,v in out.items())
 return out
def common(a,b,what,require_stream=False):
 keys=a.keys()&b.keys();assert keys,what
 for k in keys:assert a[k]==b[k],(what,k,a[k],b[k])
 if require_stream:assert any(k[0]=='0' for k in keys)
 return {'shared':len(keys),'leftOnly':len(a.keys()-b.keys()),'rightOnly':len(b.keys()-a.keys())}
def cover(s):
 out={}
 for line in rows(s,'RAVENWOOD_COVER_CRC '):
  a=kv(line);k=(a['low'],a['size'],a['fast']);assert a['registered']=='1'and a['collision']=='0'
  if k in out:assert out[k]==a
  out[k]=a
 assert out
 return out
def exact_marker(a,b,marker):
 aa=rows(a,marker);bb=rows(b,marker);assert aa and bb and sorted(set(aa))==sorted(set(bb)),marker
 return len(set(aa))
def perf(s):
 r=rows(s,'RAVENWOOD_FRAME_CAPTURE ');t=rows(s,'RAVENWOOD_PERF_TORCH samples=');assert r and t and 'unlit=0' in t[-1]
 k=kv(r[-1]);return {x:k[x]for x in ('n','avgFPS','p99ms','over33','over50')}
report={}
for seed in (314159,271828):
 order=[]
 if mode in ('Capture','All'):order+=['Capture1','Capture3']
 if mode in ('Regression','All'):order+=['Stream','Wet']+(['Wind','Contact']if seed==314159 else [])
 if mode in ('Perf','All'):order+=['Static','Route']
 for test in order:
  a=read(test,seed,'Control');b=read(test,seed,'Candidate');key=f'{seed}_{test}';r={}
  if test.startswith('Capture'):
   kind=test[-1];ap=rows(a,f'RAVENWOOD_CAPTURE kind={kind} pose=');bp=rows(b,f'RAVENWOOD_CAPTURE kind={kind} pose=');assert ap and bp and ap[-1]==bp[-1],('pose',key,ap,bp)
   for state in ('Control','Candidate'):
    for light in ('On','Off'):
     assert (P/f'{test}_{seed}_{state}_{light}_{run}.png').is_file()
   r['pose']=ap[-1];r['ledger']=common(ledger(a,'Control'),ledger(b,'Candidate'),key);r['visualProof']='manual selected real tree confirmation required; pose alone is insufficient'
  elif test in ('Stream','Wet'):
   r['ledger']=common(ledger(a,'Control'),ledger(b,'Candidate'),key,True)
   if test=='Stream':
    r['cover']=common(cover(a),cover(b),key+' cover')
    r['landmarkSummary']=exact_marker(a,b,'RAVENWOOD_LANDMARK_QA_SUMMARY ')
    r['edgeChecks']=exact_marker(a,b,'RAVENWOOD_EDGE_CHECK ');assert r['edgeChecks']>=6 and all(kv(x)['collision']=='1' for x in rows(a,'RAVENWOOD_EDGE_CHECK '))
   else:r['wet']=exact_marker(a,b,'RAVENWOOD_WET_STREAM_QA ')
  elif test=='Wind':
   for s in (a,b):
    v=[kv(x)for x in rows(s,'RAVENWOOD_WIND_QA ')];assert len(v)>=30 and all(x['enabled']=='1' and x['read']=='1' and float(x['error'])==0 for x in v);assert {'calm','rise','peak','release'}<=set(x['phase']for x in v)
   r['wind']='actual readback valid both'
  elif test=='Contact':
   for s in (a,b):
    v=rows(s,'RAVENWOOD_CONTACT_QA ');assert len(v)>=6
    assert all(float(kv(x).get('errorCm',kv(x).get('paramErrorCm','nan')))==0 for x in v)
    assert [kv(x)['on']for x in v if 'phase=' in x]==['1','0','1','0']
   r['contact']='actual parameter readbacks valid both'
  else:
   r['control']=perf(a);r['candidate']=perf(b)
   if test=='Route':
    r['routeMarkers']=[rows(a,'RAVENWOOD_ROUTE_CAPTURE '),rows(b,'RAVENWOOD_ROUTE_CAPTURE ')];assert all(r['routeMarkers'])
   r['performanceNote']='review repeated routes with comparable distance and tiles; no automatic equivalence claim'
  report[key]=r
print(json.dumps(report,indent=2));print('CB_ANALYSIS_PASS requested logs; visual acceptance remains manual')
