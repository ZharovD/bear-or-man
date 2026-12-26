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

    private:
        bool EnsureInitialized(ABearOrManCharacter* Player);
        FRandomStream StepRandom;
        FRandomStream CabinStepRandom;
        FRandomStream CabinCreakRandom;
        int32 CabinStepsUntilCreak=0;
        int32 CabinStepCount=0;
        double NextCabinCreakAllowed=0.0;
        FRandomStream EventRandom;
        FRandomStream WindRandom;
        TWeakObjectPtr<AForestGenerator> Forest;
        TWeakObjectPtr<UMaterialParameterCollectionInstance> Wind;
        TWeakObjectPtr<UAudioComponent> LastStep;
        TWeakObjectPtr<UAudioComponent> LastEvent;
        TWeakObjectPtr<UAudioComponent> LastWind;
        double NextEventTime = 0.0;
        double NextWindCheck = 0.0;
        double NextWindAllowed = 0.0;
        bool bGustHigh = false;
        bool bInitialized = false;
        bool bCheck = false;
        int32 StepIndex = 0;
        int32 EventIndex = 0;
    };
}
