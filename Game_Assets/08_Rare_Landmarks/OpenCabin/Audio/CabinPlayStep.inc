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
