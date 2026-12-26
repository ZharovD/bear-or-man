#pragma once

#include "CoreMinimal.h"

class ABearOrManCharacter;
class AForestGenerator;
class UAudioComponent;
class UMaterialParameterCollectionInstance;

namespace RavenForestAudio
{
    enum class ESurface : uint8 { DryLitter, DampSoil, Stone, ShallowWater, CabinWood };

    struct FSurfaceSample
    {
        ESurface Surface = ESurface::DryLitter;
        float Foliage = 0.0f; // estimated contact density from the forest's own habitat/field rules
        float WaterDepthCm = 0.0f;
    };

    // Local-player-only, no gameplay variables, actors, timers, or global RNG writes.
    // Called at the existing foot plant, and once per Tick with a time gate for rare sounds.
    struct FState
    {
        static bool IsEnabled();
        void PlayStep(ABearOrManCharacter* Player, float Gait);
        void UpdateAmbient(ABearOrManCharacter* Player);
        void Stop();
        // Independent, local diegetic objective cue; no gameplay or ambient state.
        void PlayRadioCue(ABearOrManCharacter* Player, const FVector& At, bool bConfirmed);
        void StopRadio(const TCHAR* Reason);

    private:
        bool EnsureInitialized(ABearOrManCharacter* Player);
        void UpdateFearBreath(ABearOrManCharacter* Player, double Now);
        void YieldFearBreathToEnvironment();
#if !UE_BUILD_SHIPPING
        void UpdateFearBreathQA(ABearOrManCharacter* Player, double Now);
#endif
        FRandomStream StepRandom;
        FRandomStream CabinStepRandom;
        FRandomStream CabinCreakRandom;
        int32 CabinStepsUntilCreak=0;
        int32 CabinStepCount=0;
        double NextCabinCreakAllowed=0.0;
        FRandomStream EventRandom;
        FRandomStream WetDripRandom;
        FRandomStream WindRandom;
        FRandomStream FearBreathRandom;
        TWeakObjectPtr<AForestGenerator> Forest;
        TWeakObjectPtr<UMaterialParameterCollectionInstance> Wind;
        TWeakObjectPtr<UAudioComponent> LastStep;
        TWeakObjectPtr<UAudioComponent> LastEvent;
        TWeakObjectPtr<UAudioComponent> LastWind;
        TWeakObjectPtr<UAudioComponent> LastFearBreath;
        TWeakObjectPtr<UAudioComponent> LastRadio;
        double NextEventTime = 0.0;
        double NextWetDripAllowed = 0.0;
        double NextWindCheck = 0.0;
        double NextWindAllowed = 0.0;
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
        bool bGustHigh = false;
        bool bInitialized = false;
        bool bCheck = false;
        bool bWetDripCheck = false;
        int32 StepIndex = 0;
        int32 EventIndex = 0;
    };
}
