"""Original generic matte micro-surface normal map; no object/reference image.
Only isotropic periodic noise creates subtle decorative surface relief. No
geometry, functional features, real-world device or other gameplay content.
Portable --audit-only computes statistics without writing a texture.
"""
from pathlib import Path
import argparse,hashlib,json,math,random,struct,zlib
P=Path(__file__).resolve().parent;SIZE=512;NAME='T_BZ_GenericMatteMicro_NormalDX.png'

def field(size):
    rng=random.Random(479321)
    grids=[]
    for n,amp in ((24,.62),(57,.28),(101,.10)):
        grids.append((n,amp,[rng.uniform(-1.,1.)for _ in range(n*n)]))
    def smooth(t):return t*t*(3.-2.*t)
    def noise(x,y,n,g):
        u=x*n/size;v=y*n/size;ix=math.floor(u);iy=math.floor(v);fx=smooth(u-ix);fy=smooth(v-iy)
        z00=g[(iy%n)*n+(ix%n)];z10=g[(iy%n)*n+((ix+1)%n)];z01=g[((iy+1)%n)*n+(ix%n)];z11=g[((iy+1)%n)*n+((ix+1)%n)]
        return (z00+(z10-z00)*fx)*(1-fy)+(z01+(z11-z01)*fx)*fy
    h=[sum(amp*noise(x,y,n,g)for n,amp,g in grids)for y in range(size)for x in range(size)]
    d=[]
    for y in range(size):
        for x in range(size):
            dx=.5*(h[y*size+(x+1)%size]-h[y*size+(x-1)%size]);dy=.5*(h[((y+1)%size)*size+x]-h[((y-1)%size)*size+x]);d.append((dx,dy))
    rms=math.sqrt(sum(x*x+y*y for x,y in d)/len(d));scale=.085/rms
    normals=[]
    for x,y in d:
        # Tangent-space DirectX art texture, row y increases downward; gradients
        # wrapped at edges. Cap slope before normalizing for restrained relief.
        sx=-x*scale;sy=-y*scale;l=math.hypot(sx,sy)
        if l>.22:sx*=.22/l;sy*=.22/l
        q=math.sqrt(1+sx*sx+sy*sy);normals.append((sx/q,sy/q,1/q))
    return normals

def audit(normals):
    slopes=[math.hypot(x,y)for x,y,z in normals];rms=math.sqrt(sum(s*s for s in slopes)/len(slopes));means=[sum(v[i]for v in normals)/len(normals)for i in range(3)];length_error=max(abs(math.sqrt(x*x+y*y+z*z)-1.)for x,y,z in normals)
    assert len(normals)==SIZE*SIZE and .07<rms<.09 and max(slopes)<.22 and min(z for x,y,z in normals)>.97 and abs(means[0])<.001 and abs(means[1])<.001 and length_error<1e-8
    # Expected shader roughness modulation uses slope squared * .40, capped .025.
    deltas=[min(.025,.40*s*s)for s in slopes];assert max(deltas)<.025 and .001<sum(deltas)/len(deltas)<.005
    return {'version':'BZ_GENERIC_MATTE_MICRO_V1','texture':NAME,'size':[SIZE,SIZE],'tangent_convention':'DirectX, no green flip','normal_xy_rms':rms,'normal_xy_max':max(slopes),'normal_mean':means,'normal_length_max_error':length_error,'roughness_delta_mean':sum(deltas)/len(deltas),'roughness_delta_max':max(deltas),'periodic_wrapped_gradients':True,'original_generic_surface_only':True,'qualification':'portable numeric surface quality only; actual UE material and held visual proof pending'}

def png_bytes(normals):
    q=lambda x:max(0,min(255,round((x*.5+.5)*255)))
    rows=[]
    for y in range(SIZE):
        row=bytearray([0]);
        for x in range(SIZE):nx,ny,nz=normals[y*SIZE+x];row.extend((q(nx),q(ny),q(nz),255))
        rows.append(row)
    def chunk(tag,data):return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data)&0xffffffff)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',SIZE,SIZE,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(rows),9))+chunk(b'IEND',b'')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--audit-only',action='store_true');p.add_argument('--out',required=True,type=Path);a=p.parse_args();out=a.out.resolve();assert out==P or P in out.parents;out.mkdir(parents=True,exist_ok=True)
    normals=field(SIZE);r=audit(normals);r['builder_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest();(out/'BZ_PlannedMicroAudit.json').write_text(json.dumps(r,indent=2),encoding='utf-8');print(json.dumps(r,indent=2))
    if not a.audit_only:
        data=png_bytes(normals);path=out/NAME;assert not path.exists();path.write_bytes(data);r['png_sha256']=hashlib.sha256(data).hexdigest();(out/'BZ_MicroSourceReceipt.json').write_text(json.dumps(r,indent=2),encoding='utf-8')