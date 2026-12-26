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
