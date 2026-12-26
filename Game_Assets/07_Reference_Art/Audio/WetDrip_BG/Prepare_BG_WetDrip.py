"""Build isolated BG candidate only; exact baseline, no live writes."""
import hashlib,json,sys,subprocess
from pathlib import Path
P=Path(sys.argv[1]).resolve();A=(P/'Saved'/'BG_HorrorAudio_Audit').resolve();O=A/'Candidate'
assert not O.exists()
SRC=P/'Source'/'Bear_or_man'
expected={'RavenForestAudio.cpp':'e24da2bc38cb8d0a005c143b09149de08c5263932891c7b18caa1f7f6771a81f','RavenForestAudio.h':'85e9fc296c848bca946f6854cbc5d999f1dd51b66d3475dc71e5e2c9bcad5dc8'}
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for name,h in expected.items():assert sha(SRC/name)==h,(name,'baseline changed')
def rep(s,old,new):
    assert s.count(old)==1,('anchor',old[:100],s.count(old))
    return s.replace(old,new,1)
h=(SRC/'RavenForestAudio.h').read_text(encoding='utf-8')
h=rep(h,'        FRandomStream EventRandom;\n','        FRandomStream EventRandom;\n        FRandomStream WetDripRandom;\n')
h=rep(h,'        double NextEventTime = 0.0;\n','        double NextEventTime = 0.0;\n        double NextWetDripAllowed = 0.0;\n')
h=rep(h,'        bool bCheck = false;\n','        bool bCheck = false;\n        bool bWetDripCheck = false;\n')
s=(SRC/'RavenForestAudio.cpp').read_text(encoding='utf-8')
insert='''        // Two irregular small surface drops, not steps, rain or a musical cue.
        // Noise excites a brief downward bubble resonance; the second impact is
        // quieter. No loop, long tone, external recording or extra active voice.
        TArray<int16> MakeWetDrips(FRandomStream& Rng)
        {
            constexpr int32 Count = 13920; // .58s at 24kHz
            TArray<int16> PCM;
            PCM.SetNumUninitialized(Count);
            const float StartA=Rng.FRandRange(.055f,.095f);
            const float StartB=Rng.FRandRange(.245f,.385f);
            const float BaseA=Rng.FRandRange(515.f,775.f);
            const float BaseB=Rng.FRandRange(430.f,670.f);
            const float SweepA=Rng.FRandRange(300.f,540.f);
            const float SweepB=Rng.FRandRange(245.f,435.f);
            const float GainB=Rng.FRandRange(.43f,.65f);
            float Low=0.f,Mid=0.f,Fast=0.f;
            const auto Drop=[](float T,float Offset,float Base,float Sweep,float LowNoise,float HighNoise)
            {
                if (T<Offset) { return 0.f; }
                const float Q=T-Offset;
                // Analytic integral of a fast-decaying frequency excursion, only
                // a short damped nonharmonic transient, with splash noise.
                const float Phase=2.f*PI*(Base*Q+Sweep*(1.f-FMath::Exp(-87.f*Q))/87.f);
                return (.22f*FMath::Sin(Phase)+.37f*LowNoise)*Grain(T,Offset,91.f,700.f)
                    +.29f*HighNoise*Grain(T,Offset+.003f,155.f,950.f)
                    +.23f*HighNoise*Grain(T,Offset+.019f,63.f,330.f);
            };
            for (int32 I=0;I<Count;++I)
            {
                const float T=static_cast<float>(I)/Rate;
                const float N=Rng.FRandRange(-1.f,1.f);
                Low+=(N-Low)*.036f; Mid+=(N-Mid)*.21f; Fast+=(N-Fast)*.67f;
                const float Body=Mid-Low, Splash=Fast-Mid;
                const float Value=Drop(T,StartA,BaseA,SweepA,Body,Splash)+
                    GainB*Drop(T,StartB,BaseB,SweepB,Body,Splash);
                const float Tail=FMath::Min(1.f,static_cast<float>(Count-1-I)/280.f);
                PCM[I]=static_cast<int16>(FMath::Clamp(Value*Tail,-1.f,1.f)*23000.f);
            }
            return PCM;
        }

'''
s=rep(s,'        USoundWaveProcedural* MakeWave(const TArray<int16>& PCM)\n',insert+'        USoundWaveProcedural* MakeWave(const TArray<int16>& PCM)\n')
site='''        // A wet sound is only available at an actual registered water surface,
        // never from a biome guess. Six bounded static floor probes per eligible
        // rare slot, separate RNG, no persistent actor/collision or navigation.
        bool FindWetDripSite(ABearOrManCharacter* Player, AForestGenerator* Forest, FRandomStream& Rng,
            FVector& At, float& Depth)
        {
            UWorld* World=Player->GetWorld();
            FCollisionQueryParams Q(SCENE_QUERY_STAT(RavenWetDripSite),false,Player);
            const FCollisionObjectQueryParams Objects(ECC_WorldStatic);
            const float Angle0=Rng.FRandRange(-PI,PI);
            for (int32 Trial=0;Trial<6;++Trial)
            {
                const float Angle=Angle0+static_cast<float>(Trial)*(2.f*PI/6.f)+Rng.FRandRange(-.16f,.16f);
                const float Rad=Rng.FRandRange(400.f,950.f);
                const FVector P=Player->GetActorLocation()+FVector(FMath::Cos(Angle)*Rad,FMath::Sin(Angle)*Rad,0.f);
                FHitResult Floor;
                if (!World->LineTraceSingleByObjectType(Floor,P+FVector(0,0,1300),P-FVector(0,0,1800),Objects,Q) ||
                    Floor.GetActor()!=Forest || Floor.ImpactNormal.Z<=.5f) { continue; }
                const FSurfaceSample Surface=Forest->SampleForestAudio(Floor.ImpactPoint);
                if (Surface.Surface!=ESurface::ShallowWater || Surface.WaterDepthCm<=2.5f) { continue; }
                Depth=Surface.WaterDepthCm;
                At=Floor.ImpactPoint+FVector(0,0,Depth+5.f);
                return true;
            }
            return false;
        }
'''
s=rep(s,'            return false;\n        }\n    }\n\n    bool FState::IsEnabled()', '            return false;\n        }\n\n'+site+'    }\n\n    bool FState::IsEnabled()')
s=rep(s,'        bCheck = FParse::Param(FCommandLine::Get(), TEXT("RavenHorrorAudioCheck"));\n','''        bCheck = FParse::Param(FCommandLine::Get(), TEXT("RavenHorrorAudioCheck"));
        bWetDripCheck = FParse::Param(FCommandLine::Get(), TEXT("RavenWetDripCheck")) &&
            !FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyWetDripAudio"));
''')
s=rep(s,'        EventRandom.Initialize(static_cast<int32>(Seed ^ 0x3177ad8fu));\n','        EventRandom.Initialize(static_cast<int32>(Seed ^ 0x3177ad8fu));\n        WetDripRandom.Initialize(static_cast<int32>(Seed ^ 0xc4812e95u));\n')
s=rep(s,'        NextEventTime = Now + (bCheck ? 2.5f : EventRandom.FRandRange(16.0f, 38.0f));\n','''        NextEventTime = Now + (bWetDripCheck ? .7f : (bCheck ? 2.5f : EventRandom.FRandRange(16.0f, 38.0f)));
        NextWetDripAllowed = Now;
''')
old='''            const int32 Index = EventIndex++;
            const EEvent Kind = static_cast<EEvent>(bCheck ? Index % 3 : EventRandom.RandRange(0, 2));
            NextEventTime = Now + (bCheck ? 6.0f : EventRandom.FRandRange(28.0f, 76.0f));
            FVector Source;
            if (!(LastEvent.IsValid() && LastEvent->IsPlaying()) && FindSoundSite(Player, Forest.Get(), EventRandom, 1600.0f, 3500.0f, 70.0f, Source))
            {
                const TArray<int16> PCM = MakeEvent(Kind, EventRandom);
                UAudioComponent* Voice = PlaySpatial(Player, Source, PCM, 0.47f, 5200.0f, EventRandom.FRandRange(.93f, 1.07f));
                LastEvent = Voice;
                if (bCheck)
                {
                    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_AUDIO_QA event=%d type=%s distanceM=%.2f source=%s nextIn=%.2f samples=%d voice=%d"),
                        Index, EventName(Kind), FVector::Dist(Player->GetActorLocation(), Source)/100.0,
                        *Source.ToString(), NextEventTime-Now, PCM.Num(), Voice != nullptr);
                }
            }
            else if (bCheck) { UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_AUDIO_QA event=%d skipped=no_safe_ground_or_busy"), Index); }'''
new='''            const int32 Index = EventIndex++;
            static const bool bLegacyWetDrip=FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyWetDripAudio"));
            const auto TryWetDrip=[&](float PlayerDepth) -> bool
            {
                if (bLegacyWetDrip || Now<NextWetDripAllowed) { return false; }
                FVector At=FVector::ZeroVector; float Depth=0.f;
                if (!FindWetDripSite(Player,Forest.Get(),WetDripRandom,At,Depth)) { return false; }
                const TArray<int16> PCM=MakeWetDrips(WetDripRandom);
                UAudioComponent* Voice=PlaySpatial(Player,At,PCM,.34f,1800.f,WetDripRandom.FRandRange(.97f,1.04f));
                LastEvent=Voice; // replacement for the existing ambient voice, never layered
                NextWetDripAllowed=Now+WetDripRandom.FRandRange(95.f,150.f);
                if (bWetDripCheck)
                {
                    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_WET_DRIP_QA event=%d emitted=1 playerDepthCm=%.2f sourceDepthCm=%.2f distanceM=%.2f source=%s cooldown=%.2f samples=%d voice=%d"),
                        Index,PlayerDepth,Depth,FVector::Dist2D(Player->GetActorLocation(),At)/100.0,*At.ToString(),
                        NextWetDripAllowed-Now,PCM.Num(),Voice!=nullptr);
                }
                return true;
            };
            const bool bBusy=LastEvent.IsValid() && LastEvent->IsPlaying();
            if (bWetDripCheck)
            {
                // Short fixture schedule only; wait for actual grounded crossing,
                // and use the exact same bounded spatial placement/synthesis as production.
                NextEventTime=Now+1.1;
                float PlayerDepth=0.f;
                const UCharacterMovementComponent* Move=Player->GetCharacterMovement();
                if (Move && Move->IsMovingOnGround() && Move->CurrentFloor.IsWalkableFloor() &&
                    Move->CurrentFloor.HitResult.GetActor()==Forest.Get())
                {
                    const FSurfaceSample Surface=Forest->SampleForestAudio(Move->CurrentFloor.HitResult.ImpactPoint);
                    if (Surface.Surface==ESurface::ShallowWater) { PlayerDepth=Surface.WaterDepthCm; }
                }
                if (!bBusy && PlayerDepth>2.5f && TryWetDrip(PlayerDepth)) { NextEventTime=NextWetDripAllowed; }
                else
                {
                    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_WET_DRIP_QA event=%d emitted=0 playerDepthCm=%.2f reason=%s"),
                        Index,PlayerDepth,bBusy?TEXT("busy"):PlayerDepth<=2.5f?TEXT("dry_ground"):TEXT("no_water_site_or_cooldown"));
                }
            }
            else
            {
                const EEvent Kind = static_cast<EEvent>(bCheck ? Index % 3 : EventRandom.RandRange(0, 2));
                NextEventTime = Now + (bCheck ? 6.0f : EventRandom.FRandRange(28.0f, 76.0f));
                FVector Source;
                if (!bBusy && FindSoundSite(Player, Forest.Get(), EventRandom, 1600.0f, 3500.0f, 70.0f, Source))
                {
                    // Preserve EXACT old EventRandom consumption even when the
                    // wet variant replaces this slot. Old QA sequence stays exact.
                    const TArray<int16> PCM = MakeEvent(Kind, EventRandom);
                    const float Pitch=EventRandom.FRandRange(.93f,1.07f);
                    if (bCheck || !TryWetDrip(0.f))
                    {
                        UAudioComponent* Voice=PlaySpatial(Player,Source,PCM,.47f,5200.f,Pitch);
                        LastEvent=Voice;
                        if (bCheck)
                        {
                            UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_AUDIO_QA event=%d type=%s distanceM=%.2f source=%s nextIn=%.2f samples=%d voice=%d"),
                                Index, EventName(Kind), FVector::Dist(Player->GetActorLocation(), Source)/100.0,
                                *Source.ToString(), NextEventTime-Now, PCM.Num(), Voice != nullptr);
                        }
                    }
                }
                else if (bCheck) { UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_AUDIO_QA event=%d skipped=no_safe_ground_or_busy"), Index); }
            }'''
s=rep(s,old,new)
O.mkdir(parents=True)
for name,text in [('RavenForestAudio.cpp',s),('RavenForestAudio.h',h)]:(O/name).write_bytes(text.encode('utf-8'))
assert all(sha(SRC/name)==v for name,v in expected.items())
manifest={'version':'RAVEN_BG_WET_DRIP_V1','base_commit':subprocess.check_output(['git','-C',str(P),'rev-parse','HEAD'],text=True).strip(),'base_tree':subprocess.check_output(['git','-C',str(P),'rev-parse','HEAD^{tree}'],text=True).strip(),'baseline_sha256':expected,'candidate_sha256':{name:sha(O/name) for name in expected}}
(O/'BG_Manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
print(json.dumps(manifest,indent=2))
