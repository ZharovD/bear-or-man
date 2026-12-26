"""Read-only actual BR limb diagnostics and regression. No game launch."""
from pathlib import Path
import re,sys,json
P=Path(__file__).resolve().parent;root=P.parents[3];logs=root/'Saved/Logs';run=sys.argv[1] if len(sys.argv)>1 else '20261226';mode=sys.argv[2] if len(sys.argv)>2 else 'Capture'
assert re.fullmatch(r'[A-Za-z0-9_-]+',run)and mode in ('Capture','Regression','Perf','All')
def read(name,seed,state):
 p=logs/f'Ravenwood_BR_{name}_{seed}_{state}_{run}.log';s=p.read_text(encoding='utf-8-sig',errors='replace')
 assert not re.search(r'Fatal error:|Assertion failed:|Ensure condition failed:|Failed to compile Material|Error compiling Material|LogShaderCompilers: Error:|RAVENWOOD_SPLIT_LIMB_CAPTURE (preflight failed|range mismatch|index mismatch|actual geometry CRC mismatch|actual color mismatch|no safe target)',s,re.I),p
 return s
def rows(s,marker):return [line.split(marker,1)[1].strip()for line in s.splitlines() if marker in line]
def kv(s):return dict(re.findall(r'(\w+)=([^\s]+)',s))
def one(s,marker):
 v=rows(s,marker);assert len(v)==1,(marker,v);return v[0]
def exact(a,b,marker):
 aa=rows(a,marker);bb=rows(b,marker);assert aa and bb and sorted(set(aa))==sorted(set(bb)),marker
 return len(set(aa))
def common(a,b,what):
 keys=a.keys()&b.keys();assert keys,what
 for k in keys:assert a[k]==b[k],(what,k,a[k],b[k])
 return dict(shared=len(keys),leftOnly=len(a.keys()-b.keys()),rightOnly=len(b.keys()-a.keys()))
def litter(s,control):
 a=kv(one(s,'RAVENWOOD_SPLIT_LIMB '));w=kv(one(s,'RAVENWOOD_WOOD_LITTER '))
 assert a['pieces']==w['pieces'] and a['tris']==w['tris'] and a['noCollision']=='1'
 assert a['control']==str(int(control)) and 0<=int(a['eligible'])<=12 and int(a['applied'])==(0 if control else int(a['eligible']))
 assert re.fullmatch(r'[0-9a-f]{8}',a['placementCRC'])
 return a
def compare_litter(a,b):
 x=litter(a,True);y=litter(b,False)
 for k in ('pieces','eligible','placementCRC','litterFinalSeed','noCollision'):assert x[k]==y[k],(k,x,y)
 delta=int(y['tris'])-int(x['tris']);assert delta==30*int(y['applied']) and 0<=delta<=360
 return dict(pieces=int(x['pieces']),eligible=int(x['eligible']),applied=int(y['applied']),trianglesDelta=delta,controlTris=int(x['tris']),candidateTris=int(y['tris']),placementCRC=x['placementCRC'],litterFinalSeed=x['litterFinalSeed'])
def colors(s,control,ledger):
 d=kv(one(s,'RAVENWOOD_BR_COLOR_LEDGER '))
 assert d['pass']=='1'and d['sections']=='1'and d['control']==str(int(control)) and int(d['sourceMatch'])==int(d['vertices'])
 assert int(d['oldWhite'])==int(d['white']) and int(d['candidateDark'])==int(d['dark']) and int(d['dark'])+int(d['white'])==int(d['vertices'])
 assert int(d['dark'])==(0 if control else 37*ledger['applied'])
 assert d['material']==('M_Raven_DampRoots' if control else 'M_BR_WeatheredLimbColor') and re.fullmatch(r'[0-9a-f]{8}',d['colorCRC'])
 return d
def target(s,seed,control,ledger):
 line=one(s,'RAVENWOOD_SPLIT_LIMB_CAPTURE control=');a=kv('control='+line)
 assert a['control']==str(int(control)) and a['seed']==str(seed) and int(a['count'])==ledger['eligible'] and ledger['eligible']>0
 assert int(a['actualVerts'])==(24 if control else 37) and int(a['actualTris'])==(30 if control else 60)
 assert a['noCollision']=='1'and a['npc']=='0'and a['colorVerified']=='1'and a['floorMaterial']=='M_Raven_WetForestSoil' and 0<=float(a['floorError'])<=6 and 0<=float(a['broadside'])<=.45
 assert re.fullmatch(r'[0-9a-f]{8}',a['verifiedCRC'])
 # Runtime explicitly validates every ledger record actual registered PMC point and index CRC against source before logging selected target.
 assert one(s,'RAVENWOOD_SPLIT_LIMB_CAPTURE_NPC spawnSuppressed=')=='1 refillTimer=0'
 assert set(rows(s,'RAVENWOOD_SPLIT_LIMB_CAPTURE_NPC phase='))=={'on count=0','off count=0'}
 assert not rows(s,'RAVEN_HUMAN_SPAWN ')and not rows(s,'RAVEN_BEAR_PASSIVE spawn ')
 # Match complete exact physical target/eye/floor. Geometry CRC intentionally differs.
 physical=re.search(r'target=(.+?) verifiedCRC=',line);assert physical
 return dict(physical=physical.group(1),verifiedCRC=a['verifiedCRC'],actualVerts=a['actualVerts'],actualTris=a['actualTris'],floorError=a['floorError'],floorMaterial=a['floorMaterial'])
def cb(s):
 out={}
 for line in rows(s,'RAVENWOOD_CB_TRUNK_BATCH '):
  a=kv(line);k=(a['near'],a['tile'],a['species']);assert a['count']==a['actual']and a['needleExact']=='1'and a['noCollision']=='1'and a['partsDelta']=='1'and a['eligible']==a['applied']
  if k in out:assert out[k]==a
  out[k]=a
 assert out
 return out
def cover(s):
 out={}
 for line in rows(s,'RAVENWOOD_COVER_CRC '):
  a=kv(line);k=(a['low'],a['size'],a['fast']);assert a['registered']=='1'and a['collision']=='0'
  if k in out:assert out[k]==a
  out[k]=a
 assert out
 return out
def existing(a,b):
 for marker in ('RAVENWOOD_CD_BATCH ','RAVENWOOD_WINDTHROW_SURFACE ','RAVENWOOD_WINDTHROW_COUNTS ','RAVENWOOD_MUSHROOM_INITIAL ','RAVENWOOD_FOREST_FLOOR '):exact(a,b,marker)
 assert any('index=1 'in x and 'applied=1' in x and 'M_CD_WeatheredSplinteredBark' in x for x in rows(a,'RAVENWOOD_CD_BATCH '))
 assert any('M_Raven_Windthrow_RootSoil' in x for x in rows(a,'RAVENWOOD_CD_BATCH '))
def perf(s):
 r=kv(one(s,'RAVENWOOD_FRAME_CAPTURE '));t=kv(one(s,'RAVENWOOD_PERF_TORCH samples='));assert t['unlit']=='0'
 return {x:r[x]for x in ('n','avgFPS','p99ms','over33','over50')}
report={}
for seed in (314159,271828):
 order=[]
 if mode in ('Capture','All'):order+=['Capture13']
 if mode in ('Regression','All'):order+=['Stream','Wet']+(['Wind','Contact']if seed==314159 else [])
 if mode in ('Perf','All'):order+=['Static','Route']
 for test in order:
  a=read(test,seed,'Control');b=read(test,seed,'Candidate');r={};key=f'{seed}_{test}'
  if test in ('Capture13','Stream','Wet'):
   r['litter']=compare_litter(a,b);existing(a,b)
   x=colors(a,True,r['litter']);y=colors(b,False,r['litter'])
   assert int(x['white'])-24*r['litter']['applied']==int(y['white']) and int(y['vertices'])-int(x['vertices'])==13*r['litter']['applied']
   r['colors']={'control':x,'candidate':y}
  if test=='Capture13':
   pose=one(a,'RAVENWOOD_CAPTURE kind=13 pose=');assert pose==one(b,'RAVENWOOD_CAPTURE kind=13 pose=')
   for state in ('Control','Candidate'):
    for light in ('On','Off'):assert (P/f'Capture13_{seed}_{state}_{light}_{run}.png').is_file()
   x=target(a,seed,True,r['litter']);y=target(b,seed,False,r['litter'])
   assert x['physical']==y['physical']and x['floorError']==y['floorError'] and x['floorMaterial']==y['floorMaterial'] and x['verifiedCRC']!=y['verifiedCRC']
   # V2 is color-only relative to already verified V1 shape; compare exact archived target and pose.
   for state,now in [('Control',x),('Candidate',y)]:
    old=(logs/f'Ravenwood_BR_Capture13_{seed}_{state}_20261226.log').read_text(encoding='utf-8-sig',errors='replace')
    orig=one(old,'RAVENWOOD_SPLIT_LIMB_CAPTURE control=')
    assert kv('control='+orig)['verifiedCRC']==now['verifiedCRC'] and one(old,'RAVENWOOD_CAPTURE kind=13 pose=')==pose
    assert re.search(r'target=(.+?) verifiedCRC=',orig).group(1)==now['physical']
   r['v1GeometryCRCExact']=True
   r.update(pose=pose,controlTarget=x,candidateTarget=y,visualQualification='Actual registered PMC geometry proof; manually inspect visible target, no floating/occlusion/cartoon prism.')
  elif test=='Stream':
   r['cover']=common(cover(a),cover(b),key+' cover');r['CB']=common(cb(a),cb(b),key+' CB')
   r['landmarkSummary']=exact(a,b,'RAVENWOOD_LANDMARK_QA_SUMMARY ')
   r['edgeChecks']=exact(a,b,'RAVENWOOD_EDGE_CHECK ');assert r['edgeChecks']>=6 and all(kv(x)['collision']=='1'for x in rows(a,'RAVENWOOD_EDGE_CHECK '))
  elif test=='Wet':r['CB']=common(cb(a),cb(b),key+' CB');r['wet']=exact(a,b,'RAVENWOOD_WET_STREAM_QA ')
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
print(json.dumps(report,indent=2));print('BR_ANALYSIS_PASS requested logs; visual acceptance remains manual')
