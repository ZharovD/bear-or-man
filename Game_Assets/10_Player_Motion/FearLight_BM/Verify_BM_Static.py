"""BM static preservation and numeric rates, no engine runtime."""
import hashlib,json,math,sys
from pathlib import Path
P=Path(sys.argv[1]).resolve();A=P/'Saved'/'BM_FearMechanic_Audit';C=A/'Candidate'
m=json.loads((C/'BM_Manifest.json').read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for n,h in m['baseline_sha256'].items():assert sha(P/'Source'/'Bear_or_man'/n)==h
for n,h in m['candidate_sha256'].items():assert sha(C/n)==h
for n,h in m['protected_BK_audio_not_modified'].items():assert sha(P/'Source'/'Bear_or_man'/n)==h
def read(n,live):return ((P/'Source'/'Bear_or_man' if live else C)/n).read_bytes().decode('latin1')
def body(s,anchor):
    k=s.index(anchor);start=s.index('{',k);level=0
    for i in range(start,len(s)):
        if s[i]=='{':level+=1
        elif s[i]=='}':
            level-=1
            if level==0:return s[k:i+1]
    raise AssertionError(anchor)
old=read('BearOrManCharacter.cpp',True);new=read('BearOrManCharacter.cpp',False)
unchanged=['void ABearOrManCharacter::ApplyMovementSettings()','bool UseLegacyDirectionalSprint()','float DirectionalSprintBoost(','void ABearOrManCharacter::Tick(','void ABearOrManCharacter::UpdateDirectionalSprintQA()','void ABearOrManCharacter::CalcCamera(','void ABearOrManCharacter::UpdateStepFeedback(','void ABearOrManCharacter::UpdateArms(','void ABearOrManCharacter::MoveForward(','void ABearOrManCharacter::MoveRight(','void ABearOrManCharacter::StartSprint()','void ABearOrManCharacter::StopSprint()','float ABearOrManCharacter::GetFearPercent()','void ABearOrManCharacter::AddFear(','void ABearOrManCharacter::AddHealth(','float ABearOrManCharacter::TakeDamage(','void ABearOrManCharacter::Respawn()','void ABearOrManCharacter::ToggleFlashlight()']
assert all(body(old,a)==body(new,a) for a in unchanged)
fear0=body(old,'void ABearOrManCharacter::UpdateFear(');fear1=body(new,'void ABearOrManCharacter::UpdateFear(')
health='if (GetFearPercent() >= PanicFearThreshold)'
assert body(fear0,health)==body(fear1,health)
assert 'Fear = FMath::Clamp(Fear + EffectiveRate * DeltaSeconds, 0.0f, MaxFear);' in fear1
assert 'const float Multiplier=UseLegacyFearLight()?1.f:(bWorking?.90f:1.10f);' in fear1
assert 'Inventory->GetCurrentItem()' in body(new,'bool ABearOrManCharacter::HasWorkingFlashlightForFear()')
assert 'Light->GetOwningCharacter()==this' in body(new,'bool ABearOrManCharacter::HasWorkingFlashlightForFear()')
# Getter-only flashlight change; actual setter/equip/tick/drop bytes unchanged.
light0=read('Flashlight.cpp',True);light1=read('Flashlight.cpp',False)
getter=body(light1,'bool AFlashlight::HasWorkingHeldBeam() const')
assert light1.replace(getter+('\r\n\r\n' if '\r\n' in getter else '\n\n'),'')==light0
assert all(x in getter for x in ('bIsOn','IsHeld()','GetOwningCharacter()!=nullptr','!IsHidden()','IsValid(BeamLight)','BeamLight->IsRegistered()','BeamLight->IsVisible()','BeamLight->bAffectsWorld','BeamLight->Intensity>KINDA_SMALL_NUMBER'))
assert not any(x in getter for x in ('SetOn','SetVisibility','SetIntensity','Toggle('))
qa=body(new,'void ABearOrManCharacter::UpdateFearLightQA(')
assert 'Fear-FearBefore' in qa and 'Q.Elapsed+=DeltaSeconds' in qa and 'Inventory->SelectSlot(Q.LightSlot)' in qa and 'ToggleFlashlight();' in qa and 'Beam->SetVisibility(false)' in qa and 'Inventory->SelectSlot(Q.EmptySlot)' in qa
assert 'AddFear(' not in qa and 'AddHealth(' not in qa and 'Fear=' not in qa and 'Health=' not in qa.replace('Q.InitialHealth=Health','')
assert 'RavenLegacyFearLight' in new
# Actual old flashlight/light and all existing fear/health mechanisms preserved.
# Numeric reference for default tuning, not measured UE integration.
base=.5;rates={'legacy':base,'working':base*.90,'not_working':base*1.10}
assert math.isclose((rates['working']+rates['not_working'])/2,base)
times={k:80/v for k,v in rates.items()}
assert all(v>0 for v in rates.values())
cases={'selected_off':False,'selected_working':True,'selected_on_beam_invisible':False,'unequipped':False}
qa_expected={k:rates['working' if v else 'not_working'] for k,v in cases.items()}
# float32 check actual delta/time estimator tolerance under multiple rates.
import struct
f32=lambda x:struct.unpack('<f',struct.pack('<f',x))[0]
measured={}
for fps in (15,30,60,120):
    rows={}
    for name,r in qa_expected.items():
        t=d=0.;fear=f32(5.0)
        while t<1.20:
            before=fear;dt=f32(1/fps);fear=f32(fear+f32(f32(r)*dt));t+=dt;d+=fear-before
        rows[name]=d/t
        assert abs(rows[name]-r)<.015
    measured[str(fps)]=rows
report={'unchanged_accepted_BI_and_old_gameplay':unchanged,'old_panic_health_block_exact':True,'flashlight_cpp_getter_only':True,'protected_BK_exact':True,'reference_rates_points_sec':rates,'reference_panic80_sec':times,'reference_50_50_average':base,'actual_fixture_expected_rates_not_runtime':qa_expected,'float32_numeric_reference':measured}
(A/'BM_StaticQA.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('RAVEN_BM_STATIC_PASS',json.dumps(report))
