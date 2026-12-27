"""Original 512-square hazel pigment and gentle vein relief using the known leaf-local UV convention."""
import numpy as np, math, struct,zlib,hashlib,json
from pathlib import Path
D=Path(__file__).parent;O=D/'CandidateV1';assert not O.exists();O.mkdir();N=512;rng=np.random.default_rng(814073);yy,xx=np.mgrid[0:N,0:N].astype(np.float32)/N;t=1-yy;x=np.abs(xx-.5)*2;side=np.sign(xx-.5)
def field(nx,ny):
 g=rng.normal(0,1,(ny,nx)).astype(np.float32);u=xx*nx;v=yy*ny;i=np.floor(u).astype(int);j=np.floor(v).astype(int);a=u-i;b=v-j;a=a*a*(3-2*a);b=b*b*(3-2*b)
 return ((1-a)*(1-b)*g[j%ny,i%nx]+a*(1-b)*g[j%ny,(i+1)%nx]+(1-a)*b*g[(j+1)%ny,i%nx]+a*b*g[(j+1)%ny,(i+1)%nx])
def smooth(a,b,z):q=np.clip((z-a)/(b-a),0,1);return q*q*(3-2*q)
big=field(8,10);medium=field(24,33);fine=field(115,145);micro=field(250,260)
fade=smooth(.03,.13,t)*(1-smooth(.86,.99,t));midrib=np.exp(-((x/(.032-.019*t))**2))*fade
pairs=np.zeros_like(xx);network=np.zeros_like(xx)
for k,basal in enumerate((.11,.22,.33,.44,.55,.66,.77)):
 slope=.20-.075*basal+float(rng.uniform(-.015,.015));asym=float(rng.uniform(-.018,.018))*side
 curve=basal+slope*x+.024*x*x+asym
 tap=(1-smooth(.72,.99,x))*smooth(.018,.1,x)
 sigma=.0085-.003*x
 vein=np.exp(-((t-curve)/sigma)**2)*tap
 pairs=np.maximum(pairs,vein)
 for q in (.30,.54,.73):
  branch=curve+(.048+.011*math.sin(k+q))*np.maximum(0,(x-q))*4
  mask=smooth(q,q+.10,x)*(1-smooth(q+.19,q+.28,x))
  network=np.maximum(network,np.exp(-((t-branch)/.0048)**2)*mask*.55)
margin=smooth(.79,1,x);weather=smooth(.65,1.8,big+.38*medium)*margin;spot=smooth(1.05,2.1,medium+.34*fine)
# Subtle irregular leaf pigment; not a repeated horizontal stripe pattern.
tone=np.clip(.39+.034*big+.017*medium+.008*fine+.034*midrib+.019*pairs+.008*network-.024*margin-.027*weather-.011*spot,.25,.55)
rgb=np.stack([tone*1.04+weather*.012,tone*.96-weather*.009,tone*.94-weather*.012],axis=-1)
h=.19*midrib+.11*pairs+.045*network+.043*medium+.028*fine+.009*micro
dx=(np.roll(h,-1,axis=1)-np.roll(h,1,axis=1))*.35;dy=(np.roll(h,-1,axis=0)-np.roll(h,1,axis=0))*.35
den=np.sqrt(1+dx*dx+dy*dy);normal=np.stack([.5-.5*dx/den,.5+.5*dy/den,.5+.5/den],axis=-1)
def png(path,im):
 a=np.clip(np.round(im*255),0,255).astype(np.uint8);assert a.shape==(N,N,3)
 def chunk(k,data):return struct.pack('!I',len(data))+k+data+struct.pack('!I',zlib.crc32(k+data)&0xffffffff)
 path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',N,N,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(b'\x00'+row.tobytes()for row in a),7))+chunk(b'IEND',b''))
png(O/'T_DC_HazelPigment.png',rgb);png(O/'T_DC_HazelNormal_GL.png',normal)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();r=dict(version='DC_HAZEL_V1_ORIGINAL',size=[N,N],originalProcedural=True,uvConvention='U across blade, V=1-original longitudinal fraction due exported FBX',colorRange=[float(rgb.min()),float(rgb.max())],colorMeans=list(map(float,np.mean(rgb,axis=(0,1)))),normalXYRMS=float(np.sqrt(np.mean(dx*dx+dy*dy))),normalXYMax=float(np.max(np.sqrt(dx*dx+dy*dy))),files={name:sha(O/name)for name in ('T_DC_HazelPigment.png','T_DC_HazelNormal_GL.png')});(O/'DC_Texture_Manifest.json').write_text(json.dumps(r,indent=2));print('RAVEN_DC_TEXTURE_PASS',json.dumps(r),flush=True)
