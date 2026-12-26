"""CE read-only capture evidence: strict runtime parameters and matched physical depth; visual acceptance remains manual."""
from pathlib import Path
import re,sys,hashlib,json
import struct,zlib,functools
def paeth(a,b,c):
 p=a+b-c;pa=abs(p-a);pb=abs(p-b);pc=abs(p-c)
 return a if pa<=pb and pa<=pc else b if pb<=pc else c
@functools.lru_cache(maxsize=4)
def png(path):
 data=path.read_bytes();assert data[:8]==b'\x89PNG\r\n\x1a\n'
 pos=8;chunks=[];end=False;header=None
 while pos<len(data):
  n=struct.unpack_from('>I',data,pos)[0];kind=data[pos+4:pos+8];body=data[pos+8:pos+8+n]
  assert pos+12+n<=len(data) and zlib.crc32(kind+body)&0xffffffff==struct.unpack_from('>I',data,pos+8+n)[0]
  pos+=12+n
  if kind==b'IHDR':assert header is None;header=struct.unpack('>IIBBBBB',body)
  elif kind==b'IDAT':chunks.append(body)
  elif kind==b'IEND':assert n==0;end=True;break
 assert end and pos==len(data) and header and chunks
 w,h,bits,typ,compression,filtermethod,interlace=header
 assert (w,h)==(1920,1080) and bits==8 and typ in (2,6) and (compression,filtermethod,interlace)==(0,0,0),header
 bpp=3 if typ==2 else 4;stride=w*bpp
 raw=zlib.decompress(b''.join(chunks));assert len(raw)==h*(stride+1)
 rows=[];prev=bytearray(stride)
 for y in range(h):
  i=y*(stride+1);f=raw[i];line=bytearray(raw[i+1:i+1+stride]);assert f in range(5),f
  if f:
   for j in range(stride):
    a=line[j-bpp] if j>=bpp else 0;b=prev[j];c=prev[j-bpp] if j>=bpp else 0
    delta=a if f==1 else b if f==2 else (a+b)//2 if f==3 else paeth(a,b,c)
    line[j]=(line[j]+delta)&255
  rows.append(line);prev=line
 return w,h,bpp,rows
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
def roi(path,x,y,r=8):
 w,h,bpp,rows=png(path);assert r<=x<w-r and r<=y<h-r
 values=[]
 for yy in range(y-r,y+r+1):
  line=rows[yy]
  for xx in range(x-r,x+r+1):
   rr,gg,bb=line[xx*bpp:xx*bpp+3];values.append((299*rr+587*gg+114*bb+500)//1000)
 return round(sum(values)/len(values),3)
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
   for p in imgs.values():assert png(p)[:2]==(1920,1080)
   pair.append((pose,view,depth,imgs))
  a,b=pair;assert a[:3]==b[:3],(seed,kind,'Actual pose, view or depth identity differs; investigate rather than claim matched evidence')
  rows=[]
  for d in a[2]:
   v=kv(d)
   if v['hit']!='1':continue
   x,y=map(int,v['px'].split(','))
   row=dict(depth=v['cm'],band=v['band'],pixel=(x,y),component=v['component'],mesh=v['mesh'])
   for phase in ('On','Off'):
    c=roi(a[3][phase],x,y);n=roi(b[3][phase],x,y)
    row[phase]=dict(control=c,candidate=n,delta=round(n-c,3))
   rows.append(row)
  summary.append(dict(seed=seed,kind=kind,pose=a[0],view=a[1],physical_depth=rows,sha={f'{state}_{phase}':sha(pair[i][3][phase])for i,state in enumerate(('control','candidate'))for phase in ('On','Off')}))
  print(f'CE_MATCH seed={seed} kind={kind} near={sum(r["band"]=="near" for r in rows)} far={sum(r["band"]=="far" for r in rows)}')
print(json.dumps(summary,indent=2))
print(('CE_NEAR_GATE_ANALYSIS_PASS' if gate else 'CE_CAPTURE_ANALYSIS_PASS')+' runtime and physical match only; evaluate near ROI, far readability, distant haze, off and actual stills manually.')
