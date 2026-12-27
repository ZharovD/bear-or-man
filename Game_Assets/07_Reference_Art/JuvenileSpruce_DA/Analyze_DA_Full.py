"""Read-only comparisons of actual full-stream DA logs; no universal FPS claim."""
import re,sys,json
from pathlib import Path
D=Path(sys.argv[1]);mode=sys.argv[2];logs={k:(D/k/(k+'.log')).read_text(encoding='utf-8',errors='replace')for k in ('Control','Candidate')};out={}
if mode in ('Stream','Wet'):
 pat=r'RAVENWOOD_DA_STREAM tile=(-?\d+),(-?\d+) plans=(\d+) swaps=(\d+) sourceTotal=(\d+) kept=(\d+) actualNew=(\d+) sourceCRC=([0-9a-fA-F]+) noCollision=(\d+) assetOK=(\d+) partsDelta=(\d+)';cover=r'RAVENWOOD_COVER_CRC low=(-?\d+),(-?\d+) size=(\d+) fast=(\d+) vertices=(\d+) triangles=(\d+) crc=([0-9a-fA-F]+) registered=(\d+) collision=(\d+)'
 def parse(p,s,nkey):
  rows={}
  for r in re.findall(p,s):
   key=tuple(r[:nkey]);val=tuple(r[nkey:]);assert key not in rows or rows[key]==val,('nonrepeatable same-run',key);rows[key]=val
  return rows
 a,b=[parse(pat,logs[k],2)for k in logs];common=a.keys()&b.keys();assert len(common)>=5,('insufficient common tiles',len(a),len(b),len(common))
 swaps=0
 for k in common:
  x,y=a[k],b[k];xp,xs,xt,xk,xn,xc,xcol,xasset,xd=x;yp,ys,yt,yk,yn,yc,ycol,yasset,yd=y
  assert xp==yp and xt==yt and xc==yc,(k,x,y)
  assert (xs,xn,xd)==('0','0','0') and xk==xt and xcol==xasset=='1',(k,x)
  assert int(ys)==int(yn)==int(yp) and int(yk)+int(yn)==int(yt) and ycol==yasset=='1' and int(yd)==int(int(yn)>0),(k,y);swaps+=int(ys)
 ca,cb=[parse(cover,logs[k],4)for k in logs];cc=ca.keys()&cb.keys();assert cc and all(ca[k]==cb[k]for k in cc),'ground cover changed';out=dict(commonTiles=len(common),controlOnly=len(a.keys()-b.keys()),candidateOnly=len(b.keys()-a.keys()),actualCommonSwaps=swaps,commonCoverCRC=len(cc),controlOnlyCover=len(ca.keys()-cb.keys()),candidateOnlyCover=len(cb.keys()-ca.keys()))
 if mode=='Stream':assert swaps>0,'no actual streamed swaps in common sites; not proven' 
else:
 frame=r'RAVENWOOD_FRAME_CAPTURE n=(\d+) avgFPS=([\d.]+) p50ms=([\d.]+) p95ms=([\d.]+) p99ms=([\d.]+) over33=(\d+) over50=(\d+)';route=r'RAVENWOOD_ROUTE_CAPTURE travelM=([\d.]+) tiles=(\d+) resets=(\d+)'
 for k,s in logs.items():
  f=re.findall(frame,s);assert len(f)==1 and re.search(r'RAVENWOOD_PERF_TORCH samples=\d+ unlit=0',s);r=re.findall(route,s);out[k]=dict(frame=f[0],route=r[0]if r else None)
 a=float(out['Control']['frame'][1]);b=float(out['Candidate']['frame'][1]);out['fpsDeltaPct']=100*(b-a)/a;out['note']='Route samples may differ in travel/tiles/resets; repeat if materially different. No universal FPS claim.'
(D/'DA_FullNumerical.json').write_text(json.dumps(out,indent=2));print('DA_FULL_'+mode.upper()+'_PASS',json.dumps(out))

