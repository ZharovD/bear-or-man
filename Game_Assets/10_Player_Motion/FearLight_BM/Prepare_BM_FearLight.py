"""BM guarded source-only existing fear-rate modifier after accepted BI."""
import hashlib,json,subprocess,sys
from pathlib import Path
P=Path(sys.argv[1]).resolve();A=P/'Saved'/'BM_FearMechanic_Audit';O=A/'Candidate'
assert not O.exists()
S=P/'Source'/'Bear_or_man'
expected={'BearOrManCharacter.cpp':'30ddfc4da808a51b9567e864d1f404ff7808045e7796e8f3be97f0f46e95837f','BearOrManCharacter.h':'e37269de9e0b4c0e21effc9d0da9ce2d8f61d13beca0c26717be1c5f8dc29096','Flashlight.cpp':'a3fa2b76bec0116c3e521605d86c435ced7e0fe4b9eba130a5cec6fa5753b6bd','Flashlight.h':'cd7f8d3485e0ea35c86788cf322b321bfbbf53c2e2e498b64ace8f79da898f98'}
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for n,h in expected.items():assert sha(S/n)==h,(n,'BI/flashlight baseline changed')
# Preserve original non-ASCII bytes and mixed endings exactly.
files={n:(S/n).read_bytes() for n in expected}
def rep(data,old,new):
    a=old.encode('ascii');b=new.encode('ascii');assert data.count(a)==1,('anchor',old[:80],data.count(a))
    return data.replace(a,b,1)
h=files['Flashlight.h']
h=rep(h,'\tbool IsOn() const { return bIsOn; }\n','\tbool IsOn() const { return bIsOn; }\n\n    // Read-only actual held beam state, not a photometric exposure estimate.\n    bool HasWorkingHeldBeam() const;\n')
files['Flashlight.h']=h
s=files['Flashlight.cpp']
anchor='void AFlashlight::Toggle()'
i=s.index(anchor.encode('ascii'))
newline='\r\n' if s[i+len(anchor):i+len(anchor)+2]==b'\r\n' else '\n'
getter='''bool AFlashlight::HasWorkingHeldBeam() const
{
    // Do not infer comfort from an on flag alone or a stowed/dropped item.
    // No beam/battery/mobility/visibility mutation here.
    return bIsOn && IsHeld() && GetOwningCharacter()!=nullptr && !IsHidden() &&
        IsValid(BeamLight) && BeamLight->IsRegistered() && BeamLight->IsVisible() &&
        BeamLight->bAffectsWorld && BeamLight->Intensity>KINDA_SMALL_NUMBER;
}

'''
s=rep(s,anchor,getter.replace('\n',newline)+anchor)
files['Flashlight.cpp']=s
h=files['BearOrManCharacter.h']
anchor='\tvoid UpdateFear(float DeltaSeconds);\n'
h=rep(h,anchor,anchor+'''    bool HasWorkingFlashlightForFear() const;
#if !UE_BUILD_SHIPPING
    void UpdateFearLightQA(float DeltaSeconds,float FearBefore,bool bWorking);
    struct FFearLightQAState
    {
        int32 Phase=-1, LightSlot=INDEX_NONE, EmptySlot=INDEX_NONE, Samples=0, InitialItemCount=0;
        double Elapsed=0.0, FearDelta=0.0;
        float InitialHealth=0.f;
    } FearLightQA;
#endif
''')
files['BearOrManCharacter.h']=h
s=files['BearOrManCharacter.cpp']
s=rep(s,'#include "Components/SkeletalMeshComponent.h"\n','#include "Components/SkeletalMeshComponent.h"\n#include "Components/SpotLightComponent.h"\n')
# Dedicated fixture only, exactly as BI suppression; no production NPC change.
anchor='''    if (FParse::Param(FCommandLine::Get(),TEXT("RavenDirectionalSprintCheck")))
    {
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_PLAYER_MOTION_QA npcSuppressed=1 fixtureOnly=1"));
        return;
    }
'''
s=rep(s,anchor,anchor+'''    if (FParse::Param(FCommandLine::Get(),TEXT("RavenFearLightCheck")))
    {
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_FEAR_LIGHT_QA npcSuppressed=1 fixtureOnly=1"));
        return;
    }
''')
# Existing BI anonymous namespace unchanged except new independent rollback.
anchor='    // 0% extra speed directly backward, 38% sideways and 100% forward.\n'
s=rep(s,anchor,'''    bool UseLegacyFearLight()
    {
        static const bool bLegacy=FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyFearLight")) ||
            FParse::Param(FCommandLine::Get(),TEXT("RavenBaseline")) ||
            FParse::Param(FCommandLine::Get(),TEXT("RavenReferenceBaseline"));
        return bLegacy;
    }

'''+anchor)
helper='''bool ABearOrManCharacter::HasWorkingFlashlightForFear() const
{
    // The light must be the actual selected item in our hands, not just
    // owned somewhere in inventory or a lamp on the ground.
    const AFlashlight* Light=Inventory?Cast<AFlashlight>(Inventory->GetCurrentItem()):nullptr;
    return IsValid(Light) && Light->GetOwningCharacter()==this && Light->HasWorkingHeldBeam();
}

'''
s=rep(s,'void ABearOrManCharacter::UpdateFear(float DeltaSeconds)\n',helper+'void ABearOrManCharacter::UpdateFear(float DeltaSeconds)\n')
s=rep(s,'\tFear = FMath::Clamp(Fear + FearPerSecond * DeltaSeconds, 0.0f, MaxFear);\n','''#if !UE_BUILD_SHIPPING
    const float FearBefore=Fear;
#endif
    // Small symmetric passive-rate modifier. Not an illumination measurement:
    // a functioning held light offers a sense of control, no immunity.
    const bool bWorking=HasWorkingFlashlightForFear();
    const float Multiplier=UseLegacyFearLight()?1.f:(bWorking?.90f:1.10f);
    const float EffectiveRate=FearPerSecond*Multiplier;
    Fear = FMath::Clamp(Fear + EffectiveRate * DeltaSeconds, 0.0f, MaxFear);
''')
# Append QA call AFTER unchanged original panic/health block.
a=s.index(b'void ABearOrManCharacter::UpdateFear(float DeltaSeconds)\n')
b=s.index(b'void ABearOrManCharacter::Respawn()\n',a)
chunk=s[a:b];last=chunk.rfind(b'}')
assert last>=0
chunk=chunk[:last]+b'''#if !UE_BUILD_SHIPPING
    static const bool bFearLightCheck=FParse::Param(FCommandLine::Get(),TEXT("RavenFearLightCheck"));
    if (bFearLightCheck) { UpdateFearLightQA(DeltaSeconds,FearBefore,bWorking); }
#endif
'''+chunk[last:]
s=s[:a]+chunk+s[b:]
qa='''#if !UE_BUILD_SHIPPING
void ABearOrManCharacter::UpdateFearLightQA(float DeltaSeconds,float FearBefore,bool bWorking)
{
    APlayerController* PC=Cast<APlayerController>(Controller);
    if (!PC || !Inventory || !GetWorld() || !IsLocallyControlled()) { return; }
    auto& Q=FearLightQA;
    if (Q.Phase>=4) { return; }
    const bool bLegacy=UseLegacyFearLight();
    const auto ItemCount=[&]()
    {
        int32 N=0;
        for (const FInventorySlot& Slot : Inventory->GetSlots()) { N+=Slot.Count; }
        return N;
    };
    const auto Finish=[&](bool bPass,const TCHAR* Reason)
    {
        const int32 Phases=Q.Phase;
        Q.Phase=4;
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_FEAR_LIGHT_QA complete pass=%d phases=%d legacy=%d hpBefore=%.2f hpAfter=%.2f itemsBefore=%d itemsAfter=%d reason=%s"),
            bPass,Phases,bLegacy,Q.InitialHealth,Health,Q.InitialItemCount,ItemCount(),Reason);
        PC->ConsoleCommand(TEXT("quit"));
    };
    if (Q.Phase<0)
    {
        // Wait for the actual existing delayed inventory grant. Never spawn
        // a test light or inject a fake brightness/fear value.
        for (int32 I=0;I<Inventory->GetSlots().Num();++I)
        {
            if (IsValid(Cast<AFlashlight>(Inventory->GetSlots()[I].Item)))
            { Q.LightSlot=I; break; }
        }
        if (Q.LightSlot==INDEX_NONE)
        {
            if (GetWorld()->GetTimeSeconds()>5.0) { Finish(false,TEXT("no_actual_flashlight")); }
            return;
        }
        Q.EmptySlot=Inventory->FindFreeSlot();
        Q.InitialHealth=Health; Q.InitialItemCount=ItemCount();
        if (Q.EmptySlot==INDEX_NONE || FearPerSecond<=0.f || GetFearPercent()>=.20f ||
            !Inventory->SelectSlot(Q.LightSlot))
        { Finish(false,TEXT("fixture_precondition")); return; }
        AFlashlight* Light=Cast<AFlashlight>(Inventory->GetCurrentItem());
        if (!IsValid(Light)) { Finish(false,TEXT("select_failed")); return; }
        if (Light->IsOn()) { ToggleFlashlight(); }
        Q.Phase=0;Q.Elapsed=0.0;Q.FearDelta=0.0;Q.Samples=0;
        return;
    }
    const auto& Slots=Inventory->GetSlots();
    AFlashlight* Light=Slots.IsValidIndex(Q.LightSlot)?Cast<AFlashlight>(Slots[Q.LightSlot].Item):nullptr;
    if (!IsValid(Light)) { Finish(false,TEXT("light_lost")); return; }
    USpotLightComponent* Beam=Light->FindComponentByClass<USpotLightComponent>();
    if (!IsValid(Beam) || Beam->GetFName()!=FName(TEXT("BeamLight")))
    { Finish(false,TEXT("beam_missing_or_wrong")); return; }
    const bool bSelected=Inventory->GetCurrentItem()==Light;
    const bool bHeld=Light->IsHeld();
    const bool bOn=Light->IsOn();
    const bool bVisible=Beam->IsVisible();
    const bool bExpectedWorking=Q.Phase==1;
    const bool bExpectedSelected=Q.Phase!=3;
    const bool bExpectedOn=Q.Phase==1 || Q.Phase==2;
    const bool bStateOk=bWorking==bExpectedWorking && bSelected==bExpectedSelected &&
        bHeld==bExpectedSelected && bOn==bExpectedOn && bVisible==bExpectedWorking &&
        (!bSelected || Light->GetOwningCharacter()==this);
    if (!bStateOk || FMath::Abs(Health-Q.InitialHealth)>.05f || ItemCount()!=Q.InitialItemCount ||
        GetFearPercent()>=.20f)
    {
        UE_LOG(LogTemp,Warning,TEXT("RAVENWOOD_FEAR_LIGHT_QA invalidState phase=%d selected=%d held=%d on=%d visible=%d working=%d fear=%.3f"),
            Q.Phase,bSelected,bHeld,bOn,bVisible,bWorking,GetFearPercent());
        Finish(false,TEXT("actual_state_or_health_changed")); return;
    }
    // Real UpdateFear has just run for this frame. Measure the actual
    // integrated delta against its actual time, no artificial fear injection.
    Q.Elapsed+=DeltaSeconds;
    Q.FearDelta+=static_cast<double>(Fear-FearBefore);
    ++Q.Samples;
    if (Q.Elapsed<1.20) { return; }
    const float Expected=FearPerSecond*(bLegacy?1.f:(bExpectedWorking?.90f:1.10f));
    const double Measured=Q.FearDelta/Q.Elapsed;
    const bool bPass=Q.Samples>=6 && FMath::Abs(Measured-Expected)<.015 && Measured>0.0;
    const TCHAR* Label=Q.Phase==0?TEXT("selected_off"):Q.Phase==1?TEXT("selected_working"):
        Q.Phase==2?TEXT("selected_on_beam_invisible"):TEXT("unequipped");
    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_FEAR_LIGHT_QA phase=%s pass=%d selected=%d held=%d on=%d visible=%d working=%d elapsed=%.3f samples=%d fearDelta=%.4f rate=%.5f expected=%.5f"),
        Label,bPass,bSelected,bHeld,bOn,bVisible,bWorking,Q.Elapsed,Q.Samples,Q.FearDelta,Measured,Expected);
    if (!bPass) { Finish(false,TEXT("rate_mismatch")); return; }
    if (Q.Phase==0)
    {
        // Use the ordinary F action on the actual equipped actor.
        ToggleFlashlight();
    }
    else if (Q.Phase==1)
    {
        // QA-only fault injection: real on flag stays true, actual beam
        // component becomes invisible. Production must not reward this.
        Beam->SetVisibility(false);
    }
    else if (Q.Phase==2)
    {
        // Restore actual beam through existing API then select an actual empty
        // slot. Original OnUnequipped switches off/clears held state.
        Light->SetOn(true);
        if (!Inventory->SelectSlot(Q.EmptySlot)) { Finish(false,TEXT("unequip_failed")); return; }
    }
    ++Q.Phase;Q.Elapsed=0.0;Q.FearDelta=0.0;Q.Samples=0;
    if (Q.Phase==4) { Finish(true,TEXT("all_real_light_states")); }
}
#endif

'''
s=rep(s,'void ABearOrManCharacter::Respawn()\n',qa+'void ABearOrManCharacter::Respawn()\n')
files['BearOrManCharacter.cpp']=s
O.mkdir(parents=True)
for n,b in files.items():(O/n).write_bytes(b)
assert all(sha(S/n)==h for n,h in expected.items())
m={'version':'RAVEN_BM_FEAR_LIGHT_V1','base_commit':subprocess.check_output(['git','-C',str(P),'rev-parse','HEAD'],text=True).strip(),'base_tree':subprocess.check_output(['git','-C',str(P),'rev-parse','HEAD^{tree}'],text=True).strip(),'baseline_sha256':expected,'candidate_sha256':{n:sha(O/n) for n in expected},'protected_BK_audio_not_modified':{n:sha(S/n) for n in ('RavenForestAudio.cpp','RavenForestAudio.h')}}
(O/'BM_Manifest.json').write_text(json.dumps(m,indent=2),encoding='utf-8')
print(json.dumps(m,indent=2))
