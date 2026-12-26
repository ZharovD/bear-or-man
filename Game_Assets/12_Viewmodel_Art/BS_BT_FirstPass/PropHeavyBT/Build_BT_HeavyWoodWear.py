"""Original generic wood wear mask for decorative game art only. No external
photos, no artifact dimensions, no functional components. Source-only; run
only after the actual existing UV/material audit confirms suitability.
R=roughness variation, G=base-color modulation, B=grain/wear accent, A=opaque.
"""
from pathlib import Path
import argparse,hashlib,json,math,struct,zlib

def grain(x,y):
    # Periodic wavy grain with subtle fine pores; seamless repeat in x/y.
    warp=.16*math.sin(math.tau*(2*y))+ .065*math.sin(math.tau*(3*y+x))
    primary=.5+.5*math.sin(math.tau*(15*x+warp))
    secondary=.5+.5*math.sin(math.tau*(39*x+warp*1.7+.17*math.sin(math.tau*5*y)))
    pore=.5+.5*math.sin(math.tau*(93*x+warp*2.9+.08*math.sin(math.tau*9*y)))
    return .57*primary**3+.30*secondary**2+.13*pore**4

def build(out,size=512):
    rows=[];state=0xa4173d90
    for y in range(size):
        row=bytearray([0]);fy=y/size
        for x in range(size):
            fx=x/size;g=grain(fx,fy);state=(1664525*state+1013904223)&0xffffffff;noise=(state>>24)/255-.5
            val=lambda f:max(0,min(255,round(f)))
            row.extend((val(145+38*g+noise*8),val(211-46*g+noise*9),val(20+125*g+noise*13),255))
        rows.append(row)
    def chunk(tag,data):return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data)&0xffffffff)
    data=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',size,size,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(rows),9))+chunk(b'IEND',b'')
    p=out/'T_BT_HeavyWoodWear_RGBA.png';p.write_bytes(data);receipt={'version':'BT_HEAVY_GENERIC_WOOD_WEAR_V1','texture':p.name,'size':[size,size],'sha256':hashlib.sha256(data).hexdigest(),'builder_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'original_procedural_generic_surface_only':True,'channels':['roughness variation','base color modulation','grain/wear accent','opaque']};(out/'BT_HeavyWoodWear_Source.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);a=p.parse_args();out=a.out.resolve();root=Path(r'G:\Bear_or_man_UE59\Saved\BT_HeavyMaterial_Audit').resolve();assert out==root or root in out.parents
    audit=root/'UE_BT_Heavy_ReadOnlyReceipt.json';r=json.loads(audit.read_text(encoding='utf-8'));assert r['material_only_textured_candidate_ready'] and r['no_packages_dirty_or_saved'];out.mkdir(parents=True,exist_ok=True);build(out)