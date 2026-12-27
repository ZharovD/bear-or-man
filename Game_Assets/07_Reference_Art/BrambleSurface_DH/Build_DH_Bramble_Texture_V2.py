"""Original bramble leaflet pigment and delicate raised venation in 512x512 leaf-local UV.
No external images, no baked light; preserve existing mesh and WPO. Generate in Saved only.
"""
import numpy as np, math, struct,zlib,hashlib,json
from pathlib import Path
D=Path(__file__).parent; O=D/'CandidateV2'; assert not O.exists(); O.mkdir(); N=512
rng=np.random.default_rng(132157); yy,xx=np.mgrid[0:N,0:N].astype(np.float32)/(N-1); t=1-yy; x=np.abs(xx-.5)*2; side=np.sign(xx-.5)
def field(nx,ny):
 g=rng.normal(0,1,(ny,nx)).astype(np.float32);u=xx*nx;v=yy*ny;i=np.floor(u).astype(int);j=np.floor(v).astype(int);a=u-i;b=v-j;a=a*a*(3-2*a);b=b*b*(3-2*b)
 return (1-a)*(1-b)*g[j%ny,i%nx]+a*(1-b)*g[j%ny,(i+1)%nx]+(1-a)*b*g[(j+1)%ny,i%nx]+a*b*g[(j+1)%ny,(i+1)%nx]
def smooth(a,b,z):
 q=np.clip((z-a)/(b-a),0,1);return q*q*(3-2*q)
large=field(8,10); medium=field(22,29); fine=field(100,135); micro=field(240,260)
fade=smooth(.03,.13,t)*(1-smooth(.94,1,t));midrib=np.exp(-(x/(.025-.011*t))**2)*fade
veins=np.zeros_like(t); net=np.zeros_like(t)
# Bramble leaflets: alternating curved lateral veins, branches into a subtle reticulate network.
for j,base in enumerate((.10,.195,.285,.37,.45,.53,.61,.695,.77,.84)):
 slope=.23-.105*base+float(rng.uniform(-.012,.012));curve=base+slope*x+.037*x*x+side*float(rng.uniform(-.022,.022))
 taper=smooth(.012,.065,x)*(1-smooth(.76,1,x)); sigma=.008-.004*x
 ridge=np.exp(-((t-curve)/sigma)**2)*taper;veins=np.maximum(veins,ridge)
 for q in (.27,.48,.69):
  reach=np.maximum(0,(x-q));bend=curve+(.10+.045*math.sin(j+q))*reach+.019*reach**2
  mask=smooth(q,q+.075,x)*(1-smooth(q+.17,q+.30,x));net=np.maximum(net,np.exp(-((t-bend)/.0048)**2)*mask*.62)
# Vein continuity ends at surface margin, varied chlorophyll between veins; sparse brown tips and tiny imperfections.
margin=smooth(.83,1,x);weather=smooth(.55,1.8,large+.40*medium)*margin;tip=smooth(.87,1,t)*smooth(.45,1.4,medium+.3*large)
spot=smooth(1.25,2.4,medium+.30*fine); tone=np.clip(.28+.037*large+.018*medium+.007*fine+.045*midrib+.029*veins+.009*net-.025*margin-.026*weather-.018*tip-.013*spot,.15,.45)
rgb=np.stack([tone*1.03+weather*.012+tip*.012,tone*.94-weather*.012-tip*.009,tone*.95-weather*.012-tip*.010],axis=-1)
# Shallow broad rib and thin lateral raised veins. No deeply embossed plastic appearance.
h=.17*midrib+.10*veins+.047*net+.033*medium+.021*fine+.007*micro
dx=(np.roll(h,-1,axis=1)-np.roll(h,1,axis=1))*.75;dy=(np.roll(h,-1,axis=0)-np.roll(h,1,axis=0))*.75;den=np.sqrt(1+dx*dx+dy*dy)
normal=np.stack([.5-.5*dx/den,.5+.5*dy/den,.5+.5/den],axis=-1)
def png(path,im):
 a=np.clip(np.round(im*255),0,255).astype(np.uint8);assert a.shape==(N,N,3)
 def chunk(k,data):return struct.pack('!I',len(data))+k+data+struct.pack('!I',zlib.crc32(k+data)&0xffffffff)
 path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',N,N,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(b'\x00'+row.tobytes()for row in a),7))+chunk(b'IEND',b''))
files=('T_DH_BramblePigment.png','T_DH_BrambleNormal_GL.png');png(O/files[0],rgb);png(O/files[1],normal)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();r=dict(version='DH_BRAMBLE_V2_DARKER',size=[N,N],originalProcedural=True,uvConvention='U across blade, V=1-original longitudinal fraction due exported FBX',colorRange=[float(rgb.min()),float(rgb.max())],colorMeans=list(map(float,np.mean(rgb,axis=(0,1)))),normalXYRMS=float(np.sqrt(np.mean(dx*dx+dy*dy))),normalXYMax=float(np.max(np.sqrt(dx*dx+dy*dy))),files={name:sha(O/name)for name in files});(O/'DH_Texture_Manifest.json').write_text(json.dumps(r,indent=2));print('RAVEN_DH_TEXTURE_PASS',json.dumps(r),flush=True)