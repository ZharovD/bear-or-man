#include "RavenForestAudio.h"

#include "BearOrManCharacter.h"
#include "ForestGenerator.h"
#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/CommandLine.h"
#include "Misc/Crc.h"
#include "Misc/Parse.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundWaveProcedural.h"

namespace RavenForestAudio
{
    namespace
    {
        constexpr int32 Rate = 24000;
        enum class EEvent : uint8 { Branch, Leaves, Wood, Gust };

        const TCHAR* SurfaceName(ESurface S)
        {
            switch (S)
            {
            case ESurface::DampSoil: return TEXT("damp");
            case ESurface::Stone: return TEXT("stone");
            case ESurface::ShallowWater: return TEXT("water");
            case ESurface::CabinWood: return TEXT("wood");
            default: return TEXT("dry");
            }
        }

        const TCHAR* EventName(EEvent E)
        {
            switch (E)
            {
            case EEvent::Branch: return TEXT("branch");
            case EEvent::Leaves: return TEXT("leaves");
            case EEvent::Wood: return TEXT("wood");
            default: return TEXT("gust");
            }
        }

        float Grain(float T, float Offset, float Decay, float Attack = 1000.0f)
        {
            if (T < Offset) { return 0.0f; }
            const float Q = T - Offset;
            return FMath::Min(1.0f, Q * Attack) * FMath::Exp(-Q * Decay);
        }

        float Bell(float T, float Start, float Length)
        {
            const float Q = (T - Start) / Length;
            if (Q <= 0.0f || Q >= 1.0f) { return 0.0f; }
            return FMath::Sin(PI * Q);
        }

        enum class ECabinSupport : uint8 { None, Floor, Tread };

        ECabinSupport CabinetFloor(const FHitResult& Hit)
        {
            // Only a real walkable hit on an explicitly authored cabin proxy.
            // No proximity test, broad material guess, or additional trace.
            const UBoxComponent* Box = Cast<UBoxComponent>(Hit.GetComponent());
            const UStaticMeshComponent* Model = Box ? Cast<UStaticMeshComponent>(Box->GetAttachParent()) : nullptr;
            const UStaticMesh* Mesh = Model ? Model->GetStaticMesh() : nullptr;
            if (!Box || !Mesh || Mesh->GetFName()!=FName(TEXT("SM_Raven_AbandonedCabin_Open")) ||
                Mesh->GetPathName()!=TEXT("/Game/Ravenwood/ReferenceArt/RareLandmarks/SM_Raven_AbandonedCabin_Open.SM_Raven_AbandonedCabin_Open") ||
                Hit.ImpactNormal.Z<.70f) { return ECabinSupport::None; }
            const FVector E=Box->GetUnscaledBoxExtent();
            const FVector Center=Box->GetRelativeLocation();
            const FVector Impact=Box->GetComponentTransform().InverseTransformPosition(Hit.ImpactPoint);
            if (FMath::Abs(Impact.Z-E.Z)>6.0) { return ECabinSupport::None; }
            // Match the exact shallow floor/tread collider dimensions and heights
            // from the authored open cabin. Sorted XY tolerates the orientation
            // audit's axis swap; walls, bench and roof never match these profiles.
            const double MinXY=FMath::Min(E.X,E.Y), MaxXY=FMath::Max(E.X,E.Y);
            if (FMath::Abs(MinXY-220.0)<1.5 && FMath::Abs(MaxXY-270.0)<1.5 &&
                FMath::Abs(E.Z-6.0)<1.0 && FMath::Abs(Center.Z-39.0)<1.5)
            { return ECabinSupport::Floor; }
            if (FMath::Abs(MinXY-20.0)<1.5 && FMath::Abs(MaxXY-66.5)<1.5 &&
                FMath::Abs(E.Z-7.0)<1.0 &&
                (FMath::Abs(Center.Z-15.0)<1.5 || FMath::Abs(Center.Z-38.0)<1.5))
            { return ECabinSupport::Tread; }
            return ECabinSupport::None;
        }

        // Hollow old timber impact, not another dirt/stone variant. The uncommon
        // quiet board creak is embedded into the real step, never a separate voice.
        TArray<int16> MakeCabinFootstep(bool bCreak, FRandomStream& Rng)
        {
            const int32 Count = bCreak ? 6240 : 5040;
            TArray<int16> PCM;
            PCM.SetNumUninitialized(Count);
            const float BodyHz=Rng.FRandRange(143.0f,191.0f);
            const float BoardHz=Rng.FRandRange(291.0f,417.0f);
            const float Settle=Rng.FRandRange(.032f,.065f);
            const float CreakRate=Rng.FRandRange(96.0f,143.0f);
            float Low=0.0f,Mid=0.0f,Fast=0.0f,CreakPhase=0.0f;
            for (int32 I=0;I<Count;++I)
            {
                const float T=static_cast<float>(I)/Rate;
                const float N=Rng.FRandRange(-1.0f,1.0f);
                Low+=(N-Low)*.049f;
                Mid+=(N-Mid)*.19f;
                Fast+=(N-Fast)*.62f;
                const float High=Fast-Mid;
                // Short, nonharmonic damped board resonances with rough boot noise.
                const float Hollow=(.15f*FMath::Sin(2.f*PI*BodyHz*T)+.085f*FMath::Sin(2.f*PI*BoardHz*T)+
                    .29f*Mid+.18f*Low)*Grain(T,0.f,37.f);
                const float Sole=(.52f*High+.22f*(Mid-Low))*(.86f*Grain(T,.004f,105.f)+.40f*Grain(T,Settle,57.f));
                float Value=Hollow+Sole+.17f*(Mid-Low)*Grain(T,.066f,33.f,240.f);
                if (bCreak)
                {
                    CreakPhase+=2.f*PI*(CreakRate+42.f*Low+13.f*T)/Rate;
                    const float Friction=(.075f*FMath::Sin(CreakPhase)*(1.f+.65f*Mid)+
                        .32f*(Mid-Low)+.12f*High);
                    Value+=Friction*(.52f*Bell(T,.055f,.176f)+.22f*Bell(T,.129f,.095f));
                }
                const float Tail=FMath::Min(1.0f,static_cast<float>(Count-1-I)/280.f);
                PCM[I]=static_cast<int16>(FMath::Clamp(Value*Tail,-1.0f,1.0f)*23000.0f);
            }
            return PCM;
        }

        // All samples are synthesized at the point of use from independently seeded noise.
        // No imported music, no tones arranged into melodies, no external recordings.
        TArray<int16> MakeFootstep(const FSurfaceSample& Surface, FRandomStream& Rng)
        {
            const bool bWater = Surface.Surface == ESurface::ShallowWater;
            const int32 Count = bWater ? 6480 : 5040;
            TArray<int16> PCM;
            PCM.SetNumUninitialized(Count);
            const float BootHz = Rng.FRandRange(82.0f, 115.0f);
            const float Settle = Rng.FRandRange(0.041f, 0.085f);
            const float Drag = Rng.FRandRange(0.090f, 0.128f);
            const float Foliage = FMath::Clamp(Surface.Foliage, 0.0f, 1.0f);
            float Low = 0.0f, Mid = 0.0f, Fast = 0.0f, Previous = 0.0f;
            for (int32 I = 0; I < Count; ++I)
            {
                const float T = static_cast<float>(I) / Rate;
                const float N = Rng.FRandRange(-1.0f, 1.0f);
                Low += (N - Low) * 0.052f;
                Mid += (N - Mid) * 0.18f;
                Fast += (N - Fast) * 0.62f;
                const float High = Fast - Mid;
                const float Air = N - Previous;
                Previous = N;
                const float Boot = (0.25f * FMath::Sin(2.0f * PI * BootHz * T) + 0.27f * Low);
                float Value = 0.0f;
                switch (Surface.Surface)
                {
                case ESurface::DampSoil:
                    Value = Boot * Grain(T, 0.0f, 29.0f) +
                        (0.76f * (Mid - Low) + 0.18f * High) *
                        (0.58f * Grain(T, 0.009f, 46.0f) + 0.41f * Grain(T, Settle, 24.0f, 150.0f));
                    break;
                case ESurface::Stone:
                    Value = Boot * Grain(T, 0.0f, 49.0f) + 0.70f * High *
                        (Grain(T, 0.005f, 105.0f) + 0.40f * Grain(T, Settle, 88.0f)) +
                        0.13f * Air * Grain(T, Drag, 60.0f);
                    break;
                case ESurface::ShallowWater:
                {
                    const float Depth = FMath::Clamp(Surface.WaterDepthCm / 32.0f, 0.12f, 1.0f);
                    Value = Boot * Grain(T, 0.0f, 37.0f) * 0.60f + (0.78f * High + 0.41f * (Mid - Low)) *
                        (0.82f * Grain(T, 0.012f, 24.0f, 350.0f) + 0.50f * Grain(T, Settle, 35.0f) +
                         0.24f * Grain(T, Drag, 24.0f)) * (0.55f + Depth * 0.45f);
                    Value += 0.12f * Air * (Grain(T, 0.126f, 72.0f) + 0.44f * Grain(T, 0.175f, 65.0f));
                    break;
                }
                default:
                    Value = Boot * Grain(T, 0.0f, 39.0f) +
                        (Fast - Low) * (0.67f * Grain(T, 0.007f, 83.0f) +
                        0.38f * Grain(T, Settle, 91.0f) + 0.19f * Grain(T, Drag, 54.0f));
                    break;
                }
                // Clothing brushing tall grass is a quiet broad-band tail, not an extra voice.
                if (!bWater)
                {
                    Value += Foliage * (0.21f * High + 0.055f * Air) *
                        (Bell(T, 0.014f, 0.105f) + 0.48f * Bell(T, 0.085f, 0.077f));
                }
                const float Tail = FMath::Min(1.0f, static_cast<float>(Count - 1 - I) / 280.0f);
                PCM[I] = static_cast<int16>(FMath::Clamp(Value * Tail, -1.0f, 1.0f) * 23000.0f);
            }
            return PCM;
        }

        TArray<int16> MakeEvent(EEvent Kind, FRandomStream& Rng)
        {
            const float Length = Kind == EEvent::Gust ? 3.2f :
                Kind == EEvent::Branch ? 0.75f : Kind == EEvent::Leaves ? 1.3f : 1.55f;
            const int32 Count = FMath::RoundToInt(Length * Rate);
            TArray<int16> PCM;
            PCM.SetNumUninitialized(Count);
            const float P1 = Rng.FRandRange(0.06f, 0.13f), P2 = Rng.FRandRange(0.25f, 0.35f);
            const float P3 = Rng.FRandRange(0.39f, 0.48f), P4 = Rng.FRandRange(0.70f, 0.85f);
            float Low = 0.0f, Mid = 0.0f, Fast = 0.0f, Phase = 0.0f;
            const float CreakRate = Rng.FRandRange(62.0f, 115.0f);
            for (int32 I = 0; I < Count; ++I)
            {
                const float T = static_cast<float>(I) / Rate;
                const float N = Rng.FRandRange(-1.0f, 1.0f);
                Low += (N - Low) * 0.017f;
                Mid += (N - Mid) * 0.13f;
                Fast += (N - Fast) * 0.58f;
                const float High = Fast - Mid;
                float Value = 0.0f;
                switch (Kind)
                {
                case EEvent::Branch:
                    Value = (0.73f * High + 0.67f * Mid) *
                        (Grain(T, P1, 125.0f) + 0.61f * Grain(T, P1 + 0.027f, 79.0f) +
                         0.44f * Grain(T, P2, 67.0f)) + 0.22f * High * Bell(T, P2, 0.27f);
                    break;
                case EEvent::Leaves:
                    Value = (0.75f * High + 0.30f * Mid) *
                        (0.75f * Bell(T, P1, 0.31f) + 0.42f * Bell(T, P3, 0.24f) +
                         0.58f * Bell(T, P4, 0.40f));
                    break;
                case EEvent::Wood:
                    Phase += 2.0f * PI * (CreakRate + 110.0f * Low + 15.0f * T) / Rate;
                    Value = (0.19f * FMath::Sin(Phase) * (1.0f + 2.0f * Mid) + 0.57f * Mid + 0.15f * High) *
                        (Bell(T, P1, 0.64f) + 0.63f * Bell(T, P4, 0.60f)) +
                        0.36f * High * Grain(T, P4, 55.0f);
                    break;
                case EEvent::Gust:
                    Value = (0.7f * Mid + 1.7f * Low + 0.24f * High) *
                        (0.65f * Bell(T, 0.0f, Length) + 0.19f * Bell(T, 0.7f, 1.65f)) +
                        0.15f * High * (Bell(T, 0.65f, 0.46f) + Bell(T, 1.3f, 0.69f));
                    break;
                }
                const float Tail = FMath::Min(1.0f, static_cast<float>(Count - 1 - I) / 420.0f);
                PCM[I] = static_cast<int16>(FMath::Clamp(Value * Tail, -1.0f, 1.0f) * 23500.0f);
            }
            return PCM;
        }

        // Two irregular small surface drops, not steps, rain or a musical cue.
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

        // One small uneven inhale/exhale, rather than a loop, heartbeat,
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

        // Original fictional electronic apparatus: no voice, external recording,
        // musical notes, broadcast or radio protocol. Noise is wholly independent
        // of every terrain, footstep, weather and ambient RNG stream.
        TArray<int16> MakeRadioCue(bool bConfirmed)
        {
            const int32 Count=bConfirmed?6480:92400; // .27s / 3.85s at 24kHz
            TArray<int16> PCM;PCM.SetNumUninitialized(Count);
            uint32 NoiseState=bConfirmed?0x9ca327d1u:0x42a9417bu;
            float Slow=0.f,Mid=0.f,Fast=0.f,Flutter=0.f;
            for (int32 I=0;I<Count;++I)
            {
                const float T=static_cast<float>(I)/Rate;
                NoiseState=1664525u*NoiseState+1013904223u;
                const float N=static_cast<float>(NoiseState>>8)/8388607.5f-1.f;
                Slow+=(N-Slow)*.09f;Mid+=(N-Mid)*.34f;Fast+=(N-Fast)*.68f;
                Flutter+=(N-Flutter)*.012f;
                const float Band=Mid-Slow,ClickNoise=Fast-Mid;
                float Value;
                if (bConfirmed)
                {
                    // A small mechanical latch, not a success fanfare or tone.
                    Value=.38f*ClickNoise*Grain(T,.025f,116.f,520.f)+
                        .25f*Band*Grain(T,.039f,58.f,430.f)+.17f*ClickNoise*Grain(T,.108f,92.f,400.f);
                }
                else
                {
                    const float Gate=.66f*Bell(T,.24f,.62f)+.39f*Bell(T,1.08f,.48f)+
                        .78f*Bell(T,1.86f,.69f)+.45f*Bell(T,2.95f,.56f);
                    // Irregular amplitude flutter of band-limited noise only;
                    // recognizable quiet interference, no sustained oscillator.
                    const float Texture=Band*(1.f+FMath::Clamp(Flutter*2.6f,-.35f,.35f));
                    const float Click=.52f*ClickNoise*Grain(T,.018f,112.f,600.f)+.29f*Band*Grain(T,.034f,62.f,480.f);
                    Value=Click+.42f*Gate*Gate*Texture;
                }
                const float Tail=FMath::Min(1.f,static_cast<float>(Count-1-I)/280.f);
                PCM[I]=static_cast<int16>(FMath::Clamp(Value*Tail,-.45f,.45f)*23000.f);
            }
            return PCM;
        }

        bool IsRadioAudioCheck()
        {
#if !UE_BUILD_SHIPPING
            static const bool bCheck=FParse::Param(FCommandLine::Get(),TEXT("RavenRadioAudioCheck"));
            return bCheck;
#else
            return false;
#endif
        }

        USoundWaveProcedural* MakeWave(const TArray<int16>& PCM)
        {
            USoundWaveProcedural* Wave = NewObject<USoundWaveProcedural>();
            Wave->SetSampleRate(Rate);
            Wave->NumChannels = 1;
            Wave->Duration = static_cast<float>(PCM.Num()) / Rate;
            Wave->bLooping = false;
            Wave->QueueAudio(reinterpret_cast<const uint8*>(PCM.GetData()), PCM.Num() * sizeof(int16));
            return Wave;
        }

        UAudioComponent* PlaySpatial(ABearOrManCharacter* Player, const FVector& At, const TArray<int16>& PCM,
            float Volume, float Falloff, float Pitch)
        {
            USoundWaveProcedural* Wave = MakeWave(PCM);
            // The transient attenuation asset belongs to the wave; the active audio voice
            // holds the wave. No asset/package modifications or audio-only actor.
            USoundAttenuation* Profile = NewObject<USoundAttenuation>(Wave);
            FSoundAttenuationSettings& A = Profile->Attenuation;
            A.bAttenuate = true;
            A.bSpatialize = true;
            A.DistanceAlgorithm = EAttenuationDistanceModel::Linear;
            A.AttenuationShape = EAttenuationShape::Sphere;
            A.AttenuationShapeExtents = FVector(130.0f, 0.0f, 0.0f);
            A.FalloffDistance = Falloff;
            // Do not introduce expensive real-time occlusion traces for these short events.
            A.bEnableOcclusion = false;
            Wave->AttenuationSettings = Profile;
            UAudioComponent* Voice = UGameplayStatics::SpawnSoundAtLocation(Player, Wave, At,
                FRotator::ZeroRotator, Volume, Pitch, 0.0f, Profile);
            if (Voice) { Voice->StopDelayed(Wave->Duration / Pitch + 0.08f); }
            return Voice;
        }

        // Only emit a distant sound over real terrain. Bounded probes, no gameplay AI or collision mutators.
        bool FindSoundSite(ABearOrManCharacter* Player, AForestGenerator* Forest, FRandomStream& Random,
            float Near, float Far, float Height, FVector& At)
        {
            UWorld* World = Player->GetWorld();
            FCollisionQueryParams Q(SCENE_QUERY_STAT(RavenAudioSite), false, Player);
            const FCollisionObjectQueryParams Objects(ECC_WorldStatic);
            for (int32 Trial = 0; Trial < 4; ++Trial)
            {
                const float Rad = Random.FRandRange(Near, Far);
                const float Angle = Random.FRandRange(-PI, PI);
                const FVector P = Player->GetActorLocation() + FVector(FMath::Cos(Angle)*Rad, FMath::Sin(Angle)*Rad, 0.0f);
                FHitResult Floor;
                if (World->LineTraceSingleByObjectType(Floor, P+FVector(0,0,1300), P-FVector(0,0,1800), Objects, Q) &&
                    Floor.GetActor() == Forest && Floor.ImpactNormal.Z > 0.5f)
                {
                    At = Floor.ImpactPoint + FVector(0,0,Height);
                    return true;
                }
            }
            return false;
        }

        // The narrow streamed pools are only 3.8-6.2m across (before
        // clipping) and 8.4-13m long. Prefer a more distant point, then
        // sample a separate nearer ring; each site must still hit actual
        // static terrain and the registered water triangle.
        struct FWetDripProbeStats
        {
            int32 Trials=0, Hits=0, ForestHits=0, UpwardHits=0, DryHits=0;
            int32 Ring=-1;
            float MaxDepth=0.f;
            FString LastComponent;
        };

        bool FindWetDripSite(ABearOrManCharacter* Player, AForestGenerator* Forest, FRandomStream& Rng,
            FVector& At, float& Depth, FWetDripProbeStats& Stats, bool bDiagnostics)
        {
            UWorld* World=Player->GetWorld();
            // The authored streamed/near terrain uses complex-as-simple
            // collision. Explicit triangle query, and local vertical bounds
            // avoid overhead canopy hits without ignoring any floor obstacle.
            FCollisionQueryParams Q(SCENE_QUERY_STAT(RavenWetDripSite),true,Player);
            const FCollisionObjectQueryParams Objects(ECC_WorldStatic);
            const float Angle0=Rng.FRandRange(-PI,PI);
            const FVector Origin=Player->GetActorLocation();
            for (int32 Ring=0;Ring<2;++Ring)
            {
                const int32 Count=Ring==0?6:8;
                const float MinRadius=Ring==0?400.f:200.f;
                const float MaxRadius=Ring==0?600.f:260.f;
                const float RingOffset=Ring==0?0.f:PI/8.f;
                for (int32 Trial=0;Trial<Count;++Trial)
                {
                    ++Stats.Trials;
                    const float Angle=Angle0+RingOffset+static_cast<float>(Trial)*(2.f*PI/Count);
                    const float Rad=Rng.FRandRange(MinRadius,MaxRadius);
                    const FVector P=Origin+FVector(FMath::Cos(Angle)*Rad,FMath::Sin(Angle)*Rad,0.f);
                    FHitResult Floor;
                    if (!World->LineTraceSingleByObjectType(Floor,P+FVector(0,0,350),P-FVector(0,0,600),Objects,Q)) { continue; }
                    ++Stats.Hits;
                    if (bDiagnostics) { Stats.LastComponent=GetNameSafe(Floor.GetComponent()); }
                    if (Floor.GetActor()!=Forest) { continue; }
                    ++Stats.ForestHits;
                    if (Floor.ImpactNormal.Z<=.5f) { continue; }
                    ++Stats.UpwardHits;
                    const FSurfaceSample Surface=Forest->SampleForestAudio(Floor.ImpactPoint);
                    Stats.MaxDepth=FMath::Max(Stats.MaxDepth,Surface.WaterDepthCm);
                    if (Surface.Surface!=ESurface::ShallowWater || Surface.WaterDepthCm<=2.5f)
                    {
                        ++Stats.DryHits;
                        continue;
                    }
                    Depth=Surface.WaterDepthCm;
                    At=Floor.ImpactPoint+FVector(0,0,Depth+5.f);
                    Stats.Ring=Ring;
                    return true;
                }
            }
            return false;
        }
    }

    bool FState::IsEnabled()
    {
        static const bool bEnabled = !FParse::Param(FCommandLine::Get(), TEXT("RavenLegacyForestAudio")) &&
            !FParse::Param(FCommandLine::Get(), TEXT("RavenBaseline")) &&
            !FParse::Param(FCommandLine::Get(), TEXT("RavenReferenceBaseline"));
        return bEnabled;
    }

    bool FState::EnsureInitialized(ABearOrManCharacter* Player)
    {
        if (!Player || !Player->IsLocallyControlled() || Player->GetHealth() <= 0.0f ||
            Player->GetNetMode() == NM_DedicatedServer || !Player->GetWorld()) { return false; }
        if (bInitialized && Forest.IsValid()) { return true; }
        AForestGenerator* Generator = AForestGenerator::Get(Player);
        if (!Generator) { return false; }
        Forest = Generator;
#if !UE_BUILD_SHIPPING
        bCheck = FParse::Param(FCommandLine::Get(), TEXT("RavenHorrorAudioCheck"));
        bFearBreathCheck = FParse::Param(FCommandLine::Get(),TEXT("RavenFearBreathCheck"));
        bWetDripCheck = FParse::Param(FCommandLine::Get(), TEXT("RavenWetDripCheck")) &&
            !FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyWetDripAudio"));
#endif
        const uint32 Seed = static_cast<uint32>(Generator->GetForestAudioSeed());
        StepRandom.Initialize(static_cast<int32>(Seed ^ 0x8e66c12au));
        CabinStepRandom.Initialize(static_cast<int32>(Seed ^ 0x3cf249e1u));
        CabinCreakRandom.Initialize(static_cast<int32>(Seed ^ 0xb7135a8bu));
        CabinStepsUntilCreak=CabinCreakRandom.RandRange(5,9);
        CabinStepCount=0;
        NextCabinCreakAllowed=0.0;
        EventRandom.Initialize(static_cast<int32>(Seed ^ 0x3177ad8fu));
        WetDripRandom.Initialize(static_cast<int32>(Seed ^ 0xc4812e95u));
        WindRandom.Initialize(static_cast<int32>(Seed ^ 0x852d345bu));
        FearBreathRandom.Initialize(static_cast<int32>(Seed ^ 0x4af711d3u));
        const double Now = Player->GetWorld()->GetTimeSeconds();
        NextEventTime = Now + (bWetDripCheck ? .7f : (bCheck ? 2.5f : EventRandom.FRandRange(16.0f, 38.0f)));
        NextWetDripAllowed = Now;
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
        NextWindCheck = Now + 0.7;
        NextWindAllowed = Now;
        bGustHigh = false;
        UMaterialParameterCollection* Collection = LoadObject<UMaterialParameterCollection>(nullptr,
            TEXT("/Game/Ravenwood/Materials/MPC_RavenWind.MPC_RavenWind"));
        Wind = Collection ? Player->GetWorld()->GetParameterCollectionInstance(Collection) : nullptr;
        bInitialized = true;
        if (bCheck)
        {
            UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_AUDIO_QA ready seed=%u wind=%d firstEventAt=%.2f"), Seed,
                Wind.IsValid(), NextEventTime);
        }
        return true;
    }

    void FState::PlayStep(ABearOrManCharacter* Player, float Gait)
    {
        if (!EnsureInitialized(Player)) { return; }
        FSurfaceSample Surface;
        ECabinSupport Support=ECabinSupport::None;
        static const bool bLegacyCabinAudio=FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyCabinAudio"));
        const UCharacterMovementComponent* Move = Player->GetCharacterMovement();
        if (Move && Move->CurrentFloor.IsWalkableFloor() && Move->CurrentFloor.HitResult.GetActor() == Forest.Get())
        {
            const FHitResult& Floor=Move->CurrentFloor.HitResult;
            if (!bLegacyCabinAudio) { Support=CabinetFloor(Floor); }
            if (Support!=ECabinSupport::None) { Surface.Surface=ESurface::CabinWood; }
            else { Surface = Forest->SampleForestAudio(Floor.ImpactPoint); }
        }
        // Separate wood RNG/pacing: choosing wood or a creak cannot consume the
        // still-exact dry/damp/stone/splash, gust or distant-event wave streams.
        const bool bWood=Surface.Surface==ESurface::CabinWood;
        bool bCreak=false;
        if (bWood)
        {
            ++CabinStepCount;
            CabinStepsUntilCreak=FMath::Max(0,CabinStepsUntilCreak-1);
            const double Now=Player->GetWorld()->GetTimeSeconds();
            if (CabinStepsUntilCreak==0 && Now>=NextCabinCreakAllowed)
            {
                bCreak=true;
                CabinStepsUntilCreak=CabinCreakRandom.RandRange(5,9);
                NextCabinCreakAllowed=Now+CabinCreakRandom.FRandRange(5.0,9.0);
            }
        }
        FRandomStream& Random=bWood?CabinStepRandom:StepRandom;
        const TArray<int16> PCM=bWood?MakeCabinFootstep(bCreak,Random):MakeFootstep(Surface,Random);
        USoundWaveProcedural* Wave = MakeWave(PCM);
        const float Pitch = Random.FRandRange(0.95f, 1.06f);
        const float Volume = 0.39f + 0.24f * FMath::Clamp(Gait, 0.0f, 1.0f);
        // Keep the existing centered local footfall and one sound per real foot plant.
        UAudioComponent* Voice = UGameplayStatics::SpawnSound2D(Player, Wave, Volume, Pitch);
        if (Voice) { Voice->StopDelayed(Wave->Duration / Pitch + 0.04f); LastStep = Voice; }
        if (bCheck)
        {
            UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_AUDIO_QA step=%d surface=%s depthCm=%.2f foliage=%.3f gait=%.2f samples=%d voice=%d"),
                ++StepIndex, SurfaceName(Surface.Surface), Surface.WaterDepthCm, Surface.Foliage, Gait, PCM.Num(), Voice != nullptr);
        }
#if !UE_BUILD_SHIPPING
        static const bool bCabinCheck=FParse::Param(FCommandLine::Get(),TEXT("RavenCabinAudioCheck"));
        if (bWood && (bCheck || bCabinCheck))
        {
            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_CABIN_AUDIO_QA woodStep=%d support=%s creak=%d stepsToNext=%d samples=%d voice=%d"),
                CabinStepCount,Support==ECabinSupport::Floor?TEXT("floor"):TEXT("tread"),bCreak,
                CabinStepsUntilCreak,PCM.Num(),Voice!=nullptr);
        }
#endif
    }

    void FState::UpdateAmbient(ABearOrManCharacter* Player)
    {
        if (!EnsureInitialized(Player)) { return; }
        const double Now = Player->GetWorld()->GetTimeSeconds();
        // Hearing after a quiet pause is more unsettling than constant repeated sound. No music or jumpscare loop.
        if (Now >= NextEventTime)
        {
            const int32 Index = EventIndex++;
            static const bool bLegacyWetDrip=FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyWetDripAudio"));
            const TCHAR* WetReject=TEXT("not_attempted");
            const auto TryWetDrip=[&](float PlayerDepth) -> bool
            {
                if (bLegacyWetDrip) { WetReject=TEXT("legacy"); return false; }
                if (Now<NextWetDripAllowed) { WetReject=TEXT("cooldown"); return false; }
                FVector At=FVector::ZeroVector; float Depth=0.f;
                FWetDripProbeStats Stats;
                const bool bSite=FindWetDripSite(Player,Forest.Get(),WetDripRandom,At,Depth,Stats,bWetDripCheck);
                if (bWetDripCheck)
                {
                    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_WET_DRIP_QA site event=%d found=%d probes=%d hits=%d forestHits=%d upwardHits=%d dryHits=%d maxDepthCm=%.2f ring=%d lastComponent=%s"),
                        Index,bSite,Stats.Trials,Stats.Hits,Stats.ForestHits,Stats.UpwardHits,Stats.DryHits,Stats.MaxDepth,
                        Stats.Ring,*Stats.LastComponent);
                }
                if (!bSite) { WetReject=TEXT("no_water_site"); return false; }
                const TArray<int16> PCM=MakeWetDrips(WetDripRandom);
                YieldFearBreathToEnvironment();
                UAudioComponent* Voice=PlaySpatial(Player,At,PCM,.34f,1800.f,WetDripRandom.FRandRange(.97f,1.04f));
                // No spawned voice means no replacement: preserve old event
                // fallback and do not claim success or commit a wet cooldown.
                if (!Voice) { WetReject=TEXT("voice_null"); return false; }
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
                        Index,PlayerDepth,bBusy?TEXT("busy"):PlayerDepth<=2.5f?TEXT("dry_ground"):WetReject);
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
                        YieldFearBreathToEnvironment();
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
            }
        }
        UpdateFearBreath(Player,Now);
        // Match the exact visual weather strength; low-frequency read, one gust per rise.
        if (Now < NextWindCheck) { return; }
        NextWindCheck = Now + 0.7;
        FLinearColor Value;
        UMaterialParameterCollectionInstance* Instance = Wind.Get();
        if (!Instance || !Instance->GetVectorParameterValue(FName(TEXT("RavenWind")), Value) || Value.A < 0.5f) { return; }
        if (Value.B < 0.28f) { bGustHigh = false; }
        if (Value.B < 0.58f || bGustHigh) { return; }
        bGustHigh = true;
        if (Now < NextWindAllowed || (LastWind.IsValid() && LastWind->IsPlaying())) { return; }
        NextWindAllowed = Now + 10.0;
        const FVector Source = Player->GetActorLocation() + FVector(-Value.R * 620.0, -Value.G * 620.0, 190.0);
        const TArray<int16> PCM = MakeEvent(EEvent::Gust, WindRandom);
        const float Volume = FMath::Lerp(0.14f, 0.27f, FMath::Clamp(Value.B, 0.0f, 1.0f));
        YieldFearBreathToEnvironment();
        UAudioComponent* Voice = PlaySpatial(Player, Source, PCM, Volume, 2000.0f, 1.0f);
        LastWind = Voice;
        if (bCheck)
        {
            UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_AUDIO_QA gust strength=%.3f dir=(%.3f,%.3f) source=%s samples=%d voice=%d"),
                Value.B, Value.R, Value.G, *Source.ToString(), PCM.Num(), Voice != nullptr);
        }
    }

    void FState::YieldFearBreathToEnvironment()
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

    void FState::StopRadio(const TCHAR* Reason)
    {
        if (UAudioComponent* Voice=LastRadio.Get())
        {
            const bool bWasPlaying=Voice->IsPlaying();
            Voice->Stop();
            if (IsRadioAudioCheck())
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_RADIO_AUDIO stop reason=%s wasPlaying=%d playingAfter=%d"),Reason,bWasPlaying,IsValid(Voice)&&Voice->IsPlaying());
        }
        LastRadio.Reset();
    }

    void FState::PlayRadioCue(ABearOrManCharacter* Player,const FVector& At,bool bConfirmed)
    {
        // One independent objective voice at most, never dependent on ambient
        // initialization or its RNG. Disabled/failure cannot change call state.
        StopRadio(bConfirmed?TEXT("confirmed"):TEXT("restart"));
        const bool bEnabled=IsEnabled() && !FParse::Param(FCommandLine::Get(),TEXT("RavenSilentRadio"));
        const bool bLocal=Player && Player->GetWorld() && Player->IsLocallyControlled() && Player->GetNetMode()!=NM_DedicatedServer && Player->GetHealth()>0.f;
        if (!bEnabled || !bLocal)
        {
            if (IsRadioAudioCheck())
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_RADIO_AUDIO cue=%s voice=0 enabled=%d local=%d"),bConfirmed?TEXT("confirmed"):TEXT("call"),bEnabled,bLocal);
            return;
        }
        const TArray<int16> PCM=MakeRadioCue(bConfirmed);
        UAudioComponent* Voice=PlaySpatial(Player,At,PCM,bConfirmed?.48f:.52f,400.f,1.f);
        LastRadio=Voice;
        if (IsRadioAudioCheck())
        {
            int32 Peak=0;double Energy=0.;for (int16 Sample:PCM) { Peak=FMath::Max(Peak,FMath::Abs(static_cast<int32>(Sample)));Energy+=static_cast<double>(Sample)*Sample; }
            const double Rms=FMath::Sqrt(Energy/PCM.Num());
            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_RADIO_AUDIO cue=%s voice=%d playing=%d spatial=1 at=%s actualAt=%s errorCm=%.3f falloffCm=400 samples=%d peak=%d rms=%.2f crc=%08x"),
                bConfirmed?TEXT("confirmed"):TEXT("call"),Voice!=nullptr,Voice&&Voice->IsPlaying(),*At.ToString(),Voice?*Voice->GetComponentLocation().ToString():TEXT("none"),
                Voice?FVector::Dist(Voice->GetComponentLocation(),At):-1.0,PCM.Num(),Peak,Rms,FCrc::MemCrc32(PCM.GetData(),PCM.Num()*sizeof(int16)));
        }
    }

    void FState::Stop()
    {
        StopRadio(TEXT("owner_end"));
        for (const TWeakObjectPtr<UAudioComponent>& Voice : {LastStep, LastEvent, LastWind, LastFearBreath})
        {
            if (UAudioComponent* Playing = Voice.Get()) { Playing->Stop(); }
        }
        LastStep.Reset();
        LastEvent.Reset();
        LastWind.Reset();
        LastFearBreath.Reset();
    }
}
