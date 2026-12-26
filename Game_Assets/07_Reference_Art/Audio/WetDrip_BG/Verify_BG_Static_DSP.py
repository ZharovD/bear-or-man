"""Static preservation + lightweight numerical reference, no audio output."""
import math,struct,hashlib,json,sys
from pathlib import Path
P=Path(sys.argv[1]).resolve();A=P/'Saved'/'BG_HorrorAudio_Audit';C=A/'Candidate'
old=(P/'Source'/'Bear_or_man'/'RavenForestAudio.cpp').read_text(encoding='utf-8')
new=(C/'RavenForestAudio.cpp').read_text(encoding='utf-8')
manifest=json.loads((C/'BG_Manifest.json').read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for name,h in manifest['baseline_sha256'].items():assert sha(P/'Source'/'Bear_or_man'/name)==h
for name,h in manifest['candidate_sha256'].items():assert sha(C/name)==h
def body(s,anchor):
    k=s.index(anchor);start=s.index('{',k);level=0
    for i in range(start,len(s)):
        if s[i]=='{':level+=1
        elif s[i]=='}':
            level-=1
            if level==0:return s[k:i+1]
    raise AssertionError(anchor)
unchanged=['float Grain(','float Bell(','TArray<int16> MakeFootstep(','TArray<int16> MakeCabinFootstep(','TArray<int16> MakeEvent(','USoundWaveProcedural* MakeWave(','UAudioComponent* PlaySpatial(','bool FindSoundSite(','void FState::PlayStep(','void FState::Stop()']
assert all(body(old,a)==body(new,a) for a in unchanged)
gust='        // Match the exact visual weather strength;'
assert old[old.index(gust):]==new[new.index(gust):]
site=body(new,'bool FindWetDripSite(')
assert 'Trial<6' in site and 'Surface.Surface!=ESurface::ShallowWater' in site and 'Surface.WaterDepthCm<=2.5f' in site
assert 'At=Floor.ImpactPoint+FVector(0,0,Depth+5.f)' in site
a=new.index('const auto TryWetDrip=');b=new.index('const bool bBusy',a)
assert 'EventRandom' not in new[a:b] and 'LastEvent=Voice' in new[a:b]
assert new.index('const TArray<int16> PCM = MakeEvent(Kind, EventRandom);')<new.index('const float Pitch=EventRandom.FRandRange(.93f,1.07f);')<new.index('if (bCheck || !TryWetDrip(0.f))')
assert 'EventRandom.FRandRange(28.0f, 76.0f)' in new and 'EventRandom.FRandRange(16.0f, 38.0f)' in new
# Reference seeded recurrence and double-precision math, not engine PCM bit proof.
class RNG:
    def __init__(self,seed):self.seed=seed&0xffffffff
    def rand(self,a,b):
        self.seed=(self.seed*196314165+907633515)&0xffffffff
        f=struct.unpack('<f',struct.pack('<I',0x3f800000|(self.seed&0x007fffff)))[0]-1.
        return a+(b-a)*f
def grain(t,o,decay,attack=1000.):
    if t<o:return 0.
    q=t-o;return min(1.,q*attack)*math.exp(-q*decay)
def drop(t,o,base,sweep,low,high):
    if t<o:return 0.
    q=t-o;phase=math.tau*(base*q+sweep*(1.-math.exp(-87.*q))/87.)
    return (.22*math.sin(phase)+.37*low)*grain(t,o,91.,700.)+.29*high*grain(t,o+.003,155.,950.)+.23*high*grain(t,o+.019,63.,330.)
def render(seed):
    r=RNG(seed)
    a=r.rand(.055,.095);b=r.rand(.245,.385);basea=r.rand(515,775);baseb=r.rand(430,670);sa=r.rand(300,540);sb=r.rand(245,435);gb=r.rand(.43,.65)
    low=mid=fast=0.;pcm=[]
    for i in range(13920):
        t=i/24000.;n=r.rand(-1,1);low+=(n-low)*.036;mid+=(n-mid)*.21;fast+=(n-fast)*.67
        value=drop(t,a,basea,sa,mid-low,fast-mid)+gb*drop(t,b,baseb,sb,mid-low,fast-mid)
        pcm.append(int(max(-1.,min(1.,value*min(1.,(13919-i)/280.)))*23000.))
    return pcm,(a,b,gb)
results=[]
for seed in range(32):
    pcm,(a,b,g)=render(314159+seed)
    assert len(pcm)==13920 and pcm[0]==pcm[-1]==0
    peak=max(abs(v) for v in pcm);rms=math.sqrt(sum(v*v for v in pcm)/len(pcm))
    assert 500<peak<14000 and rms>50 and b-a>=.15
    raw=struct.pack('<'+'h'*len(pcm),*pcm)
    assert pcm==render(314159+seed)[0]
    # Check first transient and second (quieter envelope), separated by quiet gap.
    win=lambda x,y:math.sqrt(sum(v*v for v in pcm[round(x*24000):round(y*24000)])/max(1,round(y*24000)-round(x*24000)))
    assert win(a,a+.075)>win(a+.11,b-.022)
    assert win(b,b+.075)>win(a+.11,b-.022)
    results.append({'seed':314159+seed,'peak_dBFS':20*math.log10(peak/32768),'rms_dBFS':20*math.log10(rms/32768),'separation_sec':b-a,'pcm_sha256':hashlib.sha256(raw).hexdigest()})
report={'reference_not_engine':True,'unchanged_source_blocks':unchanged+['gust+stop tail'],'seed_count':len(results),'peak_dBFS_range':[min(r['peak_dBFS'] for r in results),max(r['peak_dBFS'] for r in results)],'rms_dBFS_range':[min(r['rms_dBFS'] for r in results),max(r['rms_dBFS'] for r in results)],'separation_sec_range':[min(r['separation_sec'] for r in results),max(r['separation_sec'] for r in results)],'results':results}
(A/'BG_StaticDSP_QA.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('RAVEN_BG_STATIC_DSP_PASS',json.dumps({k:v for k,v in report.items() if k!='results'}))
