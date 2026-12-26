"""BK isolated fear-breath feedback after exact accepted BG source."""
import hashlib,json,subprocess,sys
from pathlib import Path
P=Path(sys.argv[1]).resolve();A=P/'Saved'/'BK_HorrorMechanic_Audit';O=A/'CandidateV2'
assert not O.exists()
S=P/'Source'/'Bear_or_man'
expected={'RavenForestAudio.cpp':'53e8367684ab367a6ed18ce577caba6c7db243c475733cff5876b307b484c803','RavenForestAudio.h':'4523c8fac9f11b7208356935b4b80adb50f3ea2db763924202863e862612f638'}
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for n,h in expected.items():assert sha(S/n)==h,(n,'live BG baseline changed')
cpp=(S/'RavenForestAudio.cpp').read_text(encoding='utf-8');hdr=(S/'RavenForestAudio.h').read_text(encoding='utf-8')
def rep(s,old,new):
    assert s.count(old)==1,('anchor',old[:80],s.count(old))
    return s.replace(old,new,1)
cpp=rep(cpp,'#include "GameFramework/CharacterMovementComponent.h"\n','#include "GameFramework/CharacterMovementComponent.h"\n#include "GameFramework/PlayerController.h"\n')
hdr=rep(hdr,'        bool EnsureInitialized(ABearOrManCharacter* Player);\n','''        bool EnsureInitialized(ABearOrManCharacter* Player);
        void UpdateFearBreath(ABearOrManCharacter* Player, double Now);
        void YieldFearBreathToEnvironment();
#if !UE_BUILD_SHIPPING
        void UpdateFearBreathQA(ABearOrManCharacter* Player, double Now);
#endif
''')
hdr=rep(hdr,'        FRandomStream WindRandom;\n','        FRandomStream WindRandom;\n        FRandomStream FearBreathRandom;\n')
hdr=rep(hdr,'        TWeakObjectPtr<UAudioComponent> LastWind;\n','        TWeakObjectPtr<UAudioComponent> LastWind;\n        TWeakObjectPtr<UAudioComponent> LastFearBreath;\n')
hdr=rep(hdr,'        double NextWindAllowed = 0.0;\n','''        double NextWindAllowed = 0.0;
        double NextFearBreathCheck = 0.0;
        double NextFearBreathAllowed = 0.0;
        double PendingFearBreathUntil = 0.0;
        bool bFearBreathArmed = true;
        bool bFearBreathCheck = false;
        int32 FearBreathCount = 0;
        int32 FearBreathRearmCount = 0;
        int32 FearBreathCooldownSkips = 0;
#if !UE_BUILD_SHIPPING
        double FearQAStart = 0.0;
        float FearQAInitialHealth = 0.f;
        int32 FearQAPhase = 0;
#endif
''')
# Noise-only breathing, no melody or speech. Local feedback differs from
# spatial wind by envelope, filtering and position.
breath='''        // One small uneven inhale/exhale, rather than a loop, heartbeat,
        // word, pitched sound or musical cue. Noise-only mouth/air texture.
        TArray<int16> MakeFearBreath(FRandomStream& Rng)
        {
            constexpr int32 Count=28800; // 1.20s mono
            TArray<int16> PCM;
            PCM.SetNumUninitialized(Count);
            const float StartIn=Rng.FRandRange(.045f,.085f);
            const float InLength=Rng.FRandRange(.255f,.330f);
            const float StartOut=Rng.FRandRange(.420f,.505f);
            const float OutLength=Rng.FRandRange(.490f,.625f);
            const float AirRate=Rng.FRandRange(.38f,.51f);
            float Low=0.f,Mid=0.f,Fast=0.f,Flutter=0.f;
            for (int32 I=0;I<Count;++I)
            {
                const float T=static_cast<float>(I)/Rate;
                const float N=Rng.FRandRange(-1.f,1.f);
                Low+=(N-Low)*.020f;
                Mid+=(N-Mid)*.102f;
                Fast+=(N-Fast)*AirRate;
                Flutter+=(N-Flutter)*.005f;
                const float Body=Mid-Low, Air=Fast-Mid;
                const float Inhale=Bell(T,StartIn,InLength);
                const float Exhale=Bell(T,StartOut,OutLength);
                // Closed mouth-ish inhale, slightly rougher slower release.
                const float In=.58f*Inhale*Inhale*(.56f*Air+.33f*Body+.05f*(N-Fast));
                const float Out=.78f*Exhale*Exhale*(.43f*Air+.58f*Body+.03f*(N-Fast));
                const float Value=(In+Out)*(1.f+FMath::Clamp(Flutter*1.25f,-.2f,.2f));
                const float Tail=FMath::Min(1.f,static_cast<float>(Count-1-I)/280.f);
                PCM[I]=static_cast<int16>(FMath::Clamp(Value*Tail,-1.f,1.f)*23000.f);
            }
            return PCM;
        }

'''
cpp=rep(cpp,'        USoundWaveProcedural* MakeWave(const TArray<int16>& PCM)\n',breath+'        USoundWaveProcedural* MakeWave(const TArray<int16>& PCM)\n')
cpp=rep(cpp,'        bCheck = FParse::Param(FCommandLine::Get(), TEXT("RavenHorrorAudioCheck"));\n','        bCheck = FParse::Param(FCommandLine::Get(), TEXT("RavenHorrorAudioCheck"));\n        bFearBreathCheck = FParse::Param(FCommandLine::Get(),TEXT("RavenFearBreathCheck"));\n')
cpp=rep(cpp,'        WindRandom.Initialize(static_cast<int32>(Seed ^ 0x852d345bu));\n','        WindRandom.Initialize(static_cast<int32>(Seed ^ 0x852d345bu));\n        FearBreathRandom.Initialize(static_cast<int32>(Seed ^ 0x4af711d3u));\n')
cpp=rep(cpp,'        NextWetDripAllowed = Now;\n','''        NextWetDripAllowed = Now;
        NextFearBreathCheck=Now;
        NextFearBreathAllowed=Now;
        PendingFearBreathUntil=0.0;
        bFearBreathArmed=true;
        FearBreathCount=FearBreathRearmCount=FearBreathCooldownSkips=0;
#if !UE_BUILD_SHIPPING
        FearQAStart=Now;
        FearQAInitialHealth=Player->GetHealth();
        FearQAPhase=0;
#endif
''')
# Keep old ambient block exact; call between existing rare event and wind
# check, defer if wind check is due this frame (old gust unchanged).
cpp=rep(cpp,'        // Match the exact visual weather strength; low-frequency read, one gust per rise.\n','        UpdateFearBreath(Player,Now);\n        // Match the exact visual weather strength; low-frequency read, one gust per rise.\n')
# Environmental slots retain unconditional priority. Stop the local cue before
# a newly-starting old sound; never delay, skip or reseed the environment.
cpp=rep(cpp,'                UAudioComponent* Voice=PlaySpatial(Player,At,PCM,.34f,1800.f,WetDripRandom.FRandRange(.97f,1.04f));\n','                YieldFearBreathToEnvironment();\n                UAudioComponent* Voice=PlaySpatial(Player,At,PCM,.34f,1800.f,WetDripRandom.FRandRange(.97f,1.04f));\n')
cpp=rep(cpp,'                        UAudioComponent* Voice=PlaySpatial(Player,Source,PCM,.47f,5200.f,Pitch);\n','                        YieldFearBreathToEnvironment();\n                        UAudioComponent* Voice=PlaySpatial(Player,Source,PCM,.47f,5200.f,Pitch);\n')
cpp=rep(cpp,'        UAudioComponent* Voice = PlaySpatial(Player, Source, PCM, Volume, 2000.0f, 1.0f);\n','        YieldFearBreathToEnvironment();\n        UAudioComponent* Voice = PlaySpatial(Player, Source, PCM, Volume, 2000.0f, 1.0f);\n')
func='''    void FState::YieldFearBreathToEnvironment()
    {
        if (UAudioComponent* Voice=LastFearBreath.Get(); Voice && Voice->IsPlaying())
        {
            Voice->Stop();
            LastFearBreath.Reset();
            if (bFearBreathCheck)
            {
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_FEAR_BREATH_QA yielded_to_environment=1"));
            }
        }
    }

    void FState::UpdateFearBreath(ABearOrManCharacter* Player,double Now)
    {
        static const bool bLegacy=FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyFearBreath"));
#if !UE_BUILD_SHIPPING
        // Explicit fixture drives the real existing fear API, never a fake
        // value passed to the production cue. Normal gameplay is read-only.
        if (bFearBreathCheck)
        {
            UpdateFearBreathQA(Player,Now);
            if (FearQAPhase>=5) { return; }
        }
#endif
        if (bLegacy || Now<NextFearBreathCheck) { return; }
        NextFearBreathCheck=Now+.25;
        const float Fear=Player->GetFearPercent();
        if (Fear<.52f)
        {
            if (!bFearBreathArmed)
            {
                ++FearBreathRearmCount;
                if (bFearBreathCheck)
                {
                    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_FEAR_BREATH_QA rearmed=1 fear=%.3f"),Fear);
                }
            }
            bFearBreathArmed=true;
            PendingFearBreathUntil=0.0;
            return;
        }
        if (bFearBreathArmed && Fear>=.65f)
        {
            // One cue per high-fear spell. Cooldown suppresses a fast recross;
            // it never releases a delayed repeat while sustained high.
            bFearBreathArmed=false;
            if (Now<NextFearBreathAllowed)
            {
                ++FearBreathCooldownSkips;
                if (bFearBreathCheck)
                {
                    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_FEAR_BREATH_QA suppressed=cooldown fear=%.3f remaining=%.2f"),Fear,NextFearBreathAllowed-Now);
                }
                return;
            }
            PendingFearBreathUntil=Now+1.6;
        }
        if (PendingFearBreathUntil<=0.0) { return; }
        if (Fear<.65f || Now>PendingFearBreathUntil)
        {
            PendingFearBreathUntil=0.0;
            if (bFearBreathCheck)
            {
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_FEAR_BREATH_QA skipped=expired_or_recovered fear=%.3f"),Fear);
            }
            return;
        }
        // Keep environmental one-shots independent and don't compete with a
        // nearby snap/real gust. If a weather check is due this frame, defer
        // until its existing path has evaluated, within the short deadline.
        if ((LastEvent.IsValid() && LastEvent->IsPlaying()) ||
            (LastWind.IsValid() && LastWind->IsPlaying()) ||
            (LastFearBreath.IsValid() && LastFearBreath->IsPlaying()) || Now>=NextWindCheck || NextEventTime-Now<1.3) { return; }
        PendingFearBreathUntil=0.0;
        const TArray<int16> PCM=MakeFearBreath(FearBreathRandom);
        USoundWaveProcedural* Wave=MakeWave(PCM);
        const float Pitch=FearBreathRandom.FRandRange(.97f,1.03f);
        UAudioComponent* Voice=UGameplayStatics::SpawnSound2D(Player,Wave,.26f,Pitch);
        if (!Voice)
        {
            if (bFearBreathCheck) { UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_FEAR_BREATH_QA emitted=0 reason=voice_null fear=%.3f"),Fear); }
            return;
        }
        Voice->StopDelayed(Wave->Duration/Pitch+.05f);
        LastFearBreath=Voice;
        NextFearBreathAllowed=Now+35.0;
        ++FearBreathCount;
        if (bFearBreathCheck)
        {
            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_FEAR_BREATH_QA emitted=1 count=%d fear=%.3f samples=%d voice=1 cooldown=35.0"),
                FearBreathCount,Fear,PCM.Num());
        }
    }

#if !UE_BUILD_SHIPPING
    void FState::UpdateFearBreathQA(ABearOrManCharacter* Player,double Now)
    {
        if (FearQAPhase>=5) { return; }
        APlayerController* PC=Cast<APlayerController>(Player->GetController());
        if (!PC) { return; }
        const bool bLegacy=FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyFearBreath"));
        const double Elapsed=Now-FearQAStart;
        const auto Finish=[&](bool bPass,const TCHAR* Reason)
        {
            FearQAPhase=5;
            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_FEAR_BREATH_QA complete pass=%d legacy=%d emitted=%d rearmed=%d cooldownSkips=%d fear=%.3f hpBefore=%.2f hpAfter=%.2f reason=%s"),
                bPass,bLegacy,FearBreathCount,FearBreathRearmCount,FearBreathCooldownSkips,Player->GetFearPercent(),
                FearQAInitialHealth,Player->GetHealth(),Reason);
            PC->ConsoleCommand(TEXT("quit"));
        };
        if (FMath::Abs(Player->GetHealth()-FearQAInitialHealth)>.05f)
        { Finish(false,TEXT("foreign_health_change")); return; }
        const auto SetFear=[&](float Target,const TCHAR* Phase)
        {
            // Only explicit QA: use the real public gameplay method and getter.
            Player->AddFear(Target*Player->GetMaxFear()-Player->GetFear());
            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_FEAR_BREATH_QA phase=%s actualFear=%.3f target=%.3f emitted=%d"),
                Phase,Player->GetFearPercent(),Target,FearBreathCount);
        };
        if (FearQAPhase==0 && Elapsed>=.10)
        { SetFear(.45f,TEXT("low")); ++FearQAPhase; }
        else if (FearQAPhase==1 && Elapsed>=.50)
        {
            if (FearBreathCount!=0) { Finish(false,TEXT("cue_below_gate")); return; }
            SetFear(.68f,TEXT("rise")); ++FearQAPhase;
        }
        else if (FearQAPhase==2 && Elapsed>=1.95)
        {
            if (FearBreathCount!=(bLegacy?0:1)) { Finish(false,TEXT("high_hold_count")); return; }
            SetFear(.40f,TEXT("recover")); ++FearQAPhase;
        }
        else if (FearQAPhase==3 && Elapsed>=2.50)
        {
            if (!bLegacy && FearBreathRearmCount!=1) { Finish(false,TEXT("not_rearmed")); return; }
            SetFear(.68f,TEXT("fast_recross")); ++FearQAPhase;
        }
        else if (FearQAPhase==4 && Elapsed>=3.25)
        {
            const bool bPass=FearBreathCount==(bLegacy?0:1) &&
                FearBreathRearmCount==(bLegacy?0:1) &&
                FearBreathCooldownSkips==(bLegacy?0:1);
            Finish(bPass,bPass?TEXT("actual_state_and_voice_gate"):TEXT("recross_count"));
        }
    }
#endif

'''
cpp=rep(cpp,'    void FState::Stop()\n',func+'    void FState::Stop()\n')
cpp=rep(cpp,'{LastStep, LastEvent, LastWind})','{LastStep, LastEvent, LastWind, LastFearBreath})')
cpp=rep(cpp,'        LastWind.Reset();\n','        LastWind.Reset();\n        LastFearBreath.Reset();\n')
O.mkdir(parents=True)
(O/'RavenForestAudio.cpp').write_bytes(cpp.encode('utf-8'));(O/'RavenForestAudio.h').write_bytes(hdr.encode('utf-8'))
assert all(sha(S/n)==h for n,h in expected.items())
m={'version':'RAVEN_BK_FEAR_BREATH_V1','base_commit':subprocess.check_output(['git','-C',str(P),'rev-parse','HEAD'],text=True).strip(),'base_tree':subprocess.check_output(['git','-C',str(P),'rev-parse','HEAD^{tree}'],text=True).strip(),'baseline_sha256':expected,'candidate_sha256':{n:sha(O/n) for n in expected}}
(O/'BK_Manifest.json').write_text(json.dumps(m,indent=2),encoding='utf-8')
print(json.dumps(m,indent=2))

