import hashlib,json,math,sys
from pathlib import Path
P=Path(r'G:\Bear_or_man_UE59');A=P/'Saved/BQ_RadioAudio_Audit';D=A/'Stage';S=P/'Source/Bear_or_man';m=json.loads((D/'Manifest.json').read_text());sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
for n,h in {**m['baseline_sha256'],**m['protected_sha256']}.items():assert sha(S/n)==h
for n,h in m['candidate_sha256'].items():assert sha(D/n)==h
# Original implementation uses a local integer noise seed; double precision reference
# quantization may differ slightly from actual C++ float PCM, so measure bounds, not exact CRC.
def make(confirmed):
 c=6480 if confirmed else 92400;s=0x9ca327d1 if confirmed else 0x42a9417b;slow=mid=fast=flutter=0.;pcm=[]
 def grain(t,o,d,a):return min(1.,(t-o)*a)*math.exp(-(t-o)*d) if t>=o else 0.
 def bell(t,o,l):q=(t-o)/l; return math.sin(math.pi*q) if 0<q<1 else 0
 for i in range(c):
  t=i/24000;s=(1664525*s+1013904223)&0xffffffff;n=(s>>8)/8388607.5-1;slow+=(n-slow)*.09;mid+=(n-mid)*.34;fast+=(n-fast)*.68;flutter+=(n-flutter)*.012;band=mid-slow;click=fast-mid
  if confirmed:val=.38*click*grain(t,.025,116,520)+.25*band*grain(t,.039,58,430)+.17*click*grain(t,.108,92,400)
  else:
   gate=.66*bell(t,.24,.62)+.39*bell(t,1.08,.48)+.78*bell(t,1.86,.69)+.45*bell(t,2.95,.56);texture=band*(1+max(-.35,min(.35,flutter*2.6)));val=.52*click*grain(t,.018,112,600)+.29*band*grain(t,.034,62,480)+.42*gate*gate*texture
  pcm.append(int(max(-.45,min(.45,val*min(1,(c-1-i)/280)))*23000))
 return pcm
rms=lambda v:math.sqrt(sum(i*i for i in v)/len(v))
qa={}
for name,confirm in [('call',False),('confirmed',True)]:
 pcm=make(confirm);assert pcm==make(confirm);peak=max(map(abs,pcm));assert 2500<peak<5500;assert pcm[0]==pcm[-1]==0;assert 160<rms(pcm)<650;assert all(i==0 for i in pcm[-int(.05*24000):]);assert len(pcm)==(6480 if confirm else 92400)
 if not confirm:
  for lo,hi in [(.90,1.08),(1.60,1.85),(2.60,2.90),(3.55,3.85)]:assert all(i==0 for i in pcm[int(lo*24000):int(hi*24000)])
 qa[name]={'samples':len(pcm),'duration_sec':len(pcm)/24000,'peak_i16':peak,'rms_i16':rms(pcm),'max_block_rms':max(rms(pcm[i:i+2400]) for i in range(0,len(pcm),2400)),'silent_end':True,'deterministic':True}
# Exact old method bodies outside deliberate call hooks; verify old audio generators and ambient state.
def body(s,a):
 start=s.index(a);i=s.index('{',start);d=0
 for j in range(i,len(s)):
  d+=(s[j]=='{')-(s[j]=='}')
  if d==0:return s[start:j+1]
 raise ValueError(a)
old=(S/'RavenForestAudio.cpp').read_bytes().decode('latin1');new=(D/'RavenForestAudio.cpp').read_bytes().decode('latin1')
for a in ['bool FState::IsEnabled(', 'bool FState::EnsureInitialized(', 'void FState::PlayStep(', 'void FState::UpdateAmbient(', 'void FState::UpdateFearBreath(', 'void FState::YieldFearBreathToEnvironment(', 'USoundWaveProcedural* MakeWave(', 'UAudioComponent* PlaySpatial(', 'TArray<int16> MakeWetDrips(', 'TArray<int16> MakeFearBreath(']:assert body(old,a)==body(new,a),a
assert 'FRandomStream' not in body(new,'TArray<int16> MakeRadioCue(')
old=(S/'BearOrManCharacter.cpp').read_bytes().decode('latin1');new=(D/'BearOrManCharacter.cpp').read_bytes().decode('latin1')
for a in ('void ABearOrManCharacter::UpdateEscapeStateQA(', 'void ABearOrManCharacter::UpdateEscapeRouteQA(', 'void ABearOrManCharacter::EndPlay(', 'void ABearOrManCharacter::ToggleGrab(', 'void ABearOrManCharacter::UpdateFear('):assert body(old,a)==body(new,a),a
assert new.count('HorrorAudio.PlayRadioCue(')==2
assert 'S.Phase=RavenEscape::EPhase::Calling;S.Calling=Target;S.CallStart=GetWorld()->GetTimeSeconds();\n        HorrorAudio.PlayRadioCue(this,S.Calling.Point,false);' in new
assert 'S.Phase=RavenEscape::EPhase::Won;S.WinAt=Now;\n            HorrorAudio.PlayRadioCue(this,S.Calling.Point,true);' in new
r={'static_PASS':True,'manifest_sha256':sha(D/'Manifest.json'),'protected_assets_and_sources_unchanged':True,'existing_audio_generators_and_scheduler_exact':True,'existing_BP_QA_and_interactions_exact':True,'actual_transition_only_start_and_confirm':True,'portable_PCM_reference':qa,'qualification':'reference is double precision not actual UE float playback; CRC logged at runtime; no audio files generated'};(A/'BQ_StaticQA.json').write_text(json.dumps(r,indent=2),encoding='utf-8');print(json.dumps(r,indent=2))