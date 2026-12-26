"""BK static preservation, deterministic noise-envelope reference and gate state tests."""
import hashlib,json,math,struct,sys
from pathlib import Path
P=Path(sys.argv[1]).resolve();A=P/'Saved'/'BK_HorrorMechanic_Audit';C=A/'CandidateV2'
m=json.loads((C/'BK_Manifest.json').read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for n,h in m['baseline_sha256'].items():assert sha(P/'Source'/'Bear_or_man'/n)==h
for n,h in m['candidate_sha256'].items():assert sha(C/n)==h
old=(P/'Source'/'Bear_or_man'/'RavenForestAudio.cpp').read_text(encoding='utf-8')
new=(C/'RavenForestAudio.cpp').read_text(encoding='utf-8')
def body(s,anchor):
    k=s.index(anchor);start=s.index('{',k);level=0
    for i in range(start,len(s)):
        if s[i]=='{':level+=1
        elif s[i]=='}':
            level-=1
            if level==0:return s[k:i+1]
    raise AssertionError(anchor)
unchanged=['float Grain(','float Bell(','TArray<int16> MakeFootstep(','TArray<int16> MakeCabinFootstep(','TArray<int16> MakeEvent(','TArray<int16> MakeWetDrips(','USoundWaveProcedural* MakeWave(','UAudioComponent* PlaySpatial(','bool FindSoundSite(','bool FindWetDripSite(','void FState::PlayStep(','bool FState::IsEnabled()']
assert all(body(old,a)==body(new,a) for a in unchanged)
ambient=body(new,'void FState::UpdateAmbient(')
assert ''.join(line for line in ambient.splitlines(keepends=True) if line.strip() not in ('YieldFearBreathToEnvironment();','UpdateFearBreath(Player,Now);'))==body(old,'void FState::UpdateAmbient(')
# All old scheduling, event/cabin/wind RNG and voice blocks exact apart from
# those explicit priority hooks. No player game state writes outside QA.
f=body(new,'void FState::UpdateFearBreath(ABearOrManCharacter')
assert 'AddFear(' not in f and 'AddHealth(' not in f and 'GetFearPercent()' in f
assert 'FearBreathRandom' in f and all(x not in f for x in ('StepRandom','EventRandom','WetDripRandom','WindRandom','CabinStepRandom','CabinCreakRandom'))
assert 'Now+.25' in f and 'Fear<.52f' in f and 'Fear>=.65f' in f and 'Now+35.0' in f and 'Now+1.6' in f
assert 'SpawnSound2D(Player,Wave,.26f,Pitch)' in f and 'NextEventTime-Now<1.3' in f
assert 'LastEvent.IsValid() && LastEvent->IsPlaying()' in f and 'LastWind.IsValid() && LastWind->IsPlaying()' in f
assert 'if (!Voice)' in f and f.index('if (!Voice)')<f.index('NextFearBreathAllowed=Now+35.0')
assert body(new,'void FState::YieldFearBreathToEnvironment(').count('Voice->Stop()')==1
# Gate reference: production threshold/hysteresis/cooldown and pending
# priority cases, not engine proof. Track successful voice only.
class Gate:
    def __init__(self):self.arm=True;self.pending=0.;self.allowed=0.;self.count=0;self.rearm=0;self.skip=0
    def update(self,t,f,busy=False,voice=True):
        if f<.52:
            if not self.arm:self.rearm+=1
            self.arm=True;self.pending=0.;return 'low'
        if self.arm and f>=.65:
            self.arm=False
            if t<self.allowed:self.skip+=1;return 'cooldown'
            self.pending=t+1.6
        if not self.pending:return 'hold'
        if f<.65 or t>self.pending:self.pending=0.;return 'expired'
        if busy:return 'pending'
        self.pending=0.
        if not voice:return 'null'
        self.count+=1;self.allowed=t+35.;return 'played'
g=Gate()
assert g.update(0,.45)=='low' and g.update(.5,.68)=='played'
for i in range(1,100):assert g.update(.5+i/4,.7)=='hold'
assert g.count==1 and g.update(26,.4)=='low' and g.update(27,.68)=='cooldown'
assert g.update(36,.68)=='hold' and g.count==1
assert g.update(37,.4)=='low' and g.update(38,.68)=='played' and g.count==2
assert g.rearm==2 and g.skip==1
g=Gate();assert g.update(1,.7,True)=='pending' and g.update(1.5,.7,True)=='pending' and g.update(2,.7)=='played'
g=Gate();assert g.update(1,.7,True)=='pending' and g.update(2.7,.7,True)=='expired' and g.count==0
g=Gate();assert g.update(1,.7,False,False)=='null' and g.count==0 and g.allowed==0 and g.update(2,.7)=='hold'
g=Gate();assert g.update(1,.7,True)=='pending' and g.update(1.2,.51)=='low' and g.update(2,.7)=='played'
# Noise-only reference, deterministic seed recurrence in double precision.
class RNG:
    def __init__(self,s):self.s=s&0xffffffff
    def rand(self,a,b):
        self.s=(self.s*196314165+907633515)&0xffffffff
        f=struct.unpack('<f',struct.pack('<I',0x3f800000|(self.s&0x007fffff)))[0]-1.
        return a+(b-a)*f
def bell(t,a,l):
    q=(t-a)/l
    return math.sin(math.pi*q) if 0<q<1 else 0.
def render(seed):
    r=RNG(seed)
    si=r.rand(.045,.085);il=r.rand(.255,.330);so=r.rand(.420,.505);ol=r.rand(.490,.625);ar=r.rand(.38,.51)
    low=mid=fast=flutter=0.;pcm=[]
    for i in range(28800):
        t=i/24000.;n=r.rand(-1,1)
        low+=(n-low)*.020;mid+=(n-mid)*.102;fast+=(n-fast)*ar;flutter+=(n-flutter)*.005
        body=mid-low;air=fast-mid;inh=bell(t,si,il);ex=bell(t,so,ol)
        v=(.58*inh*inh*(.56*air+.33*body+.05*(n-fast))+.78*ex*ex*(.43*air+.58*body+.03*(n-fast)))*(1.+max(-.2,min(.2,flutter*1.25)))
        pcm.append(int(max(-1.,min(1.,v*min(1.,(28799-i)/280.)))*23000.))
    return pcm,(si,il,so,ol)
rows=[]
for i in range(32):
    seed=314159+i;pcm,(si,il,so,ol)=render(seed)
    assert pcm[0]==pcm[-1]==0 and pcm==render(seed)[0] and so>si+il
    peak=max(abs(v) for v in pcm);rms=math.sqrt(sum(v*v for v in pcm)/len(pcm))
    assert 400<peak<12000 and rms>50
    assert max(abs(v) for v in pcm[round((si+il+.001)*24000):round((so-.001)*24000)])==0
    rows.append({'seed':seed,'peak_dBFS':20*math.log10(peak/32768),'rms_dBFS':20*math.log10(rms/32768),'gap_sec':so-(si+il),'pcm_sha256':hashlib.sha256(struct.pack('<'+'h'*len(pcm),*pcm)).hexdigest()})
report={'static_unchanged':unchanged,'old_ambient_exact_except_priority_hooks':True,'gate_reference_pass':True,'numeric_noise_reference_not_engine':True,'seed_count':32,'peak_dBFS_range':[min(r['peak_dBFS'] for r in rows),max(r['peak_dBFS'] for r in rows)],'rms_dBFS_range':[min(r['rms_dBFS'] for r in rows),max(r['rms_dBFS'] for r in rows)],'gap_sec_range':[min(r['gap_sec'] for r in rows),max(r['gap_sec'] for r in rows)],'rows':rows}
(A/'BK_StaticDSP_QA.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('RAVEN_BK_STATIC_DSP_PASS',json.dumps({k:v for k,v in report.items() if k!='rows'}))

