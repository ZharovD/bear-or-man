"""DG V2: original organic growth rings with local microdetail from existing CC0 rough wood scan."""
import bpy, hashlib, json, math, struct, zlib
import numpy as np
from pathlib import Path
ROOT=Path(r"G:\Bear_or_man_UE59")
OUT=ROOT/"Saved"/"DG_CabinWood_Audit"/"Maps_V2"
SRC=ROOT/"Game_Assets"/"08_Rare_Landmarks"/"Textures"/"Rough_Wood"/"rough_wood_diff_2k.jpg"
assert SRC.is_file() and not OUT.exists()
OUT.mkdir()
N=1024
rng=np.random.default_rng(20261227)
Y,X=np.mgrid[0:N,0:N].astype(np.float32);x=(X+.5)/N*2-1;y=(Y+.5)/N*2-1
theta=np.arctan2((y-.035)*.95,(x+.08)*1.02)
r=np.sqrt(((x+.08)*1.02)**2+((y-.035)*.95)**2)
warp=r*(.022*np.sin(theta*3+.4)+.011*np.sin(theta*7-1.6)+.006*np.sin(theta*11+r*8))
# Positive radial progression, irregular but no broad stalled/collapsed ring bands.
phase=(r+warp)*40+1.25*np.sin(r*7.5)+.22*np.sin(r*30)+.11*np.sin(theta*5+r*9)
f=np.mod(phase,1.)
late=np.exp(-((f-.78)/(.105+.025*np.sin(r*13)))**2)
soft=.5+.5*np.sin(phase*math.tau)
img=bpy.data.images.load(str(SRC),check_existing=False)
W,H=img.size
assert W>=N and H>=N
buf=np.empty(W*H*4,np.float32);img.pixels.foreach_get(buf)
photo=np.flipud(buf.reshape(H,W,4))[::H//N,::W//N,:3][:N,:N]
assert photo.shape==(N,N,3)
photo_lum=(photo[...,0]*.2126+photo[...,1]*.7152+photo[...,2]*.0722)*255
# High pass of the actual old wood scan: fine sawing marks and fibers, not plank
# color, macro seams, or printed geometry. Keep only a restrained local component.
smooth=np.mean([np.roll(np.roll(photo_lum,i,0),j,1) for i in (-8,-4,0,4,8) for j in (-8,-4,0,4,8)],axis=0)
micro=np.clip(photo_lum-smooth,-25,25)
broad=np.clip(smooth-np.median(smooth),-18,18)
fine=rng.normal(0,1,(N,N)).astype(np.float32)
weather=.55*np.sin(x*11+y*7)+.33*np.sin(y*18-x*13+.8)+.22*np.sin(x*37+y*41)
crack=np.zeros((N,N),np.float32)
for j in range(10):
    ang=float(rng.uniform(-math.pi,math.pi));start=float(rng.uniform(.22,.80));wid=float(rng.uniform(.0018,.005))
    jitter=.008*np.sin(r*29+j)+.003*np.sin(r*95+j*2)
    d=np.abs(np.arctan2(np.sin(theta-ang-jitter),np.cos(theta-ang-jitter)))*np.maximum(r,.08)
    strength=np.exp(-(d/wid)**2)*np.clip((r-start)/.11,0,1)*np.clip((1.36-r)/.15,0,1)
    crack=np.maximum(crack,strength*float(rng.uniform(.58,1.0)))
lum=96+6*weather-15*late+3*soft-28*crack+1.1*fine+.85*micro+.24*broad
albedo=np.stack((lum*1.04,lum*.95,lum*.86),axis=-1).clip(26,145).astype(np.uint8)
height=-.010*late-.022*crack+.001*fine+.0017*weather+.00028*micro
dy,dx=np.gradient(height);nx=-dx*2.9;ny=dy*2.9;nz=np.ones_like(nx)
norm=np.sqrt(nx*nx+ny*ny+nz*nz)
normal=(np.stack((nx/norm,ny/norm,nz/norm),axis=-1)*127.5+127.5).clip(0,255).astype(np.uint8)
rough=(218+12*late+13*crack-4*soft+1.1*fine).clip(193,251).astype(np.uint8)
rough=np.repeat(rough[...,None],3,axis=-1)
def png(path,rgb):
    h,w,_=rgb.shape
    def chunk(t,x):return struct.pack(">I",len(x))+t+x+struct.pack(">I",zlib.crc32(t+x)&0xffffffff)
    rows=b"".join(b"\0"+row.tobytes() for row in rgb)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(rows,7))+chunk(b"IEND",b""))
maps={"T_DG_EndGrain_Color.png":albedo,"T_DG_EndGrain_NormalGL.png":normal,"T_DG_EndGrain_Roughness.png":rough}
result={}
for name,pixels in maps.items():
    path=OUT/name;png(path,pixels);result[name]=dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),size=path.stat().st_size,shape=list(pixels.shape),mean_rgb=np.mean(pixels,axis=(0,1)).tolist())
proof=dict(status="candidate",method="Original monotonic organic ring field with restrained high-pass microdetail of already licensed CC0 rough_wood source.",source_relative=str(SRC.relative_to(ROOT)),source_sha256=hashlib.sha256(SRC.read_bytes()).hexdigest(),textures=result)
(OUT/"DG_MapV2_Manifest.json").write_text(json.dumps(proof,indent=2),encoding="utf-8")
print("DG_MAP_V2",json.dumps(proof),flush=True)
