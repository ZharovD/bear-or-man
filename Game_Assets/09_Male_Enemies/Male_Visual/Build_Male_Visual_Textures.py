"""Generate original seamless texture sets for the three Ravenwood male NPCs.

Standard Python 3, no dependencies or downloads. Output default: sibling Textures/.
Surface R encodes linear palette multiplier 0.72 + 0.56*R; G is roughness;
B is dirt/wear mask (retained for possible future use). Separate normal is
DirectX-style tangent-space RGB, intended for TC_NORMALMAP/sRGB off.
All sources are newly generated from seeded tileable noise and thread geometry.
"""
import argparse
import hashlib
import json
import math
import random
import struct
import zlib
from pathlib import Path

SIZE = 512
TAU = math.tau
VERSION = "RAVENWOOD_MALE_VISUAL_V1"
TYPES = ("Canvas", "Wool", "Twill", "Leather", "Skin", "Hair")
SEEDS = dict(zip(TYPES, (88191, 52273, 30491, 19087, 71023, 80933)))

def clamp(x, lo=0.0, hi=1.0):
    return min(hi, max(lo, x))

def smooth(t):
    t = clamp(t)
    return t*t*(3-2*t)

def blend(a,b,t):
    return a+(b-a)*t

def noise(size, frequency, seed):
    """Periodic lattice value noise, seamless in both axes."""
    rng = random.Random(seed)
    grid = [[rng.uniform(-1,1) for _ in range(frequency)] for _ in range(frequency)]
    rowaxis=[]
    for p in range(size):
        v=p*frequency/size
        i=int(v)%frequency
        rowaxis.append((i,(i+1)%frequency,smooth(v-int(v))))
    result=[]
    for y0,y1,fy in rowaxis:
        top,bottom=grid[y0],grid[y1]
        for x0,x1,fx in rowaxis:
            result.append(blend(blend(top[x0],top[x1],fx),blend(bottom[x0],bottom[x1],fx),fy))
    return result

def png_bytes(data, size):
    def chunk(kind,payload):
        return struct.pack('>I',len(payload))+kind+payload+struct.pack('>I',zlib.crc32(kind+payload)&0xffffffff)
    stride=size*3
    raw=b''.join(b'\0'+data[i:i+stride] for i in range(0,len(data),stride))
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',size,size,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(raw,9))+chunk(b'IEND',b'')

def generate(kind):
    seed=SEEDS[kind]
    w=SIZE
    n0=noise(w,4,seed+1)
    n1=noise(w,11,seed+2)
    n2=noise(w,29,seed+3)
    n3=noise(w,103,seed+4)
    n4=noise(w,179,seed+5)
    heights=[0.0]*(w*w)
    tones=[0.0]*(w*w)
    roughs=[0.0]*(w*w)
    surface=bytearray()
    for y in range(w):
        v=y/w
        for x in range(w):
            u=x/w
            i=y*w+x
            a,b,c,d,e=n0[i],n1[i],n2[i],n3[i],n4[i]
            dirt=smooth((a*.54+b*.46+.10)*1.15)*.85
            # Integer repeat counts plus periodic displacement keep the texture
            # seamless. Larger-scale fibers are aperiodic in value, not layout.
            if kind=="Canvas":
                wx=TAU*(56*u+.11*c+.07*d)
                wy=TAU*(61*v+.09*c-.07*d)
                tx=.5+.5*math.cos(wx); ty=.5+.5*math.cos(wy)
                inter=.5+.5*math.cos(TAU*(28*u+30*v))
                weave=blend(tx,ty,.25+.5*inter)-.5
                h=.35*weave+.07*d+.045*c
                tone=1.035+.13*weave+.095*b+.045*c+.025*d-.18*dirt
                rough=.80+.07*dirt+.05*weave+.025*b
                strength=.95
            elif kind=="Wool":
                a1=math.cos(TAU*(41*u+4*v+.18*c+.09*d))
                a2=math.cos(TAU*(44*v-3*u-.18*c+.09*d))
                fuzz=.30*a1+.30*a2+.27*d+.13*e
                h=.24*fuzz+.17*d+.065*c
                tone=1.02+.11*fuzz+.13*b+.065*c-.16*dirt
                rough=.85+.07*dirt+.035*fuzz+.015*b
                strength=.95
            elif kind=="Twill":
                tw=math.cos(TAU*(55*u-40*v+.13*c+.07*d))
                yarn=math.cos(TAU*(64*u+2*v+.13*c))
                weave=.36*tw+.12*yarn+.16*d
                h=.28*weave+.05*c
                tone=1.02+.14*weave+.10*b+.05*c-.13*dirt
                rough=.76+.08*dirt+.05*weave+.02*b
                strength=.85
            elif kind=="Leather":
                grain=.62*c+.38*d
                pores=-smooth((grain+.35)*1.10)
                crease=math.cos(TAU*(9*u+4*v+.48*a+.30*b))
                scuff=smooth((b-.10)*1.65)
                h=.18*pores+.075*crease+.04*e
                tone=.99+.14*b+.06*c+.13*scuff-.13*dirt
                rough=.66+.15*dirt+.10*scuff+.035*grain
                strength=.75
            elif kind=="Skin":
                # Vary flesh tone weakly, no painted makeup/markings or waxy
                # shiny pores. Micro detail disappears in mips.
                pores=-smooth((c*.28+d*.45+e*.27+.15)*1.45)
                h=.075*pores+.025*c
                tone=1.005+.055*a+.038*b+.022*c-.015*dirt
                rough=.64+.055*b+.018*c+.025*dirt
                strength=.32
                dirt*=.15
            else: # Hair, restrained strand grain for sculpted hair cap/beard
                strand=math.cos(TAU*(93*u+3*v+.23*b+.11*c))
                cluster=math.cos(TAU*(22*u+2*v+.20*a+.18*c))
                h=.13*strand+.045*cluster+.03*d
                tone=1.025+.085*strand+.07*cluster+.075*b+.03*c
                rough=.74+.075*b+.05*cluster+.02*dirt
                strength=.47
                dirt*=.25
            tones[i]=clamp(tone,.76,1.22)
            roughs[i]=clamp(rough,.50,.96)
            heights[i]=h
            surface.extend((round(clamp((tones[i]-.72)/.56)*255),
                            round(roughs[i]*255),round(clamp(dirt)*255)))
    normal=bytearray()
    for y in range(w):
        yp=((y+1)%w)*w; ym=((y-1)%w)*w; row=y*w
        for x in range(w):
            dx=.5*(heights[row+(x+1)%w]-heights[row+(x-1)%w])
            dy=.5*(heights[yp+x]-heights[ym+x])
            nx=-dx*strength
            ny=-dy*strength # DirectX texture convention, V increasing down
            inv=1.0/math.sqrt(nx*nx+ny*ny+1.0)
            normal.extend((round((nx*inv*.5+.5)*255),round((ny*inv*.5+.5)*255),round((inv*.5+.5)*255)))
    stats={"tone_min":round(min(tones),4),"tone_max":round(max(tones),4),"tone_mean":round(sum(tones)/len(tones),4),
           "roughness_min":round(min(roughs),4),"roughness_max":round(max(roughs),4),"roughness_mean":round(sum(roughs)/len(roughs),4)}
    return {"Surface":png_bytes(bytes(surface),w),"NormalDX":png_bytes(bytes(normal),w)},stats

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path(__file__).parent/"Textures")
    parser.add_argument("--overwrite",action="store_true",help="Replace only generated T_RavenHumanV1_* files")
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    names=[f"T_RavenHumanV1_{kind}_{key}.png" for kind in TYPES for key in ("Surface","NormalDX")]
    targets=[args.out/name for name in names]+[args.out/"manifest.json"]
    if not args.overwrite and any(path.exists() for path in targets):
        raise SystemExit("Generated files already exist; inspect before --overwrite.")
    manifest={"version":VERSION,"size":SIZE,"layout":{"Surface":"R tone=(0.72+0.56*R); G roughness; B dirt","NormalDX":"RGB directx tangent normal"},
              "assets":{},"statistics":{}}
    for kind in TYPES:
        maps,stats=generate(kind)
        manifest["statistics"][kind]=stats
        for key,data in maps.items():
            name=f"T_RavenHumanV1_{kind}_{key}.png"
            path=args.out/name
            path.write_bytes(data)
            manifest["assets"][name]={"sha256":hashlib.sha256(data).hexdigest(),"size":len(data),"kind":kind,"map":key}
        print("RAVENWOOD_MALE_TEXTURES",kind,stats,flush=True)
    (args.out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print("RAVENWOOD_MALE_TEXTURE_GENERATOR_READY",len(names),args.out,flush=True)

if __name__=="__main__":
    main()
