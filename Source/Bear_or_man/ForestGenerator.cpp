// Copyright Epic Games, Inc. All Rights Reserved.

#include "ForestGenerator.h"
#include "BearOrManCharacter.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Camera/CameraComponent.h"
#include "Async/ParallelFor.h"

#include "Components/BoxComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/LightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkyLightComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Engine.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureCube.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformTime.h"
#include "Containers/Ticker.h"
#include "ProfilingDebugging/CpuProfilerTrace.h"
#include "PhysicsEngine/BodySetup.h"
#include "ProceduralMeshComponent.h"
#include "Engine/LocalFogVolume.h"
#include "Components/LocalFogVolumeComponent.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "TimerManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Materials/MaterialInterface.h"
#include "GameFramework/HUD.h"
#include "InventoryComponent.h"
#include "Flashlight.h"
#include "Kismet/GameplayStatics.h"
#include "RavenStages.h"
#include "RavenLootPickup.h"
#include "WeaponTypes.h"
#include "Cigarette.h"
#include "Misc/CommandLine.h"
#include "Misc/Crc.h"
#if !UE_BUILD_SHIPPING
#include "EnemyCharacter.h"
#endif
#include "Misc/PackageName.h"
#include "Misc/Parse.h"
#include "UnrealClient.h"
#include "HAL/FileManager.h"
#include "Misc/Paths.h"

namespace
{
    enum class ERavenwoodHabitat : uint8 { PineRidge, SpruceThicket, RockyBank, WetHollow };
    constexpr int32 HabitatCount = 4;
    constexpr int32 StreamTileSize = 2400; // 3 legacy 8-metre terrain tiles
    constexpr int32 LegacyTerrainHalfWidth = 12000;
    constexpr int32 PreloadRadius = 4;
    constexpr int32 RetainRadius = 5;
    // One possible landmark in a 240 m cell, in one of the central 6x6 stream tiles.
    constexpr int32 LandmarkCellTiles = 10;
    constexpr int32 LandmarkInnerTiles = 6;
    constexpr int32 LandmarkInnerBorder = 2;
    constexpr double LandmarkStartExclusionCm = 16500.0;
    constexpr double LandmarkChance = 0.32;

    // --- Домик охотника (сюжетный домик на 1-м этапе) ---
    // Стартовое кольцо: недалеко от спауна, но так, чтобы домик нужно было найти.
    constexpr double HunterCabinInitialRadiusMin = 5600.0;
    constexpr double HunterCabinInitialRadiusMax = 9800.0;
    // Если игрок не зашёл в домик за это время — домик передислоцируется ближе к игроку.
    constexpr float HunterCabinRelocateSeconds = 60.0f;
    constexpr double HunterCabinMinRadius = 1600.0;
    FIntPoint LandmarkCellForTile(FIntPoint Tile)
    {
        const auto Divide = [](int32 I) { return I / LandmarkCellTiles - (I % LandmarkCellTiles < 0 ? 1 : 0); };
        return FIntPoint(Divide(Tile.X), Divide(Tile.Y));
    }

    bool LandmarkTileForCell(FIntPoint Cell, int32 Seed, FRandomStream& Random, FIntPoint& Tile)
    {
        const uint32 QuickHash = HashCombineFast(static_cast<uint32>(Seed) ^ 0x7f4e3b1du, GetTypeHash(Cell));
        Random.Initialize(static_cast<int32>(QuickHash ^ 0xca61fd21u));
        if (Random.FRand() >= LandmarkChance) { return false; }
        const int32 PickX = Random.RandRange(0, LandmarkInnerTiles - 1);
        const int32 PickY = Random.RandRange(0, LandmarkInnerTiles - 1);
        Tile = Cell * LandmarkCellTiles + FIntPoint(LandmarkInnerBorder + PickX, LandmarkInnerBorder + PickY);
        return true;
    }

    // One possible old human trace per 144m cell, independent of all layout RNG.
    constexpr int32 ColdCampCellTiles=6;
    FIntPoint ColdCampCellForTile(FIntPoint T)
    {
        const auto Divide=[](int32 I){return I/ColdCampCellTiles-(I%ColdCampCellTiles<0?1:0);};
        return FIntPoint(Divide(T.X),Divide(T.Y));
    }
    bool ColdCampOwnerForCell(FIntPoint Cell,int32 Seed,FIntPoint& Owner)
    {
        FRandomStream Choice(static_cast<int32>(HashCombineFast(static_cast<uint32>(Seed)^0x4ab35fc1u,GetTypeHash(Cell))));
        if (Choice.FRand()>=.42f) { return false; }
        Owner=Cell*ColdCampCellTiles+FIntPoint(Choice.RandRange(1,4),Choice.RandRange(1,4));
        return true;
    }
    UStaticMesh* LoadEscapeProp(bool bRadio)
    {
        if (!RavenEscape::IsEnabled()) { return nullptr; }
        const FString Name=bRadio?TEXT("SM_Escape_RadioStand"):TEXT("SM_Escape_NoteStake");
        const FString Package=TEXT("/Game/Ravenwood/ReferenceArt/Escape/")+Name;
        if (!FPackageName::DoesPackageExist(Package)) { return nullptr; }
        UStaticMesh* Mesh=LoadObject<UStaticMesh>(nullptr,*(Package+TEXT(".")+Name));
        if (!Mesh || Mesh->GetPathName()!=Package+TEXT(".")+Name) { return nullptr; }
        const FBoxSphereBounds Bounds=Mesh->GetBounds();
        const FVector Min=Bounds.Origin-Bounds.BoxExtent,Max=Bounds.Origin+Bounds.BoxExtent;
        const double Limit=bRadio?36.0:26.0;
        if (Min.Z< -6.0 || Min.Z>2.0 || Max.Z<85.0 || Max.Z>125.0 ||
            FMath::Abs(Min.X)>Limit || FMath::Abs(Max.X)>Limit ||
            FMath::Abs(Min.Y)>Limit || FMath::Abs(Max.Y)>Limit) { return nullptr; }
        return Mesh;
    }

    UStaticMesh* LoadColdCampTrace()
    {
        if (FParse::Param(FCommandLine::Get(),TEXT("RavenNoColdCampTrace"))||FParse::Param(FCommandLine::Get(),TEXT("RavenBaseline"))) { return nullptr; }
        const FString Package=TEXT("/Game/Ravenwood/ReferenceArt/ColdCampTrace/SM_Raven_ColdCampTrace");
        return FPackageName::DoesPackageExist(Package)?LoadObject<UStaticMesh>(nullptr,*(Package+TEXT(".SM_Raven_ColdCampTrace"))):nullptr;
    }

    // A mortality patch changes only the visual mesh of already chosen dead snags.
    // Tile-local deterministic hash, not the forest, root, brush or encounter RNG.
    bool RavenBrokenSnagPatch(const FVector2D& P, int32 Seed)
    {
        const FIntPoint Cell(FMath::FloorToInt(P.X/StreamTileSize), FMath::FloorToInt(P.Y/StreamTileSize));
        const FVector2D Center((Cell.X+0.5)*StreamTileSize,(Cell.Y+0.5)*StreamTileSize);
        const double Phase=static_cast<double>(Seed%997)*0.0083;
        const double Chance=FMath::Clamp(0.43+0.22*FMath::PerlinNoise2D(Center/4800.0+FVector2D(Phase,23.1)),0.30,0.58);
        FRandomStream Choice(static_cast<int32>(HashCombineFast(static_cast<uint32>(Seed)^0xb79f2a13u,GetTypeHash(Cell))));
        return Choice.FRand()<Chance;
    }

    // BN only changes which mesh an existing AU broken-snag batch uses. No third batch.
    uint32 RavenHookHash(uint32 X)
    {
        X ^= X >> 16; X *= 0x7feb352du; X ^= X >> 15; X *= 0x846ca68bu; X ^= X >> 16;
        return X;
    }
    bool RavenHookNear(int32 Seed)
    {
        return RavenHookHash(static_cast<uint32>(Seed)^0x9d37be30u)%100u<25u;
    }
    bool RavenHookTile(int32 Seed, const FIntPoint& Key)
    {
        return RavenHookHash(static_cast<uint32>(Seed)^0xa67c31e5u^(static_cast<uint32>(Key.X)*0x9e3779b9u)^(static_cast<uint32>(Key.Y)*0x85ebca6bu))%100u<25u;
    }
#if !UE_BUILD_SHIPPING
    uint32 RavenHookTransformCRC(const TArray<FTransform>& Instances)
    {
        uint32 CRC=0;
        for (const FTransform& T:Instances)
        {
            const FVector L=T.GetLocation(), S=T.GetScale3D(); const FQuat Q=T.GetRotation();
            const double Data[]={L.X,L.Y,L.Z,Q.X,Q.Y,Q.Z,Q.W,S.X,S.Y,S.Z};
            CRC=FCrc::MemCrc32(Data,sizeof(Data),CRC);
        }
        return CRC;
    }
#endif

    bool RavenDampTrunkEligible(UStaticMesh* Mesh)
    {
        if (!Mesh || Mesh->GetStaticMaterials().Num()!=2 || !Mesh->GetMaterial(0)) { return false; }
        const FString Path=Mesh->GetPathName();
        return (Path==TEXT("/Game/Ravenwood/ReferenceArt/CanopiesLOD/SM_Shade_Spruce_01_Canopy.SM_Shade_Spruce_01_Canopy") ||
                Path==TEXT("/Game/Ravenwood/ReferenceArt/CanopiesLOD/SM_Shade_Fir_01_Canopy.SM_Shade_Fir_01_Canopy")) &&
               Mesh->GetMaterial(0)->GetPathName()==TEXT("/Game/Ravenwood/Materials/M_Bark_Spruce.M_Bark_Spruce");
    }
#if !UE_BUILD_SHIPPING
    void RavenDampTrunkAudit(UInstancedStaticMeshComponent* Batch, const TArray<FTransform>& Planned, int32 X, int32 Y, int32 Species, bool bNear, int32 PartsDelta, UMaterialInterface* Damp)
    {
        if (!Batch || !FParse::Param(FCommandLine::Get(),TEXT("RavenDampTrunkCheck"))) { return; }
        UStaticMesh* Mesh=Batch->GetStaticMesh();
        if (!Mesh) { return; }
        TArray<FTransform> Actual;
        for(int32 I=0;I<Batch->GetInstanceCount();++I){FTransform T;if(Batch->GetInstanceTransform(I,T,false)){Actual.Add(T);}}
        const bool bEligible=RavenDampTrunkEligible(Mesh);
        const bool bApplied=Damp && Batch->GetMaterial(0)==Damp;
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_CB_TRUNK_BATCH near=%d tile=%d,%d species=%d asset=%s eligible=%d applied=%d material=%s needleExact=%d count=%d actual=%d sourceCRC=%08x actualCRC=%08x noCollision=%d partsDelta=%d"),bNear?1:0,X,Y,Species,*Mesh->GetPathName(),bEligible?1:0,bApplied?1:0,*GetNameSafe(Batch->GetMaterial(0)),Batch->GetMaterial(1)==Mesh->GetMaterial(1)?1:0,Planned.Num(),Actual.Num(),RavenHookTransformCRC(Planned),RavenHookTransformCRC(Actual),Batch->GetCollisionEnabled()==ECollisionEnabled::NoCollision?1:0,PartsDelta);
    }
#endif

    UStaticMesh* LoadForestLandmark(bool bLookout)
    {
        const FString Package = bLookout
            ? TEXT("/Game/Ravenwood/ReferenceArt/RareLandmarks/SM_Raven_HunterWatchtower")
            : TEXT("/Game/Ravenwood/ReferenceArt/RareLandmarks/SM_Raven_AbandonedCabin");
        if (!FPackageName::DoesPackageExist(Package)) { return nullptr; }
        return LoadObject<UStaticMesh>(nullptr, *(Package + TEXT(".") + FPackageName::GetShortName(Package)));
    }

    // Exact orientation measured from actual imported render triangles, not FBX guesses.
    FVector RavenCabinToMesh(const FVector& P) { return FVector(1*P.X,-1*P.Y,P.Z); }
    FVector RavenCabinToCanonical(const FVector& P) { return FVector(1*P.X,-1*P.Y,P.Z); }
    FVector RavenCabinExtents(const FVector& P) { return P; }
    // An open cabin is selected only at its original rare placement when the
    // raised plank floor and approach actually clear the procedural terrain.
    UStaticMesh* ResolveCabinMesh(const FTransform& Placement, TFunctionRef<float(const FVector2D&)> Height)
    {
        if (!FParse::Param(FCommandLine::Get(),TEXT("RavenNoOpenCabin")) &&
            !FParse::Param(FCommandLine::Get(),TEXT("RavenBaseline")))
        {
            const FString Package=TEXT("/Game/Ravenwood/ReferenceArt/RareLandmarks/SM_Raven_AbandonedCabin_Open");
            const auto Ground=[&](double X,double Y)
            {
                const FVector P=Placement.TransformPositionNoScale(RavenCabinToMesh(FVector(X,Y,0)));
                return Height(FVector2D(P.X,P.Y))-Placement.GetLocation().Z;
            };
            bool bFits=true;
            for (int32 X=-270;X<=270;X+=45)
            for (int32 Y=-220;Y<=220;Y+=44)
            {
                const double Z=Ground(X,Y); if (Z>39.0 || Z < -15.0) { bFits=false; }
            }
            // Both stair surfaces and ground just outside must be walkable.
            for (int32 X=-110;X<=-40;X+=35)
            for (int32 Y=-370;Y<=-230;Y+=20)
            {
                const double Z=Ground(X,Y);
                if (Z < -13.0 || Z > 39.0) { bFits=false; }
            }
            if (bFits && FPackageName::DoesPackageExist(Package))
            {
                if (UStaticMesh* Open=LoadObject<UStaticMesh>(nullptr,*(Package+TEXT(".SM_Raven_AbandonedCabin_Open"))))
                { return Open; }
            }
        }
        return LoadForestLandmark(false);
    }

    bool IsOpenCabinMesh(const UStaticMesh* Mesh)
    {
        return Mesh && Mesh->GetFName()==TEXT("SM_Raven_AbandonedCabin_Open");
    }

    // One world-continuous transform for legacy ground, wet banks, and streamed ground.
    // Rotation breaks section-aligned repetition, two low-frequency offsets de-phase
    // the photoscan repeats, and the oblique height term gives steep banks extra coverage.
    constexpr double SoilC = 0.8571673007, SoilS = 0.5150380749;
    FVector2D ForestSoilUV(const FVector2D& P, double Z)
    {
        const double U = SoilC * P.X - SoilS * P.Y;
        const double V = SoilS * P.X + SoilC * P.Y;
        const FVector2D R(U, V);
        const double DU = 95.0 * FMath::PerlinNoise2D(R / 630.0 + FVector2D(38.1, 21.3));
        const double DV = 110.0 * FMath::PerlinNoise2D(R / 775.0 + FVector2D(-17.7, 42.8));
        return FVector2D(U + DU + 0.19 * Z, V + DV - 0.16 * Z) / 470.0;
    }
    FProcMeshTangent ForestSoilTangent(double DX, double DY)
    {
        return FProcMeshTangent(FVector(SoilC, -SoilS, DX * SoilC - DY * SoilS).GetSafeNormal(), false);
    }

    FIntPoint ForestTile(const FVector2D& Position)
    {
        return FIntPoint(FMath::FloorToInt(Position.X / StreamTileSize), FMath::FloorToInt(Position.Y / StreamTileSize));
    }

    // Keep the 3-triangle budget per silhouette in both terrain pipelines.
    void AppendGrassBlade(TArray<FVector>& Vertices, TArray<FVector>& Normals,
        TArray<FVector2D>& UVs, TArray<FLinearColor>& Colors, TArray<FProcMeshTangent>& Tangents,
        TArray<int32>& Indices, const FVector& Root, const FVector& Lean, float Height,
        float Width, float Bend, float Twist, float Tone, float Dryness, bool bSeedStem)
    {
        // Broader tapered leaves make the grass read as blades rather than wires.
        // Same three triangles per blade, no extra actors, collision or shadow passes.
        static const bool bWiderLeaves = !FParse::Param(FCommandLine::Get(), TEXT("RavenBaseline"));
        if (bWiderLeaves && !bSeedStem) { Width *= 1.40f; }
        // Tall field blades are more upright, gently curved and closer together
        // visually, instead of an overly diagonal tangle. Keep the same roots,
        // random draws, UVs and three triangles, including rooted wind/contact.
        static const bool bUprightTall = bWiderLeaves && !FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyTallBlades"));
        if (bUprightTall && !bSeedStem)
        {
            const float Tall=FMath::SmoothStep(58.0f,92.0f,Height);
            Height *= FMath::Lerp(1.0f,1.08f,Tall);
            Width *= FMath::Lerp(1.0f,1.18f,Tall);
            Bend *= FMath::Lerp(1.0f,0.64f,Tall);
            Twist *= FMath::Lerp(1.0f,0.68f,Tall);
        }
        const FVector Side(-Lean.Y, Lean.X, 0.0);
        const float Shade = FMath::Clamp(Tone, 0.61f, 0.97f);
        const FLinearColor Hue = FMath::Lerp(FLinearColor(0.75f, 0.89f, 0.71f),
            FLinearColor(0.99f, 0.68f, 0.45f), FMath::Clamp(Dryness, 0.0f, 1.0f));
        const int32 Base = Vertices.Num();
        auto Vertex = [&](const FVector& Pos, const FVector& Normal, const FVector& Tangent, float U, float V, float Light)
        {
            Vertices.Add(Pos);
            Normals.Add(Normal.GetSafeNormal());
            UVs.Add(FVector2D(U, V));
            Colors.Add(FLinearColor(Hue.R * Shade * Light, Hue.G * Shade * Light, Hue.B * Shade * Light, 1.0f));
            Tangents.Add(FProcMeshTangent(Tangent, false));
        };
        if (bSeedStem)
        {
            const FVector StemTop = Root + FVector::UpVector * (Height * 0.91f) + Lean * (Height * Bend * 0.64f);
            const FVector Panicle = StemTop + FVector::UpVector * (Height * 0.085f);
            const FVector N = FVector::UpVector * 0.66 + Lean * 0.74;
            const FVector Narrow = Side * (Width * 0.39f);
            Vertex(Root + Narrow, N, Side, 0.0f, 0.0f, 0.59f);
            Vertex(Root - Narrow, N, Side, 1.0f, 0.0f, 0.59f);
            Vertex(StemTop + Narrow * 0.52f, N, Side, 0.0f, 0.89f, 0.75f);
            Vertex(StemTop - Narrow * 0.52f, N, Side, 1.0f, 0.89f, 0.75f);
            Vertex(Panicle + Side * (Width * 0.92f), N, Side, 0.0f, 0.90f, 0.83f);
            Vertex(Panicle - Side * (Width * 0.78f) - FVector::UpVector * (Width * 3.0f), N, Side, 1.0f, 0.90f, 0.79f);
            Vertex(Panicle + FVector::UpVector * (Width * 4.0f) + Lean * Width, N, Side, 0.52f, 1.0f, 0.83f);
            Indices.Append({Base, Base+2, Base+1, Base+2, Base+3, Base+1, Base+4, Base+6, Base+5});
            return;
        }

        const float Pivot = FMath::Clamp(0.48f + 0.24f * Twist, 0.32f, 0.66f);
        const FVector Middle = Root + FVector::UpVector * (Height * Pivot) + Lean * (Height * Bend * 0.30f);
        const FVector Tip = Root + FVector::UpVector * (Height * (1.03f - Bend * 0.40f))
            + Lean * (Height * Bend) + Side * (Height * Twist * 0.25f);
        const FVector RolledSide = (Side + FVector::UpVector * (Twist * 0.82f) + Lean * (Twist * 0.26f)).GetSafeNormal();
        const FVector BaseNormal = FVector::UpVector * 0.70 + Lean * 0.66;
        const FVector BendNormal = FVector::UpVector * 0.55 + Lean * 0.78 + Side * (Twist * 0.33f);
        const float MidWidth = Width * (bWiderLeaves ? (0.83f - Bend * 0.15f) : (0.62f - Bend * 0.22f));
        // Botanical silhouettes: a narrower leaf sheath, fuller midsection and
        // varying droop in the taller foliage. Reuse existing per-blade inputs,
        // keep the same roots, UVs, seed draws, triangle counts and contact WPO.
        // Leave the short understory and seed stalks unchanged.
        static const bool bBotanical = bWiderLeaves &&
            !FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyBotanicalBlades"));
        const bool bShape = bBotanical && Height >= 45.0f;
        const float Form = bShape ? FMath::Clamp((Tone-0.70f)/0.32f,0.0f,1.0f) : 0.0f;
        const float Arch = bShape ? FMath::SmoothStep(0.20f,0.72f,FMath::Abs(Twist)) *
            FMath::SmoothStep(45.0f,88.0f,Height) * (1.0f-0.32f*Dryness) : 0.0f;
        const float SheathWidth = Width * (bShape ? FMath::Lerp(0.55f,0.75f,Form) : 0.86f);
        const float ShapedMidWidth = MidWidth * (bShape ? FMath::Lerp(1.02f,1.20f,Form) : 1.0f);
        const FVector ShapedMiddle = bShape ? Middle + FVector::UpVector*(Height*0.045f*Arch)
            + Lean*(Height*0.06f*Arch) : Middle;
        const FVector ShapedTip = bShape ? Tip + Lean*(Height*0.18f*Arch)
            - FVector::UpVector*(Height*0.16f*Arch) + Side*(Height*Twist*0.075f*Arch) : Tip;
        // Only wider, tall leaves get a second bend
        // segment. Other leaves retain three triangles, and seed stems and short
        // leaves stay unchanged. U/V remain across/along the blade for WPO.
        static const bool bCurvedTall = bWiderLeaves && !FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyCurvedTallBlades"));
        if (bCurvedTall && Height >= 72.0f && Width >= 1.30f)
        {
            // Approximate a bending leaf with a three-span Bezier centreline.
            const FVector ControlA = Root + FVector::UpVector*(Height*0.43f) + Lean*(Height*Bend*0.08f);
            const FVector ControlB = ShapedTip - Lean*(Height*Bend*0.38f) + FVector::UpVector*(Height*(0.12f + 0.10f*Arch));
            auto Center = [&](float U)
            {
                const float V=1.0f-U;
                return Root*(V*V*V)+ControlA*(3.0f*V*V*U)+ControlB*(3.0f*V*U*U)+ShapedTip*(U*U*U);
            };
            Vertex(Root+Side*SheathWidth,BaseNormal,Side,0.0f,0.0f,0.56f);
            Vertex(Root-Side*SheathWidth,BaseNormal,Side,1.0f,0.0f,0.60f);
            for (const float U : {0.34f,0.70f})
            {
                const FVector C=Center(U);
                const FVector S=FMath::Lerp(Side,RolledSide,U).GetSafeNormal();
                const FVector N=FMath::Lerp(BaseNormal,BendNormal,U);
                const float W=Width*(bShape ? (U<0.5f ? FMath::Lerp(0.91f,1.07f,Form) : FMath::Lerp(0.51f,0.65f,Form)) : (U<0.5f ? 0.83f : 0.51f));
                Vertex(C+S*W,N,S,0.0f,U,FMath::Lerp(0.56f,0.84f,U));
                Vertex(C-S*W,N+Side*(0.18f*U),S,1.0f,U,FMath::Lerp(0.60f,0.86f,U));
            }
            Vertex(ShapedTip,BendNormal+FVector::UpVector*0.32f,RolledSide,0.5f,1.0f,0.84f);
            Indices.Append({Base,Base+2,Base+1,Base+2,Base+3,Base+1,
                Base+2,Base+4,Base+3,Base+4,Base+5,Base+3,Base+4,Base+6,Base+5});
            return;
        }
        Vertex(Root + Side * SheathWidth, BaseNormal, Side, 0.0f, 0.0f, 0.56f);
        Vertex(Root - Side * SheathWidth, BaseNormal, Side, 1.0f, 0.0f, 0.60f);
        Vertex(ShapedMiddle + RolledSide * ShapedMidWidth, BendNormal, RolledSide, 0.0f, Pivot, 0.78f);
        Vertex(ShapedMiddle - RolledSide * ShapedMidWidth, BendNormal + Side * 0.18f, RolledSide, 1.0f, Pivot, 0.86f);
        Vertex(ShapedTip, BendNormal + FVector::UpVector * 0.32f, RolledSide, 0.5f, 1.0f, 0.84f);
        Indices.Append({Base, Base+2, Base+1, Base+2, Base+3, Base+1, Base+2, Base+4, Base+3});
    }


    // Three terrain samples per candidate: choose a shoulder on the higher side of a
    // trough, or keep the original position on flatter ground. Satellites follow the bank.
    template <typename HeightFn>
    FVector2D BrushShoulder(const FVector2D& At, const FVector2D& Axis, HeightFn&& Sample, FVector2D& Fan, bool& bBank)
    {
        const float Height = Sample(At);
        const float A = Sample(At + Axis * 165.0);
        const float B = Sample(At - Axis * 165.0);
        const float Drop = Height - FMath::Min(A, B);
        const float Rise = FMath::Max(A, B) - Height;
        bBank = Drop > 15.0f && Drop < 145.0f && Rise < 84.0f;
        const FVector2D UpBank = A > B ? Axis : -Axis;
        Fan = bBank ? FVector2D(-UpBank.Y, UpBank.X) : Axis;
        return bBank ? At + UpBank * FMath::Clamp(Drop * 0.62f, 22.0f, 88.0f) : At;
    }

    FVector2D NearMeadowCenter(int32 Seed, int32 Index)
    {
        // The two centres depend only on the map seed, not on the sampling point.
        struct FNearCache { bool bReady = false; int32 Seed = 0; FVector2D Centers[2]; };
        static thread_local FNearCache Cache;
        if (!Cache.bReady || Cache.Seed != Seed)
        {
            for (int32 I = 0; I < 2; ++I)
            {
                FRandomStream Shape(static_cast<int32>(static_cast<uint32>(Seed) ^ (I == 0 ? 0x71fa427au : 0x952cb073u)));
                const double Angle = (I == 0 ? -0.15 : 2.03) + Shape.FRandRange(-0.15f, 0.15f);
                const double Distance = Shape.FRandRange(3500.0f, 4150.0f);
                Cache.Centers[I] = FVector2D(FMath::Cos(Angle), FMath::Sin(Angle)) * Distance;
            }
            Cache.Seed = Seed;
            Cache.bReady = true;
        }
        return Cache.Centers[Index];
    }

    struct FMeadowCellShape
    {
        int32 Seed = 0;
        FIntPoint Cell = FIntPoint::ZeroValue;
        bool bReady = false, bPresent = false;
        FVector2D Center = FVector2D::ZeroVector, Axis = FVector2D::ZeroVector;
        double RadiusU = 1.0, RadiusV = 1.0;
    };

    const FMeadowCellShape& MeadowCellShape(int32 Seed, FIntPoint Cell)
    {
        // Bounded direct-mapped cache; eviction changes no random values or world layout.
        // Each thread has its own entries, so future background sampling remains safe.
        static thread_local FMeadowCellShape Cache[64];
        const uint32 Hash = HashCombineFast(static_cast<uint32>(Seed) ^ 0x7f04d3b1u, GetTypeHash(Cell));
        FMeadowCellShape& Entry = Cache[Hash & 63u];
        if (!Entry.bReady || Entry.Seed != Seed || Entry.Cell != Cell)
        {
            Entry.Seed = Seed;
            Entry.Cell = Cell;
            Entry.bReady = true;
            FRandomStream Shape(static_cast<int32>(Hash));
            Entry.bPresent = Shape.FRand() <= 0.68f;
            if (Entry.bPresent)
            {
                constexpr double Spacing = 10000.0;
                Entry.Center = FVector2D((Cell.X + Shape.FRandRange(0.16f, 0.84f)) * Spacing,
                    (Cell.Y + Shape.FRandRange(0.16f, 0.84f)) * Spacing);
                const double Angle = Shape.FRandRange(0.0f, 2.0f * PI);
                Entry.Axis = FVector2D(FMath::Cos(Angle), FMath::Sin(Angle));
                Entry.RadiusU = Shape.FRandRange(2450.0f, 3650.0f);
                Entry.RadiusV = Shape.FRandRange(1650.0f, 2650.0f);
            }
        }
        return Entry;
    }

    // Sample one world-space meadow shape per coarse cell, not one per stream tile.
    // Reuse the present meadow shapes for all samples in the same coarse cell.
    // Direct-mapped, thread-local and keyed by seed/cell, so rebuilding on collision
    // is deterministic and no locks are introduced into terrain worker threads.
    struct FMeadowNeighborhood
    {
        bool bReady = false;
        int32 Seed = 0, Count = 0;
        FIntPoint Cell = FIntPoint::ZeroValue;
        FMeadowCellShape Present[9];
    };
    const FMeadowNeighborhood& MeadowNeighborhood(int32 Seed, FIntPoint Cell)
    {
        static thread_local FMeadowNeighborhood Cache[16];
        const uint32 Hash = HashCombineFast(static_cast<uint32>(Seed) ^ 0x167b5acdu, GetTypeHash(Cell));
        FMeadowNeighborhood& Entry = Cache[Hash & 15u];
        if (!Entry.bReady || Entry.Seed != Seed || Entry.Cell != Cell)
        {
            Entry.bReady = true; Entry.Seed = Seed; Entry.Cell = Cell; Entry.Count = 0;
            for (int32 DY=-1; DY<=1; ++DY)
            {
                for (int32 DX=-1; DX<=1; ++DX)
                {
                    const FMeadowCellShape& Shape = MeadowCellShape(Seed, Cell + FIntPoint(DX,DY));
                    if (Shape.bPresent) { Entry.Present[Entry.Count++] = Shape; }
                }
            }
        }
        return Entry;
    }

    float MeadowOpennessQuery(const FVector2D& P, int32 Seed, bool bLegacy)
    {
        constexpr double Spacing = 10000.0;
        const int32 IX = FMath::FloorToInt(P.X / Spacing);
        const int32 IY = FMath::FloorToInt(P.Y / Spacing);
        double Rough = 0.0;
        bool bRoughSampled = false;
        const auto SampleRough = [&]()
        {
            if (!bRoughSampled)
            {
                Rough = 0.21 * FMath::PerlinNoise2D(P / 930.0)
                    + 0.08 * FMath::PerlinNoise2D(P / 350.0 + FVector2D(72.0, -89.0));
                bRoughSampled = true;
            }
            return Rough;
        };
        float Near = 0.0f;
        for (int32 I = 0; I < 2; ++I)
        {
            const FVector2D Center = NearMeadowCenter(Seed, I);
            const FVector2D Delta = P - Center;
            if (Delta.SizeSquared() > FMath::Square(2280.0)) { continue; }
            const FVector2D Axis = Center.GetSafeNormal();
            const double U = FVector2D::DotProduct(Delta, Axis) / (I == 0 ? 1410.0 : 1320.0);
            const double V = FVector2D::DotProduct(Delta, FVector2D(-Axis.Y, Axis.X)) / (I == 0 ? 1770.0 : 1560.0);
            const double R = FMath::Sqrt(U * U + V * V) + 0.79 * SampleRough();
            const float Edge = static_cast<float>(FMath::Clamp((1.12 - R) / 0.42, 0.0, 1.0));
            Near = FMath::Max(Near, Edge * Edge * (3.0f - 2.0f * Edge));
        }
        if (P.SizeSquared() < FMath::Square(7400.0)) { return Near; }
        float Openness = 0.0f;
        const auto Accumulate = [&](const FMeadowCellShape& Shape)
        {
            const FVector2D Delta = P - Shape.Center;
            if (Delta.SizeSquared() > FMath::Square(4400.0)) { return; }
            const double U = FVector2D::DotProduct(Delta, Shape.Axis) / Shape.RadiusU;
            const double V = FVector2D::DotProduct(Delta, FVector2D(-Shape.Axis.Y, Shape.Axis.X)) / Shape.RadiusV;
            const double R = FMath::Sqrt(U * U + V * V) + SampleRough();
            const float Apron = static_cast<float>(FMath::Clamp((1.10 - R) / 0.40, 0.0, 1.0));
            Openness = FMath::Max(Openness, Apron * Apron * (3.0f - 2.0f * Apron));
        };
        if (bLegacy)
        {
            for (int32 DY=-1; DY<=1; ++DY) for (int32 DX=-1; DX<=1; ++DX)
            {
                const FMeadowCellShape& Shape = MeadowCellShape(Seed, FIntPoint(IX+DX,IY+DY));
                if (Shape.bPresent) { Accumulate(Shape); }
            }
        }
        else
        {
            const FMeadowNeighborhood& Neighborhood = MeadowNeighborhood(Seed,FIntPoint(IX,IY));
            for (int32 I=0; I<Neighborhood.Count; ++I) { Accumulate(Neighborhood.Present[I]); }
        }
        // Keep the high-detail start and avoid a sharp circular transition.
        const float Fade = static_cast<float>(FMath::Clamp((P.Size() - 7600.0) / 2600.0, 0.0, 1.0));
        return FMath::Max(Near, Openness * Fade);
    }



    float MeadowOpenness(const FVector2D& P, int32 Seed)
    {
        static const bool bLegacy = FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyMeadowQuery"));
        return MeadowOpennessQuery(P,Seed,bLegacy);
    }

#if !UE_BUILD_SHIPPING
    void RunMeadowQueryCheck(int32 Seed)
    {
        // Sample ordered local grids across coarse-cell boundaries, plus the near forest.
        // This resembles the locality of ground-cover generation rather than random far jumps.
        TArray<FVector2D> Points;
        Points.Reserve(100000);
        for (int32 TY=-4; TY<=3; ++TY) for (int32 TX=-4; TX<=3; ++TX)
        {
            const FVector2D Low(TX*10000.0-1200.0,TY*10000.0-1200.0);
            for (int32 Y=0; Y<40; ++Y) for (int32 X=0; X<40; ++X)
            { Points.Add(Low+FVector2D(X*61.0,Y*61.0)); }
        }
        for (int32 Y=-15; Y<=15; ++Y) for (int32 X=-15; X<=15; ++X)
        { Points.Add(FVector2D(X*420.0,Y*420.0)); }
        TArray<float> Old, New; Old.SetNumUninitialized(Points.Num()); New.SetNumUninitialized(Points.Num());
        for (int32 TestSeed : {Seed, Seed ^ 0x19a27, Seed ^ 0x746e1})
        {
            double OldMs=0.0, NewMs=0.0;
            const auto Trial = [&](bool bOld, TArray<float>& Values)
            {
                const double Start=FPlatformTime::Seconds();
                for (int32 I=0; I<Points.Num(); ++I) { Values[I]=MeadowOpennessQuery(Points[I],TestSeed,bOld); }
                return (FPlatformTime::Seconds()-Start)*1000.0;
            };
            Trial(true,Old); Trial(false,New); // warm both caches before timing
            for (int32 Pass=0; Pass<3; ++Pass)
            {
                if ((Pass&1)==0) { OldMs+=Trial(true,Old); NewMs+=Trial(false,New); }
                else { NewMs+=Trial(false,New); OldMs+=Trial(true,Old); }
            }
            int32 Mismatch=0;
            for (int32 I=0; I<Points.Num(); ++I) { Mismatch += FMemory::Memcmp(&Old[I],&New[I],sizeof(float))!=0; }
            UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_MEADOW_QUERY_QA seed=%d n=%d mismatch=%d oldCRC=%08x newCRC=%08x oldMs=%.3f cacheMs=%.3f"),
                TestSeed,Points.Num(),Mismatch,FCrc::MemCrc32(Old.GetData(),Old.Num()*sizeof(float)),
                FCrc::MemCrc32(New.GetData(),New.Num()*sizeof(float)),OldMs/3.0,NewMs/3.0);
        }
    }
#endif

    // Same world-space material weights on both sides of the original terrain edge.
    float SampleWeatheredForestFloor(const FVector2D& P, float DX, float DY)
    {
        const float Broad = FMath::PerlinNoise2D(P / 475.0 + FVector2D(53.8, -13.0));
        const float Broken = FMath::PerlinNoise2D(P / 184.0 + FVector2D(-7.3, 81.5));
        const float Runnels = FMath::PerlinNoise2D(FVector2D(P.X * 0.54 + P.Y * 0.21, P.Y - P.X * 0.13) / 270.0
            + FVector2D(31.3, 19.8));
        const float Slope = FMath::Min(0.28f, 0.17f * FMath::Sqrt(DX * DX + DY * DY));
        return 0.48f + Broad * 0.62f + Broken * 0.24f + Runnels * 0.18f + Slope;
    }

    // Irregular buttress section: broad shoulders where the root meets the trunk,
    // a slightly offset raised crest, smooth taper to the original buried tip.
    // The existing number of rings/sides, spine, UVs and RNG draws are unchanged.
    FVector4 RootButtressProfile(float Across, float Up, float Along, float Shape, float Flat)
    {
        // Retain a substantial shoulder into the exposed middle of the root;
        // the final third still tapers smoothly under litter, not a raised log.
        const float Collar = 1.0f-FMath::SmoothStep(0.0f,0.86f,Along);
        const float Top = FMath::Max(0.0f,Up);
        const float WidthScale = 1.0f + Collar*(0.56f*(1.0f-0.65f*Top) + 0.13f*Shape*Across);
        const float HeightScale = 1.0f + 0.73f*Collar*Top;
        const float Shift = 0.22f*Shape*Collar*Top*Top;
        return FVector4(Across*WidthScale+Shift,Up*Flat*HeightScale,
            Across/WidthScale,Up/(Flat*HeightScale));
    }

    FVector2D ExposedRootSpine(const FVector2D& Origin, float Angle, float Length, float Shape, float T)
    {
        const FVector2D Facing(FMath::Cos(Angle), FMath::Sin(Angle));
        const FVector2D Across(-Facing.Y, Facing.X);
        const float S = FMath::Sin(T * PI);
        const float Secondary = FMath::Sin(T * (2.0f * PI) + Angle) - FMath::Sin(Angle);
        return Origin + Facing * (Length * T) + Across * (Length * (0.18f * Shape * S +
            0.10f * Shape * T * T + 0.047f * Secondary * S));
    }


    FTransform ForestBrushTransform(UStaticMesh* Mesh, FVector At, float Height, float Yaw, float Shape)
    {
        const FBoxSphereBounds Bounds = Mesh->GetBounds();
        const double ScaleZ = FMath::Clamp(static_cast<double>(Height) / FMath::Max(1.0, 2.0 * Bounds.BoxExtent.Z), 0.65, 3.8);
        const double Width = FMath::Max(1.0, 2.0 * FMath::Max(Bounds.BoxExtent.X, Bounds.BoxExtent.Y));
        const double ScaleXY = FMath::Min(ScaleZ * 0.88, 350.0 / Width);
        At.Z -= (Bounds.Origin.Z - Bounds.BoxExtent.Z) * ScaleZ + 3.0;
        return FTransform(FRotator(0.0, Yaw, 0.0), At, FVector(ScaleXY * Shape, ScaleXY, ScaleZ));
    }

    bool IsHighField(const FVector2D& P, int32 Seed)
    {
        if ((P - NearMeadowCenter(Seed, 0)).SizeSquared() < FMath::Square(2160.0)) { return true; }
        if (P.SizeSquared() < FMath::Square(7200.0)) { return false; }
        return FMath::PerlinNoise2D(P / 7900.0 + FVector2D(38.1, Seed % 327)) > 0.06;
    }

    UMaterialInterface* LoadReferenceSoil()
    {
        UMaterialInterface* Candidate = LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Game/Ravenwood/ReferenceArt/Ground/M_Raven_WetForestSoil.M_Raven_WetForestSoil"));
#if WITH_EDITOR
        if (Candidate && !Candidate->IsComplete()) { Candidate->EnsureIsComplete(); }
#endif
        return Candidate && Candidate->IsComplete() ? Candidate : nullptr;
    }
    bool UseReferenceBaseline()
    {
        static const bool bBaseline = FParse::Param(FCommandLine::Get(), TEXT("RavenBaseline"));
        return bBaseline;
    }

    // DA cosmetic juvenile spruce pilot. Independent visual choice; no layout RNG draws.
    bool RavenDAEnabled()
    {
        return !UseReferenceBaseline() && !FParse::Param(FCommandLine::Get(),TEXT("RavenNoDAJuvenileSpruce"));
    }
    bool RavenDACheck()
    {
#if !UE_BUILD_SHIPPING
        return FParse::Param(FCommandLine::Get(),TEXT("RavenDAJuvenileSpruceCheck"));
#else
        return false;
#endif
    }
    UStaticMesh* LoadRavenDAJuvenile()
    {
        if(!RavenDAEnabled()){return nullptr;}
        const FString Package=TEXT("/Game/Ravenwood/ReferenceArt/JuvenileSpruce_DA/SM_Raven_JuvenileSpruce_DA");
        if(!FPackageName::DoesPackageExist(Package)){return nullptr;}
        return LoadObject<UStaticMesh>(nullptr,*(Package+TEXT(".SM_Raven_JuvenileSpruce_DA")));
    }
    bool RavenDASelect(const FVector2D& P,int32 Seed,ERavenwoodHabitat Habitat,float Height,bool bBank)
    {
        if(bBank||Height<145.f||(Habitat!=ERavenwoodHabitat::SpruceThicket&&Habitat!=ERavenwoodHabitat::PineRidge)){return false;}
        const FIntPoint Cell(FMath::FloorToInt(P.X/50.0),FMath::FloorToInt(P.Y/50.0));
        return HashCombineFast(static_cast<uint32>(Seed)^0xb7e14329u,GetTypeHash(Cell))%100u<37u;
    }
    struct FRavenDARecord
    {
        FVector2D Center;
        FTransform Original;
        FTransform Rendered;
        TWeakObjectPtr<UInstancedStaticMeshComponent> Component;
        int32 Index=INDEX_NONE;
        float Height=0.f;
    };
    TArray<FRavenDARecord>& RavenDARecords(const AForestGenerator* Owner)
    {
        static TMap<const AForestGenerator*,TArray<FRavenDARecord>> Rows;
        return Rows.FindOrAdd(Owner);
    }

    // Shared wind for all live foliage, including newly streamed mesh components.
    // Keep this weather stream separate from layout/placement RNG. GPU phase is
    // continuous material Time/world position; CPU changes only the slow envelope.
    struct FRavenWindSample
    {
        float Strength = 0.06f;
        const TCHAR* Phase = TEXT("calm");
    };

    FRavenWindSample SampleRavenWind(int32 MapSeed, double Elapsed, bool bCheck)
    {
        // QA exposes an entire deterministic calm/rise/peak/release/calm cycle
        // in 36 seconds. Normal play uses different gust intervals each cycle.
        const double Period = bCheck ? 36.0 : 30.0;
        const int64 Cycle = FMath::FloorToInt64(Elapsed / Period);
        const double Local = Elapsed - static_cast<double>(Cycle) * Period;
        FRandomStream Weather(static_cast<int32>(HashCombineFast(
            static_cast<uint32>(MapSeed) ^ 0x9ea19739u, static_cast<uint32>(Cycle))));
        const double Start = bCheck ? 7.0 : Weather.FRandRange(8.0f, 14.0f);
        const double Rise = bCheck ? 4.0 : Weather.FRandRange(2.0f, 3.0f);
        const double Hold = bCheck ? 8.0 : Weather.FRandRange(4.0f, 7.0f);
        const double Fade = bCheck ? 5.0 : Weather.FRandRange(2.0f, 4.0f);
        const float Peak = bCheck ? 1.0f : Weather.FRandRange(0.72f, 1.0f);
        const double SinceStart = Local - Start;
        const double End = Rise + Hold + Fade;

        FRavenWindSample Sample;
        if (SinceStart <= 0.0 || SinceStart >= End) { return Sample; }
        double Envelope = 1.0;
        if (SinceStart < Rise)
        {
            Sample.Phase = TEXT("rise");
            Envelope = FMath::SmoothStep(0.0, Rise, SinceStart);
        }
        else if (SinceStart < Rise + Hold)
        {
            Sample.Phase = TEXT("peak");
        }
        else
        {
            Sample.Phase = TEXT("release");
            Envelope = 1.0 - FMath::SmoothStep(Rise + Hold, End, SinceStart);
        }
        Sample.Strength = FMath::Lerp(0.06f, Peak, static_cast<float>(Envelope));
        return Sample;
    }

    void StartRavenWeatherWind(AForestGenerator* Forest, int32 MapSeed)
    {
        UWorld* World = Forest ? Forest->GetWorld() : nullptr;
        if (!World) { return; }
        UMaterialParameterCollection* Collection = LoadObject<UMaterialParameterCollection>(nullptr,
            TEXT("/Game/Ravenwood/Materials/MPC_RavenWind.MPC_RavenWind"));
        UMaterialParameterCollectionInstance* Instance = Collection
            ? World->GetParameterCollectionInstance(Collection) : nullptr;
        if (!Instance)
        {
            UE_LOG(LogTemp, Warning, TEXT("RAVENWOOD_WIND missing MPC_RavenWind; leaving material defaults"));
            return;
        }

        static const FName Param(TEXT("RavenWind"));
        const bool bLegacy = UseReferenceBaseline() ||
            FParse::Param(FCommandLine::Get(), TEXT("RavenLegacyWeatherWind"));
        bool bCheck = false;
        bool bForced = false;
        float ForcedStrength = 0.06f;
#if !UE_BUILD_SHIPPING
        bCheck = FParse::Param(FCommandLine::Get(), TEXT("RavenWindCheck"));
        if (FParse::Value(FCommandLine::Get(), TEXT("RavenWindForce="), ForcedStrength))
        {
            bForced = FMath::IsFinite(ForcedStrength);
            ForcedStrength = bForced ? FMath::Clamp(ForcedStrength, 0.0f, 1.0f) : 0.06f;
        }
#endif
        FRandomStream DirectionRandom(static_cast<int32>(
            static_cast<uint32>(MapSeed) ^ 0x32728ae1u));
        const double Heading = static_cast<double>(DirectionRandom.FRand()) * 2.0 * PI;
        const FLinearColor Initial(static_cast<float>(FMath::Cos(Heading)),
            static_cast<float>(FMath::Sin(Heading)), bForced ? ForcedStrength : 0.06f, bLegacy ? 0.0f : 1.0f);
        if (!Instance->SetVectorParameterValue(Param, Initial))
        {
            UE_LOG(LogTemp, Warning, TEXT("RAVENWOOD_WIND MPC_RavenWind missing RavenWind vector"));
            return;
        }
        UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_WIND ready seed=%d enabled=%d forced=%d strength=%.3f check=%d"),
            MapSeed, !bLegacy, bForced, Initial.B, bCheck);
        if (bLegacy) { return; }

        const TWeakObjectPtr<UMaterialParameterCollectionInstance> WeakInstance(Instance);
        const TWeakObjectPtr<AForestGenerator> WeakForest(Forest);
        const double WindStart = World->GetTimeSeconds();
        auto Update = [WeakInstance, WeakForest, MapSeed, WindStart, Heading, bCheck, bForced, ForcedStrength,
            LastLoggedSecond = -1, LastLoggedPhase = FString()]() mutable
        {
            UMaterialParameterCollectionInstance* Wind = WeakInstance.Get();
            AForestGenerator* Owner = WeakForest.Get();
            UWorld* WindWorld = Owner ? Owner->GetWorld() : nullptr;
            if (!Wind || !WindWorld) { return; }
            const double Elapsed = FMath::Max(0.0, WindWorld->GetTimeSeconds() - WindStart);
            const FRavenWindSample Sample = bForced
                ? FRavenWindSample{ForcedStrength, TEXT("forced")} : SampleRavenWind(MapSeed, Elapsed, bCheck);
            // Slow drift only; QA/forced comparisons keep direction fixed.
            const double Angle = Heading + ((bCheck || bForced) ? 0.0 :
                0.18 * FMath::Sin(Elapsed / 18.0) + 0.08 * FMath::Sin(Elapsed / 39.0));
            const FLinearColor Value(static_cast<float>(FMath::Cos(Angle)),
                static_cast<float>(FMath::Sin(Angle)), Sample.Strength, 1.0f);
            Wind->SetVectorParameterValue(Param, Value);
#if !UE_BUILD_SHIPPING
            if (bCheck && Elapsed < 36.1)
            {
                const int32 Second = FMath::FloorToInt(Elapsed);
                if (Second != LastLoggedSecond || LastLoggedPhase != Sample.Phase)
                {
                    LastLoggedSecond = Second;
                    LastLoggedPhase = Sample.Phase;
                    FLinearColor Readback = FLinearColor::Transparent;
                    const bool bRead = Wind->GetVectorParameterValue(Param, Readback);
                    UE_LOG(LogTemp, Display,
                        TEXT("RAVENWOOD_WIND_QA t=%.2f phase=%s strength=%.4f dir=(%.4f,%.4f) enabled=%.0f read=%d error=%.6f"),
                        Elapsed, Sample.Phase, Readback.B, Readback.R, Readback.G, Readback.A, bRead,
                        FMath::Max(FMath::Abs(Readback.B - Value.B), FMath::Max(
                            FMath::Abs(Readback.R - Value.R), FMath::Abs(Readback.G - Value.G))));
                }
            }
#endif
        };
        Update();
        // One uniform update, never one update per tile/plant. No timer catch-up
        // burst after long frames; elapsed world time keeps the weather continuous.
        FTimerHandle WindTimer;
        FTimerManagerTimerParameters Parameters;
        Parameters.bLoop = true;
        Parameters.bMaxOncePerFrame = true;
        World->GetTimerManager().SetTimer(WindTimer,
            FTimerDelegate::CreateWeakLambda(Forest, MoveTemp(Update)), 0.1f, Parameters);
    }

    FVector2D HabitatCenter(int32 Kind, int32 UsedSeed)
    {
        static constexpr double Distances[] = {3050.0, 3400.0, 3950.0, 3900.0};
        struct FHabitatCache { bool bReady = false; int32 Seed = 0; FVector2D Centers[HabitatCount]; };
        static thread_local FHabitatCache Cache;
        if (!Cache.bReady || Cache.Seed != UsedSeed)
        {
            const double Phase = (UsedSeed % 1021) * (2.0 * PI / 1021.0);
            for (int32 I = 0; I < HabitatCount; ++I)
            {
                const double Angle = Phase + I * (PI * 0.5) + 0.19 * FMath::Sin(static_cast<double>(UsedSeed % 238 + I));
                Cache.Centers[I] = FVector2D(FMath::Cos(Angle), FMath::Sin(Angle)) * Distances[I];
            }
            Cache.Seed = UsedSeed;
            Cache.bReady = true;
        }
        return Cache.Centers[Kind];
    }
    ERavenwoodHabitat HabitatAt(const FVector2D& P, int32 UsedSeed)
    {
        const FVector2D Offset(UsedSeed % 1731, (UsedSeed / 79) % 2219);
        const FVector2D W = P + 650.0 * FVector2D(
            FMath::PerlinNoise2D((P + Offset) / 1990.0),
            FMath::PerlinNoise2D((P - Offset) / 2040.0 + FVector2D(38.1, 17.7)));
        double Distance = TNumericLimits<double>::Max();
        int32 Best = 0;
        for (int32 Index = 0; Index < HabitatCount; ++Index)
        {
            const double D = FVector2D::DistSquared(HabitatCenter(Index, UsedSeed), W);
            if (D < Distance)
            {
                Distance = D;
                Best = Index;
            }
        }
        return static_cast<ERavenwoodHabitat>(Best);
    }
    // A small bounded, deterministic search around each existing wet-habitat pocket.
    // Ground-relative mist is visual only, does not consume any layout RNG draws.
    FVector2D RavenLowMistSite(int32 J, int32 Seed, TFunctionRef<float(const FVector2D&)> Height)
    {
        const FVector2D Hollow = HabitatCenter(3, Seed);
        const double Phase = J * 2.0 * PI / 3.0;
        const FVector2D Anchor = Hollow + FVector2D(FMath::Cos(Phase), FMath::Sin(Phase)) * 840.0;
        FVector2D Best = Anchor;
        double BestScore = -1.e20;
        for (int32 X=-2; X<=2; ++X)
        for (int32 Y=-2; Y<=2; ++Y)
        {
            const FVector2D P = Anchor + FVector2D(X*130.0,Y*130.0);
            if (HabitatAt(P,Seed) != ERavenwoodHabitat::WetHollow) { continue; }
            const double Z = Height(P);
            double Rim=0.0, High=-1.e20, Low=1.e20;
            for (int32 I=0; I<8; ++I)
            {
                const double A=I*PI/4.0;
                const double H=Height(P+FVector2D(FMath::Cos(A),FMath::Sin(A))*310.0);
                Rim+=H; High=FMath::Max(High,H); Low=FMath::Min(Low,H);
            }
            // Prefer a broad low pocket, not a sharp bank or one-cell deep pit.
            const double Score=FMath::Clamp(Rim/8.0-Z,-150.0,150.0)
                -0.18*(High-Low)-0.055*FVector2D::Distance(P,Anchor);
            if (Score>BestScore) { BestScore=Score; Best=P; }
        }
        return Best;
    }

    // Visual only: rare naturally senescent fern patches, no layout RNG draws.
    bool RavenSenescentFernNear(const FVector2D& P,int32 Seed)
    {
        if (HabitatAt(P,Seed)==ERavenwoodHabitat::WetHollow) { return false; }
        const FIntPoint Cell(FMath::FloorToInt(P.X/400.0),FMath::FloorToInt(P.Y/400.0));
        const uint32 H=HashCombineFast(static_cast<uint32>(Seed)^0x318dcb91u,GetTypeHash(Cell));
        return H%100u<37u;
    }

#if !UE_BUILD_SHIPPING
    // Capture-only ledger of placements that actually enter AddFern's dry
    // decision. The later low-understory fallback also uses FernBatch[1] but
    // intentionally never changes mesh; a position hash cannot identify it.
    int32 RavenSenescentCaptureEnemyCount(UWorld* World)
    {
        int32 Count=0;
        for (TActorIterator<AEnemyCharacter> It(World);It;++It) { if(IsValid(*It)) { ++Count; } }
        return Count;
    }

    struct FRavenLimbRecord
    {
        FVector2D Start,End,Center;
        int32 First=0,Count=0,FirstIndex=0,IndexCount=0;
        uint32 GeometryCRC=0;
    };
    struct FRavenLimbCapture
    {
        TWeakObjectPtr<AForestGenerator> Owner;
        TWeakObjectPtr<UProceduralMeshComponent> Mesh;
        TArray<FRavenLimbRecord> Records;
    };
    FRavenLimbCapture& RavenLimbCapture(AForestGenerator* Owner)
    {
        static FRavenLimbCapture Capture;
        if (Capture.Owner.Get()!=Owner) { Capture=FRavenLimbCapture(); Capture.Owner=Owner; }
        return Capture;
    }
    uint32 RavenLimbPointCRC(const FVector& V,uint32 CRC)
    {
        const double Data[]={V.X,V.Y,V.Z};
        return FCrc::MemCrc32(Data,sizeof(Data),CRC);
    }
    TArray<FTransform>& RavenSenescentCaptureRecords(AForestGenerator* Owner)
    {
        static TWeakObjectPtr<AForestGenerator> PreviousOwner;
        static TArray<FTransform> Records;
        if (PreviousOwner.Get()!=Owner) { Records.Reset();PreviousOwner=Owner; }
        return Records;
    }
#endif

    UStaticMesh* LoadSenescentFern()
    {
        if (FParse::Param(FCommandLine::Get(),TEXT("RavenNoSenescentFern"))||FParse::Param(FCommandLine::Get(),TEXT("RavenBaseline"))) { return nullptr; }
        const FString Package=TEXT("/Game/Ravenwood/ReferenceArt/SenescentFern/SM_Raven_SenescentFern_01");
        if (!FPackageName::DoesPackageExist(Package)) { return nullptr; }
        return LoadObject<UStaticMesh>(nullptr,*(Package+TEXT(".SM_Raven_SenescentFern_01")));
    }

    // Four renewable patches instead of the starting map's four radial wedges.
    ERavenwoodHabitat DistantHabitatAt(const FVector2D& P, int32 UsedSeed)
    {
        const FVector2D SeedPosition(UsedSeed % 997, (UsedSeed / 83) % 823);
        const float Wetness = FMath::PerlinNoise2D(P / 3450.0 + SeedPosition)
            + 0.26f * FMath::PerlinNoise2D(P / 1370.0 - SeedPosition);
        const float Shelter = FMath::PerlinNoise2D(P / 5120.0 - SeedPosition + FVector2D(29.3, -64.7))
            + 0.24f * FMath::PerlinNoise2D(P / 1650.0 + FVector2D(-20.0, 62.0));
        if (Wetness > 0.19f) { return ERavenwoodHabitat::WetHollow; }
        if (Wetness < -0.24f) { return ERavenwoodHabitat::RockyBank; }
        return Shelter > 0.01f ? ERavenwoodHabitat::SpruceThicket : ERavenwoodHabitat::PineRidge;
    }



    // Renewable, rare shallow wet swales in the streamed wet-hollow biome. Each
    // basin fits inside a tile with a wide margin, so neighbouring terrain and
    // the original 120 m border stay continuous. Cache only deterministic data.
    struct FStreamWetPocket
    {
        bool bReady = false, bPresent = false;
        int32 Seed = 0;
        FIntPoint Tile = FIntPoint::ZeroValue;
        float BaseZ = 0.0f, WaterZ = 0.0f, Depth = 0.0f, Phase = 0.0f;
        FVector2D Center = FVector2D::ZeroVector, Axis = FVector2D::ZeroVector;
        double RadiusU = 1.0, RadiusV = 1.0;
    };

    const FStreamWetPocket& StreamWetPocket(int32 Seed, FIntPoint Key, float GroundZ,
        TFunctionRef<float(const FVector2D&)> RawHeight)
    {
        static thread_local FStreamWetPocket Cache[64];
        const uint32 Hash = HashCombineFast(static_cast<uint32>(Seed) ^ 0x7f6c034du, GetTypeHash(Key));
        FStreamWetPocket& Entry = Cache[Hash & 63u];
        if (Entry.bReady && Entry.Seed == Seed && Entry.Tile == Key && Entry.BaseZ == GroundZ) { return Entry; }
        Entry = FStreamWetPocket{};
        Entry.bReady = true; Entry.Seed = Seed; Entry.Tile = Key; Entry.BaseZ = GroundZ;
        const FVector2D Center((Key.X + 0.5) * StreamTileSize, (Key.Y + 0.5) * StreamTileSize);
        // Never alter the original terrain or introductory landmark seats.
        if (FMath::Max(FMath::Abs(Center.X), FMath::Abs(Center.Y)) < 15600.0) { return Entry; }
        FRandomStream Random(static_cast<int32>(Hash));
        if (Random.FRand() >= 0.24f || DistantHabitatAt(Center, Seed) != ERavenwoodHabitat::WetHollow ||
            MeadowOpenness(Center, Seed) > 0.35f) { return Entry; }
        FRandomStream SiteRandom; FIntPoint SiteTile;
        if (LandmarkTileForCell(LandmarkCellForTile(Key), Seed, SiteRandom, SiteTile) && SiteTile == Key) { return Entry; }
        Entry.Center = Center + FVector2D(Random.FRandRange(-260.0f, 260.0f), Random.FRandRange(-260.0f, 260.0f));
        const double Angle = Random.FRandRange(0.0f, 2.0f * PI);
        Entry.Axis = FVector2D(FMath::Cos(Angle), FMath::Sin(Angle));
        const FVector2D Cross(-Entry.Axis.Y, Entry.Axis.X);
        Entry.RadiusU = Random.FRandRange(420.0f, 650.0f);
        Entry.RadiusV = Random.FRandRange(190.0f, 310.0f);
        Entry.Phase = Random.FRandRange(0.0f, 2.0f * PI);
        Entry.Depth = Random.FRandRange(32.0f, 58.0f);
        const float Height = RawHeight(Entry.Center);
        float Min = Height, Max = Height;
        for (const FVector2D& Offset : {Entry.Axis * Entry.RadiusU, -Entry.Axis * Entry.RadiusU,
            Cross * Entry.RadiusV, -Cross * Entry.RadiusV})
        {
            const float Z = RawHeight(Entry.Center + Offset);
            Min = FMath::Min(Min, Z); Max = FMath::Max(Max, Z);
        }
        // Skip steep slopes and avoid creating artificial embankments there.
        if (Max - Min > 115.0f) { return Entry; }
        Entry.WaterZ = FMath::Min(Height - 9.0f, Min + 20.0f);
        Entry.bPresent = true;
        return Entry;
    }

    float WetPocketRadius(const FStreamWetPocket& Pocket, const FVector2D& P)
    {
        if (!Pocket.bPresent) { return 2.0f; }
        const FVector2D D = P - Pocket.Center;
        if (D.SizeSquared() > FMath::Square(Pocket.RadiusU * 1.35)) { return 2.0f; }
        const FVector2D Cross(-Pocket.Axis.Y, Pocket.Axis.X);
        const double Along = FVector2D::DotProduct(D, Pocket.Axis);
        const double Across = FVector2D::DotProduct(D, Cross) - 46.0 * FMath::Sin(Along / 190.0 + Pocket.Phase);
        return static_cast<float>(FMath::Sqrt(FMath::Square(Along / Pocket.RadiusU) +
            FMath::Square(Across / Pocket.RadiusV)) + 0.10 * FMath::PerlinNoise2D(D / 105.0 + FVector2D(Pocket.Phase, 19.2)));
    }

    // Cheap, dense forest-floor cover: one triangle per blade, independent seeded layout.
    // Existing detailed tall grass remains intact. No per-blade actor, collision or shadow.
    template <typename AcceptFn, typename HeightFn>
    UProceduralMeshComponent* BuildGroundCover(AActor* Owner, UMaterialInterface* Material,
        const FVector2D& Low, double Size, int32 Seed, ERavenwoodHabitat Zone,
        AcceptFn&& Accept, HeightFn&& SampleHeight,
        double* DataMs = nullptr, double* UploadMs = nullptr, bool bFastCoverQuery = false)
    {
        if (!Material) { return nullptr; }
        const double DataStart = DataMs ? FPlatformTime::Seconds() : 0.0;
        constexpr double Spacing = 43.0;
        // A/B switch for the additional low, curved woodland sedges.
        static const bool bLayeredUnderstory = !FParse::Param(FCommandLine::Get(), TEXT("RavenLegacyGroundCover"));
        const int32 Grid = FMath::CeilToInt(Size / Spacing);
        const double Cell = Size / Grid;
        const FIntPoint Key(FMath::FloorToInt(Low.X / Size), FMath::FloorToInt(Low.Y / Size));
        FRandomStream Grass(static_cast<int32>(HashCombineFast(static_cast<uint32>(Seed) ^ 0x7d27a4c9u, GetTypeHash(Key))));
        const bool bWet = Zone == ERavenwoodHabitat::WetHollow;
        const bool bRocky = Zone == ERavenwoodHabitat::RockyBank;
        const bool bSpruce = Zone == ERavenwoodHabitat::SpruceThicket;
        TArray<FVector> V, N;
        TArray<FVector2D> UV;
        TArray<FLinearColor> C;
        TArray<FProcMeshTangent> T;
        TArray<int32> I;
        const int32 Estimate = Grid * Grid * (bLayeredUnderstory && !bRocky ? 21 : 12);
        V.Reserve(Estimate); N.Reserve(Estimate); UV.Reserve(Estimate);
        C.Reserve(Estimate); T.Reserve(Estimate); I.Reserve(Estimate);
        for (int32 Y = 0; Y < Grid; ++Y) for (int32 X = 0; X < Grid; ++X)
        {
            const FVector2D P = Low + FVector2D((X + Grass.FRandRange(0.13f, 0.87f)) * Cell,
                (Y + Grass.FRandRange(0.13f, 0.87f)) * Cell);
            if (!Accept(P)) { continue; }
            const float Patch = FMath::PerlinNoise2D(P / 245.0 + FVector2D(19.2, Seed % 327));
            const float Open = MeadowOpenness(P, Seed);
            const bool bTallField = Open > 0.47f && IsHighField(P, Seed);
            const float Coverage = FMath::Clamp((bWet ? 0.94f : bRocky ? 0.43f : bSpruce ? 0.84f : 0.75f) + 0.28f * Patch, 0.25f, 0.99f);
            if (Grass.FRand() > Coverage) { continue; }
            // Tall field blades already form a continuous canopy; fill lower gaps without doubling it.
            if (bTallField && Grass.FRand() < 0.52f) { continue; }
            const FVector Origin(P.X - Low.X, P.Y - Low.Y, SampleHeight(P) - 2.5f);
            const float Height = FMath::Clamp((bWet ? 58.0f : bRocky ? 23.0f : bSpruce ? 44.0f : 38.0f) + 33.0f * Patch, 10.0f, 78.0f);
            const int32 Count = Grass.RandRange(3, 5);
            for (int32 Blade = 0; Blade < Count; ++Blade)
            {
                const double Angle = Grass.FRandRange(0.0f, 2.0f * PI);
                const FVector Direction(FMath::Cos(Angle), FMath::Sin(Angle), 0);
                const FVector Side(-Direction.Y, Direction.X, 0);
                const FVector Root = Origin + Direction * Grass.FRandRange(2.0f, 16.0f);
                const float H = Height * Grass.FRandRange(0.54f, 1.24f);
                const float W = Grass.FRandRange(1.05f, 2.45f);
                const FVector Normal = (FVector::UpVector * 0.82 + Direction * 0.57).GetSafeNormal();
                const float Tone = Grass.FRandRange(0.68f, 0.96f);
                const FLinearColor Hue = FMath::Lerp(FLinearColor(0.79f, 0.94f, 0.70f), FLinearColor(0.99f, 0.72f, 0.49f), bRocky ? 0.52f : 0.12f);
                const int32 Base = V.Num();
                V.Append({Root + Side * W, Root - Side * W,
                    Root + FVector::UpVector * H + Direction * (H * Grass.FRandRange(0.22f, 0.58f))});
                N.Append({Normal, Normal, Normal});
                UV.Append({FVector2D(0,0), FVector2D(1,0), FVector2D(0.5,1)});
                C.Append({FLinearColor(Hue.R * Tone * 0.62f, Hue.G * Tone * 0.62f, Hue.B * Tone * 0.62f, 1.0f),
                    FLinearColor(Hue.R * Tone * 0.67f, Hue.G * Tone * 0.67f, Hue.B * Tone * 0.67f, 1.0f),
                    FLinearColor(Hue.R * Tone * 0.92f, Hue.G * Tone * 0.92f, Hue.B * Tone * 0.92f, 1.0f)});
                T.Append({FProcMeshTangent(Side, false), FProcMeshTangent(Side, false), FProcMeshTangent(Side, false)});
                I.Append({Base, Base+2, Base+1});
            }
            // Existing straight blades preserve their placement. A distinct random
            // stream adds low arching leaves in moist, non-rocky woodland only.
            // These bridge tufts near the ground while tall meadows remain untouched.
            if (bLayeredUnderstory && Open < 0.38f && !bRocky &&
                Patch > (bWet || bSpruce ? -0.16f : 0.12f))
            {
                const uint32 LeafHash = HashCombineFast(HashCombineFast(static_cast<uint32>(Seed) ^ 0x4ab3d527u,
                    GetTypeHash(Key)), GetTypeHash(FIntPoint(X, Y)));
                FRandomStream Sedge(static_cast<int32>(LeafHash));
                const double FanAngle = Sedge.FRandRange(0.0f, 2.0f * PI);
                const FVector Fan(FMath::Cos(FanAngle), FMath::Sin(FanAngle), 0);
                const FVector Cluster = Origin + Fan * Sedge.FRandRange(10.0f, 17.0f);
                const float Moist = bWet ? 1.0f : bSpruce ? 0.78f : 0.40f;
                const int32 LeafCount = Moist > 0.70f ? 2 : 1;
                for (int32 Leaf = 0; Leaf < LeafCount; ++Leaf)
                {
                    const double A = FanAngle + (Leaf - (LeafCount - 1) * 0.5) * 1.28 +
                        Sedge.FRandRange(-0.26f, 0.26f);
                    const FVector Dir(FMath::Cos(A), FMath::Sin(A), 0);
                    const FVector Root = Cluster + Dir * Sedge.FRandRange(1.0f, 5.0f);
                    const float H = Sedge.FRandRange(17.0f, 34.0f) * (0.82f + 0.29f * Moist);
                    const float W = Sedge.FRandRange(0.95f, 1.65f);
                    AppendGrassBlade(V, N, UV, C, T, I, Root, Dir, H, W,
                        Sedge.FRandRange(0.72f, 1.10f), Sedge.FRandRange(-0.42f, 0.42f),
                        Sedge.FRandRange(0.65f, 0.89f), Sedge.FRandRange(0.08f, 0.43f), false);
                }
            }
        }
        if (DataMs) { *DataMs = (FPlatformTime::Seconds()-DataStart)*1000.0; }
        if (V.IsEmpty()) { return nullptr; }
        const double UploadStart = UploadMs ? FPlatformTime::Seconds() : 0.0;
        UProceduralMeshComponent* Cover = NewObject<UProceduralMeshComponent>(Owner);
        Cover->SetupAttachment(Owner->GetRootComponent());
        Cover->SetRelativeLocation(FVector(Low.X, Low.Y, 0));
        Cover->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Cover->SetCanEverAffectNavigation(false);
        Cover->SetCastShadow(false);
        Cover->SetCullDistance(3600.0f);
        Cover->SetMaterial(0, Material);
        Cover->RegisterComponent();
        Cover->CreateMeshSection_LinearColor(0, V, I, N, UV, C, T, false);
        if (UploadMs) { *UploadMs = (FPlatformTime::Seconds()-UploadStart)*1000.0; }
#if !UE_BUILD_SHIPPING
        static const bool bCoverCRC=FParse::Param(FCommandLine::Get(),TEXT("RavenCoverCRC"));
        if (bCoverCRC)
        {
            if (const FProcMeshSection* S=Cover->GetProcMeshSection(0))
            {
                uint32 CRC=FCrc::MemCrc32(S->ProcIndexBuffer.GetData(),S->ProcIndexBuffer.Num()*sizeof(uint32));
                const auto AddCRC=[&](const void* P,int32 N){CRC=FCrc::MemCrc32(P,N,CRC);};
                for (const FProcMeshVertex& P : S->ProcVertexBuffer)
                {
                    const double Values[]={P.Position.X,P.Position.Y,P.Position.Z,P.Normal.X,P.Normal.Y,P.Normal.Z,
                        P.Tangent.TangentX.X,P.Tangent.TangentX.Y,P.Tangent.TangentX.Z,
                        P.UV0.X,P.UV0.Y,P.UV1.X,P.UV1.Y,P.UV2.X,P.UV2.Y,P.UV3.X,P.UV3.Y};
                    AddCRC(Values,sizeof(Values));
                    AddCRC(&P.Color,sizeof(FColor));
                    const uint8 Flip=P.Tangent.bFlipTangentY?1:0; AddCRC(&Flip,sizeof(Flip));
                }
                const FBox& B=S->SectionLocalBox;
                const double Box[]={B.Min.X,B.Min.Y,B.Min.Z,B.Max.X,B.Max.Y,B.Max.Z};
                AddCRC(Box,sizeof(Box));
                const uint8 Flags=(S->bEnableCollision?1:0)|(S->bSectionVisible?2:0)|(B.IsValid?4:0);
                AddCRC(&Flags,sizeof(Flags));
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_COVER_CRC low=%.0f,%.0f size=%.0f fast=%d vertices=%d triangles=%d crc=%08x registered=%d collision=%d"),
                    Low.X,Low.Y,Size,bFastCoverQuery?1:0,S->ProcVertexBuffer.Num(),S->ProcIndexBuffer.Num()/3,CRC,
                    Cover->IsRegistered(),static_cast<int32>(Cover->GetCollisionEnabled()));
            }
        }
#endif
        return Cover;
    }

    float HabitatHeight(const FVector2D& P, int32 UsedSeed)
    {
        const double D = FVector2D::DistSquared(HabitatCenter(3, UsedSeed), P);
        const double H = FVector2D::DistSquared(HabitatCenter(2, UsedSeed), P);
        return static_cast<float>(140.0 * FMath::Exp(-H / 4900000.0) - 165.0 * FMath::Exp(-D / 5200000.0));
    }
}

AForestGenerator::AForestGenerator()
{
	PrimaryActorTick.bCanEverTick = false;

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	ForestRadius = 7500.0f;
	ClearingRadius = 235.0f;
	SparseOuterRadius = 3200.0f;
	Seed = 0;
	GroundZ = 2.0f;

	// Хоррор-ночь: тусклая луна и лёгкий туман, основной свет даёт фонарик
	MoonLightIntensity = 0.145f;
	NightFogDensity = 0.077f;

	GroundBatch = nullptr;
	TrunkBatch = nullptr;
	FirBatchA = nullptr;
	FirBatchB = nullptr;
	LeafBatchA = nullptr;
	LeafBatchB = nullptr;
	BushBatch = nullptr;
	RockBatch = nullptr;
	LogBatch = nullptr;
}

AForestGenerator* AForestGenerator::Get(const UObject* WorldContext)
{
	if (!WorldContext || !GEngine)
	{
		return nullptr;
	}

	UWorld* World = GEngine->GetWorldFromContextObject(WorldContext, EGetWorldErrorMode::ReturnNull);
	if (!World)
	{
		return nullptr;
	}

	for (TActorIterator<AForestGenerator> It(World); It; ++It)
	{
		return *It;
	}

	return nullptr;
}

AForestGenerator* AForestGenerator::SpawnIfNeeded(UWorld* World, const FVector& InCenter)
{
	if (!World)
	{
		return nullptr;
	}

	if (AForestGenerator* Existing = Get(World))
	{
		return Existing;
	}

	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	SpawnParams.ObjectFlags |= RF_Transient;

	const FVector Origin(InCenter.X, InCenter.Y, 0.0f);
	AForestGenerator* Forest = World->SpawnActor<AForestGenerator>(
		AForestGenerator::StaticClass(), Origin, FRotator::ZeroRotator, SpawnParams);

	if (Forest)
	{
		Forest->Generate(Origin);
	}

	return Forest;
}

void AForestGenerator::Generate(const FVector& InCenter)
{
	Center = InCenter;
	GroundZ = 2.0f;

    int32 OverrideSeed = 0;
    FParse::Value(FCommandLine::Get(), TEXT("RavenSeed="), OverrideSeed);
    const int32 UsedSeed = OverrideSeed > 0 ? OverrideSeed :
        ((Seed != 0) ? Seed : FMath::RandRange(1, MAX_int32));
    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_LAYOUT seed=%d explicit=%d"), UsedSeed, OverrideSeed > 0);
	Rng.Initialize(UsedSeed);
#if !UE_BUILD_SHIPPING
    if (FParse::Param(FCommandLine::Get(),TEXT("RavenMeadowQueryCheck"))) { RunMeadowQueryCheck(UsedSeed); }
#endif

	UE_LOG(LogTemp, Log, TEXT("Forest: генерация, сид %d, радиус %.0f см"), UsedSeed, ForestRadius);

    const double StartTime = FPlatformTime::Seconds();
	AudioNearWaterMeshes.Reset();
    BuildGround();
    const double GroundEnd = FPlatformTime::Seconds();
	BuildForest();
    const double ForestEnd = FPlatformTime::Seconds();
	BuildDetails();
    BuildMushroomDetails();
    const double DetailsEnd = FPlatformTime::Seconds();
	ApplyNightAtmosphere();
    StartRavenWeatherWind(this, UsedSeed);
    if (!UseReferenceBaseline()) { StartForestStreaming(); }
    const double EndTime = FPlatformTime::Seconds();
    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_PERF initialMs=%.1f groundMs=%.1f treesMs=%.1f detailsMs=%.1f atmosphereMs=%.1f"),
        (EndTime-StartTime)*1000.0, (GroundEnd-StartTime)*1000.0, (ForestEnd-GroundEnd)*1000.0,
        (DetailsEnd-ForestEnd)*1000.0, (EndTime-DetailsEnd)*1000.0);
    // Opt-in pure frame-time capture: same seed/resolution/route across builds.
    // Avoid profiling overhead during normal play, and release samples after one run.
#if !UE_BUILD_SHIPPING
    if (FParse::Param(FCommandLine::Get(), TEXT("RavenPerfCapture")))
    {
        const TWeakObjectPtr<AForestGenerator> Weak(this);
        const bool bRoute = FParse::Param(FCommandLine::Get(), TEXT("RavenPerfRoute"));
        const bool bAutoQuit = FParse::Param(FCommandLine::Get(), TEXT("RavenPerfAutoQuit"));
        const bool bTorch = FParse::Param(FCommandLine::Get(), TEXT("RavenPerfTorch"));
        const FVector2D TowardMeadow = NearMeadowCenter(Rng.GetInitialSeed(), 0).GetSafeNormal();
        const FVector Course(TowardMeadow.X, TowardMeadow.Y, 0.0);
        FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda(
            [Weak, bRoute, bAutoQuit, bTorch, Course, Start = 0.0, Last = 0.0, Samples = TArray<double>(),
             PreviousPawn = TWeakObjectPtr<APawn>(), LastPosition = FVector::ZeroVector,
             Direction = FVector::ZeroVector, NextSteer = 0.0, TravelCm = 0.0, Resets = 0,
             Visited = TSet<FIntPoint>(), TorchPawn = TWeakObjectPtr<APawn>(),
             Torch = TWeakObjectPtr<AFlashlight>(), NextTorchAttempt = 0.0,
             TorchActivations = 0, TorchUnlitSamples = 0](float) mutable -> bool
            {
                if (!Weak.IsValid()) { return false; }
                const double Now = FPlatformTime::Seconds();
                if (Start == 0.0) { Start = Now; }
                const double Elapsed = Now - Start;
                // QA-only: use the same held flashlight as normal play; no new light.
                bool bTorchLit = false;
                if (bTorch)
                {
                    APlayerController* PC = Weak->GetWorld()->GetFirstPlayerController();
                    APawn* Pawn = PC ? PC->GetPawn() : nullptr;
                    if (TorchPawn.Get() != Pawn)
                    {
                        TorchPawn = Pawn;
                        Torch.Reset();
                        NextTorchAttempt = 0.0;
                    }
                    if (Pawn && (!Torch.IsValid() || !Torch->IsOn()) && Now >= NextTorchAttempt)
                    {
                        NextTorchAttempt = Now + 0.5;
                        if (UInventoryComponent* Inv = Pawn->FindComponentByClass<UInventoryComponent>())
                        {
                            for (int32 I = 0; I < Inv->GetSlots().Num(); ++I)
                            {
                                if (AFlashlight* Item = Cast<AFlashlight>(Inv->GetSlots()[I].Item))
                                {
                                    if (Inv->GetCurrentItem() == Item || Inv->SelectSlot(I))
                                    {
                                        Item->SetOn(true);
                                        Torch = Item;
                                        ++TorchActivations;
                                        UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_PERF_TORCH armed elapsed=%.3f pawn=%s"), Elapsed, *Pawn->GetName());
                                        break;
                                    }
                                }
                            }
                        }
                    }
                    bTorchLit = Pawn && Torch.IsValid() && Torch->IsOn();
                }
                if (Elapsed < 12.0) { Last = 0.0; return true; }
                if (bRoute)
                {
                    APlayerController* PC = Weak->GetWorld()->GetFirstPlayerController();
                    APawn* Pawn = PC ? PC->GetPawn() : nullptr;
                    if (Pawn)
                    {
                        const FVector Pos = Pawn->GetActorLocation();
                        const FVector Local = Pos - Weak->GetActorLocation();
                        Visited.Add(ForestTile(FVector2D(Local.X, Local.Y)));
                        if (PreviousPawn.Get() == Pawn)
                        {
                            const double Step = FVector::Dist2D(Pos, LastPosition);
                            if (Step < 200.0) { TravelCm += Step; }
                            else { ++Resets; } // don't count a respawn/teleport as walking
                        }
                        else if (Last != 0.0) { ++Resets; }
                        PreviousPawn = Pawn;
                        LastPosition = Pos;
                        // Drive ordinary capsule movement, not teleportation; a cheap
                        // obstacle probe every 0.6 s avoids testing one stationary tree.
                        if (Now >= NextSteer)
                        {
                            NextSteer = Now + 0.6;
                            Direction = Course;
                            FCollisionQueryParams Query;
                            Query.AddIgnoredActor(Pawn);
                            FHitResult Hit;
                            for (const float Yaw : {0.0f, 35.0f, -35.0f, 70.0f, -70.0f})
                            {
                                const FVector Try = Course.RotateAngleAxis(Yaw, FVector::UpVector);
                                if (!Weak->GetWorld()->LineTraceSingleByChannel(Hit, Pos, Pos + Try * 180.0f, ECC_Pawn, Query))
                                { Direction = Try; break; }
                            }
                            PC->SetControlRotation(Direction.Rotation());
                        }
                        Pawn->AddMovementInput(Direction, 1.0f, true);
                    }
                }
                if (Last == 0.0) { Samples.Reserve(6000); Last = Now; return true; }
                Samples.Add((Now - Last) * 1000.0);
                if (bTorch && !bTorchLit) { ++TorchUnlitSamples; }
                Last = Now;
                if (Elapsed < 42.0) { return true; }
                Samples.Sort();
                const int32 Count = Samples.Num();
                if (Count > 0)
                {
                    const auto Percentile = [&](double P) { return Samples[FMath::Clamp(FMath::CeilToInt(P * Count) - 1, 0, Count - 1)]; };
                    int32 Slow33 = 0, Slow50 = 0;
                    double Total = 0.0;
                    for (double Ms : Samples) { Total += Ms; Slow33 += Ms > 33.333; Slow50 += Ms > 50.0; }
                    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_FRAME_CAPTURE n=%d avgFPS=%.2f p50ms=%.3f p95ms=%.3f p99ms=%.3f over33=%d over50=%d"),
                        Count, 1000.0 * Count / Total, Percentile(0.50), Percentile(0.95), Percentile(0.99), Slow33, Slow50);
                }
                if (bRoute)
                {
                    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_ROUTE_CAPTURE travelM=%.2f tiles=%d resets=%d"),
                        TravelCm / 100.0, Visited.Num(), Resets);
                }
                if (bTorch)
                {
                    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_PERF_TORCH samples=%d unlit=%d activations=%d"),
                        Count, TorchUnlitSamples, TorchActivations);
                }
                if (bAutoQuit)
                {
                    if (APlayerController* PC = Weak->GetWorld()->GetFirstPlayerController())
                    { PC->ConsoleCommand(TEXT("quit")); }
                }
                return false;
            }), 0.0f);
    }
#endif


#if !UE_BUILD_SHIPPING
    if (FParse::Param(FCommandLine::Get(), TEXT("RavenLandmarkCheck"))) { PrintLandmarkCheck(); }
    if (FParse::Param(FCommandLine::Get(), TEXT("RavenLandmarkRender")))
    {
        struct FRenderLandmarkFixture
        {
            FIntPoint Key = FIntPoint::ZeroValue;
            FTransform WorldRelative = FTransform::Identity;
            double DistanceSquared = TNumericLimits<double>::Max();
            bool bFound = false;
        };
        FRenderLandmarkFixture Fixtures[2];
        for (int32 Type = 0; Type < 2; ++Type)
        {
            const FNearLandmark& Site = NearLandmarks[Type];
            if (Site.bFound) { Fixtures[Type] = {Site.Tile, Site.Placement, Site.Placement.GetLocation().SizeSquared2D(), true}; }
        }
        constexpr int32 Radius = 4;
        for (int32 Y = -Radius; Y <= Radius; ++Y)
        {
            for (int32 X = -Radius; X <= Radius; ++X)
            {
                FRandomStream Random;
                FIntPoint Key(0, 0);
                if (!LandmarkTileForCell(FIntPoint(X, Y), UsedSeed, Random, Key)) { continue; }
                FTransform At;
                FVector2D Footprint;
                bool bLookout = false;
                if (!FindLandmark(Key, At, Footprint, bLookout)) { continue; }
                FRenderLandmarkFixture& Result = Fixtures[bLookout ? 1 : 0];
                const FVector L = At.GetLocation();
                const double DistanceSquared = L.SizeSquared2D();
                if (DistanceSquared >= Result.DistanceSquared) { continue; }
                Result = {Key, At, DistanceSquared, true};
            }
        }
        const FString Suffix = FString::Printf(TEXT("_%d_%s"), UsedSeed, *FDateTime::UtcNow().ToString(TEXT("%Y%m%d_%H%M%S")));
        for (int32 Type = 0; Type < 2; ++Type)
        {
            const FRenderLandmarkFixture Fixture = Fixtures[Type];
            const bool bLookout = Type == 1;
            FTimerHandle SetupLandmark;
            GetWorld()->GetTimerManager().SetTimer(SetupLandmark, FTimerDelegate::CreateWeakLambda(this, [this, bLookout, Fixture, Suffix]()
            {
                const TCHAR* Label = bLookout ? TEXT("Lookout") : TEXT("Cabin");
                APlayerController* PC = GetWorld()->GetFirstPlayerController();
                APawn* Pawn = PC ? PC->GetPawn() : nullptr;
                UStaticMesh* Expected = bLookout ? LoadForestLandmark(true) :
                    ResolveCabinMesh(Fixture.WorldRelative,[this](const FVector2D& XY){return GroundHeightAt(XY);});
                if (!Pawn || !Expected || !Fixture.bFound)
                {
                    UE_LOG(LogTemp, Error, TEXT("RAVENWOOD_LANDMARK_RENDER type=%s pawn=%d asset=%d fixture=%d"), Label, Pawn != nullptr, Expected != nullptr, Fixture.bFound);
                    return;
                }
                BuildStreamTile(Fixture.Key);
                const auto Inspect = [&]()
                {
                    FIntVector Result(0, 0, 0);
                    if (const FStreamTile* T = StreamTiles.Find(Fixture.Key))
                    {
                        for (const TWeakObjectPtr<UActorComponent>& Part : T->Parts)
                        {
                            if (UBoxComponent* Box = Cast<UBoxComponent>(Part.Get()))
                            {
                                ++Result.Y;
                                const FVector A = Box->GetComponentLocation() + Box->GetForwardVector() * (Box->GetScaledBoxExtent().X + 40);
                                const FVector B = Box->GetComponentLocation() - Box->GetForwardVector() * (Box->GetScaledBoxExtent().X + 40);
                                FHitResult Hit;
                                if (Box->GetCollisionResponseToChannel(ECC_Pawn) == ECR_Block &&
                                    Box->LineTraceComponent(Hit, A, B, FCollisionQueryParams(SCENE_QUERY_STAT(RavenLandmarkFixture), false))) { ++Result.Z; }
                            }
                            else if (const UStaticMeshComponent* Model = Cast<UStaticMeshComponent>(Part.Get()))
                            {
                                if (Model->GetStaticMesh() == Expected) { ++Result.X; }
                            }
                        }
                    }
                    return Result;
                };
                const FIntVector Before = Inspect();
                RemoveStreamTile(Fixture.Key);
                const bool bRemoved = !StreamTiles.Contains(Fixture.Key);
                BuildStreamTile(Fixture.Key);
                const FIntVector After = Inspect();
                const int32 Count = bLookout ? 4 : (IsOpenCabinMesh(Expected)?10:1);
                const bool bPass = bRemoved && Before == After && After == FIntVector(1, Count, Count);
                if (bPass)
                {
                    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_LANDMARK_RENDER type=%s mesh=%d boxes=%d rayHits=%d reloadStable=1"), Label, After.X, After.Y, After.Z);
                }
                else
                {
                    UE_LOG(LogTemp, Error, TEXT("RAVENWOOD_LANDMARK_RENDER type=%s mesh=%d boxes=%d rayHits=%d reloadStable=%d"), Label, After.X, After.Y, After.Z, bRemoved && Before == After);
                    return;
                }

                const FVector L = Fixture.WorldRelative.GetLocation();
                const FVector RelativeView = Fixture.WorldRelative.TransformPositionNoScale(
                    bLookout ? FVector(410, -680, 0) : (IsOpenCabinMesh(Expected)?RavenCabinToMesh(FVector(335,-610,0)):FVector(335,-610,0)));
                BuildStreamTile(ForestTile(FVector2D(RelativeView.X, RelativeView.Y)));
                const FVector View(GetActorLocation().X + RelativeView.X, GetActorLocation().Y + RelativeView.Y,
                    GetActorLocation().Z + GroundHeightAt(FVector2D(RelativeView.X, RelativeView.Y)));
                FCollisionQueryParams Params(SCENE_QUERY_STAT(RavenLandmarkView), false);
                Params.AddIgnoredActor(Pawn);
                FHitResult Floor;
                if (!GetWorld()->LineTraceSingleByChannel(Floor, View + FVector(0, 0, 700), View - FVector(0, 0, 700), ECC_Pawn, Params))
                {
                    UE_LOG(LogTemp, Error, TEXT("RAVENWOOD_LANDMARK_RENDER type=%s no eye ground"), Label);
                    return;
                }
                const FVector Eye = Floor.ImpactPoint + FVector(0, 0, Pawn->GetSimpleCollisionHalfHeight() + 6);
                Pawn->SetActorLocation(Eye, false, nullptr, ETeleportType::TeleportPhysics);
                const FVector Aim = GetActorLocation() + L + FVector(0, 0, bLookout ? 405 : 170);
                PC->SetControlRotation((Aim - Eye - FVector(0, 0, 65)).Rotation());
                PC->SetIgnoreMoveInput(true);
                PC->SetIgnoreLookInput(true);
                if (AHUD* HUD = PC->GetHUD()) { HUD->bShowHUD = false; }
                bool bFlash = false;
                if (UInventoryComponent* Inv = Pawn->FindComponentByClass<UInventoryComponent>())
                {
                    for (int32 I = 0; I < Inv->GetSlots().Num(); ++I)
                    {
                        if (AFlashlight* Flashlight = Cast<AFlashlight>(Inv->GetSlots()[I].Item))
                        {
                            if (Inv->SelectSlot(I)) { Flashlight->SetOn(true); bFlash = true; break; }
                        }
                    }
                }
                if (!bFlash) { UE_LOG(LogTemp, Warning, TEXT("RAVENWOOD_LANDMARK_RENDER type=%s no flashlight"), Label); }
                const FString Filename = FString::Printf(TEXT("Ravenwood_Landmark_%s%s.png"), Label, *Suffix);
                FTimerHandle SnapLandmark;
                GetWorld()->GetTimerManager().SetTimer(SnapLandmark, FTimerDelegate::CreateWeakLambda(this, [Filename]()
                {
                    FScreenshotRequest::RequestScreenshot(Filename, false, false);
                    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_LANDMARK_SCREENSHOT_REQUEST %s"), *Filename);
                }), 3.0f, false);
            }), bLookout ? 11.0f : 3.0f, false);
        }
        FTimerHandle QuitLandmark;
        GetWorld()->GetTimerManager().SetTimer(QuitLandmark, FTimerDelegate::CreateWeakLambda(this, [this]()
        {
            if (APlayerController* PC = GetWorld()->GetFirstPlayerController()) { PC->ConsoleCommand(TEXT("quit")); }
        }), 18.0f, false);
    }
    if (FParse::Param(FCommandLine::Get(),TEXT("RavenCabinWalkCheck")))
    {
        FTimerHandle SetupCabin;
        GetWorld()->GetTimerManager().SetTimer(SetupCabin,FTimerDelegate::CreateWeakLambda(this,[this]()
        {
            APlayerController* PC=GetWorld()->GetFirstPlayerController();
            ACharacter* Player=PC?Cast<ACharacter>(PC->GetPawn()):nullptr;
            const FNearLandmark Fixture=NearLandmarks[0];
            if (!Player || !Fixture.bFound)
            {
                UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_CABIN_WALK missing player or landmark"));
                if (PC) { PC->ConsoleCommand(TEXT("quit")); } return;
            }
            BuildStreamTile(Fixture.Tile);
            UStaticMesh* Expected=ResolveCabinMesh(Fixture.Placement,[this](const FVector2D& XY){return GroundHeightAt(XY);});
            if (!IsOpenCabinMesh(Expected))
            {
                UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_CABIN_WALK selected closed fallback"));
                PC->ConsoleCommand(TEXT("quit")); return;
            }
            FTransform Frame=Fixture.Placement;
            Frame.AddToTranslation(GetActorLocation());
            const FVector Entry=Frame.TransformPositionNoScale(RavenCabinToMesh(FVector(-75,-370,0)));
            const FVector Relative=Entry-GetActorLocation();
            BuildStreamTile(ForestTile(FVector2D(Relative.X,Relative.Y)));
            FCollisionQueryParams Params(SCENE_QUERY_STAT(RavenCabinWalk),false);
            Params.AddIgnoredActor(Player);
            FHitResult Ground;
            if (!GetWorld()->LineTraceSingleByChannel(Ground,Entry+FVector(0,0,300),Entry-FVector(0,0,300),ECC_Pawn,Params))
            {
                UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_CABIN_WALK no approach ground"));
                PC->ConsoleCommand(TEXT("quit")); return;
            }
            FVector Start=Ground.ImpactPoint+FVector(0,0,Player->GetSimpleCollisionHalfHeight()+2);
            Player->SetActorLocation(Start,false,nullptr,ETeleportType::TeleportPhysics);
            Player->GetCharacterMovement()->StopMovementImmediately();
            Player->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
            const FVector Along=Frame.TransformVectorNoScale(RavenCabinToMesh(FVector(0,1,0)));
            PC->SetControlRotation(Along.Rotation());
            if (AHUD* HUD=PC->GetHUD()) { HUD->bShowHUD=false; }
            if (UInventoryComponent* Inv=Player->FindComponentByClass<UInventoryComponent>())
            {
                for (int32 I=0;I<Inv->GetSlots().Num();++I)
                {
                    if (AFlashlight* Flashlight=Cast<AFlashlight>(Inv->GetSlots()[I].Item))
                    {
                        if (Inv->SelectSlot(I)) { Flashlight->SetOn(true); break; }
                    }
                }
            }
            struct FCabinWalkState
            {
                int32 Phase=0,Ticks=0,LongLegs=0;
                double StartTime=0.0,NextDiag=0.0,SettleUntil=0.0;
                bool bBenchAim=false,bBenchCaptured=false;
                bool bWall=false,bFloor=false,bInterior=false;
                double MinY=100000,MaxY=-100000;
            };
            TSharedRef<FCabinWalkState> State=MakeShared<FCabinWalkState>();
            State->StartTime=GetWorld()->GetTimeSeconds();
            const TWeakObjectPtr<AForestGenerator> WeakForest(this);
            const TWeakObjectPtr<ACharacter> WeakWalker(Player);
            const TWeakObjectPtr<APlayerController> WeakPC(PC);
            // Drive the same real movement input every frame as the existing route/wet walk.
            // Timer impulses were not sustained player input (zero velocity between callbacks).
            FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([WeakForest,WeakWalker,WeakPC,Frame,Along,State](float)
            {
                AForestGenerator* Forest=WeakForest.Get();
                ACharacter* Player=WeakWalker.Get();
                APlayerController* PC=WeakPC.Get();
                if(!Forest || !PC || !Forest->GetWorld()) { return false; }
                if(!Player || PC->GetPawn()!=Player)
                { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_CABIN_WALK pawn_changed")); PC->ConsoleCommand(TEXT("quit")); return false; }
                const double Now=Forest->GetWorld()->GetTimeSeconds();
                const bool bLong=FParse::Param(FCommandLine::Get(),TEXT("RavenCabinAudioLongCheck"));
                ++State->Ticks;
                const FVector Local=RavenCabinToCanonical(Frame.InverseTransformPositionNoScale(Player->GetActorLocation()));
                State->MinY=FMath::Min(State->MinY,Local.Y); State->MaxY=FMath::Max(State->MaxY,Local.Y);
                auto Finish=[&](bool bPass)
                {
                    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_CABIN_WALK pass=%d interior=%d floor=%d wall=%d minY=%.1f maxY=%.1f final=%s ticks=%d"),
                        bPass,State->bInterior,State->bFloor,State->bWall,State->MinY,State->MaxY,*Local.ToString(),State->Ticks);
                    PC->ConsoleCommand(TEXT("quit"));
                    return false;
                };
                if(Now>=State->NextDiag || Now-State->StartTime>(bLong?35.0:25.0))
                {
                    State->NextDiag=Now+2.0;
                    const UCharacterMovementComponent* Move=Player->GetCharacterMovement();
                    const FHitResult& Floor=Move->CurrentFloor.HitResult;
                    const UPrimitiveComponent* FloorComp=Floor.GetComponent();
                    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_CABIN_WALK_DIAG ticks=%d phase=%d local=%s speed=%.1f grounded=%d floor=%s floorDistance=%.2f floorImpact=%s"),
                        State->Ticks,State->Phase,*Local.ToString(),Player->GetVelocity().Size2D(),Move->IsMovingOnGround(),
                        *GetNameSafe(FloorComp),Move->CurrentFloor.FloorDist,*RavenCabinToCanonical(Frame.InverseTransformPositionNoScale(Floor.ImpactPoint)).ToString());
                    FCollisionQueryParams Probe(SCENE_QUERY_STAT(RavenCabinWalkBlock),false); Probe.AddIgnoredActor(Player);
                    FHitResult Block;
                    const FVector Test=Player->GetActorLocation()+((State->Phase==2||State->Phase==3)?-Along:Along)*150.0;
                    const FCollisionShape FullCapsule=FCollisionShape::MakeCapsule(Player->GetSimpleCollisionRadius(),Player->GetSimpleCollisionHalfHeight());
                    if(Forest->GetWorld()->SweepSingleByChannel(Block,Player->GetActorLocation(),Test,FQuat::Identity,ECC_Pawn,FullCapsule,Probe))
                    {
                        const UPrimitiveComponent* Blocking=Block.GetComponent();
                        const UBoxComponent* BB=Cast<UBoxComponent>(Blocking);
                        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_CABIN_WALK_BLOCK component=%s actor=%s parent=%s center=%s extent=%s hitLocal=%s normal=%s startPen=%d time=%.4f"),
                            *GetNameSafe(Blocking),*GetNameSafe(Block.GetActor()),*GetNameSafe(Blocking?Blocking->GetAttachParent():nullptr),
                            BB?*BB->GetRelativeLocation().ToString():TEXT("none"),BB?*BB->GetUnscaledBoxExtent().ToString():TEXT("none"),
                            *RavenCabinToCanonical(Frame.InverseTransformPositionNoScale(Block.ImpactPoint)).ToString(),*Block.ImpactNormal.ToString(),Block.bStartPenetrating,Block.Time);
                    }
                }
                if (Now-State->StartTime>(bLong?35.0:25.0)) { return Finish(false); }
                if (State->Phase==0)
                {
                    if (Local.Y < 65.0) { Player->AddMovementInput(Along,0.65f,true); return true; }
                    Player->GetCharacterMovement()->StopMovementImmediately();
                    State->Phase=1; State->SettleUntil=Now+1.4;
                    State->bInterior=FMath::Abs(Local.X+75.0)<35 && Local.Y>60 && Local.Y<180;
                    const UBoxComponent* BaseBox=Cast<UBoxComponent>(Player->GetCharacterMovement()->CurrentFloor.HitResult.GetComponent());
                    const UStaticMeshComponent* BaseModel=BaseBox?Cast<UStaticMeshComponent>(BaseBox->GetAttachParent()):nullptr;
                    State->bFloor=FMath::Abs(Local.Z-Player->GetSimpleCollisionHalfHeight()-45.0)<6 && Player->GetCharacterMovement()->IsMovingOnGround() && BaseModel && IsOpenCabinMesh(BaseModel->GetStaticMesh()) && BaseBox->GetRelativeLocation().Equals(FVector(0,0,39),0.1);
                    FCollisionQueryParams Q(SCENE_QUERY_STAT(RavenCabinWall),false); Q.AddIgnoredActor(Player);
                    FHitResult Wall;
                    const FCollisionShape Capsule=FCollisionShape::MakeCapsule(Player->GetSimpleCollisionRadius(),Player->GetSimpleCollisionHalfHeight()-2.0f);
                    State->bWall=Forest->GetWorld()->SweepSingleByChannel(Wall,Player->GetActorLocation(),Frame.TransformPositionNoScale(RavenCabinToMesh(FVector(340,Local.Y,Local.Z))),
                        FQuat::Identity,ECC_Pawn,Capsule,Q);
                    const UBoxComponent* WallBox=Cast<UBoxComponent>(Wall.GetComponent());
                    State->bWall=State->bWall && WallBox && BaseModel && WallBox->GetAttachParent()==BaseModel && FMath::Abs(RavenCabinToCanonical(Frame.InverseTransformPositionNoScale(Wall.ImpactPoint)).X-268.0)<8.0;
                    FScreenshotRequest::RequestScreenshot(TEXT("Raven_OpenCabin_Interior.png"),false,false);
                    return true;
                }
                if (State->Phase==1)
                {
                    if (Now<State->SettleUntil || FScreenshotRequest::IsScreenshotRequested()) { return true; }
                    if (!State->bBenchAim)
                    {
                        const FVector Aim=Frame.TransformPositionNoScale(RavenCabinToMesh(FVector(175,166,100)));
                        FVector Eye; FRotator CurrentRotation;
                        PC->GetPlayerViewPoint(Eye,CurrentRotation);
                        PC->SetControlRotation((Aim-Eye).Rotation());
                        State->bBenchAim=true; State->SettleUntil=Now+0.65; return true;
                    }
                    if (!State->bBenchCaptured)
                    {
                        FScreenshotRequest::RequestScreenshot(TEXT("Raven_OpenCabin_Bench.png"),false,false);
                        State->bBenchCaptured=true; State->SettleUntil=Now+0.7; return true;
                    }
                    State->Phase=bLong?3:2;
                    PC->SetControlRotation((-Along).Rotation());
                }
                if (State->Phase==3 || State->Phase==4)
                {
                    // Optional only: enough actual steps on the floor to exercise a naturally due
                    // creak, not forced audio. Both directions remain in the authored open room.
                    const bool bBack=State->Phase==3;
                    const bool bReached=bBack?Local.Y<=-140.0:Local.Y>=125.0;
                    if (!bReached) { Player->AddMovementInput(bBack?-Along:Along,0.65f,true); return true; }
                    ++State->LongLegs;
                    Player->GetCharacterMovement()->StopMovementImmediately();
                    if (State->LongLegs>=6)
                    {
                        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_CABIN_WALK_LONG legs=%d"),State->LongLegs);
                        State->Phase=2; PC->SetControlRotation((-Along).Rotation());
                    }
                    else
                    {
                        State->Phase=bBack?4:3;
                        PC->SetControlRotation((bBack?Along:-Along).Rotation()); return true;
                    }
                }
                if (Local.Y>-350.0) { Player->AddMovementInput(-Along,0.60f,true); return true; }
                return Finish(State->bInterior&&State->bFloor&&State->bWall&&FMath::Abs(Local.X+75.0)<45.0);
            }));
        }),4.0f,false);
    }
    int32 CaptureKind = INDEX_NONE;
    if (FParse::Value(FCommandLine::Get(), TEXT("RavenCapture="), CaptureKind) && CaptureKind >= 0 && CaptureKind < 14)
    {
        FTimerHandle Setup;
        GetWorld()->GetTimerManager().SetTimer(Setup, FTimerDelegate::CreateWeakLambda(this, [this, UsedSeed, CaptureKind]()
        {
            APlayerController* PC = GetWorld()->GetFirstPlayerController();
            APawn* Player = PC ? PC->GetPawn() : nullptr;
            if (!Player) { if(CaptureKind==11){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE missing pawn"));if(PC){PC->ConsoleCommand(TEXT("quit"));}} return; }
            UInventoryComponent* Inventory = Player->FindComponentByClass<UInventoryComponent>();
            if (!Inventory) { if(CaptureKind==11){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE missing inventory"));PC->ConsoleCommand(TEXT("quit"));} return; }
            AFlashlight* Flashlight = nullptr;
            for (int32 I = 0; I < Inventory->GetSlots().Num(); ++I)
            {
                if (AFlashlight* Item = Cast<AFlashlight>(Inventory->GetSlots()[I].Item))
                {
                    if (Inventory->SelectSlot(I)) { Flashlight = Item; break; }
                }
            }
            if (!Flashlight) { if(CaptureKind==11){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE missing flashlight"));PC->ConsoleCommand(TEXT("quit"));} return; }
            FVector2D Goal;
            FVector2D Best;
            double CrownAimLocalZ = 0.0;
            double MushroomAimLocalZ = 0.0;
            double MushroomFloorWorldZ = 0.0;
            double MushroomEyeOffset = 64.0;
            double WindthrowTargetZ=0.0, WindthrowGroundZ=0.0, WindthrowEyeOffset=64.0;
            double ColdCampFloorZ=0.0,ColdCampAimZ=0.0;
            double LimbFloorZ=0.0,LimbAimZ=0.0;
            if(CaptureKind==4&&RavenDACheck())
            {
                // Match the exact same planned dry tall-brush site regardless of which visual is used.
                const auto& Rows=RavenDARecords(this);double BestScore=-1.e20;int32 Pick=INDEX_NONE;
                for(int32 J=0;J<Rows.Num();++J)
                {
                    const auto& R=Rows[J];const FVector2D Center=R.Center;
                    if(Center.SizeSquared()>FMath::Square(4400.0)||!R.Component.IsValid()){continue;}
                    FTransform Actual;
                    if(!R.Component->GetInstanceTransform(R.Index,Actual,false)||!Actual.Equals(R.Rendered,0.01)||R.Component->GetCollisionEnabled()!=ECollisionEnabled::NoCollision){continue;}
                    const bool Variant=R.Component->GetStaticMesh()&&R.Component->GetStaticMesh()->GetName()==TEXT("SM_Raven_JuvenileSpruce_DA");
                    if(Variant!=RavenDAEnabled()){continue;}
                    for(int32 K=0;K<24;++K)
                    {
                        const double A=K*2.0*PI/24.0;const FVector2D Dir(FMath::Cos(A),FMath::Sin(A));
                        const FVector2D Eye=Center+Dir*420.0;
                        if(IsReliefTile(Eye)||TreeSpots.ContainsByPredicate([&](const FVector2D& T){return (T-Eye).SizeSquared()<FMath::Square(125.0);})){continue;}
                        if(FMath::Abs(GroundHeightAt(Eye)-GroundHeightAt(Center))>75.0){continue;}
                        double Clear=220.0;for(const auto& P:TreeSpots){const FVector2D D=P-Eye;const double Along=FMath::Clamp(FVector2D::DotProduct(D,-Dir),0.0,420.0);if(D.SizeSquared()<FMath::Square(650.0)){Clear=FMath::Min(Clear,(D+Dir*Along).Size());}}
                        if(Clear<90.0){continue;}
                        FCollisionQueryParams Sight;Sight.AddIgnoredActor(Player);FHitResult Obstacle;
                        const FVector From=GetActorLocation()+FVector(Eye.X,Eye.Y,GroundHeightAt(Eye)+155.0);
                        const FVector To=GetActorLocation()+FVector(Center.X,Center.Y,GroundHeightAt(Center)+R.Height*.50);
                        if(GetWorld()->LineTraceSingleByChannel(Obstacle,From,To,ECC_Pawn,Sight)){continue;}
                        const double Score=Clear-0.045*Center.Size()-0.35*FMath::Abs(GroundHeightAt(Eye)-GroundHeightAt(Center));
                        if(Score>BestScore){BestScore=Score;Pick=J;Goal=Center;Best=Eye;}
                    }
                }
                if(Pick==INDEX_NONE){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_DA_CAPTURE no generated site rows=%d"),Rows.Num());PC->ConsoleCommand(TEXT("quit"));return;}
                const auto& R=Rows[Pick];
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_DA_CAPTURE rows=%d target=%s eye=%s height=%.3f original=%s rendered=%s asset=%s noCollision=1"),Rows.Num(),*Goal.ToString(),*Best.ToString(),R.Height,*R.Original.ToString(),*R.Rendered.ToString(),*GetNameSafe(R.Component->GetStaticMesh()));
            }
            else if (CaptureKind == 4)
            {
                // Capture an actually generated hazel, not a separately staged asset.
                // Choose a clear, repeatable close view based only on instance transforms,
                // terrain and tree positions (independent of the shrub mesh geometry).
                TInlineComponentArray<UInstancedStaticMeshComponent*> Batches(this);
                // DH: opt-in camera target only; ordinary Hazel and world generation stay unchanged.
                const bool bBrambleCapture = FParse::Param(FCommandLine::Get(), TEXT("RavenBrambleCapture"));
                const TCHAR* ShrubTargetName = bBrambleCapture ? TEXT("SM_Understory_Bramble") : TEXT("SM_Understory_Hazel");
                TArray<FTransform> Hazels;
                TArray<FVector2D> OtherShrubs;
                for (UInstancedStaticMeshComponent* Batch : Batches)
                {
                    if (!Batch || !Batch->GetStaticMesh()) { continue; }
                    const FString Name = Batch->GetStaticMesh()->GetName();
                    if (!Name.StartsWith(TEXT("SM_Understory_"))) { continue; }
                    for (int32 I=0; I<Batch->GetInstanceCount(); ++I)
                    {
                        FTransform T;
                        if (!Batch->GetInstanceTransform(I,T,false)) { continue; }
                        const FVector P = T.GetLocation();
                        if (Name == ShrubTargetName) { Hazels.Add(T); }
                        OtherShrubs.Add(FVector2D(P.X,P.Y));
                    }
                }
                double ScoreBest = -1.e20;
                for (const FTransform& T : Hazels)
                {
                    const FVector P = T.GetLocation();
                    const FVector2D Center(P.X,P.Y);
                    if (Center.SizeSquared() < FMath::Square(400.0) ||
                        Center.SizeSquared() > FMath::Square(2400.0)) { continue; }
                    for (int32 I=0; I<24; ++I)
                    {
                        const double Angle = I*2.0*PI/24.0;
                        const FVector2D Dir(FMath::Cos(Angle),FMath::Sin(Angle));
                        const FVector2D Eye = Center + Dir * 230.0;
                        if (IsReliefTile(Eye)) { continue; }
                        double Clearance = 280.0;
                        for (const FVector2D& Tree : TreeSpots)
                        {
                            const FVector2D D = Tree-Eye;
                            const double Along = FMath::Clamp(FVector2D::DotProduct(D,-Dir),0.0,230.0);
                            if (D.SizeSquared()<FMath::Square(520.0))
                            { Clearance=FMath::Min(Clearance,(D+Dir*Along).Size()); }
                        }
                        double ShrubClear = 170.0;
                        for (const FVector2D& Shrub : OtherShrubs)
                        {
                            if ((Shrub-Center).SizeSquared()<FMath::Square(25.0)) { continue; }
                            const FVector2D D=Shrub-Eye;
                            const double Along=FMath::Clamp(FVector2D::DotProduct(D,-Dir),0.0,200.0);
                            if (D.SizeSquared()<FMath::Square(450.0))
                            { ShrubClear=FMath::Min(ShrubClear,(D+Dir*Along).Size()); }
                        }
                        FCollisionQueryParams Sight; Sight.AddIgnoredActor(Player);
                        FHitResult Obstacle;
                        const FVector From=GetActorLocation()+FVector(Eye.X,Eye.Y,GroundHeightAt(Eye)+155.0);
                        const FVector To=GetActorLocation()+FVector(Center.X,Center.Y,P.Z+65.0*T.GetScale3D().Z);
                        if (GetWorld()->LineTraceSingleByChannel(Obstacle,From,To,ECC_Pawn,Sight)) { continue; }
                        const double Score=Clearance+1.6*ShrubClear+50.0*T.GetScale3D().Z
                            -0.07*Center.Size()-0.20*FMath::Abs(GroundHeightAt(Eye)-GroundHeightAt(Center));
                        if (Score>ScoreBest) { ScoreBest=Score; Goal=Center; Best=Eye; }
                    }
                }
                if (ScoreBest <= -1.e19)
                {
                    UE_LOG(LogTemp,Warning,TEXT("RAVENWOOD_HAZEL_CAPTURE no suitable instance candidates=%d"),Hazels.Num());
                    PC->ConsoleCommand(TEXT("quit")); return;
                }
                if (bBrambleCapture) { UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_DH_BRAMBLE_CAPTURE candidates=%d target=%s eye=%s score=%.2f asset=%s"),Hazels.Num(),*Goal.ToString(),*Best.ToString(),ScoreBest,ShrubTargetName); }
                else { UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_HAZEL_CAPTURE candidates=%d target=%s eye=%s score=%.2f"),Hazels.Num(),*Goal.ToString(),*Best.ToString(),ScoreBest); }
            }
            else if (CaptureKind == 7)
            {
                // Capture an actually generated ground cluster, not a shelf on wood.
                TInlineComponentArray<UInstancedStaticMeshComponent*> Parts(this);
                if (const UCameraComponent* Camera = Player->FindComponentByClass<UCameraComponent>())
                {
                    MushroomEyeOffset = Camera->GetComponentLocation().Z - Player->GetActorLocation().Z;
                }
                const FCollisionObjectQueryParams GroundObjects(ECC_WorldStatic);
                FCollisionQueryParams Q;
                Q.AddIgnoredActor(Player);
                double BestScore=-1.e20;
                FString BestAsset;
                int32 BestInstance=INDEX_NONE;
                for(UInstancedStaticMeshComponent* Part:Parts)
                {
                    if(!Part||!Part->GetStaticMesh()){continue;}
                    const FString Asset=Part->GetStaticMesh()->GetName();
                    if(!Asset.StartsWith(TEXT("SM_Mushroom_"))||Asset==TEXT("SM_Mushroom_BracketShelf")){continue;}
                    const FVector MeshCenter=Part->GetStaticMesh()->GetBounds().Origin;
                    for(int32 I=0;I<Part->GetInstanceCount();++I)
                    {
                        FTransform T;if(!Part->GetInstanceTransform(I,T,true)){continue;}
                        const FVector L=T.TransformPosition(MeshCenter)-GetActorLocation();
                        const FVector2D Target(L.X,L.Y);
                        if(Target.SizeSquared()>FMath::Square(3300.0)){continue;}
                        const FVector To=GetActorLocation()+L;
                        for(int32 K=0;K<12;++K)
                        {
                            const double A=K*2.0*PI/12.0;
                            const FVector2D Dir(FMath::Cos(A),FMath::Sin(A));
                            const FVector2D Eye=Target+Dir*125.0;
                            if(IsReliefTile(Eye)||TreeSpots.ContainsByPredicate([&](const FVector2D& P){return (P-Eye).SizeSquared()<FMath::Square(90.0);})){continue;}
                            const float Z=GroundHeightAt(Eye);
                            const FVector Ground=GetActorLocation()+FVector(Eye.X,Eye.Y,Z);
                            FHitResult Floor;
                            if(!GetWorld()->LineTraceSingleByObjectType(Floor,Ground+FVector(0,0,45),Ground-FVector(0,0,35),GroundObjects,Q)||
                                FMath::Abs(Floor.ImpactPoint.Z-Ground.Z)>4.0||Floor.ImpactNormal.Z<.87){continue;}
                            const FVector From=FVector(Ground.X,Ground.Y,Floor.ImpactPoint.Z+
                                Player->GetSimpleCollisionHalfHeight()+3.0+MushroomEyeOffset);
                            FHitResult Block;
                            if(GetWorld()->LineTraceSingleByObjectType(Block,From,To,GroundObjects,Q)){continue;}
                            const double Score=-.025*Target.Size()-2.0*FMath::Abs(Floor.ImpactPoint.Z-To.Z)-70.0*FMath::PerlinNoise2D(Target/230.0+FVector2D(32.7,18.3));
                            if(Score>BestScore)
                            {
                                BestScore=Score;Goal=Target;Best=Eye;
                                MushroomAimLocalZ=L.Z;
                                MushroomFloorWorldZ=Floor.ImpactPoint.Z;
                                BestAsset=Asset; BestInstance=I;
                            }
                        }
                    }
                }
                if(BestScore<-1.e19){UE_LOG(LogTemp,Warning,TEXT("RAVENWOOD_MUSHROOM_CAPTURE missing visible generated ground cluster"));PC->ConsoleCommand(TEXT("quit"));return;}
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_MUSHROOM_CAPTURE asset=%s instance=%d target=%s targetZ=%.2f eye=%s floorZ=%.2f cameraOffsetZ=%.2f"),
                    *BestAsset,BestInstance,*Goal.ToString(),MushroomAimLocalZ,*Best.ToString(),MushroomFloorWorldZ,MushroomEyeOffset);
            }
            else if (CaptureKind == 6)
            {
                // Pick an exposed, generated root (not a staged mesh) independently of
                // the profile: the legacy toggle and default use identical poses.
                double ScoreBest = -1.e20;
                for (const FVector4& Candidate : RootCaptureTargets)
                {
                    const FVector2D Center(Candidate.X,Candidate.Y);
                    const FVector2D Trunk(Candidate.Z,Candidate.W);
                    const FVector2D Radial=(Center-Trunk).GetSafeNormal();
                    if (Center.SizeSquared()<FMath::Square(700.0) ||
                        Center.SizeSquared()>FMath::Square(4800.0)) { continue; }
                    for (int32 I=0; I<24; ++I)
                    {
                        const double Angle=I*2.0*PI/24.0;
                        const FVector2D Dir(FMath::Cos(Angle),FMath::Sin(Angle));
                        const double Outward=FVector2D::DotProduct(Radial,Dir);
                        if (Outward<0.20) { continue; }
                        const FVector2D Eye=Center+Dir*255.0;
                        if (IsReliefTile(Eye)) { continue; }
                        const float EyeGround=GroundHeightAt(Eye);
                        const float RootGround=GroundHeightAt(Center);
                        if (FMath::Abs(EyeGround-RootGround)>100.0f) { continue; }
                        FCollisionQueryParams Sight; Sight.AddIgnoredActor(Player);
                        FHitResult Obstacle;
                        const FVector From=GetActorLocation()+FVector(Eye.X,Eye.Y,EyeGround+155.0);
                        const FVector To=GetActorLocation()+FVector(Center.X,Center.Y,RootGround+20.0);
                        if (GetWorld()->LineTraceSingleByChannel(Obstacle,From,To,ECC_Pawn,Sight)) { continue; }
                        double Clearance=300.0;
                        for (const FVector2D& Tree : TreeSpots)
                        {
                            if ((Tree-Trunk).SizeSquared()<FMath::Square(30.0)) { continue; }
                            const FVector2D D=Tree-Eye;
                            const double Along=FMath::Clamp(FVector2D::DotProduct(D,-Dir),0.0,255.0);
                            if (D.SizeSquared()<FMath::Square(550.0))
                            { Clearance=FMath::Min(Clearance,(D+Dir*Along).Size()); }
                        }
                        const double Score=Clearance + 45.0*Outward + 0.30*(Center-Trunk).Size()
                            -0.035*Center.Size()-0.15*FMath::Abs(EyeGround-RootGround);
                        if (Score>ScoreBest) { ScoreBest=Score; Goal=Center; Best=Eye; }
                    }
                }
                if (ScoreBest<=-1.e19)
                {
                    UE_LOG(LogTemp,Warning,TEXT("RAVENWOOD_ROOT_CAPTURE no suitable target candidates=%d"),RootCaptureTargets.Num());
                    PC->ConsoleCommand(TEXT("quit")); return;
                }
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ROOT_CAPTURE candidates=%d target=%s eye=%s score=%.2f"),
                    RootCaptureTargets.Num(),*Goal.ToString(),*Best.ToString(),ScoreBest);
            }
            else if (CaptureKind == 9)
            {
                // Capture an actually generated, physically traced soil face on the
                // original rootplate. Probe both long-axis ends (no FBX sign guess).
                TInlineComponentArray<UInstancedStaticMeshComponent*> Parts(this);
                if (const UCameraComponent* Camera=Player->FindComponentByClass<UCameraComponent>())
                    WindthrowEyeOffset=Camera->GetComponentLocation().Z-Player->GetActorLocation().Z;
                const FCollisionObjectQueryParams GroundObjects(ECC_WorldStatic);
                FCollisionQueryParams FloorQuery;FloorQuery.AddIgnoredActor(Player);
                FCollisionQueryParams Sight;Sight.AddIgnoredActor(Player);Sight.bTraceComplex=true;Sight.bReturnFaceIndex=true;
                double ScoreBest=-1.e20;
                int32 RootIndex=INDEX_NONE,FaceIndex=INDEX_NONE,SectionIndex=INDEX_NONE,CandidateCount=0;
                FString SoilName;
                for(UInstancedStaticMeshComponent* Part:Parts)
                {
                    if(!Part||!Part->GetStaticMesh()||Part->GetStaticMesh()->GetName()!=TEXT("SM_Fallen_Spruce_Rootplate")||
                        Part->GetCollisionEnabled()==ECollisionEnabled::NoCollision){continue;}
                    const FBoxSphereBounds Bounds=Part->GetStaticMesh()->GetBounds();
                    const bool bLongX=Bounds.BoxExtent.X>=Bounds.BoxExtent.Y;
                    const FVector Along=bLongX?FVector(1,0,0):FVector(0,1,0);
                    const double Extent=bLongX?Bounds.BoxExtent.X:Bounds.BoxExtent.Y;
                    for(int32 I=0;I<Part->GetInstanceCount();++I)
                    {
                        FTransform T;if(!Part->GetInstanceTransform(I,T,true)){continue;}
                        if((T.GetLocation()-GetActorLocation()).SizeSquared2D()>FMath::Square(4400.0)){continue;}
                        for(double Sign:{-1.0,1.0})
                        {
                            const FVector Target=T.TransformPosition(FVector(Bounds.Origin.X,Bounds.Origin.Y,110)+Along*(Sign*Extent*.86));
                            for(int32 K=0;K<24;++K)
                            {
                                const double A=K*2.0*PI/24.0;
                                const FVector2D Dir(FMath::Cos(A),FMath::Sin(A));
                                const FVector2D TargetLocal(Target.X-GetActorLocation().X,Target.Y-GetActorLocation().Y);
                                const FVector2D Eye=TargetLocal+Dir*215.0;
                                if(IsReliefTile(Eye)||TreeSpots.ContainsByPredicate([&](const FVector2D& V){return (V-Eye).SizeSquared()<FMath::Square(100.0);})){continue;}
                                const FVector Ground=GetActorLocation()+FVector(Eye.X,Eye.Y,GroundHeightAt(Eye));
                                FHitResult Floor;
                                if(!GetWorld()->LineTraceSingleByObjectType(Floor,Ground+FVector(0,0,45),Ground-FVector(0,0,35),GroundObjects,FloorQuery)||
                                    FMath::Abs(Floor.ImpactPoint.Z-Ground.Z)>5.0||Floor.ImpactNormal.Z<.87){continue;}
                                const FVector Camera=FVector(Ground.X,Ground.Y,Floor.ImpactPoint.Z+Player->GetSimpleCollisionHalfHeight()+3.0+WindthrowEyeOffset);
                                FHitResult Hit;
                                if(!GetWorld()->LineTraceSingleByObjectType(Hit,Camera,Target,GroundObjects,Sight)||Hit.GetComponent()!=Part||
                                   Hit.Item!=I||Hit.FaceIndex<0){continue;}
                                int32 Section=INDEX_NONE;
                                UMaterialInterface* Material=Part->GetMaterialFromCollisionFaceIndex(Hit.FaceIndex,Section);
                                const FString MatName=GetNameSafe(Material);
                                if(MatName!=TEXT("M_Floor_DampSoil")&&MatName!=TEXT("M_Raven_Windthrow_RootSoil")){continue;}
                                ++CandidateCount;
                                const double Incidence=FVector::DotProduct(Hit.ImpactNormal,(Camera-Hit.ImpactPoint).GetSafeNormal());
                                const double Score=350.0*Incidence-.025*TargetLocal.Size();
                                if(Score>ScoreBest)
                                {
                                    ScoreBest=Score;Best=Eye;Goal=FVector2D(Hit.ImpactPoint.X-GetActorLocation().X,Hit.ImpactPoint.Y-GetActorLocation().Y);
                                    WindthrowTargetZ=Hit.ImpactPoint.Z;WindthrowGroundZ=Floor.ImpactPoint.Z;
                                    RootIndex=I;FaceIndex=Hit.FaceIndex;SectionIndex=Section;SoilName=MatName;
                                }
                            }
                        }
                    }
                }
                if(ScoreBest<=-1.e19){UE_LOG(LogTemp,Warning,TEXT("RAVENWOOD_WINDTHROW_CAPTURE no verified soil face candidates=%d"),CandidateCount);PC->ConsoleCommand(TEXT("quit"));return;}
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_WINDTHROW_CAPTURE candidates=%d instance=%d face=%d section=%d material=%s goal=%s eye=%s hitZ=%.3f floorZ=%.3f"),
                    CandidateCount,RootIndex,FaceIndex,SectionIndex,*SoilName,*Goal.ToString(),*Best.ToString(),WindthrowTargetZ,WindthrowGroundZ);
            }
            else if (CaptureKind == 8)
            {
                const bool bHookCapture=FParse::Param(FCommandLine::Get(),TEXT("RavenHookSnagCheck"));
                const bool bHookControl=FParse::Param(FCommandLine::Get(),TEXT("RavenNoHookSnag"));
                if(bHookCapture && (!RavenHookNear(UsedSeed)||Rng.GetInitialSeed()!=UsedSeed||!StreamBrokenSnag||UseReferenceBaseline()||(!bHookControl&&!StreamHookSnag)||!FPackageName::DoesPackageExist(TEXT("/Game/Ravenwood/ReferenceArt/DeadSnags/SM_Dead_Snag_Hook_01"))))
                { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_HOOK_SNAG_CAPTURE preflight failed"));PC->ConsoleCommand(TEXT("quit"));return; }
                const FString HookExpected=bHookControl?TEXT("SM_Dead_Snag_Broken_01"):TEXT("SM_Dead_Snag_Hook_01");
                UStaticMesh* HookExpectedMesh=bHookControl?StreamBrokenSnag.Get():StreamHookSnag.Get();
                TInlineComponentArray<UInstancedStaticMeshComponent*> Batches(this);
                TArray<FTransform> Snags;
                for (UInstancedStaticMeshComponent* Batch:Batches)
                {
                    if(!Batch||!Batch->GetStaticMesh()){continue;}
                    const FString Name=Batch->GetStaticMesh()->GetName();
                    if(Name!=TEXT("SM_Dead_Snag_01")&&Name!=TEXT("SM_Dead_Snag_Broken_01")&&Name!=TEXT("SM_Dead_Snag_Hook_01")){continue;}
                    if(bHookCapture && (Name!=HookExpected||Batch->GetStaticMesh()!=HookExpectedMesh)){continue;}
                    for(int32 I=0;I<Batch->GetInstanceCount();++I)
                    {
                        FTransform T;
                        if(Batch->GetInstanceTransform(I,T,true))
                        {
                            const FVector Local=T.GetLocation()-GetActorLocation();
                            const FVector2D P(Local.X,Local.Y);
                            if(RavenBrokenSnagPatch(P,UsedSeed)&&P.SizeSquared()<FMath::Square(3300.0)&&P.SizeSquared()>FMath::Square(600.0)){Snags.Add(T);}
                        }
                    }
                }
                // Independent of geometry and instance insertion order, for exact poses.
                Snags.Sort([](const FTransform& A,const FTransform& B)
                {
                    const FVector X=A.GetLocation(),Y=B.GetLocation();
                    return X.X!=Y.X?X.X<Y.X:X.Y<Y.Y;
                });
                double ScoreBest=-1.e20;
                constexpr double EyeDistance=1380.0;
                double HookChosenAspect=0.0;
                for(const FTransform& T:Snags)
                {
                    const FVector P=T.GetLocation()-GetActorLocation();
                    const FVector2D Center(P.X,P.Y);
                    for(int32 I=0;I<24;++I)
                    {
                        const double Angle=I*2.0*PI/24.0;
                        const FVector2D Dir(FMath::Cos(Angle),FMath::Sin(Angle));
                        const FVector HookAxis=T.GetUnitAxis(EAxis::X);
                        const double HookAspect=FMath::Abs(FVector2D::DotProduct(Dir,FVector2D(HookAxis.X,HookAxis.Y).GetSafeNormal()));
                        if(bHookCapture && HookAspect>0.50){continue;}
                        const FVector2D Eye=Center+Dir*EyeDistance;
                        if(IsReliefTile(Eye)||TreeSpots.ContainsByPredicate([&](const FVector2D& V){return (V-Eye).SizeSquared()<FMath::Square(105.0);})){continue;}
                        double Clearance=500.0;
                        for(const FVector2D& Tree:TreeSpots)
                        {
                            if((Tree-Center).SizeSquared()<FMath::Square(80.0)){continue;}
                            const FVector2D D=Tree-Eye;
                            if(D.SizeSquared()>FMath::Square(EyeDistance+600.0)){continue;}
                            const double Along=FMath::Clamp(FVector2D::DotProduct(D,-Dir),0.0,EyeDistance);
                            Clearance=FMath::Min(Clearance,(D+Dir*Along).Size());
                        }
                        const double Score=Clearance-0.045*Center.Size()-0.15*FMath::Abs(GroundHeightAt(Eye)-GroundHeightAt(Center));
                        if(Score>ScoreBest){ScoreBest=Score;Goal=Center;Best=Eye;CrownAimLocalZ=P.Z+840.0*T.GetScale3D().Z;HookChosenAspect=HookAspect;}
                    }
                }
                if(ScoreBest<=-1.e19){UE_LOG(LogTemp,Warning,TEXT("RAVENWOOD_SNAG_CAPTURE missing candidates=%d"),Snags.Num());PC->ConsoleCommand(TEXT("quit"));return;}
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SNAG_CAPTURE candidates=%d target=%s eye=%s aimZ=%.2f score=%.2f"),Snags.Num(),*Goal.ToString(),*Best.ToString(),CrownAimLocalZ,ScoreBest);
                if(bHookCapture)
                {
                    int32 Matches=0; FString ActualAsset; bool bExpectedPointer=false;
                    for(UInstancedStaticMeshComponent* Batch:Batches)
                    {
                        if(!Batch||!Batch->IsRegistered()||!Batch->GetStaticMesh()||Batch->GetCollisionEnabled()!=ECollisionEnabled::NoCollision){continue;}
                        const FString Name=Batch->GetStaticMesh()->GetName();
                        if(Name!=TEXT("SM_Dead_Snag_01")&&Name!=TEXT("SM_Dead_Snag_Broken_01")&&Name!=TEXT("SM_Dead_Snag_Hook_01")){continue;}
                        for(int32 I=0;I<Batch->GetInstanceCount();++I){FTransform T;if(!Batch->GetInstanceTransform(I,T,true)){continue;}const FVector P=T.GetLocation()-GetActorLocation();if(FVector2D(P.X,P.Y).Equals(Goal,0.5)){++Matches;ActualAsset=Name;bExpectedPointer=Batch->GetStaticMesh()==HookExpectedMesh;}}
                    }
                    if(Matches!=1||ActualAsset!=HookExpected||!bExpectedPointer){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_HOOK_SNAG_CAPTURE mismatch matches=%d asset=%s expected=%s"),Matches,*ActualAsset,*HookExpected);PC->ConsoleCommand(TEXT("quit"));return;}
                    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_HOOK_SNAG_CAPTURE control=%d seed=%d asset=%s matches=%d pointerMatch=1 broadsideDot=%.4f target=%s eye=%s"),bHookControl?1:0,UsedSeed,*ActualAsset,Matches,HookChosenAspect,*Goal.ToString(),*Best.ToString());
                }
            }
            else if (CaptureKind == 5)
            {
                // Diagnostic only: a real spruce-02 instance, seen upwards from
                // a repeatable, unobstructed ground position. The chosen pose
                // depends on instance transforms and terrain, not crown geometry.
                TInlineComponentArray<UInstancedStaticMeshComponent*> Batches(this);
                TArray<FTransform> Spruces;
                for (UInstancedStaticMeshComponent* Batch : Batches)
                {
                    if (!Batch || !Batch->GetStaticMesh() || Batch->GetStaticMesh()->GetName()!=TEXT("SM_Shade_Spruce_02_Canopy")) { continue; }
                    for (int32 I=0; I<Batch->GetInstanceCount(); ++I)
                    {
                        FTransform T;
                        if (Batch->GetInstanceTransform(I,T,true)) { Spruces.Add(T); }
                    }
                }
                double ScoreBest=-1.e20;
                constexpr double EyeDistance=970.0;
                for (const FTransform& T : Spruces)
                {
                    const FVector P=T.GetLocation()-GetActorLocation();
                    const FVector2D Center(P.X,P.Y);
                    if (Center.SizeSquared()<FMath::Square(700.0) || Center.SizeSquared()>FMath::Square(3500.0)) { continue; }
                    for (int32 I=0; I<24; ++I)
                    {
                        const double Angle=I*2.0*PI/24.0;
                        const FVector2D Dir(FMath::Cos(Angle),FMath::Sin(Angle));
                        const FVector2D Eye=Center+Dir*EyeDistance;
                        if (IsReliefTile(Eye)) { continue; }
                        double Clearance=500.0;
                        for (const FVector2D& Tree : TreeSpots)
                        {
                            if ((Tree-Center).SizeSquared()<FMath::Square(120.0)) { continue; }
                            const FVector2D D=Tree-Eye;
                            const double Along=FMath::Clamp(FVector2D::DotProduct(D,-Dir),0.0,EyeDistance);
                            if (D.SizeSquared()<FMath::Square(EyeDistance+600.0))
                            { Clearance=FMath::Min(Clearance,(D+Dir*Along).Size()); }
                        }
                        const double Score=Clearance-0.045*Center.Size()-0.15*FMath::Abs(GroundHeightAt(Eye)-GroundHeightAt(Center));
                        if (Score>ScoreBest)
                        {
                            ScoreBest=Score; Goal=Center; Best=Eye;
                            CrownAimLocalZ=P.Z+1200.0*T.GetScale3D().Z;
                        }
                    }
                }
                if (ScoreBest<=-1.e19)
                {
                    UE_LOG(LogTemp,Warning,TEXT("RAVENWOOD_SPRUCE02_CAPTURE no suitable instance candidates=%d"),Spruces.Num());
                    PC->ConsoleCommand(TEXT("quit")); return;
                }
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SPRUCE02_CAPTURE candidates=%d target=%s eye=%s aimZ=%.3f score=%.2f"),Spruces.Num(),*Goal.ToString(),*Best.ToString(),CrownAimLocalZ,ScoreBest);
            }
            else if (CaptureKind==13)
            {
                const bool bControl=FParse::Param(FCommandLine::Get(),TEXT("RavenNoSplitLimb"));
                const FRavenLimbCapture& Ledger=RavenLimbCapture(this);
                UProceduralMeshComponent* Mesh=Ledger.Mesh.Get();
                const FProcMeshSection* Section=Mesh?Mesh->GetProcMeshSection(0):nullptr;
                if (UseReferenceBaseline()||Rng.GetInitialSeed()!=UsedSeed||RavenSenescentCaptureEnemyCount(GetWorld())!=0||
                    !Mesh||!Section||!Mesh->IsRegistered()||!Mesh->IsVisible()||Mesh->GetCollisionEnabled()!=ECollisionEnabled::NoCollision||
                    !Mesh->GetMaterial(0)||Mesh->GetMaterial(0)->GetName()!=(bControl?TEXT("M_Raven_DampRoots"):TEXT("M_BR_WeatheredLimbColor"))||Ledger.Records.IsEmpty())
                { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SPLIT_LIMB_CAPTURE preflight failed"));PC->ConsoleCommand(TEXT("quit"));return; }
                double ScoreBest=-1.e20; int32 BestI=INDEX_NONE; double AspectBest=1, FloorError=0;
                for (int32 RI=0;RI<Ledger.Records.Num();++RI)
                {
                    const FRavenLimbRecord& Record=Ledger.Records[RI];
                    const int32 VertCount=bControl?24:37,IndexCount=bControl?90:180;
                    if (Record.Count!=VertCount||Record.IndexCount!=IndexCount||Record.First<0||Record.FirstIndex<0||
                        Record.First+Record.Count>Section->ProcVertexBuffer.Num()||Record.FirstIndex+Record.IndexCount>Section->ProcIndexBuffer.Num())
                    { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SPLIT_LIMB_CAPTURE range mismatch"));PC->ConsoleCommand(TEXT("quit"));return; }
                    uint32 ActualCRC=0;
                    for(int32 I=0;I<Record.Count;++I)
                    {
                        const FProcMeshVertex& V=Section->ProcVertexBuffer[Record.First+I];
                        const bool bExpected=bControl?V.Color==FColor::White:(V.Color.R<128&&V.Color.G<128&&V.Color.B<128&&V.Color.A==255);
                        if(!bExpected){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SPLIT_LIMB_CAPTURE actual color mismatch"));PC->ConsoleCommand(TEXT("quit"));return;}
                        ActualCRC=RavenLimbPointCRC(V.Position,ActualCRC);
                    }
                    for(int32 I=0;I<Record.IndexCount;++I){const uint32 Index=Section->ProcIndexBuffer[Record.FirstIndex+I];if(Index<uint32(Record.First)||Index>=uint32(Record.First+Record.Count)){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SPLIT_LIMB_CAPTURE index mismatch"));PC->ConsoleCommand(TEXT("quit"));return;}ActualCRC=FCrc::MemCrc32(&Index,sizeof(Index),ActualCRC);}
                    if(ActualCRC!=Record.GeometryCRC){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SPLIT_LIMB_CAPTURE actual geometry CRC mismatch"));PC->ConsoleCommand(TEXT("quit"));return;}
                    const FVector2D P=Record.Center,Axis=(Record.End-Record.Start).GetSafeNormal();
                    if (P.SizeSquared()>FMath::Square(4600.0)) { continue; }
                    for(int32 I=0;I<16;++I)
                    {
                        const double A=I*PI/8.0;const FVector2D Dir(FMath::Cos(A),FMath::Sin(A));
                        const double Aspect=FMath::Abs(FVector2D::DotProduct(Dir,Axis));if(Aspect>.45){continue;}
                        const FVector2D Eye=P+Dir*210.0;
                        if(IsReliefTile(Eye)||TreeSpots.ContainsByPredicate([&](const FVector2D& V){return (V-Eye).SizeSquared()<FMath::Square(95.0);})) { continue; }
                        const FVector W=GetActorLocation()+FVector(Eye.X,Eye.Y,GroundHeightAt(Eye));FHitResult Floor;
                        FCollisionQueryParams Q(SCENE_QUERY_STAT(RavenLimbView),true);Q.AddIgnoredActor(Player);
                        if(!GetWorld()->LineTraceSingleByObjectType(Floor,W+FVector(0,0,130),W-FVector(0,0,130),FCollisionObjectQueryParams(ECC_WorldStatic),Q)||
                            Floor.GetActor()!=this||Floor.ImpactNormal.Z<.82) { continue; }
                        const UProceduralMeshComponent* FloorMesh=Cast<UProceduralMeshComponent>(Floor.GetComponent());
                        if(!FloorMesh||!FloorMesh->IsRegistered()||FloorMesh->GetCollisionEnabled()==ECollisionEnabled::NoCollision||
                            !StreamGround||FloorMesh->GetMaterial(0)!=StreamGround.Get()||FMath::Abs(Floor.ImpactPoint.Z-W.Z)>6.0) { continue; }
                        const FVector PawnAt=Floor.ImpactPoint+FVector(0,0,Player->GetSimpleCollisionHalfHeight()+3.0);
                        if(GetWorld()->OverlapBlockingTestByChannel(PawnAt,FQuat::Identity,ECC_Pawn,FCollisionShape::MakeCapsule(Player->GetSimpleCollisionRadius(),Player->GetSimpleCollisionHalfHeight()-1.0),Q)) { continue; }
                        FHitResult Obstacle;const FVector Aim=GetActorLocation()+FVector(P.X,P.Y,GroundHeightAt(P)+9.0);
                        if(GetWorld()->LineTraceSingleByChannel(Obstacle,PawnAt+FVector(0,0,60.0),Aim,ECC_Pawn,Q)){continue;}
                        const double Score=Floor.ImpactNormal.Z*100.0-40.0*Aspect-0.01*P.Size()-0.35*FMath::Abs(Floor.ImpactPoint.Z-(Aim.Z-9.0));
                        if(Score>ScoreBest){ScoreBest=Score;BestI=RI;Goal=P;Best=Eye;LimbFloorZ=Floor.ImpactPoint.Z;LimbAimZ=Aim.Z;AspectBest=Aspect;FloorError=FMath::Abs(Floor.ImpactPoint.Z-W.Z);}
                    }
                }
                if(BestI==INDEX_NONE){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SPLIT_LIMB_CAPTURE no safe target records=%d"),Ledger.Records.Num());PC->ConsoleCommand(TEXT("quit"));return;}
                const FRavenLimbRecord& Record=Ledger.Records[BestI];
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SPLIT_LIMB_CAPTURE control=%d seed=%d count=%d target=%s eye=%s aimZ=%.4f floorZ=%.4f broadside=%.3f verifiedCRC=%08x actualVerts=%d actualTris=%d noCollision=1 npc=0 colorVerified=1 floorMaterial=%s floorError=%.3f"),bControl,UsedSeed,Ledger.Records.Num(),*Goal.ToString(),*Best.ToString(),LimbAimZ,LimbFloorZ,AspectBest,Record.GeometryCRC,Record.Count,Record.IndexCount/3,*GetNameSafe(StreamGround.Get()),FloorError);
            }
            else if (CaptureKind==12)
            {
                const bool bControl=FParse::Param(FCommandLine::Get(),TEXT("RavenNoColdCampTrace"));
                if (UseReferenceBaseline()||Rng.GetInitialSeed()!=UsedSeed||RavenSenescentCaptureEnemyCount(GetWorld())!=0||
                    !FPackageName::DoesPackageExist(TEXT("/Game/Ravenwood/ReferenceArt/ColdCampTrace/SM_Raven_ColdCampTrace")))
                { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_COLD_CAMP_CAPTURE preflight failed"));PC->ConsoleCommand(TEXT("quit"));return; }
                TArray<FIntPoint> Sites;
                for(int32 Y=-4;Y<=4;++Y) for(int32 X=-4;X<=4;++X)
                { FIntPoint K;if(ColdCampOwnerForCell(FIntPoint(X,Y),UsedSeed,K)) { Sites.Add(K); } }
                Sites.Sort([](const FIntPoint& A,const FIntPoint& B){const int64 DA=int64(A.X)*A.X+int64(A.Y)*A.Y,DB=int64(B.X)*B.X+int64(B.Y)*B.Y;return DA!=DB?DA<DB:A.X!=B.X?A.X<B.X:A.Y<B.Y;});
                bool bFound=false;int32 Tried=0;
                for(const FIntPoint& K:Sites)
                {
                    if (Tried>=20) { break; }
                    const FVector2D Low(static_cast<double>(K.X)*StreamTileSize,static_cast<double>(K.Y)*StreamTileSize);
                    const FVector2D High=Low+FVector2D(StreamTileSize,StreamTileSize);
                    if (Low.X>=-LegacyTerrainHalfWidth&&High.X<=LegacyTerrainHalfWidth&&Low.Y>=-LegacyTerrainHalfWidth&&High.Y<=LegacyTerrainHalfWidth) { continue; }
                    ++Tried;BuildStreamTile(K);
                    const FStreamTile* T=StreamTiles.Find(K);if(!T||!T->ColdCampTracePlan.IsSet()) { continue; }
                    const FTransform At=T->ColdCampTracePlan.GetValue();const FVector L=At.GetLocation();const FVector2D P(L.X,L.Y);
                    const auto Confirm=[&](const FStreamTile* TileCheck)
                    {
                        if(!TileCheck||!TileCheck->ColdCampTracePlan.IsSet()||!TileCheck->ColdCampTracePlan.GetValue().Equals(At,0.01)){return false;}
                        int32 Count=0;for(const TWeakObjectPtr<UActorComponent>& Weak:TileCheck->Parts)
                        {
                            const UStaticMeshComponent* C=Cast<UStaticMeshComponent>(Weak.Get());
                            if(C&&C->GetStaticMesh()&&C->GetStaticMesh()->GetName()==TEXT("SM_Raven_ColdCampTrace"))
                            {
                                if(C->GetStaticMesh()->GetPathName()!=TEXT("/Game/Ravenwood/ReferenceArt/ColdCampTrace/SM_Raven_ColdCampTrace.SM_Raven_ColdCampTrace")||
                                   !C->IsRegistered()||!C->IsVisible()||!C->GetRelativeTransform().Equals(At,0.01)||C->GetCollisionEnabled()!=ECollisionEnabled::NoCollision){return false;}
                                ++Count;
                            }
                        }
                        return Count==(bControl?0:1);
                    };
                    if(!Confirm(T)){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_COLD_CAMP_CAPTURE mesh/plan mismatch"));PC->ConsoleCommand(TEXT("quit"));return;}
                    double BestScore=-1.e20;FVector2D Eye=P;double FloorZ=0;
                    FCollisionQueryParams Q(SCENE_QUERY_STAT(RavenColdCampView),true);Q.AddIgnoredActor(Player);
                    for(int32 I=0;I<16;++I)
                    {
                        const double A=I*PI/8.0;const FVector2D Pos=P+FVector2D(FMath::Cos(A),FMath::Sin(A))*275.0;
                        const FVector W=GetActorLocation()+FVector(Pos.X,Pos.Y,GroundHeightAt(Pos));FHitResult Floor;
                        if(!GetWorld()->LineTraceSingleByObjectType(Floor,W+FVector(0,0,160),W-FVector(0,0,160),FCollisionObjectQueryParams(ECC_WorldStatic),Q)||
                            Floor.GetActor()!=this||!Cast<UProceduralMeshComponent>(Floor.GetComponent())||Floor.ImpactNormal.Z<.82) { continue; }
                        const FVector PawnAt=Floor.ImpactPoint+FVector(0,0,Player->GetSimpleCollisionHalfHeight()+3.0);
                        if(GetWorld()->OverlapBlockingTestByChannel(PawnAt,FQuat::Identity,ECC_Pawn,FCollisionShape::MakeCapsule(Player->GetSimpleCollisionRadius(),Player->GetSimpleCollisionHalfHeight()-1.0),Q)) { continue; }
                        FHitResult Obstacle;const FVector Aim=GetActorLocation()+L+FVector(0,0,10.0);
                        if(GetWorld()->LineTraceSingleByChannel(Obstacle,PawnAt+FVector(0,0,60.0),Aim,ECC_Pawn,Q)) { continue; }
                        const double Score=Floor.ImpactNormal.Z*100.0-FMath::Abs(Floor.ImpactPoint.Z-(GetActorLocation().Z+L.Z));
                        if(Score>BestScore){BestScore=Score;Eye=Pos;FloorZ=Floor.ImpactPoint.Z;}
                    }
                    if(BestScore<=-1.e19) { continue; }
                    // Confirm unloading removes visual component and deterministic rebuild
                    // reinstalls the exact eligible plan. No fixture or spawned substitute.
                    TWeakObjectPtr<UStaticMeshComponent> BeforeTrace;
                    for(const TWeakObjectPtr<UActorComponent>& Weak:T->Parts)
                    {
                        UStaticMeshComponent* C=Cast<UStaticMeshComponent>(Weak.Get());
                        if(C&&C->GetStaticMesh()&&C->GetStaticMesh()->GetName()==TEXT("SM_Raven_ColdCampTrace")){BeforeTrace=C;}
                    }
                    RemoveStreamTile(K);
                    if(StreamTiles.Contains(K)||(BeforeTrace.IsValid()&&BeforeTrace->IsRegistered())){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_COLD_CAMP_CAPTURE unload failed meshStillRegistered=1"));PC->ConsoleCommand(TEXT("quit"));return;}
                    BuildStreamTile(K);const FStreamTile* Reload=StreamTiles.Find(K);
                    if(!Confirm(Reload)){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_COLD_CAMP_CAPTURE reload mismatch"));PC->ConsoleCommand(TEXT("quit"));return;}
                    Goal=P;Best=Eye;ColdCampFloorZ=FloorZ;ColdCampAimZ=GetActorLocation().Z+L.Z+10.0;bFound=true;
                    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_COLD_CAMP_CAPTURE control=%d tile=%d,%d tried=%d target=%s eye=%s aimZ=%.4f floorZ=%.4f residual=%.3f reloadStable=1 mesh=%d npc=0"),bControl,K.X,K.Y,Tried,*Goal.ToString(),*Best.ToString(),ColdCampAimZ,ColdCampFloorZ,Reload->ColdCampTraceResidual,bControl?0:1);break;
                }
                if(!bFound){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_COLD_CAMP_CAPTURE no safe generated trace tried=%d"),Tried);PC->ConsoleCommand(TEXT("quit"));return;}
            }
            else if (CaptureKind==11)
            {
                const bool bControl=FParse::Param(FCommandLine::Get(),TEXT("RavenNoSenescentFern"));
                if (UseReferenceBaseline()||Rng.GetInitialSeed()!=UsedSeed||!FPackageName::DoesPackageExist(TEXT("/Game/Ravenwood/ReferenceArt/SenescentFern/SM_Raven_SenescentFern_01")))
                { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE preflight failed seed=%d actual=%d assetMissingOrBaseline=1"),UsedSeed,Rng.GetInitialSeed());PC->ConsoleCommand(TEXT("quit"));return; }
                // Use the exact source transforms recorded at the eligible placement
                // decision, not a second hash over unrelated fern02 fallback instances.
                // Validate physical actual batch membership before selecting an eye.
                const int32 EnemyCount=RavenSenescentCaptureEnemyCount(GetWorld());
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SENESCENT_CAPTURE_NPC phase=setup count=%d"),EnemyCount);
                if (EnemyCount!=0) { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE enemy isolation failed"));PC->ConsoleCommand(TEXT("quit"));return; }
                const TCHAR* ExpectedBatch=bControl?TEXT("SM_Scan_Fern_02"):TEXT("RavenSenescentFern");
                const TCHAR* ExpectedMesh=bControl?TEXT("SM_Scan_Fern_02"):TEXT("SM_Raven_SenescentFern_01");
                TInlineComponentArray<UInstancedStaticMeshComponent*> Batches(this);
                UInstancedStaticMeshComponent* ExpectedPart=nullptr;
                int32 BatchMatches=0;
                for (UInstancedStaticMeshComponent* Batch:Batches)
                {
                    if (Batch && Batch->GetStaticMesh() && Batch->GetFName()==FName(ExpectedBatch) && Batch->GetStaticMesh()->GetName()==ExpectedMesh)
                    { ExpectedPart=Batch;++BatchMatches; }
                }
                const TArray<FTransform>& Records=RavenSenescentCaptureRecords(this);
                if (BatchMatches!=1||!ExpectedPart||Records.IsEmpty())
                { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE ledger/batch missing mode=%d records=%d batches=%d"),bControl?0:1,Records.Num(),BatchMatches);PC->ConsoleCommand(TEXT("quit"));return; }
                TArray<FTransform> Actual;
                for (int32 I=0;I<ExpectedPart->GetInstanceCount();++I)
                { FTransform T;if (ExpectedPart->GetInstanceTransform(I,T,false)) { Actual.Add(T); } }
                TArray<FTransform> Plants;int32 Confirmed=0;
                for (const FTransform& Record:Records)
                {
                    const FVector L=Record.GetLocation();int32 Matches=0;
                    for (const FTransform& T:Actual)
                    {
                        if (T.GetLocation().Equals(L,0.10)&&T.GetScale3D().Equals(Record.GetScale3D(),0.001)&&T.GetRotation().Equals(Record.GetRotation(),0.001)) { ++Matches; }
                    }
                    if (Matches!=1)
                    { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE ledger mismatch mode=%d local=%s matches=%d"),bControl?0:1,*L.ToString(),Matches);PC->ConsoleCommand(TEXT("quit"));return; }
                    ++Confirmed;
                    const FVector2D P(L.X,L.Y);
                    if (P.SizeSquared()>FMath::Square(500.0)&&P.SizeSquared()<FMath::Square(3500.0)) { Plants.Add(Record); }
                }
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SENESCENT_CAPTURE_LEDGER mode=%d recorded=%d matched=%d near=%d actualBatch=%d seed=%d"),bControl?0:1,Records.Num(),Confirmed,Plants.Num(),Actual.Num(),UsedSeed);
                Plants.Sort([](const FTransform& A,const FTransform& B){const FVector X=A.GetLocation(),Y=B.GetLocation();return X.X!=Y.X?X.X<Y.X:X.Y<Y.Y;});
                double ScoreBest=-1.e20;
                for (const FTransform& T:Plants)
                {
                    const FVector L=T.GetLocation();const FVector2D P(L.X,L.Y);
                    for (int32 I=0;I<16;++I)
                    {
                        const double A=I*PI/8.0;const FVector2D Dir(FMath::Cos(A),FMath::Sin(A));
                        const FVector2D Eye=P+Dir*240.0;
                        if (IsReliefTile(Eye)||TreeSpots.ContainsByPredicate([&](const FVector2D& V){return (V-Eye).SizeSquared()<FMath::Square(100.0);})) { continue; }
                        FCollisionQueryParams Sight;Sight.AddIgnoredActor(Player);FHitResult Hit;
                        const FVector From=GetActorLocation()+FVector(Eye.X,Eye.Y,GroundHeightAt(Eye)+155.0);
                        const FVector To=GetActorLocation()+FVector(P.X,P.Y,GroundHeightAt(P)+34.0);
                        if (GetWorld()->LineTraceSingleByChannel(Hit,From,To,ECC_Pawn,Sight)) { continue; }
                        double Clearance=300.0;
                        for (const FVector2D& Tree:TreeSpots)
                        {
                            const FVector2D D=Tree-Eye;const double Ahead=FMath::Clamp(FVector2D::DotProduct(D,-Dir),0.0,240.0);
                            if (D.SizeSquared()<FMath::Square(600.0)) { Clearance=FMath::Min(Clearance,(D+Dir*Ahead).Size()); }
                        }
                        const double Score=Clearance-0.045*P.Size()-0.20*FMath::Abs(GroundHeightAt(Eye)-GroundHeightAt(P))+50.0*T.GetScale3D().Z;
                        if (Score>ScoreBest) { ScoreBest=Score;Goal=P;Best=Eye; }
                    }
                }
                if (ScoreBest<=-1.e19) { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE no safe target candidates=%d"),Plants.Num());PC->ConsoleCommand(TEXT("quit"));return; }
                FString SelectedAsset;int32 Matches=0;
                for (UInstancedStaticMeshComponent* Batch:Batches)
                {
                    if (!Batch||!Batch->GetStaticMesh()||(Batch->GetFName()!=FName(TEXT("SM_Scan_Fern_02"))&&Batch->GetFName()!=FName(TEXT("RavenSenescentFern")))) { continue; }
                    for (int32 I=0;I<Batch->GetInstanceCount();++I)
                    {
                        FTransform T;if (!Batch->GetInstanceTransform(I,T,false)) { continue; }
                        const FVector L=T.GetLocation();if (FVector2D(L.X,L.Y).Equals(Goal,0.10)) { SelectedAsset=Batch->GetStaticMesh()->GetName();++Matches; }
                    }
                }
                if (Matches!=1 || SelectedAsset!=(bControl?TEXT("SM_Scan_Fern_02"):TEXT("SM_Raven_SenescentFern_01"))) { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE wrong asset matched=%d mode=%d asset=%s"),Matches,bControl?0:1,*SelectedAsset);PC->ConsoleCommand(TEXT("quit"));return; }
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SENESCENT_CAPTURE candidates=%d goal=%s eye=%s score=%.2f asset=%s"),Plants.Num(),*Goal.ToString(),*Best.ToString(),ScoreBest,*SelectedAsset);
            }
            else if (CaptureKind==10)
            {
                // Same actual candidate basin and camera on both A/B settings.
                Goal=RavenLowMistSite(0,UsedSeed,[this](const FVector2D& XY){return GroundHeightAt(XY);});
                Best=Goal;
                double BestScore=-1.e20;
                for (int32 I=0; I<32; ++I)
                {
                    const double A=I*PI/16.0;
                    const FVector2D Dir(FMath::Cos(A),FMath::Sin(A));
                    const FVector2D P=Goal+Dir*1350.0;
                    if (IsReliefTile(P)) { continue; }
                    double Clearance=300.0;
                    for (const FVector2D& Tree:TreeSpots)
                    {
                        const FVector2D V=Tree-P;
                        const double Ahead=FVector2D::DotProduct(V,-Dir);
                        if (Ahead>-80.0 && Ahead<1000.0)
                        {
                            Clearance=FMath::Min(Clearance,(V+Dir*Ahead).Size()+FMath::Max(0.0,Ahead)*0.13);
                        }
                    }
                    const double Score=Clearance-0.18*FMath::Abs(GroundHeightAt(P)-GroundHeightAt(Goal));
                    if (Score>BestScore) { BestScore=Score; Best=P; }
                }
                if (Best.Equals(Goal)) { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_LOW_MIST_CAPTURE no safe viewpoint")); return; }
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_LOW_MIST_CAPTURE goal=%s eye=%s distance=%.1f score=%.1f"),*Goal.ToString(),*Best.ToString(),FVector2D::Distance(Goal,Best),BestScore);
            }
            else
            {
                const FVector2D Region = HabitatCenter(CaptureKind, UsedSeed);
                Goal = FVector2D((FMath::FloorToInt(Region.X / 800.0) + 0.5) * 800.0,
                    (FMath::FloorToInt(Region.Y / 800.0) + 0.5) * 800.0);
                Best = Goal;
                double BestScore = -1.e20;
                for (int32 I = 0; I < 32; ++I)
                {
                    const double Angle = I * 2.0 * PI / 32.0;
                    const FVector2D Dir(FMath::Cos(Angle), FMath::Sin(Angle));
                    const FVector2D Pos = Goal + Dir * (CaptureKind == 3 ? 485.0 : 405.0);
                    if (IsReliefTile(Pos)) { continue; }
                    double Clearance = 420.0;
                    for (const FVector2D& Tree : TreeSpots)
                    {
                        const FVector2D Space = Tree - Pos;
                        const double Ahead = FVector2D::DotProduct(Space, -Dir);
                        const double Lateral = (Space + Dir * Ahead).Size();
                        if (Ahead > -65.0 && Ahead < 420.0)
                        {
                            Clearance = FMath::Min(Clearance, Lateral + FMath::Max(0.0, Ahead) * 0.22);
                        }
                    }
                    const double Score = Clearance + 0.12 * (GroundHeightAt(Pos) - GroundHeightAt(Goal));
                    if (Score > BestScore) { BestScore = Score; Best = Pos; }
                }
            }

            FVector Place = GetActorLocation() + FVector(Best.X, Best.Y,
                GroundHeightAt(Best) + Player->GetSimpleCollisionHalfHeight() + 8.0);
            FCollisionQueryParams Query;
            Query.AddIgnoredActor(Player);
            FHitResult Hit;
            if (CaptureKind==13)
            { Place.Z=LimbFloorZ+Player->GetSimpleCollisionHalfHeight()+3.0; }
            else if (CaptureKind==12)
            { Place.Z=ColdCampFloorZ+Player->GetSimpleCollisionHalfHeight()+3.0; }
            else if (CaptureKind==9)
            {
                Place.Z=WindthrowGroundZ+Player->GetSimpleCollisionHalfHeight()+3.0;
            }
            else if (CaptureKind==7)
            {
                // Reuse the same physical floor that passed the visibility test.
                Place.Z = MushroomFloorWorldZ + Player->GetSimpleCollisionHalfHeight() + 3.0;
            }
            else if (GetWorld()->LineTraceSingleByChannel(Hit, Place + FVector(0,0,290), Place - FVector(0,0,300), ECC_Pawn, Query))
            {
                Place.Z = Hit.ImpactPoint.Z + Player->GetSimpleCollisionHalfHeight() + 3.0;
            }
            const FVector2D Facing = Goal - Best;
            FRotator Rotation = FVector(Facing.X, Facing.Y, 0).Rotation();
            Rotation.Pitch = CaptureKind == 4 ? (RavenDACheck()?-7.0f:-20.0f) : (CaptureKind == 3 ? -9.0f : -5.0f);
            if (CaptureKind==5 || CaptureKind==8)
            {
                const double DeltaZ=GetActorLocation().Z+CrownAimLocalZ-(Place.Z+60.0);
                Rotation.Pitch=FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(DeltaZ,Facing.Size())),CaptureKind==8?15.0:25.0,60.0);
            }
            if (CaptureKind==9)
            {
                const double DeltaZ=WindthrowTargetZ-(Place.Z+WindthrowEyeOffset);
                Rotation.Pitch=FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(DeltaZ,Facing.Size())),-55.0,30.0);
            }
            if (CaptureKind==7)
            {
                const double DeltaZ=GetActorLocation().Z+MushroomAimLocalZ-(Place.Z+MushroomEyeOffset);
                Rotation.Pitch=FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(DeltaZ,Facing.Size())),-72.0,-25.0);
            }
            if (CaptureKind==13)
            { Rotation.Pitch=FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(LimbAimZ-(Place.Z+60.0),Facing.Size())),-55.0,-15.0); }
            if (CaptureKind==12)
            { Rotation.Pitch=FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(ColdCampAimZ-(Place.Z+60.0),Facing.Size())),-48.0,-12.0); }
            if (CaptureKind==11)
            {
                const double DeltaZ=GetActorLocation().Z+GroundHeightAt(Goal)+34.0-(Place.Z+60.0);
                Rotation.Pitch=FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(DeltaZ,Facing.Size())),-48.0,-12.0);
            }
            if (CaptureKind==6)
            {
                const double DeltaZ=GetActorLocation().Z+GroundHeightAt(Goal)+20.0-(Place.Z+60.0);
                Rotation.Pitch=FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(DeltaZ,Facing.Size())),-55.0,-15.0);
            }
            Player->SetActorLocation(Place, false, nullptr, ETeleportType::TeleportPhysics);
            PC->SetControlRotation(Rotation);
            if (AHUD* HUD = PC->GetHUD()) { HUD->bShowHUD = false; }
            PC->SetIgnoreMoveInput(true);
            PC->SetIgnoreLookInput(true);
            Flashlight->SetOn(true);
            const bool Baseline = UseReferenceBaseline();
            const FString BaseName = FString::Printf(TEXT("Raven_Ref_%s_%d"), Baseline ? TEXT("Before") : TEXT("After"), CaptureKind);
            UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_CAPTURE kind=%d pose=%s rotation=%s"), CaptureKind, *Place.ToString(), *Rotation.ToString());
            // Debug-only movie mode: keep exactly the normal generated camera and light on for a whole gust.
            if (FParse::Param(FCommandLine::Get(), TEXT("RavenMotionCapture")))
            {
                UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_MOTION_CAPTURE kind=%d begin=%.3f hold=26"), CaptureKind, GetWorld()->GetTimeSeconds());
                FTimerHandle MovieExit;
                GetWorld()->GetTimerManager().SetTimer(MovieExit, FTimerDelegate::CreateWeakLambda(PC, [PC]()
                {
                    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_MOTION_CAPTURE_COMPLETE"));
                    PC->ConsoleCommand(TEXT("quit"));
                }), 26.0f, false);
                return;
            }
            FTimerHandle On, Dark, Off, Exit;
            GetWorld()->GetTimerManager().SetTimer(On, FTimerDelegate::CreateWeakLambda(this, [this,BaseName,CaptureKind,PC,UsedSeed]()
            {
                if (CaptureKind==11)
                {
                    const int32 Count=RavenSenescentCaptureEnemyCount(GetWorld());
                    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SENESCENT_CAPTURE_NPC phase=on count=%d"),Count);
                    if(Count!=0) { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE enemy isolation failed on"));if(IsValid(PC)){PC->ConsoleCommand(TEXT("quit"));}return; }
                }
                else if (CaptureKind==12)
                { const int32 Count=RavenSenescentCaptureEnemyCount(GetWorld());UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_COLD_CAMP_CAPTURE_NPC phase=on count=%d"),Count);if(Count!=0){if(IsValid(PC)){PC->ConsoleCommand(TEXT("quit"));}return;} }
                // Opt-in nonshipping replay probe, immediately before the existing still.
                // No placement, meshes, material changes, or extra work in ordinary gameplay.
                if (CaptureKind==1 && FParse::Param(FCommandLine::Get(),TEXT("RavenDeadfallReplayCheck")))
                {
                    APawn* ReplayPawn=IsValid(PC)?PC->GetPawn():nullptr;
                    const UCameraComponent* ReplayCamera=ReplayPawn?ReplayPawn->FindComponentByClass<UCameraComponent>():nullptr;
                    int32 Width=0,Height=0;if(IsValid(PC)){PC->GetViewportSize(Width,Height);}
                    const bool bReady=UsedSeed==271828 && ReplayCamera && Width>0 && Height>0;
                    int32 Hits=0,Eligible=0,SameInstance=0;UInstancedStaticMeshComponent* First=nullptr;int32 FirstItem=INDEX_NONE;
                    if(bReady)
                    {
                        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_CD_REPLAY_VIEW seed=%d viewport=%dx%d pawn=%s camera=%s cameraRotation=%s control=%s"),UsedSeed,Width,Height,*ReplayPawn->GetActorLocation().ToString(),*ReplayCamera->GetComponentLocation().ToString(),*ReplayCamera->GetComponentRotation().ToString(),*PC->GetControlRotation().ToString());
                        // Screen coordinates sampled from the actual accepted CB seed271828 ordinary kind1 PNG.
                        // Probe broad log body and visible splinters; log every hit, including exclusions.
                        const FIntPoint Pixels[]={FIntPoint(710,655),FIntPoint(760,660),FIntPoint(805,675),FIntPoint(865,680),FIntPoint(920,675),FIntPoint(975,675),FIntPoint(1040,680),FIntPoint(1110,685),FIntPoint(1180,690),FIntPoint(850,614),FIntPoint(905,620),FIntPoint(954,610)};
                        FCollisionObjectQueryParams Objects(ECC_WorldStatic);
                        FCollisionQueryParams Ray;Ray.AddIgnoredActor(ReplayPawn);Ray.bTraceComplex=true;Ray.bReturnFaceIndex=true;
                        for(int32 I=0;I<UE_ARRAY_COUNT(Pixels);++I)
                        {
                            const FIntPoint P=Pixels[I];FVector Origin,Direction;
                            if(!PC->DeprojectScreenPositionToWorld(P.X*Width/1920.f,P.Y*Height/1080.f,Origin,Direction))
                            {UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_CD_REPLAY_RAY probe=%d px=%d,%d deproject=0"),I,P.X,P.Y);continue;}
                            FHitResult Hit;
                            if(!GetWorld()->LineTraceSingleByObjectType(Hit,Origin,Origin+Direction*12000.f,Objects,Ray))
                            {UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_CD_REPLAY_RAY probe=%d px=%d,%d deproject=1 hit=0"),I,P.X,P.Y);continue;}
                            ++Hits;
                            UInstancedStaticMeshComponent* Part=Cast<UInstancedStaticMeshComponent>(Hit.GetComponent());
                            UStaticMesh* Mesh=Part?Part->GetStaticMesh():nullptr;
                            const FString Path=Mesh?Mesh->GetPathName():TEXT("none");
                            const bool bDeadfall=Path==TEXT("/Game/Ravenwood/ForestFloor/Meshes/SM_Fallen_Spruce_Rootplate.SM_Fallen_Spruce_Rootplate") ||
                                Path==TEXT("/Game/Ravenwood/ForestFloor/Meshes/SM_Fallen_Pine_Splintered.SM_Fallen_Pine_Splintered") ||
                                Path==TEXT("/Game/Ravenwood/ForestFloor/Meshes/SM_Fallen_Deadwood_Forks.SM_Fallen_Deadwood_Forks") ||
                                Path==TEXT("/Game/Ravenwood/ScanProps/Meshes/SM_Scan_Fallen_01.SM_Scan_Fallen_01");
                            const UBodySetup* Body=Mesh?Mesh->GetBodySetup():nullptr;
                            const bool bComplex=Body && Body->CollisionTraceFlag==CTF_UseComplexAsSimple;
                            int32 Section=INDEX_NONE,Slot=INDEX_NONE,Matches=0;
                            UMaterialInterface* Material=nullptr;
                            FTransform Actual;
                            const bool bInstance=Part && Hit.Item>=0 && Part->GetInstanceTransform(Hit.Item,Actual,true);
                            if(Part && Hit.FaceIndex>=0 && bComplex)
                            {
                                Material=Part->GetMaterialFromCollisionFaceIndex(Hit.FaceIndex,Section);
                                if(Material){for(int32 S=0;S<Part->GetNumMaterials();++S){if(Part->GetMaterial(S)==Material){Slot=S;++Matches;}}}
                            }
                            const bool bProof=bDeadfall && bComplex && bInstance && Hit.FaceIndex>=0 && Section>=0 && Matches==1 && Material;
                            if(bProof){++Eligible;if(!First){First=Part;FirstItem=Hit.Item;}if(First==Part && FirstItem==Hit.Item){++SameInstance;}}
                            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_CD_REPLAY_RAY probe=%d px=%d,%d deproject=1 hit=1 mesh=%s component=%s actor=%s item=%d face=%d section=%d slot=%d slotMatches=%d mat=%s complex=%d instance=%d eligible=%d hitPoint=%s instanceLocation=%s"),
                                I,P.X,P.Y,*Path,*GetNameSafe(Hit.GetComponent()),*GetNameSafe(Hit.GetActor()),Hit.Item,Hit.FaceIndex,Section,Slot,Matches,Material?*Material->GetPathName():TEXT("none"),bComplex?1:0,bInstance?1:0,bProof?1:0,*Hit.ImpactPoint.ToString(),bInstance?*Actual.GetLocation().ToString():TEXT("none"));
                        }
                    }
                    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_CD_REPLAY_RESULT seed=%d ready=%d hits=%d eligible=%d sameInstance=%d pass=%d"),UsedSeed,bReady?1:0,Hits,Eligible,SameInstance,bReady&&Eligible>=3&&SameInstance>=3?1:0);
                }
                if(CaptureKind==13)
                {const int32 Count=RavenSenescentCaptureEnemyCount(GetWorld());UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SPLIT_LIMB_CAPTURE_NPC phase=on count=%d"),Count);if(Count!=0){if(IsValid(PC)){PC->ConsoleCommand(TEXT("quit"));}return;}}
                if(FParse::Param(FCommandLine::Get(),TEXT("RavenNearBeamCheck")) && IsValid(PC) &&
                    (CaptureKind==13||CaptureKind==1||CaptureKind==3||CaptureKind==10))
                {
                    APawn* ProbePawn=PC->GetPawn();
                    const UCameraComponent* Camera=ProbePawn?ProbePawn->FindComponentByClass<UCameraComponent>():nullptr;
                    int32 W=0,H=0;PC->GetViewportSize(W,H);
                    if(Camera&&W>0&&H>0)
                    {
                        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_CE_DEPTH_VIEW kind=%d seed=%d viewport=%dx%d camera=%s rotation=%s"),CaptureKind,UsedSeed,W,H,*Camera->GetComponentLocation().ToString(),*Camera->GetComponentRotation().ToString());
                        const FIntPoint Pixels[]={FIntPoint(800,340),FIntPoint(960,340),FIntPoint(1120,340),FIntPoint(800,500),FIntPoint(960,500),FIntPoint(1120,500),
                            FIntPoint(800,680),FIntPoint(960,680),FIntPoint(1120,680),FIntPoint(800,850),FIntPoint(960,850),FIntPoint(1120,850)};
                        FCollisionQueryParams Ray;Ray.AddIgnoredActor(ProbePawn);Ray.bTraceComplex=true;Ray.bReturnFaceIndex=true;
                        FCollisionObjectQueryParams Objects(ECC_WorldStatic);
                        for(int32 I=0;I<UE_ARRAY_COUNT(Pixels);++I)
                        {
                            const FIntPoint P=Pixels[I];FVector Origin,Direction;FHitResult Hit;
                            if(!PC->DeprojectScreenPositionToWorld(P.X*W/1920.f,P.Y*H/1080.f,Origin,Direction)||
                                !GetWorld()->LineTraceSingleByObjectType(Hit,Origin,Origin+Direction*5000.f,Objects,Ray))
                            {UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_CE_DEPTH kind=%d probe=%d px=%d,%d hit=0"),CaptureKind,I,P.X,P.Y);continue;}
                            const double D=FVector::Dist(Camera->GetComponentLocation(),Hit.ImpactPoint);
                            const UPrimitiveComponent* Primitive=Hit.GetComponent();
                            const UInstancedStaticMeshComponent* Inst=Cast<UInstancedStaticMeshComponent>(Primitive);
                            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_CE_DEPTH kind=%d probe=%d px=%d,%d hit=1 cm=%.3f band=%s component=%s mesh=%s item=%d face=%d point=%s"),CaptureKind,I,P.X,P.Y,D,
                                D<=280?TEXT("near"):D<350?TEXT("transition"):D>=450?TEXT("far"):TEXT("boundary"),*GetNameSafe(Primitive),
                                Inst?*GetNameSafe(Inst->GetStaticMesh()):TEXT("none"),Hit.Item,Hit.FaceIndex,*Hit.ImpactPoint.ToString());
                        }
                    }
                }
                FScreenshotRequest::RequestScreenshot(BaseName + TEXT("_On.png"), false, false);
            }), 3.0f, false);
            GetWorld()->GetTimerManager().SetTimer(Dark, FTimerDelegate::CreateWeakLambda(Flashlight, [Flashlight]()
            {
                Flashlight->SetOn(false);
            }), 5.0f, false);
            GetWorld()->GetTimerManager().SetTimer(Off, FTimerDelegate::CreateWeakLambda(this, [this,BaseName,CaptureKind,PC]()
            {
                if (CaptureKind==11)
                {
                    const int32 Count=RavenSenescentCaptureEnemyCount(GetWorld());
                    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SENESCENT_CAPTURE_NPC phase=off count=%d"),Count);
                    if(Count!=0) { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE enemy isolation failed off"));if(IsValid(PC)){PC->ConsoleCommand(TEXT("quit"));}return; }
                }
                else if (CaptureKind==12)
                { const int32 Count=RavenSenescentCaptureEnemyCount(GetWorld());UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_COLD_CAMP_CAPTURE_NPC phase=off count=%d"),Count);if(Count!=0){if(IsValid(PC)){PC->ConsoleCommand(TEXT("quit"));}return;} }
                if(CaptureKind==13)
                {const int32 Count=RavenSenescentCaptureEnemyCount(GetWorld());UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SPLIT_LIMB_CAPTURE_NPC phase=off count=%d"),Count);if(Count!=0){if(IsValid(PC)){PC->ConsoleCommand(TEXT("quit"));}return;}}
                FScreenshotRequest::RequestScreenshot(BaseName + TEXT("_Off.png"), false, false);
            }), 8.0f, false);
            GetWorld()->GetTimerManager().SetTimer(Exit, FTimerDelegate::CreateWeakLambda(PC, [PC,Inventory,Flashlight]()
            {
                if(FParse::Param(FCommandLine::Get(),TEXT("RavenNearBeamLifecycleCheck")) && IsValid(Inventory)&&IsValid(Flashlight))
                {
                    int32 LightSlot=INDEX_NONE,EmptySlot=INDEX_NONE;
                    for(int32 I=0;I<Inventory->GetSlots().Num();++I)
                    {
                        if(Inventory->GetSlots()[I].Item==Flashlight){LightSlot=I;}
                        else if(!Inventory->GetSlots()[I].Item&&EmptySlot==INDEX_NONE){EmptySlot=I;}
                    }
                    const bool bStowed=LightSlot!=INDEX_NONE&&EmptySlot!=INDEX_NONE&&Inventory->SelectSlot(EmptySlot)&&!Flashlight->IsHeld()&&!Flashlight->HasWorkingHeldBeam();
                    const bool bEquipped=bStowed&&Inventory->SelectSlot(LightSlot)&&Flashlight->IsHeld();
                    if(bEquipped){Flashlight->SetOn(true);}
                    const bool bWorking=bEquipped&&Flashlight->HasWorkingHeldBeam();
                    if(bEquipped){Flashlight->SetOn(false);}
                    const bool bOff=bEquipped&&!Flashlight->HasWorkingHeldBeam();
                    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_CE_LIFECYCLE emptySlot=%d lightSlot=%d stowed=%d equipped=%d working=%d off=%d pass=%d"),EmptySlot,LightSlot,bStowed?1:0,bEquipped?1:0,bWorking?1:0,bOff?1:0,bStowed&&bEquipped&&bWorking&&bOff?1:0);
                }
                PC->ConsoleCommand(TEXT("quit"));
            }), 11.0f, false);
        }), 2.0f, false);
    }
#endif

    // The blank map has no authored PlayerStart. Ensure the initial capsule is above
    // the new thin terrain surface after the local controller has possessed its pawn.
    GetWorld()->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this, [this]()
    {
        APlayerController* Controller = GetWorld()->GetFirstPlayerController();
        APawn* Pawn = Controller ? Controller->GetPawn() : nullptr;
        if (!Pawn) { return; }
        FVector Position = Pawn->GetActorLocation();
        const FVector Delta = Position - GetActorLocation();
        if (Delta.SizeSquared2D() > FMath::Square(160.0)) { return; }
        const double SafeZ = GetActorLocation().Z + GroundHeightAt(FVector2D(Delta.X, Delta.Y))
            + Pawn->GetSimpleCollisionHalfHeight() + 2.0;
        if (Position.Z < SafeZ)
        {
            Position.Z = SafeZ;
            Pawn->SetActorLocation(Position, false, nullptr, ETeleportType::TeleportPhysics);
        }
    }));

	UE_LOG(LogTemp, Log, TEXT("Forest: готово, деревьев %d"), TreeSpots.Num());
}

void AForestGenerator::ApplyNightAtmosphere()
{
    UWorld* World = GetWorld();
    if (!World)
    {
        return;
    }

    // The dedicated forest level has no baked lighting or daytime sky.
    for (TActorIterator<ADirectionalLight> It(World); It; ++It)
    {
        It->GetLightComponent()->SetVisibility(false);
    }
    for (TActorIterator<ASkyLight> It(World); It; ++It)
    {
        It->GetLightComponent()->SetVisibility(false);
    }
    for (TActorIterator<AActor> It(World); It; ++It)
    {
        const FString Name = It->GetName() + It->GetClass()->GetName();
        if (Name.Contains(TEXT("SkySphere")) || Name.Contains(TEXT("Sky_Sphere"))
            || Name.Contains(TEXT("SkyAtmosphere")) || Name.Contains(TEXT("VolumetricCloud")))
        {
            It->SetActorHiddenInGame(true);
        }
    }

    const bool bLegacyAtmosphere = UseReferenceBaseline() || FParse::Param(FCommandLine::Get(), TEXT("RavenLegacyNightAtmosphere"));
    if (ADirectionalLight* Moon = World->SpawnActor<ADirectionalLight>(
        FVector::ZeroVector, FRotator(-52.0f, -23.0f, 0.0f)))
    {
        ULightComponent* Light = Moon->GetLightComponent();
        Light->SetMobility(EComponentMobility::Movable);
        Light->SetIntensity(UseReferenceBaseline() ? MoonLightIntensity : 1.86f);
        Light->SetLightColor(FLinearColor(0.65f, 0.76f, 1.0f));
        Light->SetVolumetricScatteringIntensity(UseReferenceBaseline() ? 0.62f : 0.52f);
        Light->SetCastShadows(true);
        // Keep full nearby moon shadows; avoid spending cascades beyond visible forest.
        if (!UseReferenceBaseline() && !FParse::Param(FCommandLine::Get(), TEXT("RavenFullQuality")))
        {
            if (UDirectionalLightComponent* Directional = Cast<UDirectionalLightComponent>(Light))
            {
                Directional->SetDynamicShadowDistanceMovableLight(10000.0f);
                // Measured on RTX 4060: two CSM cascades instead of the default four
                // reduced ShadowDepths substantially. Keep the same shadow distance;
                // the flashlight and all nearby shadow casters remain enabled.
                Directional->SetDynamicShadowCascades(2);
                // Same 100 m / two-cascade coverage, slightly smaller CSM atlas.
                // The 1536 setting saved GPU shadow cost on SM5 while preserving
                // the observed night scene. Do not raise a lower player setting;
                // this does not change local flashlight shadow maps or VSM.
                if (!FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyCSMResolution")))
                {
                    if (IConsoleVariable* CSMResolution=IConsoleManager::Get().FindConsoleVariable(TEXT("r.Shadow.MaxCSMResolution")))
                    {
                        const int32 Previous=CSMResolution->GetInt();
                        if (Previous>1536) { CSMResolution->Set(1536,ECVF_SetByGameSetting); }
                        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_PERF moonCSMResolution=%d previous=%d"),CSMResolution->GetInt(),Previous);
                    }
                }
                UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_PERF moonShadowCascades=%d distanceCm=10000"), Directional->DynamicShadowCascades);
            }
        }
    }

    // Very low diffuse sky irradiance lets unlit foliage and trunks retain a blue-grey
    // silhouette. Only the single moon casts directional shadows; no local fill lamps
    // or continuous reflection capture. The cubemap is the engine's own sky template.
    if (!UseReferenceBaseline())
    {
        float Fill = bLegacyAtmosphere ? 0.15f : 0.28f;
        FParse::Value(FCommandLine::Get(), TEXT("RavenSkyFill="), Fill);
        Fill = FMath::Clamp(Fill, 0.0f, bLegacyAtmosphere ? 0.15f : 0.50f);
        if (Fill > 0.0f)
        {
            UTextureCube* Cube = LoadObject<UTextureCube>(nullptr,
                TEXT("/Engine/MapTemplates/Sky/DaylightAmbientCubemap.DaylightAmbientCubemap"));
            if (Cube)
            {
                if (ASkyLight* Sky = World->SpawnActor<ASkyLight>(Center, FRotator::ZeroRotator))
                {
                    USkyLightComponent* SkyComp = Sky->GetLightComponent();
                    SkyComp->SetMobility(EComponentMobility::Movable);
                    SkyComp->SetRealTimeCapture(false);
                    SkyComp->SourceType = SLS_SpecifiedCubemap;
                    SkyComp->SetCubemap(Cube);
                    SkyComp->SetLightColor(bLegacyAtmosphere ? FLinearColor(0.42f, 0.61f, 1.0f) : FLinearColor(0.58f, 0.74f, 0.94f));
                    SkyComp->SetIntensity(Fill);
                    SkyComp->SetCastShadows(false);
                    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_SKY_FILL intensity=%.3f staticCubemap=1"), Fill);
                }
            }
            else { UE_LOG(LogTemp, Warning, TEXT("RAVENWOOD_SKY_FILL engine cubemap unavailable")); }
        }
    }

    // Canopy shadows come from a single cold moon; no suspended spot cones.

    AExponentialHeightFog* Fog = nullptr;
    for (TActorIterator<AExponentialHeightFog> It(World); It; ++It)
    {
        Fog = *It;
        break;
    }
    if (!Fog)
    {
        Fog = World->SpawnActor<AExponentialHeightFog>(Center, FRotator::ZeroRotator);
    }
    if (Fog)
    {
        UExponentialHeightFogComponent* Component = Fog->GetComponent();
        Component->SetFogDensity(NightFogDensity);
        // Lift the cold distant haze, not the nearby ground or flashlight intensity.
        float Glow = UseReferenceBaseline() ? 1.0f : bLegacyAtmosphere ? 2.8f : 5.0f;
        FParse::Value(FCommandLine::Get(), TEXT("RavenFogGlow="), Glow);
        Glow = FMath::Clamp(Glow, 0.7f, bLegacyAtmosphere ? 5.0f : 8.0f);
        Component->SetFogInscatteringColor(bLegacyAtmosphere ? FLinearColor(0.0009f * Glow, 0.00160f * Glow, 0.00385f * Glow, 1.0f) : FLinearColor(0.0021f * Glow, 0.0032f * Glow, 0.0040f * Glow, 1.0f));
        Component->SetFogHeightFalloff(0.18f);
        Component->SetFogMaxOpacity(0.79f);
        Component->SetStartDistance(95.0f);
        Component->SetVolumetricFog(true);
        Component->SetVolumetricFogDistance(UseReferenceBaseline() ? 5100.0f : 6450.0f);
        Component->SetVolumetricFogStartDistance(125.0f);
        Component->SetVolumetricFogNearFadeInDistance(255.0f);
        Component->SetVolumetricFogExtinctionScale(1.65f);
        Component->SetVolumetricFogScatteringDistribution(0.24f);
        Component->SetVolumetricFogAlbedo(FColor(148, 173, 192));
        Component->SetVolumetricFogEmissive(UseReferenceBaseline()
            ? FLinearColor(0.00072f, 0.0015f, 0.0030f) : bLegacyAtmosphere ? FLinearColor(0.00140f * Glow, 0.00310f * Glow, 0.00710f * Glow, 1.0f) : FLinearColor(0.0042f * Glow, 0.0064f * Glow, 0.0080f * Glow, 1.0f));
        if (IConsoleVariable* FogEnabled = IConsoleManager::Get().FindConsoleVariable(TEXT("r.VolumetricFog")))
        {
            FogEnabled->Set(1, ECVF_SetByGameSetting);
        }
        if (!UseReferenceBaseline() && !FParse::Param(FCommandLine::Get(), TEXT("RavenFullQuality")))
        {
            // Keep the volumetric distance, extinction, colour and depth slices unchanged.
            // Increase only an excessively fine XY froxel grid for smoother GPU frame times.
            if (IConsoleVariable* FogGrid = IConsoleManager::Get().FindConsoleVariable(TEXT("r.VolumetricFog.GridPixelSize")))
            {
                const int32 Current = FogGrid->GetInt();
                if (Current > 0 && Current < 12) { FogGrid->Set(12, ECVF_SetByGameSetting); }
                UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_PERF fogGridPixelSize=%d previous=%d"), FogGrid->GetInt(), Current);
            }
        }
        UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_FOG_GLOW multiplier=%.2f"), Glow);
        UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_VOLUME enabled=1 distanceCm=%.0f fogDensity=%.3f"),
            UseReferenceBaseline() ? 5100.0f : 6450.0f, NightFogDensity);
    }

    // The local fog renderer has a spherical maximum-axis scale, not ellipsoids.
    // Preserve the same three actors and global height fog; reshape only their low layers.
    const int32 MistSeed=Rng.GetInitialSeed();
    const bool bLowMist=!UseReferenceBaseline() && !FParse::Param(FCommandLine::Get(),TEXT("RavenNoLowMist"));
    const FVector2D Hollow = HabitatCenter(3, MistSeed);
    IConsoleVariable* StartCVar=IConsoleManager::Get().FindConsoleVariable(TEXT("r.LocalFogVolume.GlobalStartDistance"));
    const IConsoleVariable* VoxelCVar=IConsoleManager::Get().FindConsoleVariable(TEXT("r.LocalFogVolume.RenderIntoVolumetricFog"));
    const float PreviousMistStart=StartCVar?StartCVar->GetFloat():-1.0f;
    bool bOtherLocalFog=false;
    for (TActorIterator<ALocalFogVolume> It(World); It; ++It) { bOtherLocalFog=true; break; }
    // Respect explicit different settings and authored fog; shorten the stock 10m
    // cutoff to 4.5m only for this empty generated forest. No global EHF changes.
    if (bLowMist && World->WorldType == EWorldType::Game && StartCVar && !bOtherLocalFog && FMath::IsNearlyEqual(PreviousMistStart,1000.0f))
    {
        StartCVar->Set(450.0f, ECVF_SetByGameSetting);
    }
    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_LOW_MIST mode=%d localStart=%.1f previous=%.1f voxel=%d otherLocal=%d"),
        bLowMist,StartCVar?StartCVar->GetFloat():-1.0f,PreviousMistStart,VoxelCVar?VoxelCVar->GetInt():-1,bOtherLocalFog);
    int32 FogPockets = 0;
    for (int32 J = 0; J < 3; ++J)
    {
        const float Phase = J * 2.0f * PI / 3.0f;
        const FVector2D P = bLowMist ? RavenLowMistSite(J,MistSeed,[this](const FVector2D& XY){return GroundHeightAt(XY);})
            : Hollow + FVector2D(FMath::Cos(Phase), FMath::Sin(Phase)) * 840.0;
        const double MistGroundZ=GroundHeightAt(P);
        const FVector At = GetActorLocation() + FVector(P.X, P.Y, MistGroundZ + (bLowMist?20.0:70.0));
        if (ALocalFogVolume* Mist = World->SpawnActor<ALocalFogVolume>(At, FRotator::ZeroRotator))
        {
            static constexpr float RadiusScale[]={1.90f,2.10f,1.70f};
            static constexpr float Radial[]={0.40f,0.46f,0.35f};
            static constexpr float HeightDensity[]={0.25f,0.31f,0.23f};
            Mist->SetActorScale3D(bLowMist?FVector(RadiusScale[J]):FVector(2.4f,2.4f,0.76f));
            ULocalFogVolumeComponent* Comp = Mist->GetComponent();
            Comp->SetRadialFogExtinction(bLowMist?Radial[J]:UseReferenceBaseline()?0.205f:0.268f);
            Comp->SetHeightFogExtinction(bLowMist?HeightDensity[J]:UseReferenceBaseline()?0.145f:0.171f);
            // Falloff UI*0.01 in unit-sphere space; at radius 9.5m, 1000 = e-fold 95cm.
            Comp->SetHeightFogFalloff(bLowMist?1000.0f:2300.0f);
            Comp->SetFogStartDistance(bLowMist?450.0f:115.0f);
            Comp->SetFogAlbedo(bLowMist?FLinearColor(0.34f,0.41f,0.49f):FLinearColor(0.25f,0.34f,0.51f));
            Comp->SetFogEmissive(bLowMist?FLinearColor(0.00025f,0.00043f,0.00070f):FLinearColor(0.00050f,0.00095f,0.00205f));
            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_LOW_MIST_POCKET mode=%d index=%d xy=%s ground=%.2f centerZ=%.2f radius=%.1f"),
                bLowMist,J,*P.ToString(),MistGroundZ,At.Z,bLowMist?RadiusScale[J]*500.0f:1200.0f);
            ++FogPockets;
        }
    }
    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_LOW_FOG pockets=%d"), FogPockets);
    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_NIGHT moon=%.4f fog=%.4f"), UseReferenceBaseline() ? MoonLightIntensity : 1.86f, NightFogDensity);
}

UMaterialInterface* AForestGenerator::MakePlainMaterial(const FLinearColor& Color)
{
	UMaterialInterface* BaseMaterial = LoadObject<UMaterialInterface>(nullptr,
		TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	if (!BaseMaterial)
	{
		return nullptr;
	}

	UMaterialInstanceDynamic* Material = UMaterialInstanceDynamic::Create(BaseMaterial, this);
	if (!Material)
	{
		return nullptr;
	}

	Material->SetVectorParameterValue(TEXT("Color"), Color);
	PlainMaterials.Add(Material);
	return Material;
}

UInstancedStaticMeshComponent* AForestGenerator::CreateBatch(const TCHAR* Name, UStaticMesh* Mesh,
	UMaterialInterface* Material, bool bBlocksMovement, bool bBlocksShots, bool bHierarchical)
{
	if (!Mesh)
	{
		return nullptr;
	}

	UInstancedStaticMeshComponent* Batch = bHierarchical
        ? static_cast<UInstancedStaticMeshComponent*>(NewObject<UHierarchicalInstancedStaticMeshComponent>(this, Name))
        : NewObject<UInstancedStaticMeshComponent>(this, Name);
    if (UHierarchicalInstancedStaticMeshComponent* Hierarchy = Cast<UHierarchicalInstancedStaticMeshComponent>(Batch))
    {
        Hierarchy->bAutoRebuildTreeOnInstanceChanges = false;
        Hierarchy->SetCanEverAffectNavigation(false);
    }
	if (!Batch)
	{
		return nullptr;
	}

	Batch->SetMobility(EComponentMobility::Movable);
	Batch->SetupAttachment(RootComponent);
	Batch->RegisterComponent();
	Batch->AttachToComponent(RootComponent, FAttachmentTransformRules::KeepRelativeTransform);

	Batch->SetStaticMesh(Mesh);
	if (Material)
	{
		Batch->SetMaterial(0, Material);
	}

	if (bBlocksMovement)
	{
		Batch->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		Batch->SetCollisionObjectType(ECC_WorldStatic);
		Batch->SetCollisionResponseToAllChannels(ECR_Block);
	}
	else if (bBlocksShots)
	{
		// Крона не мешает ходить, но останавливает выстрелы
		Batch->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		Batch->SetCollisionObjectType(ECC_WorldStatic);
		Batch->SetCollisionResponseToAllChannels(ECR_Ignore);
		Batch->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	}
	else
	{
		Batch->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}

	Batch->SetGenerateOverlapEvents(false);

	Batches.Add(Batch);
	return Batch;
}

// Read-only audio query; does not add collision to the water or change forest RNG.
RavenForestAudio::FSurfaceSample AForestGenerator::SampleForestAudio(const FVector& WorldFoot) const
{
    using namespace RavenForestAudio;
    FSurfaceSample Result;
    if (UseReferenceBaseline()) { return Result; }
    const FVector Local = WorldFoot - GetActorLocation();
    const FVector2D P(Local.X, Local.Y);
    const auto WaterDepth = [&WorldFoot](UProceduralMeshComponent* Water) -> float
    {
        if (!IsValid(Water) || !Water->IsRegistered()) { return 0.0f; }
        const FBox Bounds = Water->Bounds.GetBox();
        if (WorldFoot.X < Bounds.Min.X || WorldFoot.X > Bounds.Max.X ||
            WorldFoot.Y < Bounds.Min.Y || WorldFoot.Y > Bounds.Max.Y ||
            WorldFoot.Z > Bounds.Max.Z + 0.5 || WorldFoot.Z < Bounds.Min.Z - 110.0) { return 0.0f; }
        const FProcMeshSection* Section = Water->GetProcMeshSection(0);
        if (!Section) { return 0.0f; }
        const FVector Point = Water->GetComponentTransform().InverseTransformPosition(WorldFoot);
        const auto Cross2 = [](const FVector& A, const FVector& B, const FVector& Q)
        {
            return (B.X-A.X)*(Q.Y-A.Y)-(B.Y-A.Y)*(Q.X-A.X);
        };
        const auto& V = Section->ProcVertexBuffer;
        const auto& Indices = Section->ProcIndexBuffer;
        for (int32 I=0; I+2<Indices.Num(); I+=3)
        {
            const FVector& A=V[Indices[I]].Position;
            const FVector& B=V[Indices[I+1]].Position;
            const FVector& C=V[Indices[I+2]].Position;
            const double Area = Cross2(A,B,C);
            if (FMath::Abs(Area) < 0.001) { continue; }
            const double AB=Cross2(A,B,Point), BC=Cross2(B,C,Point), CA=Cross2(C,A,Point);
            if ((AB>=-0.01 && BC>=-0.01 && CA>=-0.01) || (AB<=0.01 && BC<=0.01 && CA<=0.01))
            {
                // Both rendered near and streamed surfaces are flat, horizontal planes.
                // Compare actual floor hit to that surface; a log above it stays dry.
                return static_cast<float>(FMath::Max(0.0, A.Z - Point.Z));
            }
        }
        return 0.0f;
    };
    float Depth=0.0f;
    for (const TWeakObjectPtr<UProceduralMeshComponent>& W : AudioNearWaterMeshes)
    {
        Depth=FMath::Max(Depth, WaterDepth(W.Get()));
    }
    if (const FStreamTile* Tile = StreamTiles.Find(ForestTile(P)))
    {
        for (const TWeakObjectPtr<UActorComponent>& Part : Tile->Parts)
        {
            UProceduralMeshComponent* Water = Cast<UProceduralMeshComponent>(Part.Get());
            if (Water && Water->ComponentHasTag(FName(TEXT("RavenStreamWater"))))
            {
                Depth=FMath::Max(Depth, WaterDepth(Water));
            }
        }
    }
    if (Depth > 1.5f)
    {
        Result.Surface = ESurface::ShallowWater;
        Result.WaterDepthCm = Depth;
        return Result;
    }
    // A cabin floor, crossing log or large object above the terrain should not rustle like grass.
    if (Local.Z - GroundHeightAt(P) > 36.0) { return Result; }
    const int32 LayoutSeed = Rng.GetInitialSeed();
    const bool bInitial = P.SizeSquared() < FMath::Square(static_cast<double>(ForestRadius));
    const ERavenwoodHabitat Zone = bInitial ? HabitatAt(P, LayoutSeed) : DistantHabitatAt(P, LayoutSeed);
    if (Depth > 0.0f || Zone == ERavenwoodHabitat::WetHollow) { Result.Surface = ESurface::DampSoil; }
    else if (Zone == ERavenwoodHabitat::RockyBank) { Result.Surface = ESurface::Stone; }
    // Non-colliding grass blades cannot give movement HitResults. Estimate soft brushing
    // using the SAME habitat and tall-field signals as placement, not extra overlap actors.
    // It is a density cue, not a claim of per-blade detection.
    if (P.SizeSquared() < FMath::Square(210.0) || IsReliefTile(P)) { return Result; }
    const float Open = MeadowOpenness(P, LayoutSeed);
    const float Patch = FMath::PerlinNoise2D(P/230.0 + FVector2D(32.7,18.3));
    if (IsHighField(P, LayoutSeed) && Open > 0.38f)
    {
        Result.Foliage = FMath::Clamp(0.68f + Patch*0.49f, 0.45f, 1.0f);
    }
    else
    {
        const float Base = Zone == ERavenwoodHabitat::WetHollow ? 0.55f :
            Zone == ERavenwoodHabitat::SpruceThicket ? 0.38f :
            Zone == ERavenwoodHabitat::PineRidge ? 0.23f : 0.08f;
        Result.Foliage = FMath::Clamp(Base + Patch*0.7f + Open*0.15f, 0.0f, 0.76f);
    }
    return Result;
}

bool AForestGenerator::IsReliefTile(const FVector2D& Position) const
{
    constexpr float TileSize = 800.0f;
    const FIntPoint Key(FMath::FloorToInt(Position.X / TileSize), FMath::FloorToInt(Position.Y / TileSize));
    if (ReliefTiles.Contains(Key) || CarvedRelief.Contains(Key)) { return true; }
    if (FMath::Max(FMath::Abs(Position.X), FMath::Abs(Position.Y)) > 14400.0 && !UseReferenceBaseline())
    {
        const FStreamWetPocket& Pocket = StreamWetPocket(Rng.GetInitialSeed(), ForestTile(Position), GroundZ,
            [this](const FVector2D& P) { return RawGroundHeight(P); });
        // Leave water free of tall plants, roots and trunks; reeds can grow at the rim.
        return WetPocketRadius(Pocket, Position) < 0.78f;
    }
    return false;
}

float AForestGenerator::RawGroundHeight(const FVector2D& Position) const
{
    const int32 Current = Rng.GetInitialSeed();
    const FVector2D Bias((Current % 1427) * 31.7, ((Current / 1427) % 1471) * 37.4);
    const FVector2D P = Position + Bias;
    const FVector2D W = P + 410.0 * FVector2D(
        FMath::PerlinNoise2D(P / 3100.0 + FVector2D(59.3, 43.1)),
        FMath::PerlinNoise2D(P / 2900.0 + FVector2D(-31.8, 24.7)));
    const float Hills = 490.0f * FMath::PerlinNoise2D(W / 5150.0)
        + 175.0f * FMath::PerlinNoise2D(W / 2250.0 + FVector2D(17.2, 45.1));
    const float Mounds = 44.0f * FMath::PerlinNoise2D(P / 510.0 + FVector2D(11.9, 3.8))
        + 20.0f * FMath::PerlinNoise2D(P / 220.0 + FVector2D(-45.4, -13.1));
    const float SafeSpawnBlend = FMath::SmoothStep(320.0f, 1450.0f, static_cast<float>(Position.Size()));
    return GroundZ + (Hills + Mounds + HabitatHeight(Position, Current)) * SafeSpawnBlend;
}

float AForestGenerator::GroundHeightAt(const FVector2D& Position) const
{
    constexpr float TileSize = 800.0f;
    const FIntPoint Tile(FMath::FloorToInt(Position.X / TileSize), FMath::FloorToInt(Position.Y / TileSize));
    const float Raw = RawGroundHeight(Position);
    // Relief keys are created only within the legacy terrain. Outside that area
    // and its 345 cm influence margin, skip all empty hash map queries.
    const bool bWithinReliefInfluence = FMath::Abs(Position.X) <= LegacyTerrainHalfWidth + 346.0 &&
        FMath::Abs(Position.Y) <= LegacyTerrainHalfWidth + 346.0;
    float Weight = 0.0f;
    float Target = Raw;
    // Only the neighbouring tiles whose 345 cm influence reaches this point can contribute.
    // Conservative 1 cm margin retains the original boundary/tie behaviour.
    const FVector2D Within = Position - FVector2D(Tile.X * TileSize, Tile.Y * TileSize);
    const int32 MinX = Tile.X - (Within.X < 346.0 ? 1 : 0);
    const int32 MaxX = Tile.X + (Within.X > 454.0 ? 1 : 0);
    const int32 MinY = Tile.Y - (Within.Y < 346.0 ? 1 : 0);
    const int32 MaxY = Tile.Y + (Within.Y > 454.0 ? 1 : 0);
    for (int32 X = MinX; bWithinReliefInfluence && X <= MaxX; ++X)
    {
        for (int32 Y = MinY; Y <= MaxY; ++Y)
        {
            if (const float* Anchor = ReliefTiles.Find(FIntPoint(X, Y)))
            {
                const FVector2D CenterXY((X + 0.5) * TileSize, (Y + 0.5) * TileSize);
                const FVector2D Delta = Position - CenterXY;
                const float Outside = FMath::Max(0.0f,
                    static_cast<float>(FMath::Max(FMath::Abs(Delta.X), FMath::Abs(Delta.Y))) - TileSize * 0.5f);
                const float Influence = 1.0f - FMath::SmoothStep(0.0f, 345.0f, Outside);
                if (Influence > Weight)
                {
                    Weight = Influence;
                    Target = *Anchor;
                }
            }
        }
    }
    float H = FMath::Lerp(Raw, Target, Weight);
    if (const FVector4* Shape = bWithinReliefInfluence ? CarvedRelief.Find(Tile) : nullptr)
    {
        const FVector2D Core((Tile.X+0.5)*TileSize, (Tile.Y+0.5)*TileSize);
        const FVector2D Delta = Position - Core;
        const double C = FMath::Cos(Shape->X), S = FMath::Sin(Shape->X);
        const double U = Delta.X*C+Delta.Y*S;
        const double V = -Delta.X*S+Delta.Y*C;
        const bool bGully = Shape->Y >= 2.0;
        const double Phase = Shape->W;
        const double Drift = bGully ? 44.0*FMath::Sin(V/107.0+Phase) : 14.0*FMath::Sin(V/87.0+Phase);
        const double A = (U-Drift + 14.0*FMath::Cos(Phase)) / (bGully ? 163.0 : 240.0);
        const double B = (V + 24.0*FMath::Sin(Phase)) / (bGully ? 315.0 : 226.0);
        const float L = static_cast<float>(FMath::Sqrt(A*A+B*B)) +
            0.13f * FMath::PerlinNoise2D(Delta/115.0 + FVector2D(Phase,23.5));
        const float Profile = 1.0f - FMath::SmoothStep(0.13f, 1.04f, L);
        const float CoreNoise = 12.0f * FMath::PerlinNoise2D(Delta/72.0+FVector2D(12.1,Phase));
        H -= (static_cast<float>(Shape->Z)+CoreNoise)*Profile;
    }
    if (FMath::Max(FMath::Abs(Position.X), FMath::Abs(Position.Y)) > 14400.0 && !UseReferenceBaseline())
    {
        const FStreamWetPocket& Pocket = StreamWetPocket(Rng.GetInitialSeed(), ForestTile(Position), GroundZ,
            [this](const FVector2D& P) { return RawGroundHeight(P); });
        const float R = WetPocketRadius(Pocket, Position);
        if (R < 1.16f)
        {
            const float Basin = Pocket.WaterZ + FMath::Lerp(-Pocket.Depth, 18.0f, FMath::SmoothStep(0.12f, 0.88f, R));
            H = FMath::Lerp(H, Basin, 1.0f - FMath::SmoothStep(0.87f, 1.16f, R));
        }
    }
    for (int32 Type = 0; Type < 2; ++Type)
    {
        const FNearLandmark& Site = NearLandmarks[Type];
        if (!Site.bFound || !Site.bGradeSeat) { continue; }
        const FVector L = Site.Placement.GetLocation();
        if ((Position - FVector2D(L.X, L.Y)).SizeSquared() > FMath::Square(1120.0)) { continue; }
        const FVector Local = Site.Placement.InverseTransformPositionNoScale(FVector(Position.X, Position.Y, L.Z));
        const double Edge = FMath::Max(FMath::Abs(Local.X) - (Type == 0 ? 380.0 : 235.0),
            FMath::Abs(Local.Y) - (Type == 0 ? 325.0 : 282.0));
        H = FMath::Lerp(H, static_cast<float>(L.Z + 2.0), static_cast<float>(1.0 - FMath::SmoothStep(30.0, 405.0, Edge)));
    }
    return H;
}

void AForestGenerator::BuildContouredSurface()
{
    TRACE_CPUPROFILER_EVENT_SCOPE(Ravenwood_BuildContouredSurface);
    UMaterialInterface* Material = UseReferenceBaseline() ? nullptr : LoadReferenceSoil();
    const bool bPhotoSoil = Material != nullptr;
    if (!Material) { Material = LoadObject<UMaterialInterface>(nullptr,
        TEXT("/Game/Ravenwood/ForestFloor/Materials/M_Forest_Ground_Blend.M_Forest_Ground_Blend")); }
    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_GROUND_MATERIAL %s"), *GetNameSafe(Material));
    if (!Material)
    {
        Material = LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Game/Ravenwood/ForestFloor/Materials/M_Floor_Humus.M_Floor_Humus"));
    }

    if (RavenEscape::IsEnabled()) { EscapeNearGround.Reset(); EscapeNearGroundMaterial=Material; }

    constexpr int32 Half = 15;
    constexpr int32 BlockWidth = 4;
    constexpr int32 Subdivisions = 12;
    constexpr float TileSize = 800.0f;
    constexpr float Step = TileSize / Subdivisions;
    constexpr float GradientDelta = 16.0f;
    static const bool bSerialStart=FParse::Param(FCommandLine::Get(),TEXT("RavenSerialStartTerrain"));
    static const bool bTiming=FParse::Param(FCommandLine::Get(),TEXT("RavenTerrainTiming"));
    double TotalSampleMs=0.0, TotalMeshMs=0.0;
    uint32 TerrainCRC=0;
    int32 ChunkCount = 0;
    float MinZ = GroundZ;
    float MaxZ = GroundZ;
    FVector2D Highest = FVector2D::ZeroVector;
    for (int32 BX = -Half; BX < Half; BX += BlockWidth)
    {
        for (int32 BY = -Half; BY < Half; BY += BlockWidth)
        {
            TArray<FVector> Vertices;
            TArray<int32> Indices;
            TArray<FVector> Normals;
            TArray<FVector2D> UVs;
            TArray<FLinearColor> Colors;
            TArray<FProcMeshTangent> Tangents;
            TArray<FIntPoint> Tiles;
            Tiles.Reserve(BlockWidth*BlockWidth);
            for (int32 TX=BX; TX<FMath::Min(BX+BlockWidth,Half); ++TX)
            {
                for (int32 TY=BY; TY<FMath::Min(BY+BlockWidth,Half); ++TY)
                {
                    if (!ReliefTiles.Contains(FIntPoint(TX,TY))) { Tiles.Add(FIntPoint(TX,TY)); }
                }
            }
            if (Tiles.IsEmpty()) { continue; }
            constexpr int32 TileVertexCount=(Subdivisions+1)*(Subdivisions+1);
            constexpr int32 TileIndexCount=Subdivisions*Subdivisions*6;
            const int32 VertexCapacity=Tiles.Num()*TileVertexCount;
            Vertices.SetNum(VertexCapacity); Normals.SetNum(VertexCapacity); UVs.SetNum(VertexCapacity);
            Colors.SetNum(VertexCapacity); Tangents.SetNum(VertexCapacity);
            Indices.SetNumUninitialized(Tiles.Num()*TileIndexCount);
            const double SampleStart=bTiming ? FPlatformTime::Seconds() : 0.0;
            const auto SampleTile = [&](int32 TI)
            {
                const int32 TX=Tiles[TI].X, TY=Tiles[TI].Y;
                const int32 Start=TI*TileVertexCount;
                const bool bCarved=CarvedRelief.Contains(Tiles[TI]);
                for (int32 VY=0; VY<=Subdivisions; ++VY)
                {
                    for (int32 VX=0; VX<=Subdivisions; ++VX)
                    {
                        const FVector2D P(TX*TileSize+VX*Step,TY*TileSize+VY*Step);
                        const float Z=GroundHeightAt(P);
                        const float DX=(GroundHeightAt(P+FVector2D(GradientDelta,0))-
                            GroundHeightAt(P-FVector2D(GradientDelta,0)))/(2*GradientDelta);
                        const float DY=(GroundHeightAt(P+FVector2D(0,GradientDelta))-
                            GroundHeightAt(P-FVector2D(0,GradientDelta)))/(2*GradientDelta);
                        const float Patches=SampleWeatheredForestFloor(P,DX,DY);
                        const ERavenwoodHabitat Skin=HabitatAt(P,Rng.GetInitialSeed());
                        const float Tint=bPhotoSoil ?
                            (Skin==ERavenwoodHabitat::WetHollow ? -0.17f :
                             Skin==ERavenwoodHabitat::RockyBank ? 0.12f :
                             Skin==ERavenwoodHabitat::PineRidge ? 0.10f : -0.12f) :
                            (Skin==ERavenwoodHabitat::WetHollow ? 0.19f :
                             Skin==ERavenwoodHabitat::RockyBank ? 0.095f :
                             Skin==ERavenwoodHabitat::PineRidge ? -0.15f : -0.07f);
                        const float Border=static_cast<float>(FMath::Max(FMath::Abs(P.X),FMath::Abs(P.Y)));
                        const float HabitatFade=1.0f-FMath::SmoothStep(8500.0f,11950.0f,Border);
                        const float Exposed=bCarved ? 0.32f*FMath::SmoothStep(2.0f,90.0f,RawGroundHeight(P)-Z) : 0.0f;
                        const float Earth=FMath::SmoothStep(0.26f,0.78f,
                            FMath::Clamp(Patches+HabitatFade*(bPhotoSoil ? Tint : -Tint)+Exposed,0.0f,1.0f));
                        const int32 A=Start+VY*(Subdivisions+1)+VX;
                        Vertices[A]=FVector(P.X,P.Y,Z);
                        Normals[A]=FVector(-DX,-DY,1.0).GetSafeNormal();
                        Tangents[A]=ForestSoilTangent(DX,DY);
                        UVs[A]=ForestSoilUV(P,Z);
                        Colors[A]=FLinearColor(Earth,Earth,Earth,1.0f);
                        if (VX<Subdivisions && VY<Subdivisions)
                        {
                            const int32 B=A+1,C=A+Subdivisions+1,D=C+1;
                            const int32 Dest=TI*TileIndexCount+(VY*Subdivisions+VX)*6;
                            Indices[Dest]=A; Indices[Dest+1]=C; Indices[Dest+2]=B;
                            Indices[Dest+3]=B; Indices[Dest+4]=C; Indices[Dest+5]=D;
                        }
                    }
                }
            };
            // No UObject creation or mutation on the worker threads. Tile order and
            // min/max reduction retain the old ordering, including ties at the peak.
            ParallelFor(TEXT("RavenwoodInitialTerrainTiles"),Tiles.Num(),2,SampleTile,
                bSerialStart ? EParallelForFlags::ForceSingleThread : EParallelForFlags::None);
            for (const FVector& V : Vertices)
            {
                const float Z=static_cast<float>(V.Z);
                MinZ=FMath::Min(MinZ,Z);
                if (Z>MaxZ) { MaxZ=Z; Highest=FVector2D(V.X,V.Y); }
            }
            if (bTiming)
            {
                TotalSampleMs+=(FPlatformTime::Seconds()-SampleStart)*1000.0;
                TerrainCRC=FCrc::MemCrc32(Vertices.GetData(),Vertices.Num()*sizeof(FVector),TerrainCRC);
                TerrainCRC=FCrc::MemCrc32(Normals.GetData(),Normals.Num()*sizeof(FVector),TerrainCRC);
                TerrainCRC=FCrc::MemCrc32(UVs.GetData(),UVs.Num()*sizeof(FVector2D),TerrainCRC);
                TerrainCRC=FCrc::MemCrc32(Colors.GetData(),Colors.Num()*sizeof(FLinearColor),TerrainCRC);
                TerrainCRC=FCrc::MemCrc32(Indices.GetData(),Indices.Num()*sizeof(int32),TerrainCRC);
            }
            const double MeshStart=bTiming ? FPlatformTime::Seconds() : 0.0;
            UProceduralMeshComponent* Patch = NewObject<UProceduralMeshComponent>(this);
            Patch->SetupAttachment(RootComponent);
            Patch->SetMobility(EComponentMobility::Movable);
            Patch->bUseComplexAsSimpleCollision = true;
            Patch->bUseAsyncCooking = false;
            Patch->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
            Patch->SetCollisionObjectType(ECC_WorldStatic);
            Patch->SetCollisionResponseToAllChannels(ECR_Block);
            Patch->SetGenerateOverlapEvents(false);
            Patch->SetCanEverAffectNavigation(false);
            Patch->SetMaterial(0, Material);
            Patch->RegisterComponent();
            Patch->CreateMeshSection_LinearColor(0, Vertices, Indices, Normals, UVs, Colors, Tangents, true);
            if (RavenEscape::IsEnabled()) { EscapeNearGround.Add(Patch); }
            if (bTiming) { TotalMeshMs+=(FPlatformTime::Seconds()-MeshStart)*1000.0; }
            ++ChunkCount;
        }
    }
    if (bTiming)
    {
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_START_TERRAIN serial=%d chunks=%d samplesMs=%.3f meshMs=%.3f crc=%08x"),
            bSerialStart ? 1 : 0,ChunkCount,TotalSampleMs,TotalMeshMs,TerrainCRC);
    }
    const FVector Peak = GetActorLocation() + FVector(Highest.X, Highest.Y, MaxZ);
    FHitResult Hit;
    const bool bPeakSolid = GetWorld()->LineTraceSingleByChannel(Hit,
        Peak + FVector(0,0,200), Peak - FVector(0,0,300), ECC_Pawn)
        && FMath::Abs(Hit.ImpactPoint.Z - Peak.Z) < 12.0;
    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_HILLS chunks=%d elevation=[%.0f, %.0f]cm peakCollision=%d"),
        ChunkCount, MinZ, MaxZ, bPeakSolid ? 1 : 0);
}

void AForestGenerator::BuildGround()
{
    struct FReliefSpec { const TCHAR* Name; float Width; };
    static const FReliefSpec Kinds[] = {
        { TEXT("SM_Terrain_Pit_RootHollow"), 660.0f },
        { TEXT("SM_Terrain_Pit_SlumpedBank"), 660.0f },
        { TEXT("SM_Terrain_Ditch_Washout"), 820.0f },
        { TEXT("SM_Terrain_Ditch_ErodedCurve"), 820.0f }
    };
    UInstancedStaticMeshComponent* Relief[UE_ARRAY_COUNT(Kinds)] = {};
    for (int32 I = 0; I < UE_ARRAY_COUNT(Kinds); ++I)
    {
        const FString Path = FString::Printf(TEXT("/Game/Ravenwood/ForestFloor/Meshes/%s.%s"), Kinds[I].Name, Kinds[I].Name);
        UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Path);
        const UBodySetup* Body = Mesh ? Mesh->GetBodySetup() : nullptr;
        if (Body && Body->CollisionTraceFlag == CTF_UseComplexAsSimple)
        {
            Relief[I] = CreateBatch(Kinds[I].Name, Mesh, nullptr, true, true);
        }
        else
        {
            UE_LOG(LogTemp, Warning, TEXT("RAVENWOOD relief mesh not usable for walking: %s"), Kinds[I].Name);
        }
    }

    constexpr float TileSize = 800.0f;

    constexpr int32 HalfTiles = 15;
    int32 PitCount = 0;
    int32 DitchCount = 0;
    TArray<FVector> CheckCenters;
    TArray<FVector> WetPools;
    struct FCut { FVector Center; FRotator Rotation; };
    TArray<FCut> NaturalCuts;
    const FVector2D Wet = HabitatCenter(3, Rng.GetInitialSeed());
    const FIntPoint WetTile(FMath::FloorToInt(Wet.X / TileSize), FMath::FloorToInt(Wet.Y / TileSize));
    FIntPoint NearRelief;
    switch (Rng.RandRange(0, 3))
    {
        case 0: NearRelief = FIntPoint(1, 0); break;
        case 1: NearRelief = FIntPoint(-2, 0); break;
        case 2: NearRelief = FIntPoint(0, 1); break;
        default: NearRelief = FIntPoint(0, -2); break;
    }
    for (int32 X = -HalfTiles; X < HalfTiles; ++X)
    {
        for (int32 Y = -HalfTiles; Y < HalfTiles; ++Y)
        {
            const FIntPoint Tile(X, Y);
            const FVector2D XY((X + 0.5f) * TileSize, (Y + 0.5f) * TileSize);
            const FVector Ground(XY.X, XY.Y, RawGroundHeight(XY));
            const float Radius = XY.Size();
            bool bTooClose = FMath::Max(FMath::Abs(X - NearRelief.X), FMath::Abs(Y - NearRelief.Y)) <= 1;
            for (int32 a = -1; a <= 1; ++a)
            {
                for (int32 b = -1; b <= 1; ++b)
                {
                    const FIntPoint Neighbor(X+a,Y+b);
                    bTooClose = bTooClose || ReliefTiles.Contains(Neighbor) || CarvedRelief.Contains(Neighbor);
                }
            }
            const bool bWetPreset = Tile == WetTile;
            bTooClose = bTooClose || FMath::Max(FMath::Abs(X - WetTile.X), FMath::Abs(Y - WetTile.Y)) <= 1;
            const bool bFeature = Tile == NearRelief || bWetPreset || (!bTooClose &&
                Radius > 1150.0f && Radius < ForestRadius * 0.91f && Rng.FRand() < 0.19f);
            if (bFeature)
            {
                const bool bWet = HabitatAt(XY, Rng.GetInitialSeed()) == ERavenwoodHabitat::WetHollow;
                const int32 Pick = (bWetPreset || (bWet && Rng.FRand() < 0.7f))
                    ? Rng.RandRange(2, 3) : Rng.RandRange(0, UE_ARRAY_COUNT(Kinds) - 1);
                if (Relief[Pick])
                {
                    const float Planar = TileSize / Kinds[Pick].Width;
                    const FRotator Rotation(0.0f, 90.0f * Rng.RandRange(0, 3), 0.0f);
                    const bool bNaturalCut = Pick >= 2 && bWet && !UseReferenceBaseline();
                    const bool bCarvedCut = !UseReferenceBaseline() && !bNaturalCut;
                    if (bNaturalCut) { NaturalCuts.Add({Ground, Rotation}); }
                    else if (bCarvedCut)
                    {
                        const uint32 H = HashCombineFast(static_cast<uint32>(Rng.GetInitialSeed()),GetTypeHash(Tile));
                        FRandomStream ShapeRandom(static_cast<int32>(H));
                        CarvedRelief.Add(Tile, FVector4(FMath::DegreesToRadians(Rotation.Yaw) + ShapeRandom.FRandRange(-0.49,0.49),
                            static_cast<double>(Pick), ShapeRandom.FRandRange(Pick < 2 ? 80.0 : 69.0, Pick < 2 ? 129.0 : 107.0),
                            ShapeRandom.FRandRange(0.0,2.0*PI)));
                    }
                    else { Relief[Pick]->AddInstance(FTransform(Rotation, Ground, FVector(Planar, Planar, 0.88f))); }
                    if (Pick >= 2 && bWet && (WetPools.Num() < 5 || bWetPreset))
                    {
                        WetPools.Add(Ground - FVector(0,0,bNaturalCut ? 39.0f : 64.0f));
                    }
                    if (!bCarvedCut) { ReliefTiles.Add(Tile, Ground.Z); }
                    CheckCenters.Add(Ground);
                    Pick < 2 ? ++PitCount : ++DitchCount;
                    continue;
                }
            }


        }
    }

    if (!UseReferenceBaseline()) { PlanNearLandmarks(); }
    BuildContouredSurface();
    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_TERRAIN_CARVING seamless=%d"), CarvedRelief.Num());

    // Wet channels have a water section; dry depressions are carried by the main ground mesh.
    UMaterialInterface* CutMaterial = UseReferenceBaseline() ? nullptr : LoadReferenceSoil();
    if (!CutMaterial) { CutMaterial = LoadObject<UMaterialInterface>(nullptr,
        TEXT("/Game/Ravenwood/ForestFloor/Materials/M_Forest_Ground_Blend.M_Forest_Ground_Blend")); }
    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_BANK_MATERIAL %s"), *GetNameSafe(CutMaterial));
    UInstancedStaticMeshComponent* StreamRocks[6] = {};
    for (int32 I = 0; I < UE_ARRAY_COUNT(StreamRocks) && !NaturalCuts.IsEmpty(); ++I)
    {
        const FString Name = FString::Printf(TEXT("SM_Scan_MossRock_%02d"), I + 1);
        const FString Path = FString::Printf(TEXT("/Game/Ravenwood/ScanProps/Meshes/%s.%s"), *Name, *Name);
        StreamRocks[I] = CreateBatch(*FString::Printf(TEXT("StreamPebbles%d"), I), LoadObject<UStaticMesh>(nullptr, *Path),
            nullptr, false, false);
    }
    UInstancedStaticMeshComponent* StreamFerns[4] = {};
    UInstancedStaticMeshComponent* StreamLogs = nullptr;
    if (!NaturalCuts.IsEmpty())
    {
        for (int32 I = 0; I < UE_ARRAY_COUNT(StreamFerns); ++I)
        {
            const FString Mesh = FString::Printf(TEXT("SM_Scan_Fern_%02d"), I + 1);
            const FString Path = FString::Printf(TEXT("/Game/Ravenwood/ScanProps/Meshes/%s.%s"), *Mesh, *Mesh);
            StreamFerns[I] = CreateBatch(*FString::Printf(TEXT("BankFerns%d"), I),
                LoadObject<UStaticMesh>(nullptr, *Path), nullptr, false, false);
        }
        UStaticMesh* Log = LoadObject<UStaticMesh>(nullptr,
            TEXT("/Game/Ravenwood/ScanProps/Meshes/SM_Scan_Fallen_01.SM_Scan_Fallen_01"));
        const UBodySetup* Body = Log ? Log->GetBodySetup() : nullptr;
        StreamLogs = CreateBatch(TEXT("RavenwoodBrookDeadfall"), Log, nullptr, Body && Body->CollisionTraceFlag == CTF_UseComplexAsSimple, false);
    }
    int32 FernsAtEdge = 0;
    int32 CrossingLogs = 0;
    FRandomStream StreamRng(Rng.GetInitialSeed() ^ 0x57831ae);
    FRandomStream BankRng(Rng.GetInitialSeed() ^ 0x61b37c1);
    for (const FCut& Cut : NaturalCuts)
    {
        const float Curve = StreamRng.FRandRange(-1.0f, 1.0f);
        const float Phase = StreamRng.FRandRange(-2.2f, 2.2f);
        auto Midline = [Curve, Phase](float Along)
        {
            return 82.0f * FMath::Sin(Along / 120.0f + Phase) + Curve * (Along * 0.25f + 32.0f);
        };
        auto Height = [Midline, Phase](float U, float V)
        {
            const float X = U - Midline(V);
            const float Width = 138.0f + 32.0f * FMath::Sin(V / 109.0f + Phase + 1.2f)
                + (X > 0.0f ? 13.0f : -10.0f);
            const float Edge = 1.0f - FMath::SmoothStep(260.0f, 399.0f, FMath::Max(FMath::Abs(U), FMath::Abs(V)));
            const float Bank = 1.0f - FMath::SmoothStep(18.0f, Width, FMath::Abs(X));
            const float Bed = 70.0f + 13.0f * FMath::Sin(V / 67.0f + Phase);
            const FVector2D P(U, V);
            const float Detail = 8.5f * FMath::PerlinNoise2D(P / 47.0 + FVector2D(19, -11))
                + 14.0f * FMath::PerlinNoise2D(P / 154.0 + FVector2D(Phase, 92));
            return Edge * (Detail - Bank * Bed);
        };
        constexpr int32 Grid = 52;
        constexpr float Step = 800.0f / Grid;
        TArray<FVector> V, N;
        TArray<FVector2D> UV;
        TArray<FLinearColor> C;
        TArray<FProcMeshTangent> T;
        TArray<int32> I;
        for (int32 Y = 0; Y <= Grid; ++Y)
        {
            for (int32 X = 0; X <= Grid; ++X)
            {
                const float U = X * Step - 400.0f, W = Y * Step - 400.0f;
                const float Z = Height(U, W);
                const FVector P = Cut.Center + Cut.Rotation.RotateVector(FVector(U, W, Z));
                const float DX = (Height(U+5, W) - Height(U-5, W)) / 10.0f;
                const float DY = (Height(U, W+5) - Height(U, W-5)) / 10.0f;
                const float Noise = FMath::PerlinNoise2D(FVector2D(P.X, P.Y) / 88.0);
                const float NearChannel = 1.0f - FMath::SmoothStep(42.0f, 176.0f, FMath::Abs(U-Midline(W)));
                const float Micro = FMath::PerlinNoise2D(FVector2D(P.X, P.Y) / 39.0 + FVector2D(38.1,-54.4));
                const float Earth = FMath::Clamp(0.21f - Z * 0.0065f + 0.30f * Noise + 0.19f * Micro + 0.45f * NearChannel, 0.0f, 1.0f);
                V.Add(P);
                N.Add(Cut.Rotation.RotateVector(FVector(-DX, -DY, 1).GetSafeNormal()));
                UV.Add(ForestSoilUV(FVector2D(P.X, P.Y), P.Z));
                C.Add(FLinearColor(Earth, Earth, Earth, 1));
                                const FVector BankNormal = N.Last();
                T.Add(ForestSoilTangent(-BankNormal.X / FMath::Max(0.01, BankNormal.Z),
                    -BankNormal.Y / FMath::Max(0.01, BankNormal.Z)));
                if (X < Grid && Y < Grid)
                {
                    const int32 A = Y * (Grid + 1) + X, B = A + 1, D = A + Grid + 1;
                    I.Append({A, D, B, B, D, D+1});
                }
            }
        }
        UProceduralMeshComponent* CutMesh = NewObject<UProceduralMeshComponent>(this);
        CutMesh->SetupAttachment(RootComponent);
        CutMesh->bUseComplexAsSimpleCollision = true;
        CutMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
        CutMesh->SetCollisionObjectType(ECC_WorldStatic);
        CutMesh->SetCollisionResponseToAllChannels(ECR_Block);
        CutMesh->SetGenerateOverlapEvents(false);
        CutMesh->SetCanEverAffectNavigation(false);
        CutMesh->SetMaterial(0, CutMaterial);
        CutMesh->RegisterComponent();
        CutMesh->CreateMeshSection_LinearColor(0, V, I, N, UV, C, T, true);

        // Soft fern clusters break the contour at a few patches, leaving bare wet soil elsewhere.
        for (int32 Cluster = 0; Cluster < 5; ++Cluster)
        {
            const int32 Bank = (Cluster % 2) ? 1 : -1;
            const float ClusterV = BankRng.FRandRange(-287, 270);
            const float ClusterU = BankRng.FRandRange(107, 182);
            const int32 Num = BankRng.RandRange(2, 4);
            for (int32 J = 0; J < Num; ++J)
            {
                const float W = ClusterV + BankRng.FRandRange(-24, 25);
                const float U = FMath::Clamp(Midline(W) + Bank * (ClusterU + BankRng.FRandRange(-24, 39)), -347.0f, 347.0f);
                const float Z = Height(U,W);
                const int32 Pick = BankRng.RandRange(0, UE_ARRAY_COUNT(StreamFerns) - 1);
                if (Z < -29.0f || !StreamFerns[Pick]) { continue; }
                const FVector At = Cut.Center + Cut.Rotation.RotateVector(FVector(U, W, Z - 2.0f));
                const float Scale = BankRng.FRandRange(0.39f, 0.91f);
                StreamFerns[Pick]->AddInstance(FTransform(FRotator(BankRng.FRandRange(-10,14), BankRng.FRandRange(0,360), BankRng.FRandRange(-11,11)),
                    At, FVector(Scale * 1.15f, Scale, Scale * 0.80f)));
                ++FernsAtEdge;
            }
        }
        if (StreamLogs && (CrossingLogs == 0 || BankRng.FRand() < 0.31f))
        {
            const float W = BankRng.FRandRange(65.0f, 190.0f);
            const float U = Midline(W);
            const float Left = Height(U - 145.0f, W - 38.0f);
            const float Right = Height(U + 145.0f, W + 38.0f);
            const float Pitch = FMath::RadiansToDegrees(FMath::Atan2(Right - Left, 290.0f));
            const FVector At = Cut.Center + Cut.Rotation.RotateVector(FVector(U, W, 0.5f * (Left + Right) - 6.0f));
            const float Yaw = Cut.Rotation.Yaw + BankRng.FRandRange(11, 33);
            StreamLogs->AddInstance(FTransform(FRotator(Pitch, Yaw, BankRng.FRandRange(-9, 9)), At,
                FVector(BankRng.FRandRange(0.61f, 0.78f), 0.78f, 0.86f)));
            ++CrossingLogs;
        }

        // Stones are clustered unevenly at the water's edge; most are partly buried.
        for (int32 Group = 0; Group < 5; ++Group)
        {
            const float Along = StreamRng.FRandRange(-285.0f, 285.0f);
            const int32 Side = StreamRng.RandRange(0, 1) == 0 ? -1 : 1;
            const int32 Count = StreamRng.RandRange(2, 5);
            for (int32 Stone = 0; Stone < Count; ++Stone)
            {
                const int32 Pick = StreamRng.RandRange(0, UE_ARRAY_COUNT(StreamRocks)-1);
                const float W = Along + StreamRng.FRandRange(-31, 31);
                const float U = Midline(W) + Side * StreamRng.FRandRange(46, 139);
                const float Scale = Stone == 0 ? StreamRng.FRandRange(0.39f, 0.72f) : StreamRng.FRandRange(0.10f, 0.36f);
                const FVector StoneAt = Cut.Center + Cut.Rotation.RotateVector(FVector(U, W, Height(U,W) - 7.0f * Scale));
                if (StreamRocks[Pick]) {
                    StreamRocks[Pick]->AddInstance(FTransform(FRotator(StreamRng.FRandRange(-15,15), StreamRng.FRandRange(0,360), StreamRng.FRandRange(-14,14)),
                        StoneAt, FVector(Scale * StreamRng.FRandRange(0.9f, 1.3f), Scale, Scale * 0.83f)));
                }
            }
        }
    }
    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_WET_TERRAIN organicCuts=%d bankFerns=%d crossingLogs=%d"),
        NaturalCuts.Num(), FernsAtEdge, CrossingLogs);

    int32 WaterPatches = 0;
    for (const FVector& Pool : WetPools)
    {
        UMaterialInterface* WaterCandidate = UseReferenceBaseline() ? nullptr : LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Game/Ravenwood/ForestFloor/Materials/M_Raven_ShallowWater.M_Raven_ShallowWater"));
#if WITH_EDITOR
        if (WaterPatches == 0 && WaterCandidate && !WaterCandidate->IsComplete())
        {
            WaterCandidate->EnsureIsComplete();
        }
#endif
        UMaterialInterface* WaterSurface = WaterCandidate && WaterCandidate->IsComplete() ? WaterCandidate : LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Game/StarterContent/Materials/M_Water_Lake.M_Water_Lake"));
        if (WaterPatches == 0) { UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_WATER_SURFACE ready=%d"), WaterCandidate && WaterCandidate == WaterSurface); }
        if (!WaterSurface) { break; }
        constexpr int32 Grid = 22;
        constexpr float Step = 31.0f;
        struct FWaterSample { FVector Local; float Depth; };
        FWaterSample Samples[Grid + 1][Grid + 1];
        for (int32 Y = 0; Y <= Grid; ++Y)
        {
            for (int32 X = 0; X <= Grid; ++X)
            {
                const FVector Vertex(Pool.X + (X - Grid * 0.5f) * Step,
                    Pool.Y + (Y - Grid * 0.5f) * Step, Pool.Z);
                const FVector W = GetActorLocation() + Vertex;
                FHitResult Hit;
                const bool bFound = GetWorld()->LineTraceSingleByChannel(Hit,
                    W + FVector(0,0,320), W - FVector(0,0,320), ECC_Pawn);
                Samples[Y][X] = {Vertex, bFound ? static_cast<float>(W.Z - Hit.ImpactPoint.Z) : -1.0f};
            }
        }
        TArray<FVector> V;
        TArray<FVector> N;
        TArray<FVector2D> UV;
        TArray<FLinearColor> C;
        TArray<FProcMeshTangent> T;
        TArray<int32> I;
        for (int32 Y = 0; Y < Grid; ++Y)
        {
            for (int32 X = 0; X < Grid; ++X)
            {
                const FWaterSample P[] = {Samples[Y][X], Samples[Y + 1][X],
                    Samples[Y + 1][X + 1], Samples[Y][X + 1]};
                TArray<FWaterSample, TInlineAllocator<8>> Polygon;
                for (int32 J = 0; J < 4; ++J)
                {
                    const FWaterSample A0 = P[J];
                    const FWaterSample A1 = P[(J + 1) % 4];
                    if (A0.Depth > 0) { Polygon.Add(A0); }
                    if ((A0.Depth > 0) != (A1.Depth > 0))
                    {
                        const float Alpha = A0.Depth / (A0.Depth - A1.Depth);
                        Polygon.Add({FMath::Lerp(A0.Local, A1.Local, Alpha), 0.0f});
                    }
                }
                if (Polygon.Num() < 3) { continue; }
                const int32 Base = V.Num();
                for (const FWaterSample& P0 : Polygon)
                {
                    V.Add(P0.Local);
                    UV.Add(FVector2D(P0.Local.X, P0.Local.Y) / 440.0);
                    N.Add(FVector::UpVector);
                    const float Depth = FMath::Clamp(P0.Depth / 50.0f, 0.0f, 1.0f);
                    C.Add(FLinearColor(Depth, Depth, Depth, 1.0f));
                    T.Add(FProcMeshTangent(1,0,0));
                }
                for (int32 J = 1; J + 1 < Polygon.Num(); ++J)
                {
                    I.Append({Base, Base + J, Base + J + 1});
                }
            }
        }
        if (V.IsEmpty()) { continue; }
        UProceduralMeshComponent* PoolMesh = NewObject<UProceduralMeshComponent>(this);
        PoolMesh->SetupAttachment(RootComponent);
        PoolMesh->SetMobility(EComponentMobility::Movable);
        PoolMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        PoolMesh->SetCanEverAffectNavigation(false);
        PoolMesh->SetCastShadow(false);
        PoolMesh->SetMaterial(0, WaterSurface);
        PoolMesh->RegisterComponent();
        PoolMesh->CreateMeshSection_LinearColor(0, V, I, N, UV, C, T, false);
        AudioNearWaterMeshes.Add(PoolMesh);
        if (WaterCandidate && WaterCandidate != WaterSurface)
        {
            // Keep the original dark water visible while shaders finish, never show the grid fallback.
            PlainMaterials.Add(UMaterialInstanceDynamic::Create(WaterCandidate, this));
            const TWeakObjectPtr<UMaterialInterface> Pending(WaterCandidate);
            for (float Delay : {2.0f, 6.0f, 18.0f, 45.0f})
            {
                FTimerHandle Replace;
                GetWorld()->GetTimerManager().SetTimer(Replace, FTimerDelegate::CreateWeakLambda(PoolMesh, [PoolMesh, Pending]()
                {
                    if (UMaterialInterface* Ready = Pending.Get(); Ready && Ready->IsComplete() && PoolMesh->GetMaterial(0) != Ready)
                    {
                        PoolMesh->SetMaterial(0, Ready);
                    }
                }), Delay, false);
            }
        }
        ++WaterPatches;
    }
    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_WET_CHANNELS waterPatches=%d"), WaterPatches);

    int32 Walkable = 0;
    float Deepest = 0.0f;
    for (const FVector& Local : CheckCenters)
    {
        const FVector Site = GetActorLocation() + Local;
        float Lowest = 0.0f;
        for (const int32 X : {-1, 0, 1})
        {
            for (const int32 Y : {-1, 0, 1})
            {
                FHitResult Hit;
                const FVector Offset(X * 75.0f, Y * 75.0f, 0.0f);
                if (GetWorld()->LineTraceSingleByChannel(Hit, Site + Offset + FVector(0,0,180),
                    Site + Offset - FVector(0,0,250), ECC_Pawn))
                {
                    Lowest = FMath::Max(Lowest, static_cast<float>(Site.Z - Hit.ImpactPoint.Z));
                }
            }
        }
        if (Lowest > 35.0f) { ++Walkable; }
        Deepest = FMath::Max(Deepest, Lowest);
    }
    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_RELIEF pits=%d ditches=%d collisionVerified=%d maxDepthCm=%.0f"),
        PitCount, DitchCount, Walkable, Deepest);
}

void AForestGenerator::BuildForest()
{
    RootCaptureTargets.Reset();
    int32 RootCaptureKind=INDEX_NONE;
    const bool bCaptureRoots=FParse::Value(FCommandLine::Get(),TEXT("RavenCapture="),RootCaptureKind) && RootCaptureKind==6;
    static const bool bLegacyRootFlare=FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyRootFlare"));
	UStaticMesh* CylinderMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	UStaticMesh* ConeMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cone.Cone"));
	UStaticMesh* SphereMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	UMaterialInterface* BarkMaterial = LoadObject<UMaterialInterface>(nullptr,
		TEXT("/Game/StarterContent/Materials/M_Wood_Pine.M_Wood_Pine"));

	TrunkBatch = CreateBatch(TEXT("TrunkInstances"), CylinderMesh, BarkMaterial, true, true);

	// Кроны: плоские цвета, чтобы лес читался силуэтами
	FirBatchA = CreateBatch(TEXT("FirCanopyA"), ConeMesh,
		MakePlainMaterial(FLinearColor(0.028f, 0.075f, 0.032f)), false, true);
	FirBatchB = CreateBatch(TEXT("FirCanopyB"), ConeMesh,
		MakePlainMaterial(FLinearColor(0.045f, 0.095f, 0.040f)), false, true);
	LeafBatchA = CreateBatch(TEXT("LeafCanopyA"), SphereMesh,
		MakePlainMaterial(FLinearColor(0.055f, 0.110f, 0.030f)), false, true);
	LeafBatchB = CreateBatch(TEXT("LeafCanopyB"), SphereMesh,
		MakePlainMaterial(FLinearColor(0.080f, 0.135f, 0.028f)), false, true);

	// Деревья ставим по сетке со случайным смещением: равномерная плотность
	// без «дыр», но и без заметного порядка. Густая тайга даёт хоррор-ощущение.
    struct FTreeSpec { const TCHAR* Name; float Cumulative; float TrunkRadius; };
    static const FTreeSpec Specs[] = {
        { TEXT("SM_Raven_Pine_01"), 0.12f, 34.0f },
        { TEXT("SM_Raven_Pine_02"), 0.24f, 33.0f },
        { TEXT("SM_Shade_Spruce_01"), 0.49f, 32.0f },
        { TEXT("SM_Shade_Spruce_02"), 0.74f, 36.0f },
        { TEXT("SM_Shade_Fir_01"), 0.96f, 42.0f },
        { TEXT("SM_Dead_Snag_01"), 1.00f, 32.0f }
    };
    UInstancedStaticMeshComponent* Ravenwood[UE_ARRAY_COUNT(Specs)] = {};
    TArray<FTransform> InitialSpecies[UE_ARRAY_COUNT(Specs)];
    TArray<FTransform> InitialTrunks;
    StreamDampTrunk=nullptr;
    if (!UseReferenceBaseline() && !FParse::Param(FCommandLine::Get(),TEXT("RavenNoDampTrunk")))
    {
        const FString Package=TEXT("/Game/Ravenwood/ReferenceArt/DampTrunk_CB/M_CB_DampTrunk");
        if(FPackageName::DoesPackageExist(Package)){StreamDampTrunk=LoadObject<UMaterialInterface>(nullptr,*(Package+TEXT(".M_CB_DampTrunk")));}
    }
    int32 RavenwoodAssets = 0;
    int32 RavenwoodInstances = 0;
    int32 HabitatTrees[HabitatCount] = {};
    for (int32 Index = 0; Index < UE_ARRAY_COUNT(Specs); ++Index)
    {
        const FTreeSpec& Spec = Specs[Index];
        const FString Asset = FString::Printf(TEXT("/Game/Ravenwood/Meshes/%s.%s"), Spec.Name, Spec.Name);
        UStaticMesh* Mesh = nullptr;
        if (Index != UE_ARRAY_COUNT(Specs)-1 && !UseReferenceBaseline())
        {
            const FString Detail = FString::Printf(TEXT("/Game/Ravenwood/ReferenceArt/CanopiesLOD/%s_Canopy.%s_Canopy"), Spec.Name, Spec.Name);
            Mesh = LoadObject<UStaticMesh>(nullptr, *Detail);
            if (Mesh) { UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_CANOPY_VARIANT %s"), *Mesh->GetName()); }
        }
        if (!Mesh) { Mesh = LoadObject<UStaticMesh>(nullptr, *Asset); }
        Ravenwood[Index] = CreateBatch(Spec.Name, Mesh, nullptr, false, false, !UseReferenceBaseline());
        if (Ravenwood[Index] && StreamDampTrunk && RavenDampTrunkEligible(Mesh)) { Ravenwood[Index]->SetMaterial(0,StreamDampTrunk); }
        StreamTrees.Add(Mesh);
        if (Ravenwood[Index] && !UseReferenceBaseline()) { Ravenwood[Index]->SetCullDistances(5500, 7700); }
        if (Ravenwood[Index])
        {
            ++RavenwoodAssets;
        }
    }

    // Separate invisible collision proxies keep walking and tracing independent of needle cards.
    if (RavenwoodAssets == UE_ARRAY_COUNT(Specs) && TrunkBatch)
    {
        TrunkBatch->SetVisibility(false);
        TrunkBatch->SetCastShadow(false);
    }

    const bool bReferenceLook = !UseReferenceBaseline();
    StreamBrokenSnag=nullptr;
    if (bReferenceLook && !FParse::Param(FCommandLine::Get(),TEXT("RavenNoBrokenSnag")))
    {
        const FString Package=TEXT("/Game/Ravenwood/ReferenceArt/DeadSnags/SM_Dead_Snag_Broken_01");
        if (FPackageName::DoesPackageExist(Package))
        {
            StreamBrokenSnag=LoadObject<UStaticMesh>(nullptr,*(Package+TEXT(".SM_Dead_Snag_Broken_01")));
        }
    }
    StreamHookSnag=nullptr;
    if (StreamBrokenSnag && !FParse::Param(FCommandLine::Get(),TEXT("RavenNoHookSnag")))
    {
        const FString Package=TEXT("/Game/Ravenwood/ReferenceArt/DeadSnags/SM_Dead_Snag_Hook_01");
        if (FPackageName::DoesPackageExist(Package))
        { StreamHookSnag=LoadObject<UStaticMesh>(nullptr,*(Package+TEXT(".SM_Dead_Snag_Hook_01"))); }
    }
    FRandomStream RootRng(Rng.GetInitialSeed() ^ 0x34728a13);
    TArray<FVector> RootVerts, RootNormals;
    TArray<FVector2D> RootUV;
    TArray<int32> RootFaces;
    TArray<FProcMeshTangent> RootTangents;
    TArray<FLinearColor> RootColors;
    int32 RootCount = 0;

    // Asymmetric, tapered buttress roots with several bends. Only selected trunks
    // expose them; most roots disappear under needles or moss.
    auto AddRoot = [&](FVector2D P, float Radius, float Yaw, float Length, float Shape, bool bFork)
    {
        constexpr int32 Segments = 8, Sides = 7;
        const int32 First = RootVerts.Num();
        const float Breadth = RootRng.FRandRange(0.42f, 0.80f) * Radius;
        const float Rise = RootRng.FRandRange(0.8f, 1.65f) * Radius;
        const float OriginZ = GroundHeightAt(P);
        const float Flattening = FMath::Clamp(0.62f + 0.33f * Shape, 0.43f, 0.92f);
        float Noise[Segments + 1];
        for (float& N : Noise) { N = RootRng.FRandRange(-1, 1); }
        for (int32 K = 0; K <= Segments; ++K)
        {
            const float T = static_cast<float>(K) / Segments;
            const FVector2D Here = ExposedRootSpine(P, Yaw, Length, Shape, T);
            if (IsReliefTile(Here)) { break; }
            const FVector2D Axis = (ExposedRootSpine(P, Yaw, Length, Shape, FMath::Min(1.0f, T + 0.055f)) -
                ExposedRootSpine(P, Yaw, Length, Shape, FMath::Max(0.0f, T - 0.055f))).GetSafeNormal();
            const FVector2D Side(-Axis.Y, Axis.X);
            const float Ground = GroundHeightAt(Here);
            const float Rib = 1.0f + 0.16f * Noise[K] + 0.12f * FMath::Sin(21.0f * T + Yaw);
            const float Width = FMath::Max(0.34f, Breadth * FMath::Pow(1.0f - T, 1.12f)) * Rib;
            const float Above = Rise * (bFork ? 0.24f : 0.42f) * FMath::Pow(1.0f - T, 2.45f);
            const float Litter = Width * (0.07f + 0.32f * FMath::PerlinNoise2D(Here / 126.0 + FVector2D(17.3,25.9)));
            const float Bury = (3.4f + 3.8f * FMath::Abs(Shape)) * FMath::SmoothStep(0.51f, 1.0f, T);
            const float Z = FMath::Lerp(OriginZ, Ground, FMath::SmoothStep(0.0f, 0.28f, T)) + Above + Litter - Bury;
            for (int32 J = 0; J <= Sides; ++J)
            {
                const float A = (2 * PI * J) / Sides - 0.5f * PI;
                const float W = FMath::Cos(A), H = FMath::Sin(A);
                if (bLegacyRootFlare)
                {
                    const FVector2D Edge = Here + Side * (Width * W);
                    RootVerts.Add(FVector(Edge.X, Edge.Y, Z + H * Width * Flattening));
                    RootNormals.Add(FVector(Side.X * W, Side.Y * W, H / Flattening).GetSafeNormal());
                }
                else
                {
                    const FVector4 Profile=RootButtressProfile(W,H,T,Shape,Flattening);
                    const FVector2D Edge=Here+Side*(Width*Profile.X);
                    RootVerts.Add(FVector(Edge.X,Edge.Y,Z+Width*Profile.Y));
                    RootNormals.Add(FVector(Side.X*Profile.Z,Side.Y*Profile.Z,Profile.W).GetSafeNormal());
                }
                RootTangents.Add(FProcMeshTangent(FVector(Axis.X, Axis.Y, 0), false));
                RootUV.Add(FVector2D(T * Length / 105.0f + Yaw * 0.11f, J / static_cast<float>(Sides)));
                RootColors.Add(FLinearColor::White);
                if (K > 0 && J < Sides)
                {
                    const int32 F = First + (K - 1) * (Sides + 1) + J;
                    const int32 G = F + Sides + 1;
                    RootFaces.Append({F, G, F + 1, F + 1, G, G + 1});
                }
            }
        }
        if (RootVerts.Num() > First + Sides + 1) { ++RootCount; }
        if (bCaptureRoots && !bFork && RootVerts.Num()-First >= 5*(Sides+1))
        {
            const FVector2D Center=ExposedRootSpine(P,Yaw,Length,Shape,0.375f);
            RootCaptureTargets.Add(FVector4(Center.X,Center.Y,P.X,P.Y));
        }
    };
	auto PlantArea = [this, RavenwoodAssets, &RavenwoodInstances, &HabitatTrees, bReferenceLook, &RootRng, &AddRoot, &InitialSpecies, &InitialTrunks](float InnerRadius, float OuterRadius, float CellSize)
	{
		const int32 Cells = FMath::CeilToInt(OuterRadius / CellSize);

		for (int32 Ix = -Cells; Ix <= Cells; ++Ix)
		{
			for (int32 Iy = -Cells; Iy <= Cells; ++Iy)
			{
				const FVector2D CellCenter((static_cast<float>(Ix) + 0.5f) * CellSize,
					(static_cast<float>(Iy) + 0.5f) * CellSize);

				const float Distance = CellCenter.Size();
				if (Distance < InnerRadius || Distance > OuterRadius)
				{
					continue;
				}

				// Смещение внутри ячейки прячет регулярность сетки
				const FVector2D Jitter(Rng.FRandRange(-0.28f, 0.28f) * CellSize,
					Rng.FRandRange(-0.28f, 0.28f) * CellSize);
				const FVector2D Position = CellCenter + Jitter;
                if (Position.SizeSquared() < FMath::Square(ClearingRadius) ||
                    Position.SizeSquared() > FMath::Square(ForestRadius) || IsReliefTile(Position))
                {
                    continue;
                }

                // Irregular patches, not a lane or a directional trail.
                const float SeedPhase = static_cast<float>(Rng.GetInitialSeed() % 997) * 0.031f;
                const float Patch = FMath::Sin(Position.X * 0.00155f + SeedPhase) *
                    FMath::Sin(Position.Y * 0.00130f - SeedPhase * 0.7f);
                const ERavenwoodHabitat Zone = HabitatAt(Position, Rng.GetInitialSeed());
                const int32 ZoneIndex = static_cast<int32>(Zone);
                static constexpr float Density[] = {0.64f, 0.97f, 0.48f, 0.76f};
                const float Open = MeadowOpenness(Position, Rng.GetInitialSeed());
                if (Open >= 0.42f || Rng.FRand() > FMath::Clamp(Density[ZoneIndex] + 0.17f * Patch, 0.29f, 1.0f) * (1.0f - Open))
                {
                    continue;
                }

				TreeSpots.Add(Position);
				TreeRadii.Add(CellSize);

                int32 Variant = 0;
                // Favor dense crowns in thickets, sparse pine in the naturally thinner patches.
                const float Pick = Rng.FRand();
                static constexpr float Mix[HabitatCount][6] = {
                    {0.35f, 0.72f, 0.82f, 0.90f, 0.95f, 1.00f},
                    {0.03f, 0.10f, 0.44f, 0.78f, 0.96f, 1.00f},
                    {0.25f, 0.53f, 0.62f, 0.75f, 0.81f, 1.00f},
                    {0.09f, 0.21f, 0.40f, 0.60f, 0.90f, 1.00f}
                };
                while (Variant + 1 < UE_ARRAY_COUNT(Specs) && Pick > Mix[ZoneIndex][Variant])
                {
                    ++Variant;
                }
                if (RavenwoodAssets == UE_ARRAY_COUNT(Specs))
                {
                    const float Scale = Rng.FRandRange(0.77f, 1.12f) * (Zone == ERavenwoodHabitat::RockyBank ? 0.87f : Zone == ERavenwoodHabitat::SpruceThicket ? 1.08f : 1.0f);
                    const float Width = Rng.FRand() < 0.19f ? Rng.FRandRange(0.84f, 1.04f) : Rng.FRandRange(0.54f, 0.81f);
                    const FRotator Rotation(Rng.FRandRange(-1.0f, 1.0f), Rng.FRandRange(0.0f, 360.0f), Rng.FRandRange(-1.0f, 1.0f));
                    const float Burial = !bReferenceLook ? 5.0f : RootRng.FRandRange(27.0f, 52.0f);
                    const float TreeGround = GroundHeightAt(Position);
                    const FTransform Transform(Rotation, FVector(Position.X, Position.Y, TreeGround - Burial), FVector(Scale * Width, Scale * Width, Scale));
                    if (bReferenceLook && Position.SizeSquared() < FMath::Square(5750.0) &&
                        RootRng.FRand() < (Zone == ERavenwoodHabitat::WetHollow || Zone == ERavenwoodHabitat::RockyBank ? 0.35f : 0.19f))
                    {
                        const int32 N = RootRng.RandRange(2, 4);
                        const float Phase = RootRng.FRandRange(0.0f, 2.0f * PI);
                        const float Trunk = Specs[Variant].TrunkRadius * Scale * Width;
                        for (int32 J = 0; J < N; ++J)
                        {
                            const float Heading = Phase + 2.0f * PI * J / N + RootRng.FRandRange(-0.54f, 0.54f);
                            const float Length = Trunk * RootRng.FRandRange(2.4f, J == 0 ? 8.75f : 5.5f);
                            const float Bend = RootRng.FRandRange(-1.0f, 1.0f);
                            AddRoot(Position, Trunk, Heading, Length, Bend, false);
                            if (J == 0 && Length > 130.0f && RootRng.FRand() < 0.65f)
                            {
                                const FVector2D Fork = ExposedRootSpine(Position, Heading, Length, Bend, 0.31f);
                                AddRoot(Fork, Trunk * 0.61f, Heading + RootRng.FRandRange(0.25f, 0.81f) * (Bend > 0 ? -1 : 1),
                                    Length * RootRng.FRandRange(0.44f, 0.71f), -Bend, true);
                            }
                        }
                    }
                    InitialSpecies[Variant].Add(Transform);
                    if (TrunkBatch)
                    {
                        const float Radius = Specs[Variant].TrunkRadius * Scale * Width;
                        const float Height = 420.0f * Scale;
                        // Consume exactly the same random yaw at the original call site.
                        InitialTrunks.Emplace(FRotator(0.0f, Rng.FRandRange(0.0f, 360.0f), 0.0f),
                            FVector(Position.X, Position.Y, TreeGround + Height * 0.5f),
                            FVector(Radius / 50.0f, Radius / 50.0f, Height / 100.0f));
                    }
                    ++RavenwoodInstances;
                    ++HabitatTrees[ZoneIndex];
                }
                else if (Rng.FRand() < 0.62f)
                {
                    AddFir(Position, Rng);
                }
                else
                {
                    AddBroadleaf(Position, Rng);
                }
			}
		}
	};

	// Редкая зона у поляны и густая стена тайги дальше
	PlantArea(0.0f, ForestRadius, 345.0f);
    // Keep tree records, transforms, proxy geometry and all RNG consumption unchanged.
    // At most one extra near HISM, with existing snag transforms only.
    int32 BrokenCount=0;
    constexpr int32 DeadSpec=UE_ARRAY_COUNT(Specs)-1;
    const int32 SnagTotal=InitialSpecies[DeadSpec].Num();
    const bool bHookNear=StreamHookSnag && RavenHookNear(Rng.GetInitialSeed());
#if !UE_BUILD_SHIPPING
    const bool bHookQA=FParse::Param(FCommandLine::Get(),TEXT("RavenHookSnagCheck"));
    const uint32 HookBeforeCRC=bHookQA?RavenHookTransformCRC(InitialSpecies[DeadSpec]):0;
    const uint32 HookProxyCRC=bHookQA?RavenHookTransformCRC(InitialTrunks):0;
    int32 HookActualCount=0; FString HookActualMesh; uint32 HookBatchCRC=0; bool bHookActualNoCollision=false;
#endif
    if (StreamBrokenSnag && Ravenwood[DeadSpec] && SnagTotal>0)
    {
        TArray<FTransform> OldSnags, BrokenSnags;
        for (const FTransform& T:InitialSpecies[DeadSpec])
        {
            const FVector P=T.GetLocation();
            (RavenBrokenSnagPatch(FVector2D(P.X,P.Y),Rng.GetInitialSeed())?BrokenSnags:OldSnags).Add(T);
        }
        if (!BrokenSnags.IsEmpty())
        {
            UStaticMesh* BrokenVisual=bHookNear?StreamHookSnag.Get():StreamBrokenSnag.Get();
            if (UInstancedStaticMeshComponent* Broken=CreateBatch(bHookNear?TEXT("SM_Dead_Snag_Hook_01"):TEXT("SM_Dead_Snag_Broken_01"),BrokenVisual,nullptr,false,false,true))
            {
                Broken->SetCullDistances(5500,7700);
                Broken->SetCanEverAffectNavigation(false);
                Broken->AddInstances(BrokenSnags,false,false,false);
                if (auto* Hierarchy=Cast<UHierarchicalInstancedStaticMeshComponent>(Broken))
                {
                    Hierarchy->bAutoRebuildTreeOnInstanceChanges=true;
                    Hierarchy->BuildTreeIfOutdated(true,true);
                }
#if !UE_BUILD_SHIPPING
                if (bHookQA)
                {
                    HookActualCount=Broken->GetInstanceCount(); HookActualMesh=GetNameSafe(Broken->GetStaticMesh());
                    TArray<FTransform> Actual; for(int32 I=0;I<HookActualCount;++I){FTransform T;if(Broken->GetInstanceTransform(I,T,false)){Actual.Add(T);}}
                    HookBatchCRC=RavenHookTransformCRC(Actual);
                    bHookActualNoCollision=Broken->GetCollisionEnabled()==ECollisionEnabled::NoCollision;
                }
#endif
                BrokenCount=BrokenSnags.Num();
                InitialSpecies[DeadSpec]=MoveTemp(OldSnags);
            }
        }
    }
#if !UE_BUILD_SHIPPING
    if(FParse::Param(FCommandLine::Get(),TEXT("RavenBrokenSnagCheck")))
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_BROKEN_SNAG_NEAR old=%d broken=%d total=%d variant=%d"),SnagTotal-BrokenCount,BrokenCount,SnagTotal,StreamBrokenSnag?1:0);
    if(bHookQA) UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_HOOK_SNAG_NEAR seed=%d eligible=%d old=%d broken=%d hook=%d total=%d actual=%d asset=%s noCollision=%d sourceCRC=%08x proxyCRC=%08x actualBatchCRC=%08x"),Rng.GetInitialSeed(),RavenHookNear(Rng.GetInitialSeed())?1:0,SnagTotal-BrokenCount,bHookNear?0:BrokenCount,bHookNear?BrokenCount:0,SnagTotal,HookActualCount,*HookActualMesh,bHookActualNoCollision?1:0,HookBeforeCRC,HookProxyCRC,HookBatchCRC);
#endif
    for (int32 Index = 0; Index < UE_ARRAY_COUNT(Specs); ++Index)
    {
        if (!Ravenwood[Index] || InitialSpecies[Index].IsEmpty()) { continue; }
        Ravenwood[Index]->AddInstances(InitialSpecies[Index], false, false, false);
#if !UE_BUILD_SHIPPING
        RavenDampTrunkAudit(Ravenwood[Index],InitialSpecies[Index],0,0,Index,true,1,StreamDampTrunk);
#endif
        if (UHierarchicalInstancedStaticMeshComponent* Hierarchy = Cast<UHierarchicalInstancedStaticMeshComponent>(Ravenwood[Index]))
        {
            Hierarchy->bAutoRebuildTreeOnInstanceChanges = true;
            Hierarchy->BuildTreeIfOutdated(true, true);
        }
    }
    if (TrunkBatch && !InitialTrunks.IsEmpty())
    {
        TrunkBatch->AddInstances(InitialTrunks, false, false, true);
    }
    if (!RootFaces.IsEmpty())
    {
        UMaterialInterface* RootMaterial = LoadObject<UMaterialInterface>(nullptr,
            TEXT("/Game/Ravenwood/ForestFloor/Materials/M_Raven_DampRoots.M_Raven_DampRoots"));
        UProceduralMeshComponent* RootMesh = NewObject<UProceduralMeshComponent>(this);
        RootMesh->SetupAttachment(RootComponent);
        RootMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        RootMesh->SetCanEverAffectNavigation(false);
        RootMesh->SetMaterial(0, RootMaterial ? RootMaterial : BarkMaterial);
        RootMesh->RegisterComponent();
        RootMesh->CreateMeshSection_LinearColor(0, RootVerts, RootFaces, RootNormals, RootUV, RootColors, RootTangents, false);
    }
    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_ROOTS roots=%d triangles=%d"), RootCount, RootFaces.Num()/3);
    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_FOREST assets=%d instances=%d"), RavenwoodAssets, RavenwoodInstances);
    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_HABITATS pines=%d thicket=%d rock=%d hollow=%d"), HabitatTrees[0], HabitatTrees[1], HabitatTrees[2], HabitatTrees[3]);
}

void AForestGenerator::StartForestStreaming()
{
    StreamCollision = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
    StreamFern = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Ravenwood/ScanProps/Meshes/SM_Scan_Fern_02.SM_Scan_Fern_02"));
    StreamSenescentFern = LoadSenescentFern();
    StreamColdCampTrace = LoadColdCampTrace();
    StreamDAJuvenile = LoadRavenDAJuvenile();
    StreamEscapeNote=nullptr;StreamEscapeRadio=nullptr;
    if (RavenEscape::IsEnabled())
    { StreamEscapeNote=LoadEscapeProp(false);StreamEscapeRadio=LoadEscapeProp(true); }
    StreamRock = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Ravenwood/ScanProps/Meshes/SM_Scan_MossRock_02.SM_Scan_MossRock_02"));
    static const TCHAR* ShrubAssets[] = { TEXT("SM_Understory_Hazel"), TEXT("SM_Understory_Bramble"), TEXT("SM_Understory_Broadleaf") };
    for (const TCHAR* Name : ShrubAssets)
    {
        const FString Path = FString::Printf(TEXT("/Game/Ravenwood/ForestFloor/Meshes/%s.%s"), Name, Name);
        StreamShrubs.Add(LoadObject<UStaticMesh>(nullptr, *Path));
    }
    StreamDeadfall = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Ravenwood/ScanProps/Meshes/SM_Scan_Fallen_01.SM_Scan_Fallen_01"));

    StreamGround = LoadReferenceSoil();
    if (!StreamGround) { StreamGround = LoadObject<UMaterialInterface>(nullptr,
        TEXT("/Game/Ravenwood/ForestFloor/Materials/M_Forest_Ground_Blend.M_Forest_Ground_Blend")); }
    if (!StreamGround) { StreamGround = LoadObject<UMaterialInterface>(nullptr,
        TEXT("/Game/Ravenwood/ForestFloor/Materials/M_Floor_Humus.M_Floor_Humus")); }
    if (!StreamGrass) { StreamGrass = LoadObject<UMaterialInterface>(nullptr,
        TEXT("/Game/Ravenwood/ForestFloor/Materials/M_Raven_GrassFresh.M_Raven_GrassFresh")); }
    StreamDampRoots = LoadObject<UMaterialInterface>(nullptr,
        TEXT("/Game/Ravenwood/ForestFloor/Materials/M_Raven_DampRoots.M_Raven_DampRoots"));
    FTimerManagerTimerParameters StreamParameters;
    StreamParameters.bLoop = true;
    StreamParameters.bMaxOncePerFrame = true; // do not catch up several heavy tiles after a long frame
    StreamParameters.FirstDelay = 0.2f;
    GetWorld()->GetTimerManager().SetTimer(StreamTimer, this, &AForestGenerator::UpdateForestStreaming, 0.12f, StreamParameters);
    // Сюжетный домик охотника (в обычной игре; в QA-режимах -Raven* не включается).
    StartHunterCabinQuest();

#if !UE_BUILD_SHIPPING
    if (FParse::Param(FCommandLine::Get(), TEXT("RavenWetStreamCheck")) ||
        FParse::Param(FCommandLine::Get(), TEXT("RavenAudioWetWalk")))
    {
        FTimerHandle WetCheck;
        GetWorld()->GetTimerManager().SetTimer(WetCheck, FTimerDelegate::CreateWeakLambda(this, [this]()
        {
            APlayerController* PC = GetWorld()->GetFirstPlayerController();
            APawn* Player = PC ? PC->GetPawn() : nullptr;
            if (!Player) { return; }
            const int32 Seed = Rng.GetInitialSeed();
            FStreamWetPocket Best;
            double Nearest = TNumericLimits<double>::Max();
            for (int32 X=-18; X<=18; ++X) for (int32 Y=-18; Y<=18; ++Y)
            {
                const FStreamWetPocket Pocket = StreamWetPocket(Seed, FIntPoint(X,Y), GroundZ,
                    [this](const FVector2D& P) { return RawGroundHeight(P); });
                if (Pocket.bPresent && Pocket.Center.SizeSquared() < Nearest)
                { Best=Pocket; Nearest=Pocket.Center.SizeSquared(); }
            }
            if (!Best.bPresent)
            {
                UE_LOG(LogTemp, Warning, TEXT("RAVENWOOD_WET_STREAM_QA no pocket in search radius"));
                PC->ConsoleCommand(TEXT("quit")); return;
            }
            for (int32 X=-2; X<=2; ++X) for (int32 Y=-2; Y<=2; ++Y)
            {
                const FIntPoint K=Best.Tile+FIntPoint(X,Y);
                if (!StreamTiles.Contains(K)) { BuildStreamTile(K); }
            }
            const FVector Local(Best.Center.X,Best.Center.Y,GroundHeightAt(Best.Center));
            const FVector WorldAt=GetActorLocation()+Local;
            FHitResult Hit; FCollisionQueryParams Query; Query.AddIgnoredActor(Player);
            const bool bGround=GetWorld()->LineTraceSingleByChannel(Hit,WorldAt+FVector(0,0,320),
                WorldAt-FVector(0,0,320),ECC_Pawn,Query);
            int32 WaterTriangles=0;
            if (const FStreamTile* T=StreamTiles.Find(Best.Tile))
            {
                for (const TWeakObjectPtr<UActorComponent>& Part : T->Parts)
                {
                    if (UProceduralMeshComponent* Pool=Cast<UProceduralMeshComponent>(Part.Get());
                        Pool && Pool->ComponentHasTag(FName(TEXT("RavenStreamWater"))))
                    {
                        if (const FProcMeshSection* Section=Pool->GetProcMeshSection(0))
                        { WaterTriangles+=Section->ProcIndexBuffer.Num()/3; }
                    }
                }
            }
            UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_WET_STREAM_QA seed=%d tile=%d,%d distanceM=%.1f waterTriangles=%d ground=%d depthCm=%.1f zError=%.1f"),
                Seed,Best.Tile.X,Best.Tile.Y,FMath::Sqrt(Nearest)/100.0,WaterTriangles,bGround,
                Best.WaterZ-Local.Z,bGround?FMath::Abs(Hit.ImpactPoint.Z-WorldAt.Z):-1.0);
            // The additional audio fixture is opt-in. The original wet screenshot/check is unchanged.
            if (FParse::Param(FCommandLine::Get(), TEXT("RavenAudioWetWalk")))
            {
                ACharacter* Walker = Cast<ACharacter>(Player);
                UCharacterMovementComponent* Move = Walker ? Walker->GetCharacterMovement() : nullptr;
                if (!Move || WaterTriangles <= 0)
                {
                    UE_LOG(LogTemp, Warning, TEXT("RAVENWOOD_WET_AUDIO_WALK fail=no_character_or_water"));
                    PC->ConsoleCommand(TEXT("quit")); return;
                }
                // Select a real walkable transect through the same generated wet pocket.
                // Test its actual terrain hit and actual rendered water, never synthesize an audio surface.
                const FVector2D Cross(-Best.Axis.Y, Best.Axis.X);
                const double Extent = Best.RadiusU*1.14+200.0;
                FVector StartFloor, GoalFloor;
                int32 BestWet = 0;
                for (double Offset : {0.0, -65.0, 65.0, -110.0, 110.0})
                {
                    constexpr int32 Segments = 20;
                    int32 Wet = 0;
                    bool bSafe = true;
                    FVector First = FVector::ZeroVector, Last = FVector::ZeroVector;
                    for (int32 I=0; I<=Segments; ++I)
                    {
                        const FVector2D P = Best.Center + Cross*Offset + Best.Axis*FMath::Lerp(-Extent, Extent, I/double(Segments));
                        const FVector At = GetActorLocation()+FVector(P.X,P.Y,GroundHeightAt(P));
                        FHitResult Floor;
                        if (!GetWorld()->LineTraceSingleByChannel(Floor, At+FVector(0,0,180), At-FVector(0,0,180), ECC_Pawn, Query) ||
                            Floor.GetActor()!=this || Floor.ImpactNormal.Z<.76f || FMath::Abs(Floor.ImpactPoint.Z-At.Z)>12.0 ||
                            (I>0 && FMath::Abs(Floor.ImpactPoint.Z-Last.Z)>55.0))
                        { bSafe=false; break; }
                        const auto Surface=SampleForestAudio(Floor.ImpactPoint);
                        const bool bWater=Surface.Surface==RavenForestAudio::ESurface::ShallowWater && Surface.WaterDepthCm>1.5f;
                        if (bWater && (I==0 || I==Segments)) { bSafe=false; break; }
                        Wet+=bWater ? 1 : 0;
                        if (I==0) { First=Floor.ImpactPoint; }
                        Last=Floor.ImpactPoint;
                    }
                    if (bSafe && Wet>BestWet) { BestWet=Wet; StartFloor=First; GoalFloor=Last; }
                }
                if (BestWet<3)
                {
                    UE_LOG(LogTemp,Warning,TEXT("RAVENWOOD_WET_AUDIO_WALK fail=no_safe_crossing wetProbes=%d"),BestWet);
                    PC->ConsoleCommand(TEXT("quit")); return;
                }
                const FVector Direction=(GoalFloor-StartFloor).GetSafeNormal2D();
                const double Length=FVector::Dist2D(StartFloor,GoalFloor);
                Walker->SetActorLocation(StartFloor+FVector(0,0,Walker->GetSimpleCollisionHalfHeight()+8.0),false,nullptr,ETeleportType::TeleportPhysics);
                Move->StopMovementImmediately();
                Walker->ConsumeMovementInputVector();
                PC->SetControlRotation(Direction.Rotation()); PC->SetIgnoreMoveInput(true); PC->SetIgnoreLookInput(true);
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_WET_AUDIO_WALK plannedM=%.2f waterProbes=%d start=%s goal=%s"),Length/100.0,BestWet,*StartFloor.ToString(),*GoalFloor.ToString());
                const TWeakObjectPtr<AForestGenerator> WeakForest(this);
                const TWeakObjectPtr<ACharacter> WeakWalker(Walker);
                const TWeakObjectPtr<APlayerController> WeakPC(PC);
                FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda(
                    [WeakForest,WeakWalker,WeakPC,Direction,StartFloor,Length,
                    StartTime=GetWorld()->GetTimeSeconds(), StableSince=-1.0, WalkSince=-1.0,
                    LastPosition=FVector::ZeroVector, Travel=0.0, NextSample=0.0,
                    WetSamples=0, MaxDepth=0.0f](float) mutable
                    {
                        AForestGenerator* Forest=WeakForest.Get();
                        ACharacter* Character=WeakWalker.Get();
                        APlayerController* Control=WeakPC.Get();
                        if (!Forest || !Control || !Forest->GetWorld()) { return false; }
                        if (!Character || Control->GetPawn()!=Character || !Character->GetCharacterMovement())
                        { UE_LOG(LogTemp,Warning,TEXT("RAVENWOOD_WET_AUDIO_WALK fail=pawn_changed")); Control->ConsoleCommand(TEXT("quit")); return false; }
                        UCharacterMovementComponent* Movement=Character->GetCharacterMovement();
                        const double Now=Forest->GetWorld()->GetTimeSeconds();
                        const FVector Position=Character->GetActorLocation();
                        const bool bOnGround=Movement->IsMovingOnGround() && Movement->CurrentFloor.IsWalkableFloor() &&
                            Movement->CurrentFloor.HitResult.GetActor()==Forest;
                        if (WalkSince<0.0)
                        {
                            if (bOnGround && Character->GetVelocity().Size2D()<20.0)
                            { if (StableSince<0.0) { StableSince=Now; } }
                            else { StableSince=-1.0; }
                            if (StableSince>=0.0 && Now-StableSince>=0.55)
                            { WalkSince=Now; LastPosition=Position; UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_WET_AUDIO_WALK start settled=1")); }
                            else if (Now-StartTime>5.0)
                            { UE_LOG(LogTemp,Warning,TEXT("RAVENWOOD_WET_AUDIO_WALK fail=floor_not_stable")); Control->ConsoleCommand(TEXT("quit")); return false; }
                            return true;
                        }
                        Travel+=FVector::Dist2D(Position,LastPosition); LastPosition=Position;
                        const double Along=FVector::DotProduct(Position-StartFloor,Direction);
                        if (bOnGround && Now>=NextSample)
                        {
                            NextSample=Now+0.12;
                            const auto Surface=Forest->SampleForestAudio(Movement->CurrentFloor.HitResult.ImpactPoint);
                            if (Surface.WaterDepthCm>1.5f) { ++WetSamples; MaxDepth=FMath::Max(MaxDepth,Surface.WaterDepthCm); }
                            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_WET_AUDIO_WALK sample alongM=%.2f travelM=%.2f depthCm=%.2f"),Along/100.0,Travel/100.0,Surface.WaterDepthCm);
                        }
                        const bool bReached=Along>=Length-60.0;
                        if (bReached || Now-WalkSince>12.0)
                        {
                            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_WET_AUDIO_WALK complete reached=%d travelM=%.2f alongM=%.2f wetSamples=%d maxDepthCm=%.2f elapsed=%.2f"),
                                bReached,Travel/100.0,Along/100.0,WetSamples,MaxDepth,Now-WalkSince);
                            Movement->StopMovementImmediately(); Character->ConsumeMovementInputVector();
                            Control->ConsoleCommand(TEXT("quit")); return false;
                        }
                        Character->AddMovementInput(Direction,0.68f,true);
                        return true;
                    }));
                return;
            }
            const FVector2D Eye=Best.Center-Best.Axis*(Best.RadiusU*1.15+190.0);
            Player->SetActorLocation(GetActorLocation()+FVector(Eye.X,Eye.Y,GroundHeightAt(Eye)+Player->GetSimpleCollisionHalfHeight()+8.0),
                false,nullptr,ETeleportType::TeleportPhysics);
            FRotator Facing=FVector(Best.Axis.X,Best.Axis.Y,0.0).Rotation(); Facing.Pitch=-10.0f;
            PC->SetControlRotation(Facing); PC->SetIgnoreMoveInput(true); PC->SetIgnoreLookInput(true);
            if (AHUD* HUD=PC->GetHUD()) { HUD->bShowHUD=false; }
            if (UInventoryComponent* Inv=Player->FindComponentByClass<UInventoryComponent>())
            {
                for (int32 I=0; I<Inv->GetSlots().Num(); ++I)
                {
                    if (AFlashlight* Flashlight=Cast<AFlashlight>(Inv->GetSlots()[I].Item))
                    { if (Inv->SelectSlot(I)) { Flashlight->SetOn(true); break; } }
                }
            }
            FTimerHandle Snap, Stop;
            GetWorld()->GetTimerManager().SetTimer(Snap,FTimerDelegate::CreateWeakLambda(this,[]()
            { FScreenshotRequest::RequestScreenshot(TEXT("Ravenwood_Streamed_Wet_Pocket.png"),false,false); }),5.0f,false);
            GetWorld()->GetTimerManager().SetTimer(Stop,FTimerDelegate::CreateWeakLambda(PC,[PC]()
            { PC->ConsoleCommand(TEXT("quit")); }),10.0f,false);
        }),2.5f,false);
    }
    if (FParse::Param(FCommandLine::Get(), TEXT("RavenStreamCheck")))
    {
        FTimerHandle Check;
        GetWorld()->GetTimerManager().SetTimer(Check, FTimerDelegate::CreateWeakLambda(this, [this]()
        {
            APlayerController* PC = GetWorld()->GetFirstPlayerController();
            APawn* Player = PC ? PC->GetPawn() : nullptr;
            if (!Player) { return; }
            // Check actual streamed meshes at a meadow core and the surrounding forest.
            FVector2D MeadowPoint = FVector2D::ZeroVector, ForestPoint = FVector2D::ZeroVector;
            bool bMeadow = false, bForest = false;
            for (int32 Radius = 8800; Radius <= 26800 && (!bMeadow || !bForest); Radius += 1600)
            {
                for (int32 Step = 0; Step < 40 && (!bMeadow || !bForest); ++Step)
                {
                    const double Angle = Step * (2.0 * PI / 40.0);
                    const FVector2D Candidate(FMath::Cos(Angle)*Radius, FMath::Sin(Angle)*Radius);
                    const float Open = MeadowOpenness(Candidate, Rng.GetInitialSeed());
                    if (!bMeadow && Open > 0.96f) { MeadowPoint = Candidate; bMeadow = true; }
                    if (!bForest && Open < 0.01f) { ForestPoint = Candidate; bForest = true; }
                }
            }
            for (const FVector2D& Sample : {MeadowPoint, ForestPoint})
            {
                if (Sample.IsNearlyZero()) { continue; }
                const FIntPoint SampleKey = ForestTile(Sample);
                if (!StreamTiles.Contains(SampleKey)) { BuildStreamTile(SampleKey); }
                const FStreamTile* T = StreamTiles.Find(SampleKey);
                int32 GrassTriangles = 0;
                for (const TWeakObjectPtr<UActorComponent>& Part : T->Parts)
                {
                    if (UProceduralMeshComponent* Mesh = Cast<UProceduralMeshComponent>(Part.Get()))
                    {
                        const FProcMeshSection* Section = Mesh->GetProcMeshSection(0);
                        if (Section && !Section->bEnableCollision && !Mesh->ComponentHasTag(FName(TEXT("RavenGroundDetail"))))
                        { GrassTriangles += Section->ProcIndexBuffer.Num() / 3; }
                    }
                }
                const FVector At = GetActorLocation() + FVector(Sample.X, Sample.Y, GroundHeightAt(Sample));
                FHitResult Ground;
                FCollisionQueryParams Query;
                Query.AddIgnoredActor(Player);
                const bool bCollision = GetWorld()->LineTraceSingleByChannel(Ground, At + FVector(0,0,500),
                    At - FVector(0,0,500), ECC_Pawn, Query);
                UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_MEADOW open=%.2f trees=%d grassTriangles=%d ground=%d"),
                    MeadowOpenness(Sample, Rng.GetInitialSeed()), T->Trees, GrassTriangles, bCollision);
            }

            const FVector2D Tests[] = { FVector2D(8200,220), FVector2D(11992,53), FVector2D(12008,53),
                FVector2D(13640,390), FVector2D(24060,150), FVector2D(-23880,-18220) };
            for (const FVector2D& Point : Tests)
            {
                const FIntPoint Key = ForestTile(Point);
                if (!StreamTiles.Contains(Key)) { BuildStreamTile(Key); }
                const FVector At = GetActorLocation() + FVector(Point.X, Point.Y, GroundHeightAt(Point));
                FHitResult Hit;
                FCollisionQueryParams Params;
                Params.AddIgnoredActor(Player);
                const bool bHit = GetWorld()->LineTraceSingleByChannel(Hit, At + FVector(0,0,500),
                    At - FVector(0,0,500), ECC_Pawn, Params);
                const FStreamTile* T = StreamTiles.Find(Key);
                UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_EDGE_CHECK x=%.0f y=%.0f collision=%d treesInTile=%d zError=%.1f"),
                    Point.X, Point.Y, bHit, T ? T->Trees : -1,
                    bHit ? FMath::Abs(Hit.ImpactPoint.Z - At.Z) : -1.0);
            }
            const FVector2D Point(13640,390);
            const FIntPoint Key = ForestTile(Point);
            for (int32 X = -2; X <= 2; ++X)
            {
                for (int32 Y = -2; Y <= 2; ++Y)
                {
                    const FIntPoint Neighbor = Key + FIntPoint(X,Y);
                    if (!StreamTiles.Contains(Neighbor)) { BuildStreamTile(Neighbor); }
                }
            }
            const FVector At = GetActorLocation() + FVector(Point.X, Point.Y,
                GroundHeightAt(Point) + Player->GetSimpleCollisionHalfHeight() + 8.0);
            Player->SetActorLocation(At, false, nullptr, ETeleportType::TeleportPhysics);
            PC->SetControlRotation(FRotator(-3.0f, 20.0f, 0.0f));
            PC->SetIgnoreMoveInput(true);
            PC->SetIgnoreLookInput(true);
            if (AHUD* HUD = PC->GetHUD()) { HUD->bShowHUD = false; }
            if (UInventoryComponent* Inv = Player->FindComponentByClass<UInventoryComponent>())
            {
                for (int32 I=0; I<Inv->GetSlots().Num(); ++I)
                {
                    if (AFlashlight* Flashlight=Cast<AFlashlight>(Inv->GetSlots()[I].Item))
                    {
                        if (Inv->SelectSlot(I)) { Flashlight->SetOn(true); break; }
                    }
                }
            }
            FTimerHandle Snap, PitView, PitSnap, Stop;
            GetWorld()->GetTimerManager().SetTimer(Snap, FTimerDelegate::CreateWeakLambda(this, []()
            {
                FScreenshotRequest::RequestScreenshot(TEXT("Ravenwood_Beyond_Old_Edge.png"),false,false);
            }), 6.0f, false);
            GetWorld()->GetTimerManager().SetTimer(PitView, FTimerDelegate::CreateWeakLambda(this,[this,PC,Player]()
            {
                FVector2D Pit;
                double Nearest = TNumericLimits<double>::Max();
                for (const TPair<FIntPoint,FVector4>& Entry : CarvedRelief)
                {
                    if (Entry.Value.Y >= 2.0) { continue; }
                    const FVector2D P((Entry.Key.X+0.5)*800,(Entry.Key.Y+0.5)*800);
                    if (P.SizeSquared() < Nearest)
                    {
                        Nearest = P.SizeSquared();
                        Pit = P;
                    }
                }
                if (Nearest == TNumericLimits<double>::Max()) { return; }
                FVector2D Dir=Pit.GetSafeNormal();
                if (Dir.IsNearlyZero()) { Dir = FVector2D(1,0); }
                const FVector2D Watch=Pit-Dir*285;
                Player->SetActorLocation(GetActorLocation()+FVector(Watch.X,Watch.Y,GroundHeightAt(Watch)+Player->GetSimpleCollisionHalfHeight()+8),
                    false,nullptr,ETeleportType::TeleportPhysics);
                FRotator Facing=FVector(Dir.X,Dir.Y,0).Rotation();
                Facing.Pitch=-23.0f;
                PC->SetControlRotation(Facing);
                UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_PIT_VIEW center=%s"), *Pit.ToString());
            }), 8.0f, false);
            GetWorld()->GetTimerManager().SetTimer(PitSnap, FTimerDelegate::CreateWeakLambda(this, []()
            {
                FScreenshotRequest::RequestScreenshot(TEXT("Ravenwood_Seamless_Pit.png"),false,false);
            }), 13.0f, false);
            GetWorld()->GetTimerManager().SetTimer(Stop, FTimerDelegate::CreateWeakLambda(PC,[PC]()
            {
                PC->ConsoleCommand(TEXT("quit"));
            }), 16.0f, false);
        }), 2.0f, false);
    }

    const bool bGrassContactCheck = FParse::Param(FCommandLine::Get(), TEXT("RavenGrassContactCheck"));
    const bool bDuskCheck = FParse::Param(FCommandLine::Get(), TEXT("RavenDuskCheck"));
    if (bGrassContactCheck || bDuskCheck || FParse::Param(FCommandLine::Get(), TEXT("RavenNearFieldCheck")))
    {
        FTimerHandle FieldCheck;
        GetWorld()->GetTimerManager().SetTimer(FieldCheck, FTimerDelegate::CreateWeakLambda(this, [this, bDuskCheck, bGrassContactCheck]()
        {
            APlayerController* PC = GetWorld()->GetFirstPlayerController();
            APawn* Player = PC ? PC->GetPawn() : nullptr;
            if (!Player) { UE_LOG(LogTemp, Warning, TEXT("RAVENWOOD_NEAR_FIELD no pawn")); return; }
            const int32 Seed = Rng.GetInitialSeed();
            FVector2D FirstEdge = FVector2D::ZeroVector;
            for (int32 Index = 0; Index < 2; ++Index)
            {
                const FVector2D Center = NearMeadowCenter(Seed, Index);
                const FVector2D Direction = Center.GetSafeNormal();
                int32 Edge = 0;
                for (int32 Distance = 1000; Distance < Center.Size(); Distance += 50)
                {
                    if (MeadowOpenness(Direction * Distance, Seed) >= 0.43f) { Edge = Distance; break; }
                }
                const int32 CoreTrees = TreeSpots.FilterByPredicate([&](const FVector2D& Tree)
                {
                    return (Tree - Center).SizeSquared() < FMath::Square(780.0);
                }).Num();
                const FVector At = GetActorLocation() + FVector(Center.X, Center.Y, GroundHeightAt(Center));
                FHitResult Ground;
                FCollisionQueryParams Query;
                Query.AddIgnoredActor(Player);
                const bool bHasGround = GetWorld()->LineTraceSingleByChannel(Ground, At + FVector(0,0,500),
                    At - FVector(0,0,500), ECC_Pawn, Query);
                UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_NEAR_FIELD seed=%d index=%d center=(%.0f,%.0f) edgeCm=%d open=%.2f coreTrees=%d ground=%d"),
                    Seed, Index, Center.X, Center.Y, Edge, MeadowOpenness(Center, Seed), CoreTrees, bHasGround);
                if (Index == 0 && Edge > 0) { FirstEdge = Direction * (Edge + 175.0); }
            }
            float ForwardOpenness = 0.0f;
            for (int32 Distance = 2600; Distance <= 4750; Distance += 50)
            {
                ForwardOpenness = FMath::Max(ForwardOpenness, MeadowOpenness(FVector2D(Distance, -900), Seed));
            }
            UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_NEAR_FIELD_PLUSX seed=%d maxOpenYMinus9m=%.2f"), Seed, ForwardOpenness);
            if (FirstEdge.IsNearlyZero()) { return; }
            const FVector LocalStanding(FirstEdge.X, FirstEdge.Y, GroundHeightAt(FirstEdge));
            const FVector A = GetActorLocation() + LocalStanding;
            FCollisionQueryParams ViewQuery;
            ViewQuery.AddIgnoredActor(Player);
            FHitResult Floor;
            if (!GetWorld()->LineTraceSingleByChannel(Floor, A + FVector(0,0,500), A - FVector(0,0,500), ECC_Pawn, ViewQuery)) { return; }
            Player->SetActorLocation(Floor.ImpactPoint + FVector(0, 0, Player->GetSimpleCollisionHalfHeight() + 8.0), false,
                nullptr, ETeleportType::TeleportPhysics);
            const FVector2D Direction = (NearMeadowCenter(Seed, 0) - FirstEdge).GetSafeNormal();
            FRotator Facing = FVector(Direction.X, Direction.Y, 0).Rotation();
            Facing.Pitch = -7.0f;
            PC->SetControlRotation(Facing);
            PC->SetIgnoreMoveInput(true);
            PC->SetIgnoreLookInput(true);
            if (AHUD* HUD = PC->GetHUD()) { HUD->bShowHUD = false; }
            if (UInventoryComponent* Inv = Player->FindComponentByClass<UInventoryComponent>())
            {
                for (int32 I = 0; I < Inv->GetSlots().Num(); ++I)
                {
                    if (AFlashlight* Flashlight = Cast<AFlashlight>(Inv->GetSlots()[I].Item))
                    {
                        if (Inv->SelectSlot(I)) { Flashlight->SetOn(!bDuskCheck); break; }
                    }
                }
            }
            if (bGrassContactCheck)
            {
                // A fixed actual first-person view on the lush meadow, with the
                // player's normal contact update observed first. Only the diagnostic
                // subsequently overrides the material parameter for a no-contact A/B.
                Facing.Pitch = -40.0f;
                PC->SetControlRotation(Facing);
                TArray<TWeakObjectPtr<UMaterialInstanceDynamic>> GrassMIDs;
                for (UMaterialInstanceDynamic* M : PlainMaterials)
                {
                    if (!IsValid(M) || !M->Parent) { continue; }
                    const FString Name = M->Parent->GetName();
                    if (Name == TEXT("M_Raven_GrassFresh") || Name == TEXT("M_Raven_GrassDry"))
                    { GrassMIDs.Add(M); }
                }
                if (GrassMIDs.Num() != 2)
                {
                    UE_LOG(LogTemp, Warning,TEXT("RAVENWOOD_CONTACT_QA missing mats=%d"),GrassMIDs.Num());
                    PC->ConsoleCommand(TEXT("quit")); return;
                }
                const FVector Start = Player->GetActorLocation();
                const FName Param(TEXT("RavenPlayerPosition"));
                FTimerHandle Natural;
                GetWorld()->GetTimerManager().SetTimer(Natural, FTimerDelegate::CreateWeakLambda(this,
                    [PC, Player, Start, Param, GrassMIDs]()
                    {
                        if (!IsValid(PC) || !IsValid(Player) || PC->GetPawn()!=Player) { return; }
                        const FVector PawnAt=Player->GetActorLocation();
                        for (const TWeakObjectPtr<UMaterialInstanceDynamic>& Weak : GrassMIDs)
                        {
                            if (UMaterialInstanceDynamic* M=Weak.Get())
                            {
                                const FLinearColor C=M->K2_GetVectorParameterValue(Param);
                                const double Error=FVector::Distance(PawnAt,FVector(C.R,C.G,C.B));
                                UE_LOG(LogTemp, Display,TEXT("RAVENWOOD_CONTACT_QA natural mat=%s errorCm=%.4f pawn=%s deltaCm=%.4f"),
                                    *M->Parent->GetName(),Error,*PawnAt.ToString(),FVector::Distance(PawnAt,Start));
                            }
                        }
                    }),1.4f,false);
                for (int32 Phase=0; Phase<4; ++Phase)
                {
                    // ON1 is the natural, unmodified update. OFF1/ON2/OFF2
                    // use the two existing MIDs only, with the same view/light.
                    if (Phase>0)
                    {
                        FTimerHandle SetPhase;
                        GetWorld()->GetTimerManager().SetTimer(SetPhase, FTimerDelegate::CreateWeakLambda(this,
                            [PC, Player, GrassMIDs, Param, Phase]()
                            {
                                if (!IsValid(PC) || !IsValid(Player) || PC->GetPawn()!=Player) { return; }
                                const bool bOn=(Phase%2)==0;
                                const FVector P=bOn ? Player->GetActorLocation() : FVector(10000000,10000000,0);
                                const FLinearColor V(P.X,P.Y,P.Z,1.0f);
                                for (const TWeakObjectPtr<UMaterialInstanceDynamic>& Weak : GrassMIDs)
                                { if (UMaterialInstanceDynamic* M=Weak.Get()) { M->SetVectorParameterValue(Param,V); } }
                            }),2.5f+1.3f*Phase,false);
                    }
                    FTimerHandle Capture;
                    GetWorld()->GetTimerManager().SetTimer(Capture, FTimerDelegate::CreateWeakLambda(this,
                        [PC, Player, GrassMIDs, Param, Phase, Start]()
                        {
                            if (!IsValid(PC) || !IsValid(Player) || PC->GetPawn()!=Player) { return; }
                            const bool bOn=(Phase%2)==0;
                            const FVector P=bOn ? Player->GetActorLocation():FVector(10000000,10000000,0);
                            double MaxError=0.0;
                            for (const TWeakObjectPtr<UMaterialInstanceDynamic>& Weak : GrassMIDs)
                            {
                                if (UMaterialInstanceDynamic* M=Weak.Get())
                                {
                                    const FLinearColor C=M->K2_GetVectorParameterValue(Param);
                                    MaxError=FMath::Max(MaxError,FVector::Distance(P,FVector(C.R,C.G,C.B)));
                                }
                            }
                            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_CONTACT_QA phase=%d on=%d paramErrorCm=%.4f pawn=%s deltaCm=%.4f rotation=%s"),
                                Phase,bOn,MaxError,*Player->GetActorLocation().ToString(),FVector::Distance(Player->GetActorLocation(),Start),*PC->GetControlRotation().ToString());
                            FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("Ravenwood_GrassContact_%d_%s.png"),Phase,bOn?TEXT("On"):TEXT("Off")),false,false);
                        }),3.0f+1.3f*Phase,false);
                }
                FTimerHandle StopContact;
                GetWorld()->GetTimerManager().SetTimer(StopContact,FTimerDelegate::CreateWeakLambda(PC,[PC]()
                { PC->ConsoleCommand(TEXT("quit")); }),8.2f,false);
                return;
            }
            FTimerHandle FieldSnap;
            GetWorld()->GetTimerManager().SetTimer(FieldSnap, FTimerDelegate::CreateWeakLambda(this, [bDuskCheck]()
            {
                FScreenshotRequest::RequestScreenshot(bDuskCheck ? TEXT("Ravenwood_Dusk_Field_NoFlash.png") : TEXT("Ravenwood_NearField_On.png"), false, false);
            }), 5.0f, false);
            if (bDuskCheck)
            {
                FTimerHandle ForestCamera;
                GetWorld()->GetTimerManager().SetTimer(ForestCamera, FTimerDelegate::CreateWeakLambda(this, [this, PC, Player, Seed]()
                {
                    if (!IsValid(Player) || !IsValid(PC)) { return; }
                    const FVector2D D = NearMeadowCenter(Seed, 0).GetSafeNormal();
                    const FVector2D Across(-D.Y, D.X);
                    const FVector2D Look = D * 1210.0 + Across * 1220.0 + FVector2D(72.0, -30.0);
                    const FVector2D Eye = Look - D * 890.0 - Across * 470.0;
                    const FVector FloorPoint = GetActorLocation() + FVector(Eye.X, Eye.Y, GroundHeightAt(Eye));
                    FHitResult Ground;
                    FCollisionQueryParams Ray;
                    Ray.AddIgnoredActor(Player);
                    if (GetWorld()->LineTraceSingleByChannel(Ground, FloorPoint + FVector(0,0,500),
                        FloorPoint - FVector(0,0,500), ECC_Pawn, Ray))
                    {
                        Player->SetActorLocation(Ground.ImpactPoint + FVector(0,0,Player->GetSimpleCollisionHalfHeight()+8),
                            false, nullptr, ETeleportType::TeleportPhysics);
                        FRotator Rotation = FVector(Look.X-Eye.X, Look.Y-Eye.Y, 0).Rotation();
                        Rotation.Pitch = -2.0f;
                        PC->SetControlRotation(Rotation);
                    }
                }), 6.5f, false);
                FTimerHandle ForestSnap;
                GetWorld()->GetTimerManager().SetTimer(ForestSnap, FTimerDelegate::CreateWeakLambda(this, []()
                {
                    FScreenshotRequest::RequestScreenshot(TEXT("Ravenwood_Dusk_Forest_NoFlash.png"), false, false);
                }), 10.1f, false);
                // A fixed camera observes the same grass a fraction of a second apart.
                // Keep light, footing and view still: foliage motion is GPU wind, not camera shake.
                FTimerHandle FieldWindCamera;
                GetWorld()->GetTimerManager().SetTimer(FieldWindCamera, FTimerDelegate::CreateWeakLambda(this, [this, PC, Player, FirstEdge, Facing]()
                {
                    if (!IsValid(Player) || !IsValid(PC)) { return; }
                    const FVector Eye = GetActorLocation() + FVector(FirstEdge.X, FirstEdge.Y, GroundHeightAt(FirstEdge));
                    FHitResult Ground;
                    FCollisionQueryParams Ray;
                    Ray.AddIgnoredActor(Player);
                    if (GetWorld()->LineTraceSingleByChannel(Ground, Eye + FVector(0,0,500),
                        Eye - FVector(0,0,500), ECC_Pawn, Ray))
                    {
                        Player->SetActorLocation(Ground.ImpactPoint + FVector(0,0,Player->GetSimpleCollisionHalfHeight()+8),
                            false, nullptr, ETeleportType::TeleportPhysics);
                        PC->SetControlRotation(Facing);
                    }
                    if (UInventoryComponent* Inv = Player->FindComponentByClass<UInventoryComponent>())
                    {
                        for (int32 I = 0; I < Inv->GetSlots().Num(); ++I)
                        {
                            if (AFlashlight* Flashlight = Cast<AFlashlight>(Inv->GetSlots()[I].Item))
                            {
                                if (Inv->SelectSlot(I)) { Flashlight->SetOn(true); break; }
                            }
                        }
                    }
                }), 11.3f, false);
                FTimerHandle WindStillA, WindStillB;
                GetWorld()->GetTimerManager().SetTimer(WindStillA, FTimerDelegate::CreateWeakLambda(this, []()
                {
                    FScreenshotRequest::RequestScreenshot(TEXT("Ravenwood_Field_Wind_A.png"), false, false);
                }), 15.5f, false);
                GetWorld()->GetTimerManager().SetTimer(WindStillB, FTimerDelegate::CreateWeakLambda(this, []()
                {
                    FScreenshotRequest::RequestScreenshot(TEXT("Ravenwood_Field_Wind_B.png"), false, false);
                }), 16.25f, false);

            }

            FTimerHandle Stop;
            GetWorld()->GetTimerManager().SetTimer(Stop, FTimerDelegate::CreateWeakLambda(PC, [PC]()
            {
                PC->ConsoleCommand(TEXT("quit"));
            }), bDuskCheck ? 19.0f : 8.5f, false);
        }), 2.5f, false);
    }
#endif
}

void AForestGenerator::UpdateForestStreaming()
{
    APlayerController* PC = GetWorld()->GetFirstPlayerController();
    APawn* Pawn = PC ? PC->GetPawn() : nullptr;
    if (!Pawn) { return; }

    const FVector Offset = Pawn->GetActorLocation() - GetActorLocation();
    const FIntPoint CenterKey = ForestTile(FVector2D(Offset.X, Offset.Y));
    if (CenterKey != LastStreamCenter)
    {
        LastStreamCenter = CenterKey;
        bStreamWindowFilled = false;
        PendingStreamRemoval.Reset();
        for (const TPair<FIntPoint, FStreamTile>& Entry : StreamTiles)
        {
            const FIntPoint D = Entry.Key - CenterKey;
            if (FMath::Max(FMath::Abs(D.X), FMath::Abs(D.Y)) > RetainRadius) { PendingStreamRemoval.Add(Entry.Key); }
        }
        UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_STREAM playerTile=%d,%d cached=%d queuedRemoval=%d"),
            CenterKey.X, CenterKey.Y, StreamTiles.Num(), PendingStreamRemoval.Num());
    }
    // Never combine a far-tile unload and build on the same streaming tick.
    // Keep collision directly around the player ahead of stale resource removal.
    const auto RetireOne = [&]()
    {
        if (PendingStreamRemoval.IsEmpty()) { return false; }
        const FIntPoint StaleKey = PendingStreamRemoval.Pop(EAllowShrinking::No);
        const double Start = FPlatformTime::Seconds();
        RemoveStreamTile(StaleKey);
        const double Ms = (FPlatformTime::Seconds() - Start) * 1000.0;
        if (Ms >= 4.0)
        {
            UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_PERF retireTile=%d,%d ms=%.2f"), StaleKey.X, StaleKey.Y, Ms);
        }
        return true;
    };
    if (bStreamWindowFilled) { RetireOne(); return; }

    // Prioritize collision directly under and ahead of the player. Keep only a local window
    // of live chunks, and spread uploads/collision cooking across timer ticks.
    for (int32 Budget = 0; Budget < 1; ++Budget)
    {
        FIntPoint Next = CenterKey;
        int32 Distance = MAX_int32;
        for (int32 X = -PreloadRadius; X <= PreloadRadius; ++X)
        {
            for (int32 Y = -PreloadRadius; Y <= PreloadRadius; ++Y)
            {
                const FIntPoint Key = CenterKey + FIntPoint(X,Y);
                const int32 Score = X*X + Y*Y;
                if (Score < Distance && !StreamTiles.Contains(Key)) { Next=Key; Distance=Score; }
            }
        }
        if (Distance == MAX_int32) { bStreamWindowFilled = true; RetireOne(); return; }
        if (Distance > 2 && RetireOne()) { return; }
        const double TileStart = FPlatformTime::Seconds();
        BuildStreamTile(Next);
        const double TileMs = (FPlatformTime::Seconds()-TileStart)*1000.0;
        if (TileMs >= 8.0)
        {
            UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_PERF streamTile=%d,%d ms=%.2f"), Next.X, Next.Y, TileMs);
        }
    }
}

void AForestGenerator::RemoveStreamTile(FIntPoint Key)
{
    ClearTileLoot(Key);
    if (FStreamTile* Tile = StreamTiles.Find(Key))
    {
        for (const TWeakObjectPtr<UActorComponent>& Part : Tile->Parts)
        {
            if (UActorComponent* Component = Part.Get()) { Component->DestroyComponent(); }
        }
        StreamTiles.Remove(Key);
    }
}

void AForestGenerator::ClearTileLoot(FIntPoint Key)
{
    if (TArray<TWeakObjectPtr<AActor>>* Loot = TileLoot.Find(Key))
    {
        for (const TWeakObjectPtr<AActor>& Weak : *Loot)
        {
            if (AActor* Actor = Weak.Get()) { Actor->Destroy(); }
        }
        TileLoot.Remove(Key);
    }
}

// Лампы открытой избы: фонарь над входом снаружи и висячая лампа под потолком внутри.
// Только визуал ( BasicShapes + MID ) и тёплый точечный свет без теней; коллизии нет,
// компоненты прикреплены к модели избы и уничтожаются вместе с тайлом (Tile.Parts).
void AForestGenerator::AddHunterCabinLamps(UStaticMeshComponent* Model, TArray<TWeakObjectPtr<UActorComponent>>& Parts)
{
    if (!Model) { return; }
    UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
    UStaticMesh* Sphere = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
    if (!Cube) { return; }
    UMaterialInterface* BaseMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));

    const auto AddPart = [&](const TCHAR* Name, UStaticMesh* Mesh, const FVector& CanonicalPos, const FVector& Scale,
        const FLinearColor& Color, bool bCastShadow)
    {
        if (!Mesh) { return; }
        UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this, Name);
        Part->SetupAttachment(Model);
        Part->SetStaticMesh(Mesh);
        Part->SetRelativeLocation(RavenCabinToMesh(CanonicalPos));
        Part->SetRelativeRotation(FRotator::ZeroRotator);
        Part->SetRelativeScale3D(Scale);
        Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Part->SetCanEverAffectNavigation(false);
        Part->SetGenerateOverlapEvents(false);
        Part->SetCastShadow(bCastShadow);
        Part->SetMobility(EComponentMobility::Movable);
        if (BaseMat)
        {
            if (UMaterialInstanceDynamic* Mat = UMaterialInstanceDynamic::Create(BaseMat, this))
            {
                Mat->SetVectorParameterValue(TEXT("Color"), Color);
                Part->SetMaterial(0, Mat);
            }
        }
        Part->RegisterComponent();
        Parts.Add(Part);
    };

    const auto AddLight = [&](const TCHAR* Name, const FVector& CanonicalPos, float IntensityCd, float RadiusCm, const FLinearColor& Color)
    {
        UPointLightComponent* Light = NewObject<UPointLightComponent>(this, Name);
        Light->SetupAttachment(Model);
        Light->SetRelativeLocation(RavenCabinToMesh(CanonicalPos));
        Light->SetMobility(EComponentMobility::Movable);
        Light->SetIntensityUnits(ELightUnits::Candelas);
        Light->SetIntensity(IntensityCd);
        Light->SetAttenuationRadius(RadiusCm);
        Light->SetLightColor(Color);
        Light->SetSourceRadius(4.0f);
        Light->SetCastShadows(false);
        Light->SetVolumetricScatteringIntensity(0.12f);
        Light->RegisterComponent();
        Parts.Add(Light);
    };

    const FLinearColor WarmWhite(1.0f, 0.72f, 0.40f);

    // --- Фонарь над входом снаружи (дверь в канонической стене Y=-215, X=-75; порог/ступени снаружи) ---
    // Кронштейн от стены, колпак, тёплая колба.
    AddPart(TEXT("EntranceLampArm"), Cube, FVector(-75.0f, -238.0f, 286.0f), FVector(0.035f, 0.16f, 0.035f), FLinearColor(0.045f, 0.045f, 0.05f), true);
    AddPart(TEXT("EntranceLampShade"), Cube, FVector(-75.0f, -252.0f, 278.0f), FVector(0.18f, 0.18f, 0.05f), FLinearColor(0.065f, 0.065f, 0.07f), true);
    AddPart(TEXT("EntranceLampBulb"), Sphere, FVector(-75.0f, -252.0f, 268.0f), FVector(0.085f, 0.085f, 0.11f), FLinearColor(1.0f, 0.82f, 0.50f), false);
    AddLight(TEXT("EntranceLampLight"), FVector(-75.0f, -262.0f, 258.0f), 42.0f, 820.0f, WarmWhite);

    // --- Лампа внутри избы (под потолком, ближе к центру; пол на z=45, стены до z=300) ---
    AddPart(TEXT("InteriorLampCord"), Cube, FVector(0.0f, 10.0f, 276.0f), FVector(0.025f, 0.025f, 0.48f), FLinearColor(0.04f, 0.04f, 0.045f), false);
    AddPart(TEXT("InteriorLampShade"), Cube, FVector(0.0f, 10.0f, 250.0f), FVector(0.30f, 0.30f, 0.055f), FLinearColor(0.075f, 0.07f, 0.065f), true);
    AddPart(TEXT("InteriorLampBulb"), Sphere, FVector(0.0f, 10.0f, 240.0f), FVector(0.10f, 0.10f, 0.13f), FLinearColor(1.0f, 0.84f, 0.55f), false);
    AddLight(TEXT("InteriorLampLight"), FVector(0.0f, 10.0f, 232.0f), 62.0f, 900.0f, WarmWhite);
}

void AForestGenerator::MarkHunterCabinLootTaken(int32 Slot)
{
    if (Slot >= 0 && Slot < UE_ARRAY_COUNT(HunterCabinLootTaken))
    {
        HunterCabinLootTaken[Slot] = true;
        UE_LOG(LogTemp, Display, TEXT("RAVEN_HUNTER_CABIN loot_taken slot=%d"), Slot);
    }
}

void AForestGenerator::SpawnHunterCabinLoot(FIntPoint Key, const FTransform& Placement)
{
    UWorld* World = GetWorld();
    if (!World) { return; }
    ClearTileLoot(Key);
    TArray<TWeakObjectPtr<AActor>>& Loot = TileLoot.FindOrAdd(Key);
    const float CabinYaw = Placement.Rotator().Yaw;
    auto Spawn = [&](int32 Slot, const FVector& CanonicalLocal, float YawOffset, TSubclassOf<AInventoryItem> ItemClass, int32 Count, uint8 VisualKind)
    {
        if (Slot < 0 || Slot >= UE_ARRAY_COUNT(HunterCabinLootTaken) || HunterCabinLootTaken[Slot]) { return; }
        // Канонические координаты избы -> локальные координаты модели (Y отражён, см. RavenCabinToMesh).
        const FVector Local = RavenCabinToMesh(CanonicalLocal);
        const FVector WorldPos = GetActorLocation() + Placement.TransformPositionNoScale(Local);
        const FTransform T(FRotator(0.0f, CabinYaw + YawOffset, 0.0f), WorldPos);
        ARavenLootPickup* Pickup = World->SpawnActorDeferred<ARavenLootPickup>(ARavenLootPickup::StaticClass(), T, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
        if (!Pickup) { return; }
        Pickup->InitLoot(ItemClass, Count, VisualKind, Slot, this);
        UGameplayStatics::FinishSpawningActor(Pickup, T);
        if (IsValid(Pickup)) { Loot.Add(Pickup); }
    };
    // Пол в открытой избе — верх коллайдера на локальной высоте 45 см; лавка у дальней стены — 90 см.
    // Координаты канонические (RavenCabinToMesh отражает Y): лавка = (105..248, 144..188, 90), дверь = (-75, -215).
    // Слоты: 0 — дробовик ARavenHunterShotgun (6 в магазине + 60 в запасе) на полу,
    // 1 — пачка из 3 сигарет на лавке, 2 — фонарик стоит на лавке (z=100: хвостовик на лавке z=90).
    // Всё подбирается на E и исчезает с карты.
    Spawn(0, FVector(30.0f, -110.0f, 47.0f), 38.0f, ARavenHunterShotgun::StaticClass(), 1, ARavenLootPickup::HunterShotgun);
    Spawn(1, FVector(176.0f, 166.0f, 91.5f), 12.0f, ACigarette::StaticClass(), 3, ARavenLootPickup::CigarettePack);
    Spawn(2, FVector(207.0f, 166.0f, 100.0f), 0.0f, AFlashlight::StaticClass(), 1, ARavenLootPickup::Flashlight);
    UE_LOG(LogTemp, Display, TEXT("RAVEN_HUNTER_CABIN loot tile=%d,%d shotgun=%d cigarettes=%d flashlight=%d"),
        Key.X, Key.Y, HunterCabinLootTaken[0] ? 0 : 1, HunterCabinLootTaken[1] ? 0 : 1, HunterCabinLootTaken[2] ? 0 : 1);
}

#if !UE_BUILD_SHIPPING
struct FhcPickupFixture
{
    bool bRelocate = false;      // true — фикстура переезда (RelocateCheck), false — входа (Check)
    bool bRelocated = false;
    int32 StageBefore = 0;
    float InitialRadius = 0.0f;
    float CurrentRadius = 0.0f;
    int32 Step = 0;              // 0 — проверка «только вошли», 1 — прицелиться, 2 — подобрать (E), 3 — итог
    int32 Retries = 0;
    int32 Errors = 0;
    int32 EnteredOnlyOk = 0;
    int32 Picked = 0;
    TWeakObjectPtr<ARavenLootPickup> Current;
    FString CurrentName;
    FVector CurrentPos = FVector::ZeroVector;
    FTimerHandle Timer;
};

namespace
{
    void HcFixtureInventoryCounts(const ABearOrManCharacter* Character, int32& OutShotguns, int32& OutReserve, int32& OutFlashlights, int32& OutCigarettes)
    {
        OutShotguns = 0; OutReserve = -1; OutFlashlights = 0; OutCigarettes = 0;
        if (!Character) { return; }
        if (const UInventoryComponent* Inv = Character->GetInventory())
        {
            for (const FInventorySlot& Slot : Inv->GetSlots())
            {
                if (!Slot.Item) { continue; }
                if (Slot.Item->IsA(AShotgun::StaticClass()))
                {
                    ++OutShotguns;
                    if (const AFirearm* Firearm = Cast<AFirearm>(Slot.Item)) { OutReserve = FMath::Max(OutReserve, Firearm->GetReserveAmmo()); }
                }
                if (Slot.Item->IsA(AFlashlight::StaticClass())) { ++OutFlashlights; }
                if (Slot.Item->IsA(ACigarette::StaticClass())) { OutCigarettes += Slot.Count; }
            }
        }
    }

    int32 HcFixtureValidPickups(const TMap<FIntPoint, TArray<TWeakObjectPtr<AActor>>>& LootMap, FIntPoint Key)
    {
        int32 Count = 0;
        if (const TArray<TWeakObjectPtr<AActor>>* Loot = LootMap.Find(Key))
        {
            for (const TWeakObjectPtr<AActor>& Weak : *Loot)
            {
                if (ARavenLootPickup* Candidate = Cast<ARavenLootPickup>(Weak.Get()))
                {
                    if (IsValid(Candidate) && !Candidate->IsActorBeingDestroyed()) { ++Count; }
                }
            }
        }
        return Count;
    }
}

// QA-фикстура (только !Shipping): пошагово проверяет, что после входа вещи НЕ выданы, а лежат в избе,
// затем подбирает каждую находку настоящим E-подбором (FindHoldableInReach + ToggleGrab как по клавише Interact)
// и проверяет, что они исчезли с карты и появились в инвентаре.
void AForestGenerator::RunHunterCabinPickupFixture(TSharedRef<FhcPickupFixture> State)
{
    UWorld* World = GetWorld();
    if (!World) { return; }
    APlayerController* PC = World->GetFirstPlayerController();
    ABearOrManCharacter* Character = PC ? Cast<ABearOrManCharacter>(PC->GetPawn()) : nullptr;
    if (!Character || !NearLandmarks[0].bFound)
    {
        UE_LOG(LogTemp, Error, TEXT("RAVEN_HUNTER_CABIN_PICKUP pass=0 reason=no_player_or_site"));
        PickupFixture.Reset();
        if (PC) { PC->ConsoleCommand(TEXT("quit")); }
        return;
    }
    const FNearLandmark Site = NearLandmarks[0];
    const FTransform Frame = Site.Placement;
    const auto Schedule = [this, State](float Delay)
    {
        State->Timer.Invalidate();
        GetWorld()->GetTimerManager().SetTimer(State->Timer, FTimerDelegate::CreateWeakLambda(this, [this, State]()
        {
            RunHunterCabinPickupFixture(State);
        }), Delay, false);
    };

    if (State->Step == 0)
    {
        // Сразу после входа: этап уже 2-й, но награда НЕ выдана — все три вещи лежат внутри.
        int32 Shotguns, Reserve, Flashlights, Cigarettes;
        HcFixtureInventoryCounts(Character, Shotguns, Reserve, Flashlights, Cigarettes);
        const int32 Pickups = HcFixtureValidPickups(TileLoot, Site.Tile);
        const int32 Stage = Character->GetStages() ? Character->GetStages()->GetStageIndex() : -1;
        State->EnteredOnlyOk = (bHunterCabinFound && Stage == 1 && Shotguns == 0 && Flashlights == 0 && Cigarettes == 0 && Pickups == 3) ? 1 : 0;
        UE_LOG(LogTemp, Display, TEXT("RAVEN_HUNTER_CABIN_PICKUP entered_only=%d entered=%d stage=%d pickups=%d shotgun=%d flashlight=%d cigarettes=%d"),
            State->EnteredOnlyOk, bHunterCabinFound ? 1 : 0, Stage, Pickups, Shotguns, Flashlights, Cigarettes);
        State->Step = 1;
        Schedule(0.2f);
        return;
    }

    if (State->Step == 1)
    {
        // Прицелиться в следующую лежащую находку, встав рядом (в пределах GrabRange = 300 см).
        ARavenLootPickup* Pickup = nullptr;
        if (TArray<TWeakObjectPtr<AActor>>* Loot = TileLoot.Find(Site.Tile))
        {
            for (const TWeakObjectPtr<AActor>& Weak : *Loot)
            {
                if (ARavenLootPickup* Candidate = Cast<ARavenLootPickup>(Weak.Get()))
                {
                    if (IsValid(Candidate) && !Candidate->IsActorBeingDestroyed()) { Pickup = Candidate; break; }
                }
            }
        }
        if (!Pickup)
        {
            State->Step = 3;
            Schedule(0.2f);
            return;
        }
        State->Current = Pickup;
        State->CurrentPos = Pickup->GetActorLocation();
        State->CurrentName = Pickup->GetClass()->GetName();
        const uint8 Kind = Pickup->GetVisualKind();
        // Точки опоры на полу избы (канонические): дробовик лежит у входа, сигареты и фонарик — на лавке.
        const FVector CanonicalStand = Kind == ARavenLootPickup::HunterShotgun ? FVector(-20.0f, -170.0f, 45.0f) : FVector(150.0f, 108.0f, 45.0f);
        const FVector Stand = GetActorLocation() + Frame.TransformPositionNoScale(RavenCabinToMesh(CanonicalStand)) + FVector(0.0f, 0.0f, Character->GetSimpleCollisionHalfHeight() + 2.0f);
        Character->SetActorLocation(Stand, false, nullptr, ETeleportType::TeleportPhysics);
        if (UCharacterMovementComponent* Move = Character->GetCharacterMovement()) { Move->StopMovementImmediately(); Move->SetMovementMode(MOVE_Walking); }
        const FVector Eye = Stand + FVector(0.0f, 0.0f, 64.0f);
        PC->SetControlRotation((State->CurrentPos - Eye).Rotation());
        State->Step = 2;
        Schedule(0.5f);
        return;
    }

    if (State->Step == 2)
    {
        ARavenLootPickup* Pickup = State->Current.Get();
        if (!Pickup || !IsValid(Pickup) || Pickup->IsActorBeingDestroyed())
        {
            State->Step = 1;
            Schedule(0.2f);
            return;
        }
        AHoldableActor* Seen = Character->FindHoldableInReach();
        UE_LOG(LogTemp, Display, TEXT("RAVEN_HUNTER_CABIN_PICKUP aim seen=%s expected=%s"), *GetNameSafe(Seen), *State->CurrentName);
        if (Seen != Pickup)
        {
            if (++State->Retries >= 3)
            {
                ++State->Errors;
                UE_LOG(LogTemp, Warning, TEXT("RAVEN_HUNTER_CABIN_PICKUP could_not_see expected=%s"), *State->CurrentName);
                State->Step = 3;
                Schedule(0.2f);
            }
            else { Schedule(0.25f); }
            return;
        }
        // То же, что нажатие E (BindAction "Interact" -> ToggleGrab).
        Character->InteractGrab();
        const bool bGone = !IsValid(Pickup) || Pickup->IsActorBeingDestroyed();
        UE_LOG(LogTemp, Display, TEXT("RAVEN_HUNTER_CABIN_PICKUP grab item=%s gone=%d"), *State->CurrentName, bGone ? 1 : 0);
        if (bGone) { ++State->Picked; }
        else { ++State->Errors; State->Step = 3; State->Retries = 0; Schedule(0.3f); return; }
        State->Retries = 0;
        State->Step = 1;
        Schedule(0.3f);
        return;
    }

    // Step 3: итог.
    int32 Shotguns, Reserve, Flashlights, Cigarettes;
    HcFixtureInventoryCounts(Character, Shotguns, Reserve, Flashlights, Cigarettes);
    const int32 LootLeft = HcFixtureValidPickups(TileLoot, Site.Tile);
    const int32 StageAfter = Character->GetStages() ? Character->GetStages()->GetStageIndex() : -1;
    const bool bRewardsOk = Shotguns == 1 && Reserve >= RavenHunterShotgunReserveAmmo && Flashlights == 1 && Cigarettes == 3;
    if (State->bRelocate)
    {
        const bool bPass = State->bRelocated && State->StageBefore == 0 && State->EnteredOnlyOk == 1 && StageAfter == 1 &&
            bRewardsOk && LootLeft == 0 && State->Errors == 0 && State->Picked == 3;
        UE_LOG(LogTemp, Display, TEXT("RAVEN_HUNTER_CABIN_RELOCATE_CHECK pass=%d moved=%d placedM=%.1f newDistM=%.1f stageBefore=%d stageAfter=%d entered=%d enteredOnly=%d shotgun=%d reserve=%d flashlight=%d cigarettes=%d lootLeft=%d picked=%d errors=%d"),
            bPass ? 1 : 0, State->bRelocated ? 1 : 0, State->InitialRadius / 100.0f, State->CurrentRadius / 100.0f, State->StageBefore, StageAfter,
            bHunterCabinFound ? 1 : 0, State->EnteredOnlyOk, Shotguns, Reserve, Flashlights, Cigarettes, LootLeft, State->Picked, State->Errors);
    }
    else
    {
        const bool bPass = State->EnteredOnlyOk == 1 && StageAfter == 1 && bRewardsOk && LootLeft == 0 && State->Errors == 0 && State->Picked == 3;
        UE_LOG(LogTemp, Display, TEXT("RAVEN_HUNTER_CABIN_CHECK pass=%d entered=%d stage=%d enteredOnly=%d shotgun=%d reserve=%d flashlight=%d cigarettes=%d lootLeft=%d picked=%d errors=%d"),
            bPass ? 1 : 0, bHunterCabinFound ? 1 : 0, StageAfter, State->EnteredOnlyOk, Shotguns, Reserve, Flashlights, Cigarettes, LootLeft, State->Picked, State->Errors);
    }
    PickupFixture.Reset();
    if (PC) { PC->ConsoleCommand(TEXT("quit")); }
}
#endif

void AForestGenerator::StartHunterCabinQuest()
{
    if (RavenStages::HasQACommandLineFlags() || UseReferenceBaseline()) { return; }
    if (!NearLandmarks[0].bFound)
    {
        UE_LOG(LogTemp, Warning, TEXT("RAVEN_HUNTER_CABIN placed=0 reason=no_landmark_slot"));
        return;
    }
    bHunterCabinQuestActive = true;
    bHunterCabinFound = false;
    HunterCabinNotFoundTime = 0.0f;
    HunterCabinRelocateAttempt = 0;
    HunterCabinRelocateDelay = HunterCabinRelocateSeconds;
    for (bool& bTaken : HunterCabinLootTaken) { bTaken = false; }
#if !UE_BUILD_SHIPPING
    // QA-фикстура переезда: ускоряем только задержку переезда, сам механизм тот же.
    if (FParse::Param(FCommandLine::Get(), TEXT("RavenHunterCabinRelocateCheck"))) { HunterCabinRelocateDelay = 8.0f; }
#endif
    HunterCabinRadius = static_cast<float>(NearLandmarks[0].Placement.GetLocation().Size2D());
    UE_LOG(LogTemp, Display, TEXT("RAVEN_HUNTER_CABIN placed=1 distanceM=%.1f tile=%d,%d relocateAfter=%.0fs"),
        HunterCabinRadius / 100.0, NearLandmarks[0].Tile.X, NearLandmarks[0].Tile.Y, HunterCabinRelocateDelay);
    GetWorld()->GetTimerManager().SetTimer(HunterCabinTimer, this, &AForestGenerator::UpdateHunterCabinQuest, 0.5f, true, 0.5f);
#if !UE_BUILD_SHIPPING
    if (FParse::Param(FCommandLine::Get(), TEXT("RavenHunterCabinCheck")))
    {
        // QA-фикстура: входим в домик (без телепорта к луту) и проходим пошаговый сценарий подбора
        // RunHunterCabinPickupFixture: этап 2 сразу, награда НЕ выдаётся, вещи лежат и подбираются на E.
        FTimerHandle FixtureSetup;
        GetWorld()->GetTimerManager().SetTimer(FixtureSetup, FTimerDelegate::CreateWeakLambda(this, [this]()
        {
            APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
            ABearOrManCharacter* Character = PC ? Cast<ABearOrManCharacter>(PC->GetPawn()) : nullptr;
            if (!Character || !NearLandmarks[0].bFound)
            {
                UE_LOG(LogTemp, Error, TEXT("RAVEN_HUNTER_CABIN_CHECK pass=0 reason=no_player_or_site"));
                if (PC) { PC->ConsoleCommand(TEXT("quit")); }
                return;
            }
            const FNearLandmark Site = NearLandmarks[0];
            if (!StreamTiles.Contains(Site.Tile)) { BuildStreamTile(Site.Tile); }
            const FVector Inside = GetActorLocation() + Site.Placement.TransformPositionNoScale(RavenCabinToMesh(FVector(0.0f, -80.0f, 110.0f)));
            Character->SetActorLocation(Inside, false, nullptr, ETeleportType::TeleportPhysics);
            if (UCharacterMovementComponent* Move = Character->GetCharacterMovement()) { Move->StopMovementImmediately(); }
            UE_LOG(LogTemp, Display, TEXT("RAVEN_HUNTER_CABIN_CHECK setup tile=%d,%d player=%s"), Site.Tile.X, Site.Tile.Y, *Inside.ToString());
            PickupFixture = MakeShared<FhcPickupFixture>();
            PickupFixture->bRelocate = false;
            FTimerHandle StartTimer;
            GetWorld()->GetTimerManager().SetTimer(StartTimer, FTimerDelegate::CreateWeakLambda(this, [this]()
            {
                if (PickupFixture.IsValid()) { RunHunterCabinPickupFixture(PickupFixture.ToSharedRef()); }
            }), 0.9f, false);
        }), 3.0f, false);
    }
    if (FParse::Param(FCommandLine::Get(), TEXT("RavenHunterCabinRelocateCheck")))
    {
        // QA-фикстура передислокации: игрок «зависает» над спауном (чтобы его не убили и он не вошёл в домик),
        // ждём переезд (ускоренная задержка 8 с), проверяем что домик переехал и этап ещё 1-й, затем входим в новый
        // домик (без выдачи вещей) и проходим пошаговый подбор RunHunterCabinPickupFixture.
        struct FRelocateState { float InitialRadius = 0.0f; FIntPoint InitialTile = FIntPoint::ZeroValue; FVector InitialPlacement = FVector::ZeroVector; };
        TSharedRef<FRelocateState> State = MakeShared<FRelocateState>();
        FTimerHandle SetupTimer, CheckTimer;
        GetWorld()->GetTimerManager().SetTimer(SetupTimer, FTimerDelegate::CreateWeakLambda(this, [this, State, CheckTimer]() mutable
        {
            APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
            ABearOrManCharacter* Character = PC ? Cast<ABearOrManCharacter>(PC->GetPawn()) : nullptr;
            if (!Character || !NearLandmarks[0].bFound)
            {
                UE_LOG(LogTemp, Error, TEXT("RAVEN_HUNTER_CABIN_RELOCATE_CHECK pass=0 reason=no_player_or_site"));
                if (PC) { PC->ConsoleCommand(TEXT("quit")); }
                return;
            }
            State->InitialRadius = HunterCabinRadius;
            State->InitialTile = NearLandmarks[0].Tile;
            State->InitialPlacement = NearLandmarks[0].Placement.GetLocation();
            Character->SetActorLocation(Character->GetActorLocation() + FVector(0.0f, 0.0f, 2500.0f), false, nullptr, ETeleportType::TeleportPhysics);
            if (UCharacterMovementComponent* Move = Character->GetCharacterMovement()) { Move->StopMovementImmediately(); Move->SetMovementMode(MOVE_Flying); }
            UE_LOG(LogTemp, Display, TEXT("RAVEN_HUNTER_CABIN_RELOCATE setup distanceM=%.1f tile=%d,%d"), State->InitialRadius / 100.0, State->InitialTile.X, State->InitialTile.Y);
            GetWorld()->GetTimerManager().SetTimer(CheckTimer, FTimerDelegate::CreateWeakLambda(this, [this, State, Character]() mutable
            {
                const FNearLandmark Site = NearLandmarks[0];
                const double MovedCm = FVector::Dist2D(Site.Placement.GetLocation(), State->InitialPlacement);
                const bool bRelocated = !bHunterCabinFound && MovedCm > 100.0 && HunterCabinRadius >= 1500.0f && HunterCabinRadius <= 11900.0f;
                const int32 StageBefore = Character->GetStages() ? Character->GetStages()->GetStageIndex() : -1;
                if (!StreamTiles.Contains(Site.Tile)) { BuildStreamTile(Site.Tile); }
                const int32 LootAtNewTile = HcFixtureValidPickups(TileLoot, Site.Tile);
                UE_LOG(LogTemp, Display, TEXT("RAVEN_HUNTER_CABIN_RELOCATE moved=%d distanceM=%.1f tile=%d,%d stageBefore=%d loot=%d"),
                    bRelocated ? 1 : 0, HunterCabinRadius / 100.0, Site.Tile.X, Site.Tile.Y, StageBefore, LootAtNewTile);
                const FVector Inside = GetActorLocation() + Site.Placement.TransformPositionNoScale(RavenCabinToMesh(FVector(0.0f, -80.0f, 110.0f)));
                Character->SetActorLocation(Inside, false, nullptr, ETeleportType::TeleportPhysics);
                if (UCharacterMovementComponent* Move = Character->GetCharacterMovement()) { Move->StopMovementImmediately(); Move->SetMovementMode(MOVE_Walking); }
                PickupFixture = MakeShared<FhcPickupFixture>();
                PickupFixture->bRelocate = true;
                PickupFixture->bRelocated = bRelocated;
                PickupFixture->StageBefore = StageBefore;
                PickupFixture->InitialRadius = State->InitialRadius;
                PickupFixture->CurrentRadius = HunterCabinRadius;
                FTimerHandle StartTimer;
                GetWorld()->GetTimerManager().SetTimer(StartTimer, FTimerDelegate::CreateWeakLambda(this, [this]()
                {
                    if (PickupFixture.IsValid()) { RunHunterCabinPickupFixture(PickupFixture.ToSharedRef()); }
                }), 0.9f, false);
            }), 23.0f, false);
        }), 3.0f, false);
    }
    if (FParse::Param(FCommandLine::Get(), TEXT("RavenHunterCabinViewCheck")))
    if (FParse::Param(FCommandLine::Get(), TEXT("RavenHunterCabinViewCheck")))
    {
        // QA-фикстура для скриншотов: вид снаружи на вход с лампой, затем вид внутри избы (лампа под потолком).
        FTimerHandle ViewSetup, ViewInside, ViewQuit;
        GetWorld()->GetTimerManager().SetTimer(ViewSetup, FTimerDelegate::CreateWeakLambda(this, [this, ViewInside, ViewQuit]() mutable
        {
            APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
            ABearOrManCharacter* Character = PC ? Cast<ABearOrManCharacter>(PC->GetPawn()) : nullptr;
            if (!Character || !NearLandmarks[0].bFound)
            {
                UE_LOG(LogTemp, Error, TEXT("RAVEN_HUNTER_CABIN_VIEW pass=0 reason=no_player_or_site"));
                if (PC) { PC->ConsoleCommand(TEXT("quit")); }
                return;
            }
            const FNearLandmark Site = NearLandmarks[0];
            if (!StreamTiles.Contains(Site.Tile)) { BuildStreamTile(Site.Tile); }
            if (AHUD* HUD = PC->GetHUD()) { HUD->bShowHUD = false; }
            PC->SetIgnoreMoveInput(true);
            PC->SetIgnoreLookInput(true);
            const FString Dir = FPaths::ProjectSavedDir() / TEXT("CabinView");
            IFileManager::Get().MakeDirectory(*Dir, true);

            // 1) Снаружи перед входом: лампа над дверью.
            {
                const FVector Reference = GetActorLocation() + Site.Placement.TransformPositionNoScale(RavenCabinToMesh(FVector(-75.0f, -560.0f, 45.0f)));
                FCollisionQueryParams Params(SCENE_QUERY_STAT(RavenCabinView), false, Character);
                FHitResult Ground;
                FVector Feet = Reference;
                if (GetWorld()->LineTraceSingleByChannel(Ground, Reference + FVector(0, 0, 200), Reference - FVector(0, 0, 460), ECC_Pawn, Params)) { Feet = Ground.ImpactPoint; }
                const FVector Stand = Feet + FVector(0, 0, Character->GetSimpleCollisionHalfHeight() + 2);
                Character->SetActorLocation(Stand, false, nullptr, ETeleportType::TeleportPhysics);
                if (UCharacterMovementComponent* Move = Character->GetCharacterMovement()) { Move->StopMovementImmediately(); Move->SetMovementMode(MOVE_Walking); }
                const FVector Eye = Stand + FVector(0, 0, 64);
                const FVector Target = GetActorLocation() + Site.Placement.TransformPositionNoScale(RavenCabinToMesh(FVector(-75.0f, -252.0f, 250.0f)));
                PC->SetControlRotation((Target - Eye).Rotation());
                FTimerHandle EntranceShot;
                GetWorld()->GetTimerManager().SetTimer(EntranceShot, FTimerDelegate::CreateWeakLambda(this, [Dir]()
                {
                    const FString Path = Dir / TEXT("CabinView_Entrance.png");
                    FScreenshotRequest::RequestScreenshot(Path, false, false);
                    UE_LOG(LogTemp, Display, TEXT("RAVEN_HUNTER_CABIN_VIEW shot=%s"), *Path);
                }), 1.5f, false);
            }

            // 2) Внутри избы: висячая лампа, лавка, интерьер.
            GetWorld()->GetTimerManager().SetTimer(ViewInside, FTimerDelegate::CreateWeakLambda(this, [this, PC, Character, Site, Dir, ViewQuit]() mutable
            {
                const FVector Reference = GetActorLocation() + Site.Placement.TransformPositionNoScale(RavenCabinToMesh(FVector(-55.0f, -150.0f, 45.0f)));
                FCollisionQueryParams Params(SCENE_QUERY_STAT(RavenCabinView), false, Character);
                FHitResult Ground;
                FVector Feet = Reference;
                if (GetWorld()->LineTraceSingleByChannel(Ground, Reference + FVector(0, 0, 120), Reference - FVector(0, 0, 200), ECC_Pawn, Params)) { Feet = Ground.ImpactPoint; }
                const FVector Stand = Feet + FVector(0, 0, Character->GetSimpleCollisionHalfHeight() + 2);
                Character->SetActorLocation(Stand, false, nullptr, ETeleportType::TeleportPhysics);
                if (UCharacterMovementComponent* Move = Character->GetCharacterMovement()) { Move->StopMovementImmediately(); Move->SetMovementMode(MOVE_Walking); }
                // Руки пусты (выбираем пустой слот), чтобы телефон в руке не загораживал лут на лавке.
                if (UInventoryComponent* Inv = Character->GetInventory())
                {
                    const int32 FreeSlot = Inv->FindFreeSlot();
                    if (FreeSlot != INDEX_NONE) { Inv->SelectSlot(FreeSlot); }
                }
                const FVector Eye = Stand + FVector(0, 0, 64);
                const FVector Target = GetActorLocation() + Site.Placement.TransformPositionNoScale(RavenCabinToMesh(FVector(40.0f, 90.0f, 185.0f)));
                PC->SetControlRotation((Target - Eye).Rotation());
                FTimerHandle InsideShot;
                GetWorld()->GetTimerManager().SetTimer(InsideShot, FTimerDelegate::CreateWeakLambda(this, [Dir]()
                {
                    const FString Path = Dir / TEXT("CabinView_Interior.png");
                    FScreenshotRequest::RequestScreenshot(Path, false, false);
                    UE_LOG(LogTemp, Display, TEXT("RAVEN_HUNTER_CABIN_VIEW shot=%s"), *Path);
                }), 1.5f, false);
                GetWorld()->GetTimerManager().SetTimer(ViewQuit, FTimerDelegate::CreateWeakLambda(this, [this, PC]()
                {
                    UE_LOG(LogTemp, Display, TEXT("RAVEN_HUNTER_CABIN_VIEW done=1"));
                    if (PC) { PC->ConsoleCommand(TEXT("quit")); }
                }), 3.2f, false);
            }), 3.2f, false);
        }), 3.0f, false);
    }
#endif
}

void AForestGenerator::UpdateHunterCabinQuest()
{
    if (!bHunterCabinQuestActive || bHunterCabinFound || !NearLandmarks[0].bFound || !GetWorld()) { return; }
    APlayerController* PC = GetWorld()->GetFirstPlayerController();
    APawn* Pawn = PC ? PC->GetPawn() : nullptr;
    if (!Pawn) { return; }
    const FVector WorldLoc = Pawn->GetActorLocation();
    const FVector Local = NearLandmarks[0].Placement.InverseTransformPositionNoScale(WorldLoc - GetActorLocation());
    // Интерьер открытой избы: пол 540x440 см (|X|<270, |Y|<220), стены 215/284 см.
    // Вход — дверь в локальной стене -Y. Срабатывает, когда игрок реально зашёл внутрь.
    const bool bInside = FMath::Abs(Local.X) < 245.0 && FMath::Abs(Local.Y) < 200.0 && Local.Z > -70.0 && Local.Z < 240.0;
    if (bInside)
    {
        bHunterCabinFound = true;
        GetWorld()->GetTimerManager().ClearTimer(HunterCabinTimer);
        UE_LOG(LogTemp, Display, TEXT("RAVEN_HUNTER_CABIN entered=1 tile=%d,%d"), NearLandmarks[0].Tile.X, NearLandmarks[0].Tile.Y);
        // Вход в домик охотника переводит игру на 2-й этап (враги чаще).
        // Вещи (дробовик, пачка сигарет, фонарик) при входе НЕ выдаются — они лежат внутри и подбираются на E
        // (ARavenLootPickup: подобрал → предмет в инвентаре, находка исчезает с карты).
        if (ABearOrManCharacter* Character = Cast<ABearOrManCharacter>(Pawn))
        {
            if (URavenStageComponent* Stages = Character->GetStages())
            {
                if (Stages->GetStageIndex() < 1) { Stages->SetStageIndex(1); }
            }
        }
        return;
    }

    HunterCabinNotFoundTime += 0.5f;
    if (HunterCabinNotFoundTime < HunterCabinRelocateDelay) { return; }

    // Долго не находим — передислоцируем домик ближе к игроку.
    const FVector CabinOffset = NearLandmarks[0].Placement.GetLocation() + GetActorLocation() - WorldLoc;
    const float CurrentDist = static_cast<float>(CabinOffset.Size2D());
    // Игрок уже рядом с домиком (просто ещё не зашёл) — не трогаем.
    if (CurrentDist < static_cast<float>(HunterCabinMinRadius) + 800.0f) { return; }
    const FIntPoint OldTile = NearLandmarks[0].Tile;
    ++HunterCabinRelocateAttempt;
    if (RelocateHunterCabinNear(WorldLoc, CurrentDist))
    {
        HunterCabinNotFoundTime = 0.0f;
        HunterCabinRelocateAttempt = 0;
        UE_LOG(LogTemp, Display, TEXT("RAVEN_HUNTER_CABIN relocated=1 distanceM=%.1f tile=%d,%d from=%d,%d"),
            HunterCabinRadius / 100.0, NearLandmarks[0].Tile.X, NearLandmarks[0].Tile.Y, OldTile.X, OldTile.Y);
    }
    else
    {
        // Подходящего места не нашли — попробуем ещё раз через половину интервала (другое зерно / следующие тайлы).
        HunterCabinNotFoundTime = HunterCabinRelocateDelay * 0.5f;
        UE_LOG(LogTemp, Warning, TEXT("RAVEN_HUNTER_CABIN relocate_failed fromM=%.1f attempt=%d"), CurrentDist / 100.0, HunterCabinRelocateAttempt);
    }
}

bool AForestGenerator::RelocateHunterCabinNear(const FVector& WorldAround, float CurrentDistance)
{
    if (!NearLandmarks[0].bFound || !GetWorld()) { return false; }
    const FVector LocalCenter = WorldAround - GetActorLocation();
    const FVector2D PlayerLocal(LocalCenter.X, LocalCenter.Y);
    const FIntPoint PlayerTile = ForestTile(PlayerLocal);
    const FIntPoint OldTile = NearLandmarks[0].Tile;
    const FIntPoint LookoutTile = NearLandmarks[1].bFound ? NearLandmarks[1].Tile : FIntPoint(MAX_int32, MAX_int32);
    const FVector2D Footprint(358.0, 304.0);
    const uint32 Salt = static_cast<uint32>(Rng.GetInitialSeed()) ^
        static_cast<uint32>(GetTypeHash(FIntPoint(FMath::RoundToInt(WorldAround.X), FMath::RoundToInt(WorldAround.Y)))) ^
        0x2f6d1a93u ^ (static_cast<uint32>(HunterCabinRelocateAttempt) * 0x9e3779b9u);

    // Тайлы не дальше 4 от игрока (окно стриминга PreloadRadius=4): домик строим/перестраиваем сразу.
    // Сортируем по удалённости от игрока (сначала ближайшие) — переезд делает домик ближе.
    TArray<FIntPoint> Tiles;
    for (int32 Y = -4; Y <= 4; ++Y)
    {
        for (int32 X = -4; X <= 4; ++X)
        {
            const FIntPoint K = PlayerTile + FIntPoint(X, Y);
            if (K == OldTile || K == LookoutTile) { continue; }
            const FVector2D Low(static_cast<double>(K.X) * StreamTileSize, static_cast<double>(K.Y) * StreamTileSize);
            const FVector2D High = Low + FVector2D(static_cast<double>(StreamTileSize), static_cast<double>(StreamTileSize));
            // Тайлы, целиком лежащие в legacy-зоне вокруг спауна (Generate), BuildStreamTile пропускает —
            // домик там не построится.
            const FVector2D Far(FMath::Max(FMath::Abs(Low.X), FMath::Abs(High.X)), FMath::Max(FMath::Abs(Low.Y), FMath::Abs(High.Y)));
            if (Far.SizeSquared() < FMath::Square(static_cast<double>(ForestRadius))) { continue; }
            Tiles.Add(K);
        }
    }
    Tiles.Sort([&](const FIntPoint& A, const FIntPoint& B)
    {
        const FVector2D CA((A.X + 0.5) * StreamTileSize, (A.Y + 0.5) * StreamTileSize);
        const FVector2D CB((B.X + 0.5) * StreamTileSize, (B.Y + 0.5) * StreamTileSize);
        return FVector2D::DistSquared(CA, PlayerLocal) < FVector2D::DistSquared(CB, PlayerLocal);
    });
    if (Tiles.IsEmpty()) { return false; }

    // Каждый срез из 12 ближайших тайлов пробуем дважды (с разным зерном): сначала ищем только строго ближе
    // текущего домика; если все срезы не дали результата — ищем в любом месте в радиусе стартового кольца.
    constexpr int32 TilesPerAttempt = 12;
    const int32 SliceCount = FMath::Max(1, FMath::DivideAndRoundUp(Tiles.Num(), TilesPerAttempt));
    const int32 TryIndex = FMath::Max(0, HunterCabinRelocateAttempt - 1);
    const bool bCloserOnly = TryIndex < SliceCount * 2;
    const int32 SliceIdx = bCloserOnly ? (TryIndex / 2) : ((TryIndex - SliceCount * 2) % SliceCount);
    const int32 SliceStart = SliceIdx * TilesPerAttempt;
    const int32 SliceEnd = FMath::Min(SliceStart + TilesPerAttempt, Tiles.Num());
    // Верхняя граница расстояния от игрока до нового домика.
    const double MinRad = static_cast<double>(HunterCabinMinRadius);
    const double MaxRad = bCloserOnly
        ? FMath::Max(MinRad + 400.0, static_cast<double>(CurrentDistance) - 100.0)
        : static_cast<double>(HunterCabinInitialRadiusMax);

    // Та же логика, что и в PlanNearLandmarks: 4 прохода по строгости рельефа (34 / 85 / 85 / 250 см),
    // домик ставим только в проходимом (открытом) варианте. На поздних проходах — посадка на грунт.
    FIntPoint BestTile = OldTile;
    FTransform NewPlacement;
    bool bPlaced = false;
    for (int32 Pass = 0; Pass < 4 && !bPlaced; ++Pass)
    {
        const float Grade = Pass == 0 ? 34.0f : (Pass < 3 ? 85.0f : 250.0f);
        for (int32 TileIndex = SliceStart; TileIndex < SliceEnd && !bPlaced; ++TileIndex)
        {
            const FIntPoint K = Tiles[TileIndex];
            const FVector2D Mid((K.X + 0.5) * StreamTileSize, (K.Y + 0.5) * StreamTileSize);
            FRandomStream TileRng(static_cast<int32>(HashCombineFast(Salt, GetTypeHash(K)) ^ (static_cast<uint32>(Pass) * 0x85ebca6bu)));
            for (int32 Trial = 0; Trial < 28; ++Trial)
            {
                const float Yaw = TileRng.FRandRange(-180.0f, 180.0f);
                const double Radians = FMath::DegreesToRadians(static_cast<double>(Yaw));
                const double C = FMath::Abs(FMath::Cos(Radians)), S = FMath::Abs(FMath::Sin(Radians));
                const double EX = Footprint.X + 325.0, EY = Footprint.Y + 325.0;
                const double XCap = FMath::Max(0.0, 1180.0 - C * EX - S * EY);
                const double YCap = FMath::Max(0.0, 1180.0 - S * EX - C * EY);
                const double X = TileRng.FRandRange(-1.0f, 1.0f) * XCap;
                const double Y = TileRng.FRandRange(-1.0f, 1.0f) * YCap;
                const FVector2D P = Mid + FVector2D(X, Y);
                const double DistSq = FVector2D::DistSquared(P, PlayerLocal);
                if (DistSq < FMath::Square(MinRad) || DistSq > FMath::Square(MaxRad)) { continue; }
                FTransform Candidate;
                if (!TryLandmarkGround(P, FRotator(0.0f, Yaw, 0.0f), Footprint, Grade, Candidate)) { continue; }
                if (Pass != 0) { Candidate.SetLocation(FVector(P.X, P.Y, GroundHeightAt(P) - 2.0f)); }
                if (!IsOpenCabinMesh(ResolveCabinMesh(Candidate, [this](const FVector2D& XY) { return GroundHeightAt(XY); }))) { continue; }
                NewPlacement = Candidate;
                BestTile = K;
                bPlaced = true;
                break;
            }
        }
    }
    if (!bPlaced) { return false; }

    NearLandmarks[0].bFound = true;
    NearLandmarks[0].bGradeSeat = false;
    NearLandmarks[0].Tile = BestTile;
    NearLandmarks[0].Placement = NewPlacement;
    HunterCabinRadius = static_cast<float>(FVector2D::Distance(FVector2D(NewPlacement.GetLocation().X, NewPlacement.GetLocation().Y), PlayerLocal));

    // Старый тайл перестраиваем без домика, новый — с домиком и лутом (лут спавнится в BuildStreamTile).
    const bool bHadOld = StreamTiles.Contains(OldTile);
    const bool bHadNew = StreamTiles.Contains(BestTile);
    if (bHadOld) { RemoveStreamTile(OldTile); BuildStreamTile(OldTile); }
    if (bHadNew) { RemoveStreamTile(BestTile); }
    BuildStreamTile(BestTile);
    UE_LOG(LogTemp, Display, TEXT("RAVEN_HUNTER_CABIN relocate_rebuilt newTile=%d,%d hadOld=%d hadNew=%d newInMap=%d loot=%d"),
        BestTile.X, BestTile.Y, bHadOld ? 1 : 0, bHadNew ? 1 : 0,
        StreamTiles.Contains(BestTile) ? 1 : 0, TileLoot.Contains(BestTile) ? TileLoot[BestTile].Num() : 0);
    return true;
}

bool AForestGenerator::TryLandmarkGround(const FVector2D& P, const FRotator& Rotation, const FVector2D& Footprint, float Grade, FTransform& Placement) const
{
    const int32 LayoutSeed = Rng.GetInitialSeed();
    if (IsReliefTile(P) || DistantHabitatAt(P, LayoutSeed) == ERavenwoodHabitat::WetHollow) { return false; }
    const FTransform Level(Rotation);
    float Lowest = TNumericLimits<float>::Max(), Highest = TNumericLimits<float>::Lowest();
    for (int32 J = -1; J <= 1; ++J)
    {
        for (int32 I = -1; I <= 1; ++I)
        {
            const FVector Offset = Level.TransformVectorNoScale(FVector((Footprint.X + 40) * I, (Footprint.Y + 40) * J, 0));
            const FVector2D Q = P + FVector2D(Offset.X, Offset.Y);
            if (MeadowOpenness(Q, LayoutSeed) > 0.15f || IsReliefTile(Q)) { return false; }
            const float Height = GroundHeightAt(Q);
            Lowest = FMath::Min(Lowest, Height); Highest = FMath::Max(Highest, Height);
        }
    }
    if (Highest - Lowest > Grade) { return false; }
    Placement = FTransform(Rotation, FVector(P.X, P.Y, Lowest - 2.0f));
    return true;
}

void AForestGenerator::PlanNearLandmarks()
{
    NearLandmarks[0] = FNearLandmark{};
    NearLandmarks[1] = FNearLandmark{};
    for (int32 Type = 0; Type < 2; ++Type)
    {
        const bool bLookout = Type == 1;
        if (!LoadForestLandmark(bLookout))
        {
            UE_LOG(LogTemp, Error, TEXT("RAVENWOOD_LANDMARK_PLAN type=%s installedAsset=0"), bLookout ? TEXT("lookout") : TEXT("cabin"));
            continue;
        }
        FNearLandmark& Site = NearLandmarks[Type];
        // В обычной игре домик охотника — сюжетный: ставим его ближе к спауну (56–98 м, надо найти)
        // и только в проходимом (открытом) варианте. QA-режимы сохраняют прежний план (91–156 м).
        const bool bQuestCabin = !bLookout && !RavenStages::HasQACommandLineFlags();
        const FVector2D Footprint = bLookout ? FVector2D(210, 260) : FVector2D(358, 304);
        const double DesiredRadius = bLookout ? 15100.0 : (bQuestCabin ? 7000.0 : 12000.0);
        const double MinRadius = bLookout ? 11200.0 : (bQuestCabin ? HunterCabinInitialRadiusMin : 9100.0);
        const uint32 Salt = static_cast<uint32>(Rng.GetInitialSeed()) ^ (bLookout ? 0x8bc32717u : 0x7d4feb2du);
        const auto Score = [&](FIntPoint K)
        {
            const double R = FVector2D((K.X + 0.5) * StreamTileSize, (K.Y + 0.5) * StreamTileSize).Size();
            return FMath::Abs(R - DesiredRadius) + HashCombineFast(Salt, GetTypeHash(K)) % 1350u;
        };
        TArray<FIntPoint> Sites;
        for (int32 Y = -13; Y <= 12; ++Y) for (int32 X = -13; X <= 12; ++X)
        {
            const double R = FVector2D((X + 0.5) * StreamTileSize, (Y + 0.5) * StreamTileSize).Size();
            if (R >= MinRadius - 600.0 && R <= 30400.0) { Sites.Add(FIntPoint(X, Y)); }
        }
        Sites.StableSort([&](FIntPoint A, FIntPoint B) { return Score(A) < Score(B); });
        // Prefer natural grade near the player. If needed, seat a foundation on a gently
        // blended contour, never over meadow, wet hollow or relief geometry. Last pass
        // expands the search radius rather than moving the structure to spawn.
        for (int32 Pass = 0; Pass < 4 && !Site.bFound; ++Pass) for (FIntPoint Key : Sites)
        {
            if (Site.bFound) { break; }
            const FVector2D Mid((Key.X + 0.5) * StreamTileSize, (Key.Y + 0.5) * StreamTileSize);
            const double MaxRadius = Pass < 2 ? (bLookout ? 18500.0 : (bQuestCabin ? HunterCabinInitialRadiusMax : 15600.0))
                : (bQuestCabin ? 12500.0 : 29800.0);
            if (Mid.SizeSquared() > FMath::Square(MaxRadius + 600.0)) { continue; }
            FRandomStream Local(static_cast<int32>(HashCombineFast(Salt, GetTypeHash(Key))));
            for (int32 Trial = 0; Trial < (bQuestCabin ? 28 : 12); ++Trial)
            {
                const float Yaw = Local.FRandRange(-180.0f, 180.0f);
                const double Radians = FMath::DegreesToRadians(static_cast<double>(Yaw));
                const double C = FMath::Abs(FMath::Cos(Radians)), S = FMath::Abs(FMath::Sin(Radians));
                const double EX = Footprint.X + 325.0, EY = Footprint.Y + 325.0;
                const double XCap = 1180.0 - C * EX - S * EY, YCap = 1180.0 - S * EX - C * EY;
                const double X = Local.FRandRange(-1.0f, 1.0f) * XCap, Y = Local.FRandRange(-1.0f, 1.0f) * YCap;
                const FVector2D P = Mid + FVector2D(X, Y);
                if (P.SizeSquared() < FMath::Square(MinRadius) || P.SizeSquared() > FMath::Square(MaxRadius)) { continue; }
                if (bLookout && NearLandmarks[0].bFound)
                {
                    const FVector Other = NearLandmarks[0].Placement.GetLocation();
                    if ((P - FVector2D(Other.X, Other.Y)).SizeSquared() < FMath::Square(10200.0)) { continue; }
                }
                const float Grade = Pass == 0 ? (bLookout ? 42.0f : 34.0f) : Pass < 3 ? 85.0f : 250.0f;
                if (!TryLandmarkGround(P, FRotator(0, Yaw, 0), Footprint, Grade, Site.Placement)) { continue; }
                Site.bGradeSeat = Pass != 0;
                if (Site.bGradeSeat) { Site.Placement.SetLocation(FVector(P.X, P.Y, GroundHeightAt(P) - 2.0f)); }
                // Сюжетный домик охотника должен быть проходимым (открытая изба с полом и дверью).
                if (bQuestCabin && !IsOpenCabinMesh(ResolveCabinMesh(Site.Placement, [this](const FVector2D& XY) { return GroundHeightAt(XY); }))) { continue; }
                Site.bFound = true;
                Site.Tile = Key;
                break;
            }
        }
        if (Site.bFound)
        {
            UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_LANDMARK_PLAN type=%s installedAsset=1 tile=%d,%d distanceM=%.1f seated=%d"),
                bLookout ? TEXT("lookout") : TEXT("cabin"), Site.Tile.X, Site.Tile.Y,
                Site.Placement.GetLocation().Size2D()/100.0, Site.bGradeSeat);
        }
        else { UE_LOG(LogTemp, Error, TEXT("RAVENWOOD_LANDMARK_PLAN type=%s no safe pocket"), bLookout ? TEXT("lookout") : TEXT("cabin")); }
    }
}

bool AForestGenerator::FindLandmark(FIntPoint Key, FTransform& Placement, FVector2D& Footprint, bool& bLookout) const
{
    for (int32 Type = 0; Type < 2; ++Type)
    {
        const FNearLandmark& Site = NearLandmarks[Type];
        if (!Site.bFound || Key != Site.Tile) { continue; }
        bLookout = Type == 1;
        Placement = Site.Placement;
        Footprint = bLookout ? FVector2D(210, 260) : FVector2D(358, 304);
        return true;
    }
    // Reject non-owner tiles before any height queries; no draws from terrain/forest RNG.
    FRandomStream Random;
    FIntPoint OwnerTile(0, 0);
    const int32 LayoutSeed = Rng.GetInitialSeed();
    if (!LandmarkTileForCell(LandmarkCellForTile(Key), LayoutSeed, Random, OwnerTile) || OwnerTile != Key) { return false; }

    bLookout = Random.FRand() < 0.37f;
    Footprint = bLookout ? FVector2D(210, 260) : FVector2D(358, 304);
    const FVector2D Middle((Key.X + 0.5) * StreamTileSize, (Key.Y + 0.5) * StreamTileSize);
    if (Middle.SizeSquared() < FMath::Square(LandmarkStartExclusionCm - 235.0)) { return false; }

    constexpr int32 OriginalTrials = 8;
    constexpr int32 SideTrials = 12;
    constexpr double MaxSideOffset = 650.0;
    for (int32 Trial = 0; Trial < OriginalTrials + SideTrials; ++Trial)
    {
        double X = Random.FRandRange(-165.0f, 165.0f);
        double Y = Random.FRandRange(-165.0f, 165.0f);
        const float Yaw = Random.FRandRange(-180.0f, 180.0f);
        if (Trial >= OriginalTrials)
        {
            // Search the four sides of the same tile before discarding it. Fit the full
            // rotated no-deadfall rectangle, including its 325 cm buffer, inside the tile.
            const double Radians = FMath::DegreesToRadians(static_cast<double>(Yaw));
            const double C = FMath::Abs(FMath::Cos(Radians));
            const double S = FMath::Abs(FMath::Sin(Radians));
            const double ExtentX = Footprint.X + 325.0, ExtentY = Footprint.Y + 325.0;
            const double Room = StreamTileSize * 0.5 - 20.0;
            const double SlideX = FMath::Clamp(Room - C * ExtentX - S * ExtentY, 0.0, MaxSideOffset);
            const double SlideY = FMath::Clamp(Room - S * ExtentX - C * ExtentY, 0.0, MaxSideOffset);
            const int32 Side = (Trial - OriginalTrials) % 4;
            const double SideSign = Side < 2 ? 1.0 : -1.0;
            X /= 165.0; Y /= 165.0;
            if (Side % 2 == 0) { X = SideSign * (0.72 + 0.28 * FMath::Abs(X)); }
            else { Y = SideSign * (0.72 + 0.28 * FMath::Abs(Y)); }
            X *= SlideX; Y *= SlideY;
        }
        const FVector2D P = Middle + FVector2D(X, Y);
        if (P.SizeSquared() < FMath::Square(LandmarkStartExclusionCm)) { continue; }
        bool bNearLandmark = false;
        for (const FNearLandmark& Site : NearLandmarks)
        {
            if (!Site.bFound) { continue; }
            const FVector Near = Site.Placement.GetLocation();
            bNearLandmark |= (P - FVector2D(Near.X, Near.Y)).SizeSquared() < FMath::Square(10700.0);
        }
        if (bNearLandmark) { continue; }
        if (TryLandmarkGround(P, FRotator(0, Yaw, 0), Footprint, bLookout ? 42.0f : 34.0f, Placement)) { return true; }
    }
    return false;
}

void AForestGenerator::CollectEscapeSites(const FVector& Origin,TArray<RavenEscape::FSite>& Out) const
{
    // Bounded read-only existing landmark owner cells, no world generation.
    const auto Add=[&](const FIntPoint& Key,const FTransform& At,bool bLookout)
    {
        RavenEscape::FSite S;
        S.bValid=true;S.Tile=Key;S.Role=bLookout?RavenEscape::ERole::Radio:RavenEscape::ERole::Note;
        S.World=GetActorLocation()+At.GetLocation();
        if (!IsEscapeSiteUnavailable(S) &&
            !Out.ContainsByPredicate([&](const RavenEscape::FSite& V){return V.Tile==Key && V.Role==S.Role;}))
        { Out.Add(S); }
    };
    for (int32 I=0;I<2;++I)
    {
        if (NearLandmarks[I].bFound) { Add(NearLandmarks[I].Tile,NearLandmarks[I].Placement,I==1); }
    }
    const FVector Local=Origin-GetActorLocation();
    const FIntPoint Cell=LandmarkCellForTile(ForestTile(FVector2D(Local.X,Local.Y)));
    for (int32 Y=-2;Y<=2;++Y) for (int32 X=-2;X<=2;++X)
    {
        FRandomStream LocalRandom;FIntPoint Key;
        if (!LandmarkTileForCell(Cell+FIntPoint(X,Y),Rng.GetInitialSeed(),LocalRandom,Key)) { continue; }
        FTransform At;FVector2D Footprint;bool bLookout=false;
        if (FindLandmark(Key,At,Footprint,bLookout)) { Add(Key,At,bLookout); }
    }
}

bool AForestGenerator::GetEscapePlan(const FVector& Origin,RavenEscape::FSite& Note,RavenEscape::FSite& Radio) const
{
    Note=RavenEscape::FSite{};Radio=RavenEscape::FSite{};
    if (!RavenEscape::IsEnabled() || !StreamEscapeNote || !StreamEscapeRadio || !LoadForestLandmark(false) || !LoadForestLandmark(true)) { return false; }
    // Fast path: existing introductory pair without any bounded fallback scan.
    if (NearLandmarks[0].bFound && NearLandmarks[1].bFound)
    {
        RavenEscape::FSite A,B;
        A.bValid=B.bValid=true;A.Role=RavenEscape::ERole::Note;B.Role=RavenEscape::ERole::Radio;
        A.Tile=NearLandmarks[0].Tile;B.Tile=NearLandmarks[1].Tile;
        A.World=GetActorLocation()+NearLandmarks[0].Placement.GetLocation();
        B.World=GetActorLocation()+NearLandmarks[1].Placement.GetLocation();
        const double Length=FVector::Dist2D(Origin,A.World)+FVector::Dist2D(A.World,B.World);
        if (!IsEscapeSiteUnavailable(A) && !IsEscapeSiteUnavailable(B) && Length<=45000.0)
        { Note=A;Radio=B;return true; }
    }
    TArray<RavenEscape::FSite> Sites;CollectEscapeSites(Origin,Sites);
    // Fallback only existing sites inside the modest straight-line budget.
    double Best=45000.0;bool bFound=false;
    for (const RavenEscape::FSite& A:Sites) for (const RavenEscape::FSite& B:Sites)
    {
        if (A.Role!=RavenEscape::ERole::Note || B.Role!=RavenEscape::ERole::Radio || A.Tile==B.Tile) { continue; }
        const double Length=FVector::Dist2D(Origin,A.World)+FVector::Dist2D(A.World,B.World);
        if (Length>45000.0) { continue; }
        const bool bIntro=NearLandmarks[0].bFound && NearLandmarks[1].bFound &&
            A.Tile==NearLandmarks[0].Tile && B.Tile==NearLandmarks[1].Tile;
        if (bIntro) { Note=A;Radio=B;return true; }
        if (!bFound || Length<Best) { bFound=true;Best=Length;Note=A;Radio=B; }
    }
    return bFound;
}

bool AForestGenerator::FindEscapeSite(RavenEscape::ERole RequestedRole,const FVector& From,const FIntPoint& Exclude,RavenEscape::FSite& Out) const
{
    Out=RavenEscape::FSite{};
    if (!RavenEscape::IsEnabled() || !StreamEscapeNote || !StreamEscapeRadio) { return false; }
    TArray<RavenEscape::FSite> Sites;CollectEscapeSites(From,Sites);
    double Best=35000.0;
    for (const RavenEscape::FSite& S:Sites)
    {
        const double D=FVector::Dist2D(From,S.World);
        if (S.Role==RequestedRole && S.Tile!=Exclude && D<Best) { Best=D;Out=S; }
    }
    return Out.bValid;
}

bool AForestGenerator::IsEscapeSiteUnavailable(const RavenEscape::FSite& Site) const
{
    if (!Site.bValid) { return true; }
    const FStreamTile* T=StreamTiles.Find(Site.Tile);
    return T && T->bEscapeAnchorTried && (!T->EscapeTarget.Prop.IsValid() || T->EscapeTarget.Site.Role!=Site.Role);
}

bool AForestGenerator::IsEscapeTargetCurrent(const RavenEscape::FTarget& Target) const
{
    if (!RavenEscape::IsEnabled() || !Target.Site.bValid || Target.Seed!=Rng.GetInitialSeed()) { return false; }
    const FStreamTile* T=StreamTiles.Find(Target.Site.Tile);
    UStaticMeshComponent* Prop=Target.Prop.Get();
    const UStaticMesh* Expected=Target.Site.Role==RavenEscape::ERole::Note?StreamEscapeNote.Get():StreamEscapeRadio.Get();
    const FVector LocalPoint=Target.Site.Role==RavenEscape::ERole::Note?FVector(9,0,100):FVector(20,0,85);
    return T && IsValid(Prop) && Expected && T->EscapeTarget.Prop.Get()==Prop &&
        T->EscapeTarget.Site.Role==Target.Site.Role && Prop->GetOwner()==this && Prop->IsRegistered() &&
        Prop->IsVisible() && Prop->GetStaticMesh()==Expected && Prop->GetCollisionEnabled()==ECollisionEnabled::NoCollision &&
        Prop->GetComponentTransform().GetScale3D().Equals(FVector::OneVector,.001) &&
        Prop->GetComponentTransform().TransformPositionNoScale(LocalPoint).Equals(Target.Point,.5);
}

bool AForestGenerator::GetEscapeTargetForSite(const RavenEscape::FSite& Site,RavenEscape::FTarget& Out) const
{
    Out=RavenEscape::FTarget{};
    if (!Site.bValid) { return false; }
    const FStreamTile* T=StreamTiles.Find(Site.Tile);
    if (!T || T->EscapeTarget.Site.Role!=Site.Role || !IsEscapeTargetCurrent(T->EscapeTarget)) { return false; }
    Out=T->EscapeTarget;return true;
}

bool AForestGenerator::FindEscapeTargetInReach(const ABearOrManCharacter* Player,float Range,RavenEscape::FTarget& Out) const
{
    Out=RavenEscape::FTarget{};
    if (!RavenEscape::IsEnabled() || !IsValid(Player) || Player->GetHealth()<=0.f || !Player->GetFirstPersonCamera()) { return false; }
    const UCameraComponent* Camera=Player->GetFirstPersonCamera();
    const FVector Eye=Camera->GetComponentLocation(),Forward=Camera->GetForwardVector();
    const FVector Local=Eye-GetActorLocation();
    const FIntPoint Cell=ForestTile(FVector2D(Local.X,Local.Y));
    double Closest=Range+1.0;
    // At most nine tiles, one candidate LOS trace after cheap cone/range checks.
    for (int32 Y=-1;Y<=1;++Y) for (int32 X=-1;X<=1;++X)
    {
        const FStreamTile* T=StreamTiles.Find(Cell+FIntPoint(X,Y));
        if (!T || !IsEscapeTargetCurrent(T->EscapeTarget)) { continue; }
        const RavenEscape::FTarget& A=T->EscapeTarget;
        // The visual prop has no collider. Do not allow interacting through
        // its own rear surface: the eye must lie on the actual +X front side.
        const FTransform PropWorld=A.Prop->GetComponentTransform();
        const FVector LocalEye=PropWorld.InverseTransformPositionNoScale(Eye);
        const FVector LocalPoint=PropWorld.InverseTransformPositionNoScale(A.Point);
        if (LocalEye.X<=LocalPoint.X+3.0) { continue; }
        const FVector Delta=A.Point-Eye;
        const double Along=FVector::DotProduct(Delta,Forward);
        if (Along<=0.0 || Along>Range || Delta.SizeSquared()>FMath::Square(static_cast<double>(Range)) ||
            (Delta-Forward*Along).SizeSquared()>FMath::Square(22.0) || Along>=Closest) { continue; }
        Closest=Along;Out=A;
    }
    if (!Out.Prop.IsValid()) { return false; }
    FCollisionQueryParams Query(SCENE_QUERY_STAT(RavenEscapeUse),false,Player);
    FHitResult Hit;
    if (GetWorld()->LineTraceSingleByChannel(Hit,Eye,Out.Point,ECC_Visibility,Query))
    { Out=RavenEscape::FTarget{};return false; }
    return true;
}

bool AForestGenerator::IsEscapeTerrain(const FStreamTile& Tile,const UPrimitiveComponent* Component) const
{
    const UProceduralMeshComponent* Ground=Cast<UProceduralMeshComponent>(Component);
    if (!IsValid(Ground) || !Ground->IsRegistered() || Ground->GetOwner()!=this ||
        Ground->GetCollisionObjectType()!=ECC_WorldStatic ||
        Ground->GetCollisionEnabled()==ECollisionEnabled::NoCollision) { return false; }
    if (Tile.EscapeGround.Get()==Ground) { return StreamGround && Ground->GetMaterial(0)==StreamGround.Get(); }
    return EscapeNearGroundMaterial.IsValid() && Ground->GetMaterial(0)==EscapeNearGroundMaterial.Get() &&
        EscapeNearGround.ContainsByPredicate([Ground](const TWeakObjectPtr<UProceduralMeshComponent>& W){return W.Get()==Ground;});
}

void AForestGenerator::TryInstallEscapeProp(FStreamTile& Tile,const FIntPoint& Key,const FTransform& Landmark,
    const FVector2D& Footprint,bool bLookout,UStaticMeshComponent* Model)
{
    if (!RavenEscape::IsEnabled() || !IsValid(Model) || !Model->IsRegistered() || !Model->IsVisible()) { return; }
    Tile.bEscapeAnchorTried=true;
    UStaticMesh* Mesh=bLookout?StreamEscapeRadio.Get():StreamEscapeNote.Get();
    if (!Mesh) { return; }
    ABearOrManCharacter* Player=nullptr;
    if (APlayerController* PC=GetWorld()->GetFirstPlayerController()) { Player=Cast<ABearOrManCharacter>(PC->GetPawn()); }
    if (!Player) { for (TActorIterator<ABearOrManCharacter> It(GetWorld());It;++It) { Player=*It;break; } }
    if (!Player || !Player->GetCapsuleComponent() || !Player->GetFirstPersonCamera()) { return; }
    const float Radius=Player->GetCapsuleComponent()->GetScaledCapsuleRadius();
    const float Half=Player->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    const float EyeOffset=FMath::Clamp(static_cast<float>(Player->GetFirstPersonCamera()->GetRelativeLocation().Z),40.f,80.f);
    const FCollisionShape Capsule=FCollisionShape::MakeCapsule(Radius+1.f,Half-2.f);
    // Seat selection must not depend on transient living NPCs, player or
    // dropped dynamic items. Query actual static geometry only; interaction
    // itself still uses ordinary dynamic-aware ECC_Visibility.
    FCollisionQueryParams Query(SCENE_QUERY_STAT(RavenEscapeAnchor),true,Player);
    const FCollisionObjectQueryParams StaticObjects(ECC_WorldStatic);
    const auto FloorAt=[&](const FVector2D& XY,FVector& Floor)->bool
    {
        if (ForestTile(XY)!=Key) { return false; }
        const FVector Expected=GetActorLocation()+FVector(XY.X,XY.Y,GroundHeightAt(XY));
        FHitResult Hit;
        if (!GetWorld()->LineTraceSingleByObjectType(Hit,Expected+FVector(0,0,180),Expected-FVector(0,0,180),StaticObjects,Query) ||
            !IsEscapeTerrain(Tile,Hit.GetComponent()) ||
            Hit.ImpactNormal.Z<.76f || FMath::Abs(Hit.ImpactPoint.Z-Expected.Z)>12.0) { return false; }
        if (SampleForestAudio(Hit.ImpactPoint).WaterDepthCm>1.5f) { return false; }
        Floor=Hit.ImpactPoint;return true;
    };
    const FVector Front=bLookout?FVector(0,-340,0):
        (IsOpenCabinMesh(Model->GetStaticMesh())?RavenCabinToMesh(FVector(-76.5,-360,0)):FVector(0,-394,0));
    const FVector Offsets[]={Front,
        FVector(Footprint.X+85,0,0),FVector(-Footprint.X-85,0,0),
        FVector(0,Footprint.Y+85,0),FVector(0,-Footprint.Y-85,0),
        FVector(Footprint.X+55,Footprint.Y+55,0),FVector(-Footprint.X-55,Footprint.Y+55,0),
        FVector(Footprint.X+55,-Footprint.Y-55,0),
        // Bounded alternatives nearer the already existing landmark clearing.
        // Original eight retain priority; the same physical checks still apply.
        FVector(Footprint.X+30,0,0),FVector(-Footprint.X-30,0,0),
        FVector(0,Footprint.Y+30,0),FVector(0,-Footprint.Y-30,0)};
    const float HalfFoot=bLookout?22.f:6.f;
    const FVector Interaction=bLookout?FVector(20,0,85):FVector(9,0,100);
    int32 Trials=0,VisualRejected=0;
    int32 CheckedInstances=0,CheckedGrassTriangles=0;
    // The existing landmark vegetation filter tests pivots, not wide rendered
    // leaves. Select another seat instead of modifying any foliage. Only the
    // owning tile participates, so streaming/reload order cannot choose a new
    // offset. Inputs are already registered actual instance/section data.
    const auto VisualClear=[&](const FTransform& WorldAt,const FBoxSphereBounds& Bounds,FString& Reason)->bool
    {
        const FVector Min=Bounds.Origin-Bounds.BoxExtent,Max=Bounds.Origin+Bounds.BoxExtent;
        // Conservative authored bounds + local movement margin. Full shrub/fern
        // clearance protects stand and housing; only upper grass is excluded,
        // since natural low grass around the feet is intentional.
        const FBox LeafBox(FVector(Min.X-18,Min.Y-18,4),FVector(Max.X+35,Max.Y+18,Max.Z+18));
        const FBox GrassBox(FVector(Min.X-14,Min.Y-14,bLookout?67.0:82.0),FVector(Max.X+30,Max.Y+14,Max.Z+14));
        for (const TWeakObjectPtr<UActorComponent>& Weak:Tile.Parts)
        {
            UPrimitiveComponent* Part=Cast<UPrimitiveComponent>(Weak.Get());
            if (!Part || !Part->IsRegistered() || !Part->IsVisible() || Part->GetCollisionEnabled()!=ECollisionEnabled::NoCollision) { continue; }
            if (UInstancedStaticMeshComponent* Instances=Cast<UInstancedStaticMeshComponent>(Part))
            {
                UStaticMesh* FoliageMesh=Instances->GetStaticMesh();
                if (!FoliageMesh) { continue; }
                bool bFoliage=FoliageMesh==StreamFern.Get() || FoliageMesh==StreamSenescentFern.Get();
                for (const auto& Shrub:StreamShrubs) { bFoliage|=FoliageMesh==Shrub.Get(); }
                if (!bFoliage) { continue; }
                const FBox MeshBox=FoliageMesh->GetBounds().GetBox();
                for (int32 Index=0;Index<Instances->GetInstanceCount();++Index)
                {
                    FTransform InstanceWorld;
                    if (!Instances->GetInstanceTransform(Index,InstanceWorld,true))
                    { Reason=TEXT("instance_read_failed");return false; }
                    ++CheckedInstances;
                    // AABB in actual prop-local axes; may conservatively reject
                    // empty space between leaves but cannot hide/remove plants.
                    if (MeshBox.TransformBy(InstanceWorld.GetRelativeTransform(WorldAt)).Intersect(LeafBox))
                    { Reason=FoliageMesh->GetName();return false; }
                }
            }
            else if (UProceduralMeshComponent* Grass=Cast<UProceduralMeshComponent>(Part))
            {
                if (!StreamGrass || Grass->GetMaterial(0)!=StreamGrass.Get()) { continue; }
                const FBox QueryBox=GrassBox.TransformBy(WorldAt.GetRelativeTransform(Grass->GetComponentTransform()));
                for (int32 SectionIndex=0;SectionIndex<Grass->GetNumSections();++SectionIndex)
                {
                    const FProcMeshSection* Section=Grass->GetProcMeshSection(SectionIndex);
                    if (!Section || !Section->bSectionVisible || !Section->SectionLocalBox.Intersect(QueryBox)) { continue; }
                    const auto& V=Section->ProcVertexBuffer;const auto& I=Section->ProcIndexBuffer;
                    for (int32 T=0;T+2<I.Num();T+=3)
                    {
                        if (!V.IsValidIndex(I[T]) || !V.IsValidIndex(I[T+1]) || !V.IsValidIndex(I[T+2]))
                        { Reason=TEXT("grass_index_read_failed");return false; }
                        ++CheckedGrassTriangles;
                        FBox Tri(ForceInit);Tri+=V[I[T]].Position;Tri+=V[I[T+1]].Position;Tri+=V[I[T+2]].Position;
                        if (Tri.Intersect(QueryBox)) { Reason=TEXT("grass_upper_triangle_bounds");return false; }
                    }
                }
            }
        }
        return true;
    };
    for (const FVector& Offset:Offsets)
    {
        ++Trials;
        const FVector Rel=Landmark.TransformPositionNoScale(Offset);
        const FVector Dir=Landmark.TransformVectorNoScale(Offset.GetSafeNormal2D()).GetSafeNormal2D();
        const FVector2D A(Rel.X,Rel.Y),D(Dir.X,Dir.Y);
        FVector Seat,Approach,Outer;
        if (!FloorAt(A,Seat) || !FloorAt(A+D*105.0,Approach) || !FloorAt(A+D*185.0,Outer)) { continue; }
        bool bSeat=true;const FVector2D Cross(-D.Y,D.X);
        for (const FVector2D& P:{A+D*HalfFoot+Cross*HalfFoot,A+D*HalfFoot-Cross*HalfFoot,
                               A-D*HalfFoot+Cross*HalfFoot,A-D*HalfFoot-Cross*HalfFoot})
        {
            FVector Corner;
            if (!FloorAt(P,Corner) || FMath::Abs(Corner.Z-Seat.Z)>7.0) { bSeat=false;break; }
        }
        if (!bSeat || FMath::Abs(Approach.Z-Outer.Z)>35.f) { continue; }
        const FVector Stand=Approach+FVector(0,0,Half+12),Outside=Outer+FVector(0,0,Half+12);
        FHitResult Obstacle;
        if (GetWorld()->OverlapAnyTestByObjectType(Stand,FQuat::Identity,StaticObjects,Capsule,Query) ||
            GetWorld()->SweepSingleByObjectType(Obstacle,Outside,Stand,FQuat::Identity,StaticObjects,Capsule,Query)) { continue; }
        // Full actual imported bounds, oriented with the real prop yaw.
        // Clip only the terrain seating lip; extend the actual top by 2cm.
        const FRotator Yaw(0,Dir.Rotation().Yaw,0);
        const FTransform WorldAt(Yaw,Seat);
        const FBoxSphereBounds Bounds=Mesh->GetBounds();
        const double Bottom=4.0,Top=Bounds.Origin.Z+Bounds.BoxExtent.Z+2.0;
        if (Top<=Bottom) { continue; }
        const FVector BoxLocal(Bounds.Origin.X,Bounds.Origin.Y,(Bottom+Top)*.5);
        const FCollisionShape PropBox=FCollisionShape::MakeBox(FVector(Bounds.BoxExtent.X+3.0,Bounds.BoxExtent.Y+3.0,(Top-Bottom)*.5));
        if (GetWorld()->OverlapAnyTestByObjectType(WorldAt.TransformPositionNoScale(BoxLocal),Yaw.Quaternion(),StaticObjects,PropBox,Query)) { continue; }
        const FVector Point=WorldAt.TransformPositionNoScale(Interaction);
        FHitResult Occlusion;
        if (GetWorld()->LineTraceSingleByObjectType(Occlusion,Stand+FVector(0,0,EyeOffset),Point,StaticObjects,Query)) { continue; }
        FString VisualReason;
        if (!VisualClear(WorldAt,Bounds,VisualReason))
        {
            ++VisualRejected;
            if (RavenEscape::IsCheck())
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_VISUAL_REJECT role=%s tile=%d,%d trial=%d blocker=%s seat=%s"),
                    bLookout?TEXT("radio"):TEXT("note"),Key.X,Key.Y,Trials,*VisualReason,*Seat.ToString());
            continue;
        }
        UStaticMeshComponent* Prop=NewObject<UStaticMeshComponent>(this);
        Prop->SetupAttachment(RootComponent);
        Prop->SetRelativeTransform(WorldAt.GetRelativeTransform(RootComponent->GetComponentTransform()));
        Prop->SetStaticMesh(Mesh);Prop->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Prop->SetCollisionResponseToAllChannels(ECR_Ignore);Prop->SetGenerateOverlapEvents(false);
        Prop->SetCanEverAffectNavigation(false);Prop->SetCullDistance(3200.f);Prop->RegisterComponent();
        if (!Prop->IsRegistered()) { Prop->DestroyComponent();continue; }
        Tile.Parts.Add(Prop);
        auto& Target=Tile.EscapeTarget;Target.Prop=Prop;Target.Seed=Rng.GetInitialSeed();
        Target.Site.bValid=true;Target.Site.Tile=Key;
        Target.Site.Role=bLookout?RavenEscape::ERole::Radio:RavenEscape::ERole::Note;
        Target.Site.World=Seat;Target.Point=Point;Target.Approach=Stand;
        if (RavenEscape::IsCheck())
        {
            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_VISUAL_CLEAR role=%s tile=%d,%d trial=%d previousRejected=%d instanceBounds=%d grassTriangleBounds=%d ownerTile=1 foliageRemoved=0"),
                bLookout?TEXT("radio"):TEXT("note"),Key.X,Key.Y,Trials,VisualRejected,CheckedInstances,CheckedGrassTriangles);
            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_ANCHOR role=%s tile=%d,%d trials=%d mesh=%s floor=1 capsule=1 los=1 noCollision=%d point=%s approach=%s"),
                bLookout?TEXT("radio"):TEXT("note"),Key.X,Key.Y,Trials,*Mesh->GetPathName(),
                Prop->GetCollisionEnabled()==ECollisionEnabled::NoCollision,*Point.ToString(),*Stand.ToString());
        }
        return;
    }
    if (RavenEscape::IsCheck())
    {
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_ANCHOR_FAILED role=%s tile=%d,%d trials=%d visualRejected=%d instanceBounds=%d grassTriangleBounds=%d"),
            bLookout?TEXT("radio"):TEXT("note"),Key.X,Key.Y,Trials,VisualRejected,CheckedInstances,CheckedGrassTriangles);
    }
}


#if !UE_BUILD_SHIPPING
bool AForestGenerator::PrepareEscapeSiteForQA(const RavenEscape::FSite& Site,RavenEscape::FTarget& Out,bool bReload)
{
    Out=RavenEscape::FTarget{};
    if (!RavenEscape::IsEnabled() || !FParse::Param(FCommandLine::Get(),TEXT("RavenEscapeStateCheck")) || !Site.bValid)
    { return false; }
    // Explicit isolated state/anchor fixture only, NOT functional traversal.
    if (bReload && StreamTiles.Contains(Site.Tile)) { RemoveStreamTile(Site.Tile); }
    if (!StreamTiles.Contains(Site.Tile)) { BuildStreamTile(Site.Tile); }
    return GetEscapeTargetForSite(Site,Out);
}

bool AForestGenerator::FindEscapeBacksideForQA(const ABearOrManCharacter* Player,const RavenEscape::FTarget& Target,FVector& Out) const
{
    if (!FParse::Param(FCommandLine::Get(),TEXT("RavenEscapeStateCheck")) || !IsEscapeTargetCurrent(Target) ||
        !Player || !Player->GetCapsuleComponent() || !Player->GetFirstPersonCamera()) { return false; }
    const FStreamTile* Tile=StreamTiles.Find(Target.Site.Tile);
    if (!Tile) { return false; }
    const FTransform WorldAt=Target.Prop->GetComponentTransform();
    const float Half=Player->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
    const float Radius=Player->GetCapsuleComponent()->GetScaledCapsuleRadius();
    const float EyeOffset=FMath::Clamp(static_cast<float>(Player->GetFirstPersonCamera()->GetRelativeLocation().Z),40.f,80.f);
    const FCollisionShape Shape=FCollisionShape::MakeCapsule(Radius+1.f,Half-2.f);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(RavenEscapeBacksideQA),true,Player);
    const FCollisionObjectQueryParams StaticObjects(ECC_WorldStatic);
    for (const float X : {-50.f,-75.f,-100.f}) for (const float Y : {0.f,-30.f,30.f})
    {
        const FVector L=WorldAt.TransformPositionNoScale(FVector(X,Y,0))-GetActorLocation();
        const FVector2D XY(L.X,L.Y);
        if (ForestTile(XY)!=Target.Site.Tile) { continue; }
        const FVector Expected=GetActorLocation()+FVector(XY.X,XY.Y,GroundHeightAt(XY));
        FHitResult Floor;
        if (!GetWorld()->LineTraceSingleByObjectType(Floor,Expected+FVector(0,0,180),Expected-FVector(0,0,180),StaticObjects,Query) ||
            !IsEscapeTerrain(*Tile,Floor.GetComponent()) || Floor.ImpactNormal.Z<.76f ||
            FMath::Abs(Floor.ImpactPoint.Z-Expected.Z)>12.0 || SampleForestAudio(Floor.ImpactPoint).WaterDepthCm>1.5f) { continue; }
        const FVector BacksideCapsuleCenter=Floor.ImpactPoint+FVector(0,0,Half+12);
        if (GetWorld()->OverlapAnyTestByObjectType(BacksideCapsuleCenter,FQuat::Identity,StaticObjects,Shape,Query)) { continue; }
        FHitResult Block;
        if (GetWorld()->LineTraceSingleByObjectType(Block,BacksideCapsuleCenter+FVector(0,0,EyeOffset),Target.Point,StaticObjects,Query)) { continue; }
        Out=BacksideCapsuleCenter;return true;
    }
    return false;
}
#endif

void AForestGenerator::PrintLandmarkCheck() const
{
#if !UE_BUILD_SHIPPING
    constexpr int32 ScanRadius = 3; // 49 cells / 2.8224 km^2 nominal sample area
    int32 Count = 0, Lookouts = 0;
    double Nearest = TNumericLimits<double>::Max();
    for (int32 Type = 0; Type < 2; ++Type)
    {
        const FNearLandmark& Site = NearLandmarks[Type];
        if (!Site.bFound) { continue; }
        const FVector P = Site.Placement.GetLocation();
        const double Meters = P.Size2D() / 100.0;
        Nearest = FMath::Min(Nearest, Meters);
        ++Count;
        Lookouts += Type;
        UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_LANDMARK_QA seed=%d type=%s introduction=1 tile=%d,%d xy=(%.0f,%.0f) distanceM=%.1f"),
            Rng.GetInitialSeed(), Type == 0 ? TEXT("cabin") : TEXT("lookout"), Site.Tile.X, Site.Tile.Y, P.X, P.Y, Meters);
    }
    for (int32 Y = -ScanRadius; Y <= ScanRadius; ++Y)
    {
        for (int32 X = -ScanRadius; X <= ScanRadius; ++X)
        {
            FRandomStream Random;
            FIntPoint Key(0, 0);
            if (!LandmarkTileForCell(FIntPoint(X, Y), Rng.GetInitialSeed(), Random, Key) || ((NearLandmarks[0].bFound && NearLandmarks[0].Tile == Key) || (NearLandmarks[1].bFound && NearLandmarks[1].Tile == Key))) { continue; }
            FTransform Placement;
            FVector2D Footprint;
            bool bLookout = false;
            if (!FindLandmark(Key, Placement, Footprint, bLookout)) { continue; }
            const FVector P = Placement.GetLocation();
            const double Meters = FVector2D(P.X, P.Y).Size() / 100.0;
            Nearest = FMath::Min(Nearest, Meters);
            ++Count;
            Lookouts += bLookout ? 1 : 0;
            UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_LANDMARK_QA seed=%d type=%s tile=%d,%d xy=(%.0f,%.0f) distanceM=%.1f"),
                Rng.GetInitialSeed(), bLookout ? TEXT("lookout") : TEXT("cabin"), Key.X, Key.Y, P.X, P.Y, Meters);
        }
    }
    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_LANDMARK_QA_SUMMARY seed=%d areaKm2=2.8224 cabins=%d lookouts=%d nearestM=%.1f"),
        Rng.GetInitialSeed(), Count - Lookouts, Lookouts, Count > 0 ? Nearest : -1.0);
#endif
}

void AForestGenerator::BuildStreamTile(FIntPoint Key)
{
    TRACE_CPUPROFILER_EVENT_SCOPE(Ravenwood_BuildStreamTile);
#if !UE_BUILD_SHIPPING
    if (NearLandmarks[0].bFound && Key == NearLandmarks[0].Tile && !RavenStages::HasQACommandLineFlags())
    {
        UE_LOG(LogTemp, Display, TEXT("RAVEN_HUNTER_CABIN build_enter tile=%d,%d already=%d found=%d"),
            Key.X, Key.Y, StreamTiles.Contains(Key) ? 1 : 0, bHunterCabinFound ? 1 : 0);
    }
#endif
    if (StreamTiles.Contains(Key)) { return; }
#if !UE_BUILD_SHIPPING
    static const bool bStageTiming = FParse::Param(FCommandLine::Get(),TEXT("RavenStreamStageTiming"));
#else
    constexpr bool bStageTiming = false;
#endif
    // Opt-in timings for the game thread only; no extra clocks or logging when disabled.
    const double StageStart = bStageTiming ? FPlatformTime::Seconds() : 0.0;
    double StageLast=StageStart;
    const auto MarkStage = [&]()
    {
        if (!bStageTiming) { return 0.0; }
        const double Now=FPlatformTime::Seconds();
        const double Ms=(Now-StageLast)*1000.0;
        StageLast=Now; return Ms;
    };
    double CoverDataMs=0.0, CoverUploadMs=0.0;
    FStreamTile& Tile = StreamTiles.Add(Key);
    const FVector2D Low(static_cast<double>(Key.X)*StreamTileSize, static_cast<double>(Key.Y)*StreamTileSize);
    const FVector2D High = Low + FVector2D(StreamTileSize, StreamTileSize);
    const bool bOutsideTerrain = Low.X < -LegacyTerrainHalfWidth || Low.Y < -LegacyTerrainHalfWidth ||
        High.X > LegacyTerrainHalfWidth || High.Y > LegacyTerrainHalfWidth;
    const int32 MapSeed = Rng.GetInitialSeed();
    if (bOutsideTerrain)
    {
        constexpr int32 Grid = 36; // exact height samples at seam with the legacy 800/12 grid
        constexpr double Step = static_cast<double>(StreamTileSize) / Grid;
        TArray<FVector> Vertices, Normals;
        TArray<FVector2D> UVs;
        TArray<FLinearColor> Colors;
        TArray<FProcMeshTangent> Tangents;
        TArray<int32> Indices;
        const int32 VertexCapacity = (Grid+1)*(Grid+1);
        // Sample disjoint rows in parallel; the query functions only read frozen
        // seed/relief/landmark data, and their deterministic caches are thread-local.
        // All UObject creation, mesh upload and collision cooking stay on the game thread.
        Vertices.SetNum(VertexCapacity); Normals.SetNum(VertexCapacity);
        UVs.SetNum(VertexCapacity); Colors.SetNum(VertexCapacity); Tangents.SetNum(VertexCapacity);
        Indices.SetNumUninitialized(Grid*Grid*6);
        static const bool bSerialTerrain = FParse::Param(FCommandLine::Get(), TEXT("RavenSerialTerrain"));
        static const bool bTiming = FParse::Param(FCommandLine::Get(), TEXT("RavenTerrainTiming"));
        const double SampleStart = bTiming ? FPlatformTime::Seconds() : 0.0;
        const FVector2D MoistureSeed(MapSeed % 997, (MapSeed / 83) % 823);
        const auto SampleRow = [&](int32 Y)
        {
            for (int32 X=0; X<=Grid; ++X)
            {
                const FVector2D P = Low + FVector2D(X*Step,Y*Step);
                const float H = GroundHeightAt(P);
                const float DX = (GroundHeightAt(P+FVector2D(16,0))-GroundHeightAt(P-FVector2D(16,0)))/32.0f;
                const float DY = (GroundHeightAt(P+FVector2D(0,16))-GroundHeightAt(P-FVector2D(0,16)))/32.0f;
                const float Border = static_cast<float>(FMath::Max(FMath::Abs(P.X), FMath::Abs(P.Y)));
                const float DistantFade = FMath::SmoothStep(12000.0f, 13750.0f, Border);
                const float Wetness = FMath::PerlinNoise2D(P / 3450.0 + MoistureSeed);
                const float MossBias = DistantFade * FMath::Lerp(0.10f, -0.18f, FMath::SmoothStep(-0.20f, 0.28f, Wetness));
                const float Mix = FMath::SmoothStep(0.26f, 0.78f,
                    FMath::Clamp(SampleWeatheredForestFloor(P, DX, DY) + MossBias, 0.0f, 1.0f));
                const int32 A=Y*(Grid+1)+X;
                Vertices[A]=FVector(P.X-Low.X,P.Y-Low.Y,H);
                Normals[A]=FVector(-DX,-DY,1).GetSafeNormal();
                UVs[A]=ForestSoilUV(P,H);
                Colors[A]=FLinearColor(Mix,Mix,Mix,1);
                Tangents[A]=ForestSoilTangent(DX,DY);
                if (X<Grid && Y<Grid)
                {
                    const int32 B=A+1,C=A+Grid+1,Dest=(Y*Grid+X)*6;
                    Indices[Dest]=A; Indices[Dest+1]=C; Indices[Dest+2]=B;
                    Indices[Dest+3]=B; Indices[Dest+4]=C; Indices[Dest+5]=C+1;
                }
            }
        };
        ParallelFor(TEXT("RavenwoodTerrainRows"),Grid+1,5,SampleRow,
            bSerialTerrain ? EParallelForFlags::ForceSingleThread : EParallelForFlags::None);
        const double SampleMs = bTiming ? (FPlatformTime::Seconds()-SampleStart)*1000.0 : 0.0;
        uint32 TerrainCRC = 0;
        if (bTiming)
        {
            TerrainCRC=FCrc::MemCrc32(Vertices.GetData(),Vertices.Num()*sizeof(FVector));
            TerrainCRC=FCrc::MemCrc32(Normals.GetData(),Normals.Num()*sizeof(FVector),TerrainCRC);
            TerrainCRC=FCrc::MemCrc32(UVs.GetData(),UVs.Num()*sizeof(FVector2D),TerrainCRC);
            TerrainCRC=FCrc::MemCrc32(Colors.GetData(),Colors.Num()*sizeof(FLinearColor),TerrainCRC);
            TerrainCRC=FCrc::MemCrc32(Indices.GetData(),Indices.Num()*sizeof(int32),TerrainCRC);
        }
        const double MeshStart = bTiming ? FPlatformTime::Seconds() : 0.0;
        UProceduralMeshComponent* Floor = NewObject<UProceduralMeshComponent>(this);
        Floor->SetupAttachment(RootComponent);
        Floor->SetRelativeLocation(FVector(Low.X,Low.Y,0));
        Floor->SetCanEverAffectNavigation(false);
        Floor->SetGenerateOverlapEvents(false);
        Floor->bUseComplexAsSimpleCollision = true;
        Floor->bUseAsyncCooking = false;
        Floor->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
        Floor->SetCollisionObjectType(ECC_WorldStatic);
        Floor->SetCollisionResponseToAllChannels(ECR_Block);
        Floor->SetMaterial(0,StreamGround);
        Floor->RegisterComponent();
        Floor->CreateMeshSection_LinearColor(0,Vertices,Indices,Normals,UVs,Colors,Tangents,true);
        Tile.Parts.Add(Floor);
        if (RavenEscape::IsEnabled()) { Tile.EscapeGround=Floor; }
        if (bTiming)
        {
            UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_TERRAIN_TIMING tile=%d,%d serial=%d samplesMs=%.3f meshMs=%.3f crc=%08x"),
                Key.X,Key.Y,bSerialTerrain ? 1 : 0,SampleMs,(FPlatformTime::Seconds()-MeshStart)*1000.0,TerrainCRC);
        }

        // The clipped water surface reuses the actual terrain triangles and is
        // collision-free. No raycasts or synchronous shader compilation per tile.
        const FStreamWetPocket Pocket = StreamWetPocket(MapSeed, Key, GroundZ,
            [this](const FVector2D& P) { return RawGroundHeight(P); });
        if (Pocket.bPresent)
        {
            UMaterialInterface* Water = LoadObject<UMaterialInterface>(nullptr,
                TEXT("/Game/Ravenwood/ForestFloor/Materials/M_Raven_ShallowWater.M_Raven_ShallowWater"));
            if (!Water || !Water->IsComplete())
            {
                Water = LoadObject<UMaterialInterface>(nullptr,
                    TEXT("/Game/StarterContent/Materials/M_Water_Lake.M_Water_Lake"));
            }
            if (Water)
            {
                TArray<FVector> W, WN;
                TArray<FVector2D> WUV;
                TArray<FLinearColor> WC;
                TArray<FProcMeshTangent> WT;
                TArray<int32> WI;
                const auto DepthAt = [&](const FVector& V)
                {
                    const float R = WetPocketRadius(Pocket, Low + FVector2D(V.X,V.Y));
                    return FMath::Min(static_cast<double>(Pocket.WaterZ) - V.Z, (1.01 - R) * 100.0);
                };
                TArray<double> WaterDepth;
                WaterDepth.Reserve(Vertices.Num());
                for (const FVector& V : Vertices) { WaterDepth.Add(DepthAt(V)); }
                for (int32 Tri = 0; Tri < Indices.Num(); Tri += 3)
                {
                    const FVector P[] = {Vertices[Indices[Tri]], Vertices[Indices[Tri+1]], Vertices[Indices[Tri+2]]};
                    const double D[] = {WaterDepth[Indices[Tri]],WaterDepth[Indices[Tri+1]],WaterDepth[Indices[Tri+2]]};
                    if (D[0] <= 0.0 && D[1] <= 0.0 && D[2] <= 0.0) { continue; }
                    TArray<FVector, TInlineAllocator<4>> Poly;
                    for (int32 J=0; J<3; ++J)
                    {
                        const int32 Next=(J+1)%3;
                        if (D[J]>0.0) { Poly.Add(P[J]); }
                        if ((D[J]>0.0)!=(D[Next]>0.0))
                        { Poly.Add(FMath::Lerp(P[J],P[Next],D[J]/(D[J]-D[Next]))); }
                    }
                    if (Poly.Num()<3) { continue; }
                    const int32 Base=W.Num();
                    for (FVector V : Poly)
                    {
                        const float Depth=FMath::Clamp(static_cast<float>((Pocket.WaterZ-V.Z)/50.0),0.0f,1.0f);
                        V.Z=Pocket.WaterZ;
                        W.Add(V); WN.Add(FVector::UpVector); WUV.Add((Low + FVector2D(V.X,V.Y))/440.0);
                        WC.Add(FLinearColor(Depth,Depth,Depth,1.0f)); WT.Add(FProcMeshTangent(1,0,0));
                    }
                    for (int32 J=1; J+1<Poly.Num(); ++J) { WI.Append({Base,Base+J,Base+J+1}); }
                }
                if (!WI.IsEmpty())
                {
                    UProceduralMeshComponent* Pool = NewObject<UProceduralMeshComponent>(this);
                    Pool->ComponentTags.Add(FName(TEXT("RavenStreamWater")));
                    Pool->SetupAttachment(RootComponent);
                    Pool->SetRelativeLocation(FVector(Low.X,Low.Y,0));
                    Pool->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                    Pool->SetCanEverAffectNavigation(false); Pool->SetCastShadow(false); Pool->SetCullDistance(5800.0f);
                    Pool->SetMaterial(0,Water); Pool->RegisterComponent();
                    Pool->CreateMeshSection_LinearColor(0,W,WI,WN,WUV,WC,WT,false);
                    Tile.Parts.Add(Pool);
                    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_STREAM_WATER tile=%d,%d triangles=%d depthCm=%.1f material=%s"),
                        Key.X, Key.Y, WI.Num()/3, Pocket.Depth, *GetNameSafe(Water));
                }
            }
        }
    }

    const double TerrainMs=MarkStage();
    const FVector2D Far(FMath::Max(FMath::Abs(Low.X),FMath::Abs(High.X)),
        FMath::Max(FMath::Abs(Low.Y),FMath::Abs(High.Y)));
    if (Far.SizeSquared() < FMath::Square(ForestRadius) || StreamTrees.Num() < 5) { return; }

    const uint32 Hash = HashCombineFast(static_cast<uint32>(MapSeed), GetTypeHash(Key));
    FRandomStream Local(static_cast<int32>(Hash));
    TArray<FTransform> Species[6];
    TArray<FTransform> Trunks, Ferns, Rocks;
    constexpr int32 Cells = 7;
    constexpr double Cell = static_cast<double>(StreamTileSize) / Cells;
    for (int32 Y = 0; Y < Cells; ++Y)
    {
        for (int32 X = 0; X < Cells; ++X)
        {
            const FVector2D P = Low + FVector2D((X+0.5+Local.FRandRange(-0.31,0.31))*Cell,
                (Y+0.5+Local.FRandRange(-0.31,0.31))*Cell);
            if (P.SizeSquared() < FMath::Square(ForestRadius) || IsReliefTile(P)) { continue; }
            const float Groove = FMath::PerlinNoise2D(P / 1220.0 + FVector2D(MapSeed % 701, 60.9));
            const ERavenwoodHabitat Zone = DistantHabitatAt(P, MapSeed);
            const int32 ZoneIndex = static_cast<int32>(Zone);
            const float Open = MeadowOpenness(P, MapSeed);
            static constexpr float Occupancy[] = {0.66f, 0.93f, 0.41f, 0.75f};
            static constexpr float Mix[HabitatCount][6] = {
                {0.43f, 0.82f, 0.85f, 0.89f, 0.95f, 1.0f},
                {0.03f, 0.10f, 0.44f, 0.80f, 0.97f, 1.0f},
                {0.47f, 0.68f, 0.71f, 0.75f, 0.80f, 1.0f},
                {0.09f, 0.19f, 0.36f, 0.57f, 0.91f, 1.0f}
            };
            const float Density = FMath::Clamp(Occupancy[ZoneIndex] + 0.30f * Groove, 0.21f, 0.97f);
            if (Open >= 0.42f || Local.FRand() > Density * (1.0f - Open)) { continue; }
            const float Pick = Local.FRand();
            int32 Type = 0;
            while (Type < 5 && Pick > Mix[ZoneIndex][Type]) { ++Type; }

            if (!StreamTrees.IsValidIndex(Type) || !StreamTrees[Type]) { continue; }
            const float H = GroundHeightAt(P);
            const float Scale = Local.FRandRange(0.74f, 1.12f) * (Zone == ERavenwoodHabitat::RockyBank ? 0.84f : Zone == ERavenwoodHabitat::SpruceThicket ? 1.12f : 1.0f);
            const float Width = Scale * Local.FRandRange(0.56,0.85);
            const FVector Pos(P.X-Low.X,P.Y-Low.Y,H);
            Species[Type].Add(FTransform(FRotator(Local.FRandRange(-1,1),Local.FRandRange(0,360),Local.FRandRange(-1,1)),
                Pos-FVector(0,0,34),FVector(Width,Width,Scale)));
            const float Proxy = Width * (Type == 4 ? .71f : .63f);
            Trunks.Add(FTransform(FRotator::ZeroRotator,Pos+FVector(0,0,175),FVector(Proxy,Proxy,3.8)));
            if (Local.FRand() < (Zone == ERavenwoodHabitat::WetHollow ? 0.66f : Zone == ERavenwoodHabitat::RockyBank ? 0.09f : 0.28f))
            {
                const FVector2D Q = P + FVector2D(Local.FRandRange(-135,135),Local.FRandRange(-135,135));
                Ferns.Add(FTransform(FRotator(0,Local.FRandRange(0,360),0),FVector(Q.X-Low.X,Q.Y-Low.Y,GroundHeightAt(Q)-2),
                    FVector(Local.FRandRange(.51,1.08))));
            }
            if (Local.FRand() < (Zone == ERavenwoodHabitat::RockyBank ? 0.39f : 0.085f))
            {
                const FVector2D Q = P + FVector2D(Local.FRandRange(-119,119),Local.FRandRange(-119,119));
                Rocks.Add(FTransform(FRotator(0,Local.FRandRange(0,360),Local.FRandRange(-11,11)),FVector(Q.X-Low.X,Q.Y-Low.Y,GroundHeightAt(Q)-6),
                    FVector(Local.FRandRange(.35f, Zone == ERavenwoodHabitat::RockyBank ? 1.55f : 0.86f))));
            }
            ++Tile.Trees;
        }
    }

    FRandomStream BrushRandom(static_cast<int32>(Hash ^ 0x10447fd3u));
    const FVector2D BrushTileCenter = (Low + High) * 0.5;
    const ERavenwoodHabitat BrushZone = DistantHabitatAt(BrushTileCenter, MapSeed);
    TArray<FTransform> Shrubs[3], Deadfall;
    for (int32 Group = 0; Group < (BrushZone == ERavenwoodHabitat::WetHollow ? 7 : BrushZone == ERavenwoodHabitat::RockyBank ? 2 : 5); ++Group)
    {
        const FVector2D ClumpCenter = Low + FVector2D(BrushRandom.FRandRange(350, StreamTileSize - 350),
            BrushRandom.FRandRange(350, StreamTileSize - 350));
        if (ClumpCenter.SizeSquared() < FMath::Square(ForestRadius + 110.0f) ||
            MeadowOpenness(ClumpCenter, MapSeed) > 0.65f || IsReliefTile(ClumpCenter)) { continue; }
        const int32 Count = BrushRandom.RandRange(3, 5);
        for (int32 Plant = 0; Plant < Count; ++Plant)
        {
            const FVector2D Q = ClumpCenter + FVector2D(BrushRandom.FRandRange(-260, 260), BrushRandom.FRandRange(-260, 260));
            if (IsReliefTile(Q) || MeadowOpenness(Q, MapSeed) > 0.72f) { continue; }
            const float H = GroundHeightAt(Q);
            const float Size = BrushRandom.FRandRange(0.65f, 1.24f);
            const FTransform PlantTM(FRotator(BrushRandom.FRandRange(-7,7), BrushRandom.FRandRange(0,360), 0),
                FVector(Q.X-Low.X,Q.Y-Low.Y,H-3), FVector(Size*1.10f, Size, Size*0.81f));
            const int32 Type = BrushRandom.RandRange(0, 2);
            if (Type == 2 && BrushRandom.FRand() < 0.56f) { Ferns.Add(PlantTM); }
            else { Shrubs[Type].Add(PlantTM); }
        }
        // Occasional solid, low obstacle with room at both ends; foliage itself is passable.
        if (Deadfall.IsEmpty() && BrushRandom.FRand() < (BrushZone == ERavenwoodHabitat::SpruceThicket || BrushZone == ERavenwoodHabitat::WetHollow ? 0.63f : 0.28f))
        {
            const float Yaw = BrushRandom.FRandRange(0,360);
            const FVector2D Along(FMath::Cos(FMath::DegreesToRadians(Yaw)), FMath::Sin(FMath::DegreesToRadians(Yaw)));
            const float Front = GroundHeightAt(ClumpCenter + Along * 170.0);
            const float Rear = GroundHeightAt(ClumpCenter - Along * 170.0);
            const float Grade = Front - Rear;
            if (FMath::Abs(Grade) < 112.0f)
            {
                const float Pitch = FMath::RadiansToDegrees(FMath::Atan2(Grade, 340.0f));
                Deadfall.Add(FTransform(FRotator(Pitch, Yaw, BrushRandom.FRandRange(-9, 9)),
                    FVector(ClumpCenter.X-Low.X, ClumpCenter.Y-Low.Y,
                        FMath::Max(GroundHeightAt(ClumpCenter)-14.0f, (Front+Rear)*0.5f-9.0f)),
                    FVector(BrushRandom.FRandRange(0.77f, 1.02f))));
            }
        }
    }


    // Broadleaf clumps sit in pockets, not tiled rows; the separate stream keeps trees,
    // deadfall, and ground decor unchanged when adding taller silhouettes.
    FRandomStream TallBrush(static_cast<int32>(Hash ^ 0xea91c281u));
    TArray<FVector2D> LargeCenters;
    const bool bLush = BrushZone == ERavenwoodHabitat::SpruceThicket || BrushZone == ERavenwoodHabitat::WetHollow;
    for (int32 Trial = 0; Trial < 11 && LargeCenters.Num() < (bLush ? 4 : 2); ++Trial)
    {
        FVector2D Candidate = Low + FVector2D(TallBrush.FRandRange(450, StreamTileSize - 450),
            TallBrush.FRandRange(450, StreamTileSize - 450));
        const double Aspect = Trial * 2.399 + Key.X * 0.27 - Key.Y * 0.39;
        FVector2D Axis(FMath::Cos(Aspect), FMath::Sin(Aspect));
        if (Trial == 0 && !Deadfall.IsEmpty())
        {
            const FTransform& Log = Deadfall[0];
            const FVector Loc = Log.GetLocation(), Heading = Log.GetUnitAxis(EAxis::X);
            const FVector2D Along = FVector2D(Heading.X, Heading.Y).GetSafeNormal();
            Axis = FVector2D(-Along.Y, Along.X);
            Candidate = Low + FVector2D(Loc.X, Loc.Y) + Axis * 237.0 + Along * 55.0;
        }
        FVector2D Fan;
        bool bBank = false;
        const FVector2D P = BrushShoulder(Candidate, Axis,
            [this](const FVector2D& Q) { return GroundHeightAt(Q); }, Fan, bBank);
        if (P.X < Low.X + 115.0 || P.X > High.X - 115.0 ||
            P.Y < Low.Y + 115.0 || P.Y > High.Y - 115.0) { continue; }
        if (P.SizeSquared() < FMath::Square(ForestRadius + 270.0f) ||
            MeadowOpenness(P, MapSeed) > 0.20f || IsReliefTile(P) ||
            LargeCenters.ContainsByPredicate([&](const FVector2D& O) { return (O - P).SizeSquared() < FMath::Square(560.0); }) ||
            Trunks.ContainsByPredicate([&](const FTransform& Tree) { const FVector L = Tree.GetLocation(); return (FVector2D(L.X, L.Y) + Low - P).SizeSquared() < FMath::Square(155.0); }))
        {
            continue;
        }
        const int32 Kind = TallBrush.RandRange(0, 2);
        UStaticMesh* Mesh = StreamShrubs.IsValidIndex(Kind) ? StreamShrubs[Kind].Get() : nullptr;
        if (!Mesh) { continue; }
        LargeCenters.Add(P);
        const float Height = TallBrush.FRandRange(bLush ? 145.0f : 111.0f, bLush ? 222.0f : 175.0f);
        Shrubs[Kind].Add(ForestBrushTransform(Mesh, FVector(P.X - Low.X, P.Y - Low.Y, GroundHeightAt(P)),
            Height, TallBrush.FRandRange(0, 360), TallBrush.FRandRange(0.74f, 1.24f)));

        const float Phase = TallBrush.FRandRange(0.0f, 2.0f * PI);
        for (int32 Small = 0; Small < (bLush ? 4 : 3); ++Small)
        {
            const float Angle = Phase + Small * 1.21f + TallBrush.FRandRange(-0.49f, 0.49f);
            const float Scatter = TallBrush.FRandRange(130.0f, 335.0f);
            const FVector2D Q = P + (bBank ? Fan * (FMath::Cos(Angle) * Scatter) +
                FVector2D(-Fan.Y, Fan.X) * (FMath::Sin(Angle) * Scatter * 0.42f)
                : FVector2D(FMath::Cos(Angle), FMath::Sin(Angle)) * Scatter);
            if (IsReliefTile(Q) || MeadowOpenness(Q, MapSeed) > 0.29f) { continue; }
            const float Yaw = TallBrush.FRandRange(0, 360);
            const float Scale = TallBrush.FRandRange(0.49f, 1.05f);
            const FVector Planted(Q.X - Low.X, Q.Y - Low.Y, GroundHeightAt(Q) - 2.0f);
            if (bBank && Small == 0 && StreamRock)
            {
                Rocks.Add(FTransform(FRotator(0, Yaw, 0), Planted - FVector(0,0,3.0f), FVector(Scale * 0.76f)));
            }
            else
            {
                Ferns.Add(FTransform(FRotator(0, Yaw, 0), Planted, FVector(Scale)));
            }
        }
    }

    // Wet swales receive irregular reed, fern and stone shoulders rather than a
    // ring of repeated props. Only present in rare wet tiles; no new collision.
    const FStreamWetPocket Bank = StreamWetPocket(MapSeed, Key, GroundZ,
        [this](const FVector2D& P) { return RawGroundHeight(P); });
    if (Bank.bPresent && !UseReferenceBaseline() && StreamGrass)
    {
        FRandomStream Reeds(static_cast<int32>(Hash ^ 0x346ab7e1u));
        const FVector2D Cross(-Bank.Axis.Y, Bank.Axis.X);
        TArray<FVector> V, N;
        TArray<FVector2D> UV;
        TArray<FLinearColor> C;
        TArray<FProcMeshTangent> T;
        TArray<int32> I;
        int32 Clumps = 0, BankFerns = 0, BankStones = 0;
        for (int32 Group = 0; Group < 18; ++Group)
        {
            if (Reeds.FRand() < 0.28f) { continue; }
            const double A = (Group + Reeds.FRandRange(-0.25f,0.25f)) * (2.0 * PI / 18.0);
            const float Radius = Reeds.FRandRange(0.87f,1.12f);
            const FVector2D P = Bank.Center + Bank.Axis * (FMath::Cos(A)*Bank.RadiusU*Radius) +
                Cross * (FMath::Sin(A)*Bank.RadiusV*Radius);
            const float H = GroundHeightAt(P);
            const float R = WetPocketRadius(Bank,P);
            // Avoid plants floating over the water or rooted on steep drops.
            if (R < 0.77f || H < Bank.WaterZ - 7.0f || H > Bank.WaterZ + 58.0f) { continue; }
            const int32 Count = Reeds.RandRange(10,18);
            const float Height = Reeds.FRandRange(48.0f,96.0f);
            ++Clumps;
            for (int32 Blade = 0; Blade < Count; ++Blade)
            {
                const double Angle = Reeds.FRandRange(0.0f,2.0f*PI);
                const FVector Direction(FMath::Cos(Angle),FMath::Sin(Angle),0);
                const FVector2D Q = P + FVector2D(Direction.X,Direction.Y)*Reeds.FRandRange(2.0f,32.0f);
                const float Z = GroundHeightAt(Q);
                if (Z < Bank.WaterZ - 8.0f) { continue; }
                AppendGrassBlade(V,N,UV,C,T,I,FVector(Q.X-Low.X,Q.Y-Low.Y,Z-2.0f),Direction,
                    Height*Reeds.FRandRange(0.53f,1.18f),Reeds.FRandRange(0.52f,1.18f),
                    Reeds.FRandRange(0.25f,0.65f),Reeds.FRandRange(-0.63f,0.63f),
                    Reeds.FRandRange(0.69f,0.95f),Reeds.FRandRange(0.14f,0.40f),Blade==0);
            }
            if (StreamFern && R > 0.90f && Reeds.FRand() < 0.38f)
            {
                const FVector2D Q = P + (P-Bank.Center).GetSafeNormal()*Reeds.FRandRange(48.0f,95.0f);
                const float Z = GroundHeightAt(Q);
                if (Z > Bank.WaterZ + 4.0f)
                {
                    Ferns.Add(FTransform(FRotator(0,Reeds.FRandRange(0,360),0),FVector(Q.X-Low.X,Q.Y-Low.Y,Z-4.0f),
                        FVector(Reeds.FRandRange(0.58f,1.02f))));
                    ++BankFerns;
                }
            }
            if (StreamRock && Reeds.FRand() < 0.40f)
            {
                const float Size=Reeds.FRandRange(0.16f,0.48f);
                Rocks.Add(FTransform(FRotator(Reeds.FRandRange(-8,8),Reeds.FRandRange(0,360),Reeds.FRandRange(-8,8)),
                    FVector(P.X-Low.X,P.Y-Low.Y,H-8.0f),FVector(Size,Size,Size*0.67f)));
                ++BankStones;
            }
        }
        if (!I.IsEmpty())
        {
            UProceduralMeshComponent* Rim=NewObject<UProceduralMeshComponent>(this);
            Rim->SetupAttachment(RootComponent); Rim->SetRelativeLocation(FVector(Low.X,Low.Y,0));
            Rim->SetCollisionEnabled(ECollisionEnabled::NoCollision); Rim->SetCanEverAffectNavigation(false);
            Rim->SetCastShadow(false); Rim->SetCullDistance(3600.0f);
            Rim->SetMaterial(0,StreamGrass); Rim->RegisterComponent();
            Rim->CreateMeshSection_LinearColor(0,V,I,N,UV,C,T,false); Tile.Parts.Add(Rim);
            UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_WET_BANK tile=%d,%d reedClumps=%d foliageTriangles=%d ferns=%d stones=%d"),
                Key.X,Key.Y,Clumps,I.Num()/3,BankFerns,BankStones);
        }
    }

    FTransform Landmark;
    FVector2D Footprint;
    bool bLookout = false;
    bool bLandmark = false;
    UStaticMeshComponent* LandmarkModel=nullptr;
    if (FindLandmark(Key, Landmark, Footprint, bLookout))
    {
        Tile.bEscapeAnchorTried=RavenEscape::IsEnabled();
        if (UStaticMesh* Mesh = bLookout ? LoadForestLandmark(true) :
            ResolveCabinMesh(Landmark,[this](const FVector2D& XY){return GroundHeightAt(XY);}))
        {
            UStaticMeshComponent* Model = NewObject<UStaticMeshComponent>(this);
            Model->SetupAttachment(RootComponent);
            Model->SetRelativeTransform(Landmark);
            Model->SetStaticMesh(Mesh);
            Model->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Model->SetCanEverAffectNavigation(false);
            Model->RegisterComponent();
            bLandmark = true;LandmarkModel=Model;

            const auto PlaceCollision = [&](const FVector& LocalCenter, const FVector& Extent)
            {
                UBoxComponent* Box = NewObject<UBoxComponent>(this);
                Box->SetupAttachment(Model);
                Box->SetRelativeLocation(LocalCenter);
                Box->InitBoxExtent(Extent);
                Box->SetCanEverAffectNavigation(false);
                Box->SetGenerateOverlapEvents(false);
                Box->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
                Box->SetCollisionObjectType(ECC_WorldStatic);
                Box->SetCollisionResponseToAllChannels(ECR_Block);
                Box->RegisterComponent();
                Tile.Parts.Add(Box);
            };
            if (bLookout)
            {
                // One narrow ground-level proxy per timber leg; no invisible solid square.
                // Match the source model's legs about one metre above their angled feet.
                static const FVector FootCenters[] = {
                    FVector(148, 143, 89), FVector(-149, 142, 89),
                    FVector(-143, -143, 89), FVector(147, -146, 89)
                };
                for (const FVector& PostCenter : FootCenters) { PlaceCollision(PostCenter, FVector(21, 21, 94)); }
            }
            else if (IsOpenCabinMesh(Mesh))
            {
                const auto PlaceOpenCollision=[&](const FVector& Center,const FVector& Extent){PlaceCollision(RavenCabinToMesh(Center),RavenCabinExtents(Extent));};
                // Individual colliders match the authored structure. The 110 cm
                // opening is clear for the actual 68 cm character capsule.
                PlaceOpenCollision(FVector(0,0,39),FVector(270,220,6));             // continuous plank floor
                PlaceOpenCollision(FVector(-284,0,150),FVector(16,249,150));
                PlaceOpenCollision(FVector(284,0,150),FVector(16,249,150));
                PlaceOpenCollision(FVector(0,215,150),FVector(313,15,150));
                PlaceOpenCollision(FVector(-221.5,-215,150),FVector(91.5,15,150));
                PlaceOpenCollision(FVector(146.5,-215,150),FVector(166.5,15,150));
                PlaceOpenCollision(FVector(-75,-215,270.5),FVector(55,15,29.5));
                PlaceOpenCollision(FVector(-76.5,-281,15),FVector(66.5,20,7));
                PlaceOpenCollision(FVector(-76.5,-243,38),FVector(66.5,20,7));
                PlaceOpenCollision(FVector(176.5,166,67.5),FVector(71.5,22,22.5));
                // Лампы: над входом снаружи и под потолком внутри (только визуал + тёплый свет, без коллизии).
                AddHunterCabinLamps(Model, Tile.Parts);
            }
            else
            {
                PlaceCollision(FVector(0, 0, 144), FVector(297, 227, 151));
            }
            Tile.Parts.Add(Model);
#if !UE_BUILD_SHIPPING
            const FNearLandmark& Intro = NearLandmarks[bLookout ? 1 : 0];
            if ((Intro.bFound && Intro.Tile == Key) || FParse::Param(FCommandLine::Get(), TEXT("RavenLandmarkCheck")))
            {
                UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_LANDMARK_INSTALLED type=%s tile=%d,%d mesh=%s visible=%d registered=%d"),
                    bLookout ? TEXT("lookout") : TEXT("cabin"), Key.X, Key.Y, *GetNameSafe(Model->GetStaticMesh()),
                    Model->IsVisible(), Model->IsRegistered());
            }
#endif
            // Домик охотника: внутрь кладём дробовик, пачку сигарет и фонарик (лут переезжает вместе с домиком;
            // подобранные находки не возрождаются — см. HunterCabinLootTaken).
            if (!bLookout && IsOpenCabinMesh(Mesh) && NearLandmarks[0].bFound && NearLandmarks[0].Tile == Key &&
                !RavenStages::HasQACommandLineFlags())
            {
                SpawnHunterCabinLoot(Key, Landmark);
            }
        }
    }
    const auto InLandmarkFootprint = [&](const FVector& Position, const double Padding)
    {
        if (!bLandmark) { return false; }
        const FVector Q = Landmark.InverseTransformPositionNoScale(Position + FVector(Low.X, Low.Y, 0));
        return FMath::Abs(Q.X) <= Footprint.X + Padding && FMath::Abs(Q.Y) <= Footprint.Y + Padding;
    };
    if (bLandmark)
    {
        // Filter after generation so all existing independent streams keep advancing identically.
        const auto Filter = [&](TArray<FTransform>& Instances, const double Padding)
        {
            return Instances.RemoveAll([&](const FTransform& T) { return InLandmarkFootprint(T.GetLocation(), Padding); });
        };
        for (TArray<FTransform>& Kind : Species) { Tile.Trees -= Filter(Kind, 125); }
        Filter(Trunks, 125);
        Filter(Ferns, 25);
        Filter(Rocks, 75);
        for (TArray<FTransform>& ShrubKind : Shrubs) { Filter(ShrubKind, 95); }
        Filter(Deadfall, 325);
    }

    const double PlacementMs=MarkStage();
    FRandomStream MeadowRandom(static_cast<int32>(Hash ^ 0x6ab33d19u));
    const FVector2D Midpoint = (Low + High) * 0.5;
    const FVector2D Probe(1000, 1000);
    const float Cover = FMath::Max(MeadowOpenness(Midpoint, MapSeed),
        FMath::Max(FMath::Max(MeadowOpenness(Midpoint - Probe, MapSeed), MeadowOpenness(Midpoint + Probe, MapSeed)),
            FMath::Max(MeadowOpenness(Midpoint + FVector2D(Probe.X, -Probe.Y), MapSeed),
                MeadowOpenness(Midpoint + FVector2D(-Probe.X, Probe.Y), MapSeed))));
    if (Cover > 0.05f)
    {
        TArray<FVector> V, N;
        TArray<FVector2D> UV;
        TArray<FLinearColor> C;
        TArray<FProcMeshTangent> T;
        TArray<int32> I;
        const int32 Samples = Cover > 0.42f && IsHighField(Midpoint, MapSeed) ? 1230 : 600;
        const int32 ExpectedBlades = Samples * 5;
        V.Reserve(ExpectedBlades*5); N.Reserve(ExpectedBlades*5); UV.Reserve(ExpectedBlades*5);
        C.Reserve(ExpectedBlades*5); T.Reserve(ExpectedBlades*5); I.Reserve(ExpectedBlades*9);
        for (int32 Sample = 0; Sample < Samples; ++Sample)
        {
            const FVector2D P = Low + FVector2D(MeadowRandom.FRandRange(0, StreamTileSize), MeadowRandom.FRandRange(0, StreamTileSize));
            const float Open = MeadowOpenness(P, MapSeed);
            const float Patch = FMath::PerlinNoise2D(P / 208.0 + FVector2D(19.2, -37.5));
            if (Open < 0.06f || IsReliefTile(P) ||
                MeadowRandom.FRand() > Open * FMath::Clamp(0.80f + 1.10f * Patch, 0.20f, 1.0f)) { continue; }
            const FVector Origin(P.X - Low.X, P.Y - Low.Y, GroundHeightAt(P) - 2.5f);
            const float Scale = FMath::Clamp(0.78f + 0.70f * Patch, 0.52f, 1.15f);
            const float MeadowClimate = FMath::PerlinNoise2D(P / 7600.0 + FVector2D(MapSeed % 109, -83.4));
            const bool bBroadTall = IsHighField(P, MapSeed) && Open > 0.38f;
            const bool bHighTuft = bBroadTall ? Patch > -0.33f : Open < 0.74f ? Patch > -0.15f : MeadowClimate + 0.48f * Patch > 0.21f;
            const float TuftHeight = (bHighTuft ? MeadowRandom.FRandRange(bBroadTall ? 94.0f : 63.0f, bBroadTall ? 125.0f : 115.0f)
                : MeadowRandom.FRandRange(13.0f, 39.0f)) * Scale;
            const int32 Count = MeadowRandom.RandRange(7, 11);
            for (int32 Blade = 0; Blade < Count; ++Blade)
            {
                const double Angle = MeadowRandom.FRandRange(0.0f, 2.0f * PI);
                const FVector Dir(FMath::Cos(Angle), FMath::Sin(Angle), 0);
                const float H = TuftHeight * MeadowRandom.FRandRange(bBroadTall ? 0.72f : 0.53f, 1.11f);
                const float Width = MeadowRandom.FRandRange(0.30f, bBroadTall ? 0.99f : 0.87f);
                const FVector Root = Origin + Dir * MeadowRandom.FRandRange(0.8f, bBroadTall ? 21.0f : 12.0f);
                const float Bend = MeadowRandom.FRandRange(0.24f, 0.81f);
                const float Tone = MeadowRandom.FRandRange(0.70f, 1.02f);
                const float Twist = FMath::Sin(Angle * 1.9 + Blade * 2.06) * 0.71f;
                const float Dry = FMath::Clamp((bBroadTall ? 0.18f : 0.38f) + Patch * 0.32f + Twist * 0.23f, 0.11f, 0.79f);
                const bool bStem = Blade == 0 && bHighTuft && Tone > 0.93f;
                if (InLandmarkFootprint(Root, 9.0)) { continue; }
                AppendGrassBlade(V, N, UV, C, T, I, Root, Dir, H, Width, Bend, Twist, Tone, Dry, bStem);
            }
        }
        if (!V.IsEmpty())
        {
            UMaterialInterface* Material = StreamGrass;
            if (Material)
            {
                UProceduralMeshComponent* Meadow = NewObject<UProceduralMeshComponent>(this);
                Meadow->SetupAttachment(RootComponent);
                Meadow->SetRelativeLocation(FVector(Low.X, Low.Y, 0));
                Meadow->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                Meadow->SetCanEverAffectNavigation(false);
                Meadow->SetCastShadow(false);
                Meadow->SetCullDistance(4800.0f);
                Meadow->SetMaterial(0, Material);
                Meadow->RegisterComponent();
                Meadow->CreateMeshSection_LinearColor(0, V, I, N, UV, C, T, false);
                Tile.Parts.Add(Meadow);
            }
        }
    }


    const double MeadowMs=MarkStage();
    // Cover samples stay strictly inside their tile. On a tile wholly beyond
    // the legacy relief and introductory seats we can reuse its deterministic
    // wet pocket and avoid duplicate map/pocket queries, including its radius.
    // The full height function remains authoritative everywhere else.
    static const bool bLegacyCoverQuery=FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyCoverQuery"));
    bool bFastCoverQuery=!bLegacyCoverQuery && !UseReferenceBaseline() &&
        (Low.X>=14400.0 || High.X<=-14400.0 || Low.Y>=14400.0 || High.Y<=-14400.0);
    if (bFastCoverQuery)
    {
        for (const FNearLandmark& Site : NearLandmarks)
        {
            if (!Site.bFound || !Site.bGradeSeat) { continue; }
            const FVector L=Site.Placement.GetLocation();
            const double DX=L.X-FMath::Clamp(L.X,Low.X,High.X);
            const double DY=L.Y-FMath::Clamp(L.Y,Low.Y,High.Y);
            if (DX*DX+DY*DY<=FMath::Square(1120.0)) { bFastCoverQuery=false; break; }
        }
    }
    FVector2D LastCoverPoint=FVector2D::ZeroVector;
    float LastCoverRadius=2.0f;
    bool bHaveCoverPoint=false;
    const auto AcceptCover=[&](const FVector2D& P)
    {
        if (P.SizeSquared()<FMath::Square(ForestRadius)) { return false; }
        if (bFastCoverQuery)
        {
            LastCoverPoint=P;
            LastCoverRadius=WetPocketRadius(Bank,P);
            bHaveCoverPoint=true;
            if (LastCoverRadius<0.78f) { return false; }
        }
        else if (IsReliefTile(P)) { return false; }
        return !InLandmarkFootprint(FVector(P.X-Low.X,P.Y-Low.Y,0),25.0);
    };
    const auto HeightCover=[&](const FVector2D& P)
    {
        if (!bFastCoverQuery) { return GroundHeightAt(P); }
        const float Raw=RawGroundHeight(P);
        float H=FMath::Lerp(Raw,Raw,0.0f);
        const float R=bHaveCoverPoint && LastCoverPoint==P ? LastCoverRadius : WetPocketRadius(Bank,P);
        if (R<1.16f)
        {
            const float Basin=Bank.WaterZ+FMath::Lerp(-Bank.Depth,18.0f,FMath::SmoothStep(0.12f,0.88f,R));
            H=FMath::Lerp(H,Basin,1.0f-FMath::SmoothStep(0.87f,1.16f,R));
        }
        return H;
    };
    if (UProceduralMeshComponent* CoverMesh = BuildGroundCover(this, StreamGrass, Low, StreamTileSize, MapSeed, BrushZone,
        AcceptCover, HeightCover, bStageTiming ? &CoverDataMs : nullptr,
        bStageTiming ? &CoverUploadMs : nullptr,bFastCoverQuery))
    {
        Tile.Parts.Add(CoverMesh);
    }

    const double CoverMs=MarkStage();
    // Extend exposed roots and broken wood beyond the starting forest. Generate
    // them from an independent seed after landmark filtering so navigation,
    // tree placement and existing grass stay identical.
    if (StreamDampRoots && !UseReferenceBaseline() &&
        !FParse::Param(FCommandLine::Get(), TEXT("RavenLegacyGroundDetail")))
    {
        FRandomStream Detail(static_cast<int32>(Hash ^ 0x961da67bu));
        const FStreamWetPocket DetailPocket = StreamWetPocket(MapSeed, Key, GroundZ,
            [this](const FVector2D& P) { return RawGroundHeight(P); });
        TArray<FVector> V, N;
        TArray<FVector2D> UV;
        TArray<FLinearColor> C;
        TArray<FProcMeshTangent> T;
        TArray<int32> I;
        V.Reserve(1200); N.Reserve(1200); UV.Reserve(1200);
        C.Reserve(1200); T.Reserve(1200); I.Reserve(3600);
        int32 Roots = 0, Sticks = 0, RootedTrees = 0;
        auto SafePoint = [&](const FVector2D& P)
        {
            return ForestTile(P) == Key && P.SizeSquared() >= FMath::Square(ForestRadius) &&
                !IsReliefTile(P) && WetPocketRadius(DetailPocket, P) > 1.07f &&
                !InLandmarkFootprint(FVector(P.X-Low.X,P.Y-Low.Y,0), 30.0);
        };
        auto AddWood = [&](const FVector2D& Origin, float Angle, float Length,
            float Radius, float Bend, bool bRoot)
        {
            constexpr int32 Rings = 5, Sides = 5;
            static const bool bLegacyRootFlare=FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyRootFlare"));
            FVector2D Spine[Rings];
            float Ground[Rings];
            for (int32 K=0; K<Rings; ++K)
            {
                Spine[K] = ExposedRootSpine(Origin, Angle, Length, Bend, static_cast<float>(K)/(Rings-1));
                if (!SafePoint(Spine[K])) { return false; }
                Ground[K] = GroundHeightAt(Spine[K]);
                if (K>0 && FMath::Abs(Ground[K]-Ground[K-1]) > Length/(Rings-1)*0.70f) { return false; }
            }
            const int32 First = V.Num();
            const float Spin = Detail.FRandRange(0.0f,4.0f);
            for (int32 K=0; K<Rings; ++K)
            {
                const float F = static_cast<float>(K)/(Rings-1);
                const FVector2D Axis = (Spine[FMath::Min(K+1,Rings-1)]-Spine[FMath::Max(K-1,0)]).GetSafeNormal();
                const FVector2D Side(-Axis.Y,Axis.X);
                const float R = Radius * (bRoot ? FMath::Max(0.06f,FMath::Pow(1.0f-F,1.20f)) :
                    (1.0f-0.80f*F)) * (0.94f + 0.13f*FMath::Sin(Spin+F*17.0f));
                const float CenterZ = Ground[K] + (bRoot ? Radius * 0.78f * FMath::Square(1.0f-F) -
                    3.2f*FMath::SmoothStep(0.58f,1.0f,F) : R*0.68f);
                const float Flat = bRoot ? 0.72f : 0.93f;
                for (int32 J=0; J<=Sides; ++J)
                {
                    const float A = J * (2.0f*PI/Sides)-0.5f*PI;
                    const float X = FMath::Cos(A), Z = FMath::Sin(A);
                    if (!bRoot || bLegacyRootFlare)
                    {
                        const FVector2D Edge = Spine[K]+Side*(R*X);
                        V.Add(FVector(Edge.X-Low.X,Edge.Y-Low.Y,CenterZ+R*Z*Flat));
                        N.Add(FVector(Side.X*X,Side.Y*X,Z/Flat).GetSafeNormal());
                    }
                    else
                    {
                        const FVector4 Profile=RootButtressProfile(X,Z,F,Bend,Flat);
                        const FVector2D Edge=Spine[K]+Side*(R*Profile.X);
                        V.Add(FVector(Edge.X-Low.X,Edge.Y-Low.Y,CenterZ+R*Profile.Y));
                        N.Add(FVector(Side.X*Profile.Z,Side.Y*Profile.Z,Profile.W).GetSafeNormal());
                    }
                    UV.Add(FVector2D(Spin+F*Length/105.0f,static_cast<float>(J)/Sides));
                    C.Add(FLinearColor::White);
                    T.Add(FProcMeshTangent(FVector(Axis.X,Axis.Y,0),false));
                    if (K>0 && J<Sides)
                    {
                        const int32 A0=First+(K-1)*(Sides+1)+J, B0=A0+Sides+1;
                        I.Append({A0,B0,A0+1,A0+1,B0,B0+1});
                    }
                }
            }
            return true;
        };
        const bool bMoistWood = BrushZone == ERavenwoodHabitat::SpruceThicket || BrushZone == ERavenwoodHabitat::WetHollow;
        for (const FTransform& Trunk : Trunks)
        {
            if (RootedTrees>=8) { break; }
            const FVector P = Trunk.GetLocation();
            const FVector2D Tree = Low + FVector2D(P.X,P.Y);
            if (Detail.FRand()>(bMoistWood ? 0.56f : 0.36f) || MeadowOpenness(Tree,MapSeed)>0.26f) { continue; }
            const float R = FMath::Clamp(static_cast<float>(Trunk.GetScale3D().X)*50.0f,16.0f,46.0f);
            const float Yaw = Detail.FRandRange(0.0f,2.0f*PI);
            const int32 Count = bMoistWood ? Detail.RandRange(2,3) : 2;
            int32 Made=0;
            for (int32 K=0;K<Count;++K)
            {
                const float Heading = Yaw + K*2.399f + Detail.FRandRange(-0.4f,0.4f);
                const FVector2D Dir(FMath::Cos(Heading),FMath::Sin(Heading));
                if (AddWood(Tree+Dir*(R*0.30f),Heading,R*Detail.FRandRange(2.4f,4.7f),
                    R*Detail.FRandRange(0.24f,0.42f),Detail.FRandRange(-0.8f,0.8f),true)) { ++Roots; ++Made; }
            }
            if (Made>0) { ++RootedTrees; }
        }
        // Short tapered sticks collect in a few irregular patches, never a repeated grid.
        const int32 Groups = bMoistWood ? 8 : 5;
        for (int32 K=0;K<Groups;++K)
        {
            const FVector2D P = Low+FVector2D(Detail.FRandRange(180,StreamTileSize-180),Detail.FRandRange(180,StreamTileSize-180));
            if (MeadowOpenness(P,MapSeed)>0.36f || !SafePoint(P)) { continue; }
            const float Yaw = Detail.FRandRange(0.0f,2.0f*PI);
            const float Len = Detail.FRandRange(35.0f,104.0f);
            const float Radius = Detail.FRandRange(0.9f,2.9f);
            const float Bend = Detail.FRandRange(-0.65f,0.65f);
            if (AddWood(P,Yaw,Len,Radius,Bend,false))
            {
                ++Sticks;
                if (Len>60.0f && Detail.FRand()<0.57f &&
                    AddWood(ExposedRootSpine(P,Yaw,Len,Bend,0.48f),Yaw+Detail.FRandRange(0.45f,0.85f),
                        Len*0.50f,Radius*0.64f,-Bend,false)) { ++Sticks; }
            }
        }
        if (!I.IsEmpty())
        {
            UProceduralMeshComponent* Wood = NewObject<UProceduralMeshComponent>(this);
            Wood->ComponentTags.Add(FName(TEXT("RavenGroundDetail")));
            Wood->SetupAttachment(RootComponent); Wood->SetRelativeLocation(FVector(Low.X,Low.Y,0));
            Wood->SetCollisionEnabled(ECollisionEnabled::NoCollision); Wood->SetCanEverAffectNavigation(false);
            Wood->SetCastShadow(false); Wood->SetCullDistance(3000.0f);
            Wood->SetMaterial(0,StreamDampRoots); Wood->RegisterComponent();
            Wood->CreateMeshSection_LinearColor(0,V,I,N,UV,C,T,false);
            Tile.Parts.Add(Wood);
#if !UE_BUILD_SHIPPING
            if (FParse::Param(FCommandLine::Get(),TEXT("RavenWetStreamCheck")) ||
                FParse::Param(FCommandLine::Get(),TEXT("RavenStreamCheck")))
            { UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_GROUND_DETAIL tile=%d,%d roots=%d trees=%d sticks=%d triangles=%d"),Key.X,Key.Y,Roots,RootedTrees,Sticks,I.Num()/3); }
#endif
        }
    }

    const double RootsMs=MarkStage();
    auto Install = [&](UStaticMesh* Mesh, const TArray<FTransform>& Instances, bool bProxy, bool bFern, bool bPhysical = false, bool bStandingTree = false)
    {
        if (!Mesh || Instances.IsEmpty()) { return; }
        UInstancedStaticMeshComponent* Part = bProxy
            ? NewObject<UInstancedStaticMeshComponent>(this)
            : static_cast<UInstancedStaticMeshComponent*>(NewObject<UHierarchicalInstancedStaticMeshComponent>(this));
        Part->SetupAttachment(RootComponent);
        Part->SetRelativeLocation(FVector(Low.X,Low.Y,0));
        Part->SetStaticMesh(Mesh);
        if (bStandingTree && StreamDampTrunk && RavenDampTrunkEligible(Mesh)) { Part->SetMaterial(0,StreamDampTrunk); }
        Part->SetCanEverAffectNavigation(false);
        Part->SetGenerateOverlapEvents(false);
        Part->SetCollisionEnabled((bProxy || bPhysical) ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
        Part->SetCollisionObjectType(ECC_WorldStatic);
        Part->SetCollisionResponseToAllChannels((bProxy || bPhysical) ? ECR_Block : ECR_Ignore);
        if (bProxy) { Part->SetVisibility(false); Part->SetCastShadow(false); }
        else { Part->SetCullDistances(bFern ? 2800 : 5500, bFern ? 4800 : 7700); }
        Part->RegisterComponent();
        Part->AddInstances(Instances, false, false, false);
        Tile.Parts.Add(Part);
    };
    for (int32 I=0; I<UE_ARRAY_COUNT(Species); ++I)
    {
        if (StreamTrees.IsValidIndex(I))
        {
            // Use one existing draw batch per tree species per stream tile; select
            // alternative only AFTER landmark filters, so no additional trees.
            const bool bBroken=I==5 && StreamBrokenSnag && RavenBrokenSnagPatch((Low+High)*0.5,MapSeed);
            const bool bHook=bBroken && StreamHookSnag && RavenHookTile(MapSeed,Key);
#if !UE_BUILD_SHIPPING
            const int32 HookPartsBefore=Tile.Parts.Num();
#endif
            UStaticMesh* Visual=bHook?StreamHookSnag.Get():bBroken?StreamBrokenSnag.Get():StreamTrees[I].Get();
            Install(Visual,Species[I],false,false,false,true);
#if !UE_BUILD_SHIPPING
            if (FParse::Param(FCommandLine::Get(),TEXT("RavenDampTrunkCheck")) && !Species[I].IsEmpty())
            {
                UInstancedStaticMeshComponent* Actual=Tile.Parts.Num()==HookPartsBefore+1?Cast<UInstancedStaticMeshComponent>(Tile.Parts.Last().Get()):nullptr;
                RavenDampTrunkAudit(Actual,Species[I],Key.X,Key.Y,I,false,Tile.Parts.Num()-HookPartsBefore,StreamDampTrunk);
            }
#endif
#if !UE_BUILD_SHIPPING
            if(I==5 && !Species[I].IsEmpty() && FParse::Param(FCommandLine::Get(),TEXT("RavenHookSnagCheck")))
            {
                UInstancedStaticMeshComponent* Actual=Tile.Parts.Num()==HookPartsBefore+1?Cast<UInstancedStaticMeshComponent>(Tile.Parts.Last().Get()):nullptr;
                TArray<FTransform> ActualTransforms;
                if(Actual){for(int32 Instance=0;Instance<Actual->GetInstanceCount();++Instance){FTransform T;if(Actual->GetInstanceTransform(Instance,T,false)){ActualTransforms.Add(T);}}}
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_HOOK_SNAG_TILE tile=%d,%d eligible=%d old=%d broken=%d hook=%d total=%d actual=%d asset=%s noCollision=%d partsDelta=%d sourceCRC=%08x proxyCRC=%08x actualRead=%d actualBatchCRC=%08x pointerMatch=%d"),Key.X,Key.Y,bBroken&&RavenHookTile(MapSeed,Key)?1:0,bBroken?0:Species[I].Num(),bBroken&&!bHook?Species[I].Num():0,bHook?Species[I].Num():0,Species[I].Num(),Actual?Actual->GetInstanceCount():0,Actual?*GetNameSafe(Actual->GetStaticMesh()):TEXT("none"),Actual&&Actual->GetCollisionEnabled()==ECollisionEnabled::NoCollision?1:0,Tile.Parts.Num()-HookPartsBefore,RavenHookTransformCRC(Species[I]),RavenHookTransformCRC(Trunks),ActualTransforms.Num(),RavenHookTransformCRC(ActualTransforms),Actual&&Actual->GetStaticMesh()==Visual?1:0);
            }
            if (I==5 && !Species[I].IsEmpty() && FParse::Param(FCommandLine::Get(),TEXT("RavenBrokenSnagCheck")))
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_BROKEN_SNAG_TILE tile=%d,%d old=%d broken=%d total=%d"),Key.X,Key.Y,bBroken?0:Species[I].Num(),bBroken?Species[I].Num():0,Species[I].Num());
#endif
        }
    }
    Install(StreamCollision, Trunks, true, false);
    // Whole rare dry tile uses a single existing batch; no added stream component.
    const bool bDryFern=StreamSenescentFern && BrushZone!=ERavenwoodHabitat::WetHollow && !Bank.bPresent &&
        HashCombineFast(static_cast<uint32>(MapSeed)^0x77fed0cdu,GetTypeHash(Key))%100u<19u;
    Install(bDryFern?StreamSenescentFern.Get():StreamFern.Get(), Ferns, false, true);
#if !UE_BUILD_SHIPPING
    if (!Ferns.IsEmpty()&&FParse::Param(FCommandLine::Get(),TEXT("RavenSenescentFernCheck")))
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SENESCENT_TILE tile=%d,%d original=%d dry=%d total=%d"),Key.X,Key.Y,bDryFern?0:Ferns.Num(),bDryFern?Ferns.Num():0,Ferns.Num());
#endif
    Install(StreamRock, Rocks, false, false);
    // DA streamed juvenile visual: replace at most one existing dry tall shrub per tile,
    // after original landmark filtering. Keep original Shrubs arrays for subsequent
    // clearance decisions, ground decor, and every layout RNG.
    const bool bDAStreamCheck=RavenDACheck();
    TArray<FTransform> DAStreamPlants;
    int32 DAStreamPlans=0,DAStreamSwaps=0,DAStreamTotal=0,DAStreamKept=0;
    uint32 DAStreamSourceCRC=0;
    for (int32 Kind = 0; Kind < UE_ARRAY_COUNT(Shrubs); ++Kind)
    {
        if (!StreamShrubs.IsValidIndex(Kind)||!StreamShrubs[Kind]) { continue; }
        UStaticMesh* Brush=StreamShrubs[Kind].Get();const auto& Original=Shrubs[Kind];
        DAStreamTotal+=Original.Num();
        if(bDAStreamCheck){DAStreamSourceCRC=HashCombineFast(DAStreamSourceCRC,RavenHookTransformCRC(Original));}
        if((!StreamDAJuvenile&&!bDAStreamCheck)||bLandmark||Bank.bPresent||DAStreamPlans>0||Original.IsEmpty())
        { Install(Brush,Original,false,true);DAStreamKept+=Original.Num();continue; }
        TArray<FTransform> Keep;Keep.Reserve(Original.Num());
        const double OldH=2.0*Brush->GetBounds().BoxExtent.Z;
        for(const FTransform& T:Original)
        {
            const FVector L=T.GetLocation();const FVector2D P=Low+FVector2D(L.X,L.Y);
            const float Height=static_cast<float>(T.GetScale3D().Z*OldH);
            const bool bPlan=DAStreamPlans==0&&!IsReliefTile(P)&&MeadowOpenness(P,MapSeed)<.19f&&RavenDASelect(P,MapSeed,DistantHabitatAt(P,MapSeed),Height,false);
            if(bPlan)
            {
                ++DAStreamPlans;
                if(StreamDAJuvenile)
                {
                    const float Shape=static_cast<float>(T.GetScale3D().X/FMath::Max(.001,T.GetScale3D().Y));
                    DAStreamPlants.Add(ForestBrushTransform(StreamDAJuvenile.Get(),FVector(L.X,L.Y,GroundHeightAt(P)),Height,T.Rotator().Yaw,Shape));
                    ++DAStreamSwaps;continue;
                }
            }
            Keep.Add(T);
        }
        Install(Brush,Keep,false,true);DAStreamKept+=Keep.Num();
    }
    const int32 DAStreamBefore=Tile.Parts.Num();
    if(!DAStreamPlants.IsEmpty()){Install(StreamDAJuvenile.Get(),DAStreamPlants,false,true);}
    if(bDAStreamCheck)
    {
        UInstancedStaticMeshComponent* Actual=Tile.Parts.Num()==DAStreamBefore+1?Cast<UInstancedStaticMeshComponent>(Tile.Parts.Last().Get()):nullptr;
        const bool bNoCollision=!Actual||Actual->GetCollisionEnabled()==ECollisionEnabled::NoCollision;
        const bool bAsset=!Actual||Actual->GetStaticMesh()==StreamDAJuvenile.Get();
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_DA_STREAM tile=%d,%d plans=%d swaps=%d sourceTotal=%d kept=%d actualNew=%d sourceCRC=%08x noCollision=%d assetOK=%d partsDelta=%d"),Key.X,Key.Y,DAStreamPlans,DAStreamSwaps,DAStreamTotal,DAStreamKept,Actual?Actual->GetInstanceCount():0,DAStreamSourceCRC,bNoCollision?1:0,bAsset?1:0,Tile.Parts.Num()-DAStreamBefore);
    }
    const UBodySetup* Body = StreamDeadfall ? StreamDeadfall->GetBodySetup() : nullptr;
    Install(StreamDeadfall, Deadfall, false, false, Body &&
        (Body->CollisionTraceFlag == CTF_UseComplexAsSimple || Body->AggGeom.GetElementCount() > 0));

    // A single rare cold camp trace after all physical props are already registered.
    // Never changes their placement, vegetation count, pathing or RNG. Only the
    // actual streamed terrain collider is accepted as the seating surface.
    bool bColdCampPlan=StreamColdCampTrace!=nullptr;
#if !UE_BUILD_SHIPPING
    int32 ColdCampCapture=INDEX_NONE;
    const bool bColdCampQA=FParse::Param(FCommandLine::Get(),TEXT("RavenColdCampCheck"))||
        (FParse::Value(FCommandLine::Get(),TEXT("RavenCapture="),ColdCampCapture)&&ColdCampCapture==12);
    bColdCampPlan|=bColdCampQA;
#endif
    FIntPoint ColdOwner;
    if (bColdCampPlan && bOutsideTerrain && !UseReferenceBaseline() && !bLandmark && !Bank.bPresent && BrushZone!=ERavenwoodHabitat::WetHollow &&
        ColdCampOwnerForCell(ColdCampCellForTile(Key),MapSeed,ColdOwner)&&ColdOwner==Key)
    {
        UProceduralMeshComponent* Ground=nullptr;int32 Grounds=0;
        for (const TWeakObjectPtr<UActorComponent>& Weak:Tile.Parts)
        {
            UProceduralMeshComponent* Candidate=Cast<UProceduralMeshComponent>(Weak.Get());
            if (Candidate&&Candidate->GetMaterial(0)==StreamGround&&Candidate->GetCollisionEnabled()!=ECollisionEnabled::NoCollision&&
                Candidate->GetRelativeLocation().Equals(FVector(Low.X,Low.Y,0),0.1)) { Ground=Candidate;++Grounds; }
        }
        if (Grounds==1)
        {
            TArray<TPair<FTransform,FVector2D>> NearbyLandmarks;
            for (int32 DY=-1;DY<=1;++DY) for(int32 DX=-1;DX<=1;++DX)
            {
                FTransform At;FVector2D FP;bool bNearbyLookout=false;
                if (FindLandmark(Key+FIntPoint(DX,DY),At,FP,bNearbyLookout)) { NearbyLandmarks.Emplace(At,FP); }
            }
            const FVector Origin=GetActorLocation();
            auto GroundAt=[&](const FVector2D& P,double& Z)
            {
                FHitResult Hit;const FVector W=Origin+FVector(P.X,P.Y,GroundHeightAt(P));
                FCollisionQueryParams Q(SCENE_QUERY_STAT(RavenColdCampSeat),true);
                if (!GetWorld()->LineTraceSingleByObjectType(Hit,W+FVector(0,0,85),W-FVector(0,0,85),FCollisionObjectQueryParams(ECC_WorldStatic),Q)||
                    Hit.GetComponent()!=Ground||Hit.ImpactNormal.Z<.97||FMath::Abs(Hit.ImpactPoint.Z-W.Z)>12.0) { return false; }
                Z=Hit.ImpactPoint.Z-Origin.Z;return true;
            };
            FRandomStream Camp(static_cast<int32>(HashCombineFast(static_cast<uint32>(MapSeed)^0x9815ef47u,GetTypeHash(Key))));
            for (int32 Trial=0;Trial<16;++Trial)
            {
                const FVector2D P=Low+FVector2D(Camp.FRandRange(350.0f,2050.0f),Camp.FRandRange(350.0f,2050.0f));
                const double Yaw=Camp.FRandRange(0.0f,360.0f);
                if (P.SizeSquared()<FMath::Square(static_cast<double>(ForestRadius)+1500.0)||IsReliefTile(P)||DistantHabitatAt(P,MapSeed)==ERavenwoodHabitat::WetHollow||MeadowOpenness(P,MapSeed)>.18f) { continue; }
                bool bLandmarkNear=false;
                for (const auto& Nearby:NearbyLandmarks)
                {
                    const FVector L=Nearby.Key.GetLocation();const FVector C=Nearby.Key.InverseTransformPositionNoScale(FVector(P.X,P.Y,L.Z));
                    if (FVector2D::DistSquared(P,FVector2D(L.X,L.Y))<FMath::Square(1500.0)||
                        (FMath::Abs(C.X)<Nearby.Value.X+180.0&&FMath::Abs(C.Y)<Nearby.Value.Y+180.0)) { bLandmarkNear=true;break; }
                }
                if (bLandmarkNear) { continue; }
                const FVector2D Loc=P-Low;
                const auto Clear=[&](const TArray<FTransform>& Instances,double Radius)
                {
                    return !Instances.ContainsByPredicate([&](const FTransform& T){const FVector L=T.GetLocation();return FVector2D::DistSquared(Loc,FVector2D(L.X,L.Y))<FMath::Square(Radius);});
                };
                if (!Clear(Trunks,175.0)||!Clear(Rocks,190.0)||!Clear(Deadfall,430.0)||!Clear(Ferns,145.0)) { continue; }
                bool bShrubNear=false;for (const auto& Group:Shrubs) { if (!Clear(Group,200.0)) { bShrubNear=true;break; } }
                if (bShrubNear) { continue; }
                double Z=0,E=0,W=0,N=0,S=0;
                if(!GroundAt(P,Z)||!GroundAt(P+FVector2D(80,0),E)||!GroundAt(P-FVector2D(80,0),W)||
                    !GroundAt(P+FVector2D(0,80),N)||!GroundAt(P-FVector2D(0,80),S)) { continue; }
                const double SX=(E-W)/160.0,SY=(N-S)/160.0;
                const FVector Normal=FVector(-SX,-SY,1).GetSafeNormal();if (Normal.Z<.992) { continue; }
                double MaxResidual=FMath::Max(FMath::Max(FMath::Abs(E-Z-80*SX),FMath::Abs(W-Z+80*SX)),FMath::Max(FMath::Abs(N-Z-80*SY),FMath::Abs(S-Z+80*SY)));
                bool bFit=true;
                for(int32 K=0;K<8;++K)
                {
                    const double A=K*PI/4.0;const FVector2D D(FMath::Cos(A)*85.0,FMath::Sin(A)*85.0);
                    double H=0;if (IsReliefTile(P+D)||!GroundAt(P+D,H)) { bFit=false;break; }
                    MaxResidual=FMath::Max(MaxResidual,FMath::Abs(H-(Z+SX*D.X+SY*D.Y)));
                }
                if(!bFit||MaxResidual>2.5) { continue; }
                const FVector Heading(FMath::Cos(FMath::DegreesToRadians(Yaw)),FMath::Sin(FMath::DegreesToRadians(Yaw)),0);
                const FTransform Placement(FRotationMatrix::MakeFromZX(Normal,Heading).Rotator(),FVector(P.X,P.Y,Z-.5));
#if !UE_BUILD_SHIPPING
                bool bInstalled=false;
#endif
                if (StreamColdCampTrace)
                {
                    UStaticMeshComponent* Trace=NewObject<UStaticMeshComponent>(this);
                    Trace->SetupAttachment(RootComponent);Trace->SetRelativeTransform(Placement);Trace->SetStaticMesh(StreamColdCampTrace);
                    Trace->SetCollisionEnabled(ECollisionEnabled::NoCollision);Trace->SetGenerateOverlapEvents(false);Trace->SetCanEverAffectNavigation(false);
                    Trace->SetCullDistance(3900.0f);Trace->RegisterComponent();Tile.Parts.Add(Trace);
#if !UE_BUILD_SHIPPING
                    bInstalled=Trace->IsRegistered();
#endif
                }
#if !UE_BUILD_SHIPPING
                if(bColdCampQA)
                {
                    Tile.ColdCampTracePlan=Placement;Tile.ColdCampTraceResidual=MaxResidual;
                    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_COLD_CAMP_SITE tile=%d,%d trial=%d rel=%s rot=%s residual=%.3f installed=%d terrainSamples=13 collision=0"),Key.X,Key.Y,Trial,*Placement.GetLocation().ToString(),*Placement.Rotator().ToString(),MaxResidual,bInstalled);
                }
#endif
                break;
            }
        }
    }

    // Sparse independent fungi after all terrain/vegetation placement; no legacy RNG mutation.
    if(MushroomMeshes.Num()==4)
    {
        FRandomStream Fungi(static_cast<int32>(Hash ^ 0xa2edc514u));
        TArray<FTransform> FungiInstances[3];
        const FVector2D Mid=(Low+High)*.5;
        const ERavenwoodHabitat Zone=DistantHabitatAt(Mid,MapSeed);
        const int32 Wanted=Zone==ERavenwoodHabitat::RockyBank?0:Zone==ERavenwoodHabitat::PineRidge?(Fungi.FRand()<.24f?1:0):Fungi.RandRange(0,2);
        int32 Added=0;
        for(int32 Trial=0;Trial<12 && Added<Wanted && !Trunks.IsEmpty();++Trial)
        {
            const FVector TrunkLocal=Trunks[Fungi.RandRange(0,Trunks.Num()-1)].GetLocation();
            const double A=Fungi.FRandRange(0,2.f*PI);const float Rad=Fungi.FRandRange(125,250);
            const FVector2D P=Low+FVector2D(TrunkLocal.X+FMath::Cos(A)*Rad,TrunkLocal.Y+FMath::Sin(A)*Rad);
            const FVector2D Loc=P-Low;
            if(ForestTile(P)!=Key||P.SizeSquared()<FMath::Square(ForestRadius+25.0f)||MeadowOpenness(P,MapSeed)>.27f||
                IsReliefTile(P)||WetPocketRadius(Bank,P)<1.07f||InLandmarkFootprint(FVector(Loc.X,Loc.Y,0),120.0)){continue;}
            if(Trunks.ContainsByPredicate([&](const FTransform& T){const FVector V=T.GetLocation();return FVector2D(V.X-Loc.X,V.Y-Loc.Y).SizeSquared()<FMath::Square(85.0);})||
               Rocks.ContainsByPredicate([&](const FTransform& T){const FVector V=T.GetLocation();return FVector2D(V.X-Loc.X,V.Y-Loc.Y).SizeSquared()<FMath::Square(75.0);})) {continue;}
            bool bTooClose=false;for(const auto& Group:FungiInstances)for(const auto& T:Group)if(FVector2D(T.GetLocation().X-Loc.X,T.GetLocation().Y-Loc.Y).SizeSquared()<FMath::Square(135.0)){bTooClose=true;}
            if(bTooClose){continue;}
            float H=0;if(!MushroomFloorSafe(P,H)){continue;}
            // Match the actual triangulated, registered terrain, not just its height function.
            const FVector W=GetActorLocation()+FVector(P.X,P.Y,H);
            FCollisionQueryParams Query;FHitResult Hit;
            if(!GetWorld()->LineTraceSingleByObjectType(Hit,W+FVector(0,0,45),W-FVector(0,0,35),
                FCollisionObjectQueryParams(ECC_WorldStatic),Query)||
                FMath::Abs(Hit.ImpactPoint.Z-W.Z)>4.0||Hit.ImpactNormal.Z<.87){continue;}
            const int32 Kind=Zone==ERavenwoodHabitat::PineRidge?0:(Zone==ERavenwoodHabitat::WetHollow?(Fungi.FRand()<.68f?1:2):Fungi.RandRange(0,2));
            FungiInstances[Kind].Add(FTransform(FRotator(0,Fungi.FRandRange(0,360),0),
                FVector(Loc.X,Loc.Y,Hit.ImpactPoint.Z-GetActorLocation().Z-.4),FVector(Fungi.FRandRange(.82f,1.20f))));++Added;
#if !UE_BUILD_SHIPPING
            if(FParse::Param(FCommandLine::Get(),TEXT("RavenMushroomCheck")))
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_MUSHROOM_STREAM_POINT tile=%d,%d kind=%d position=%s groundError=%.3f"),Key.X,Key.Y,Kind,*P.ToString(),FMath::Abs(Hit.ImpactPoint.Z-W.Z));
#endif
        }
        for(int32 I=0;I<3;++I)
        {
            if(FungiInstances[I].IsEmpty()){continue;}
            auto* Part=NewObject<UHierarchicalInstancedStaticMeshComponent>(this);
            Part->SetupAttachment(RootComponent);Part->SetRelativeLocation(FVector(Low.X,Low.Y,0));Part->SetStaticMesh(MushroomMeshes[I]);
            Part->SetCanEverAffectNavigation(false);Part->SetGenerateOverlapEvents(false);Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Part->SetCollisionResponseToAllChannels(ECR_Ignore);Part->SetCullDistances(1000,1800);Part->RegisterComponent();
            Part->AddInstances(FungiInstances[I],false,false,false);Tile.Parts.Add(Part);
        }
#if !UE_BUILD_SHIPPING
        if(FParse::Param(FCommandLine::Get(),TEXT("RavenMushroomCheck"))&&Added>0)
            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_MUSHROOM_TILE tile=%d,%d count=%d"),Key.X,Key.Y,Added);
#endif
    }
    if (bLandmark && RavenEscape::IsEnabled())
    { TryInstallEscapeProp(Tile,Key,Landmark,Footprint,bLookout,LandmarkModel); }
    const double InstanceMs=MarkStage();
#if !UE_BUILD_SHIPPING
    if (bStageTiming)
    {
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_STREAM_STAGE tile=%d,%d terrain=%d total=%.3f floor=%.3f placement=%.3f meadow=%.3f cover=%.3f coverData=%.3f coverUpload=%.3f roots=%.3f instances=%.3f trees=%d parts=%d"),
            Key.X,Key.Y,bOutsideTerrain?1:0,(StageLast-StageStart)*1000.0,
            TerrainMs,PlacementMs,MeadowMs,CoverMs,CoverDataMs,CoverUploadMs,RootsMs,InstanceMs,Tile.Trees,Tile.Parts.Num());
    }
#endif
}

void AForestGenerator::AddTrunk(const FVector2D& Position, float Radius, float Height)
{
	if (!TrunkBatch)
	{
		return;
	}

	// Цилиндр движка: радиус 50 см, высота 100 см
	const FTransform Transform(
		FRotator(0.0f, Rng.FRandRange(0.0f, 360.0f), 0.0f),
		FVector(Position.X, Position.Y, GroundHeightAt(Position) + Height * 0.5f),
		FVector(Radius / 50.0f, Radius / 50.0f, Height / 100.0f));

	TrunkBatch->AddInstance(Transform);
}

void AForestGenerator::AddFir(const FVector2D& Position, FRandomStream& InRng)
{
	const float Height = InRng.FRandRange(1000.0f, 1850.0f);
	const float TrunkHeight = Height * 0.55f;
	const float TrunkRadius = FMath::Max(10.0f, Height * 0.012f);

	AddTrunk(Position, TrunkRadius, TrunkHeight);

	UInstancedStaticMeshComponent* Canopy = (InRng.FRand() < 0.5f) ? FirBatchA : FirBatchB;
	if (!Canopy)
	{
		return;
	}

	// Крона: шесть ярусов от 20% высоты до верхушки, кверху сужается почти в точку
	const int32 LayerCount = 6;
	const float CrownBottom = Height * 0.20f;
	const float CrownSpan = Height - CrownBottom;
	const float MaxRadius = Height * 0.105f;
	const float LayerSpan = CrownSpan / static_cast<float>(LayerCount);

	for (int32 Layer = 0; Layer < LayerCount; ++Layer)
	{
		const float T = static_cast<float>(Layer) / static_cast<float>(LayerCount - 1);
		const float LayerRadius = MaxRadius * FMath::Lerp(1.0f, 0.10f, T) * InRng.FRandRange(0.92f, 1.08f);
		const float LayerHeight = LayerSpan * 2.4f;
		const float Base = GroundHeightAt(Position) + CrownBottom + LayerSpan * Layer - LayerSpan * 0.35f;

		const FTransform Transform(
			FRotator(0.0f, InRng.FRandRange(0.0f, 360.0f), 0.0f),
			FVector(Position.X, Position.Y, Base + LayerHeight * 0.5f),
			FVector(LayerRadius / 50.0f, LayerRadius / 50.0f, LayerHeight / 100.0f));

		Canopy->AddInstance(Transform);
	}
}

void AForestGenerator::AddBroadleaf(const FVector2D& Position, FRandomStream& InRng)
{
	const float Height = InRng.FRandRange(900.0f, 1600.0f);
	const float TrunkHeight = Height * 0.52f;
	const float TrunkRadius = FMath::Max(11.0f, Height * 0.016f);

	AddTrunk(Position, TrunkRadius, TrunkHeight);

	UInstancedStaticMeshComponent* Canopy = (InRng.FRand() < 0.5f) ? LeafBatchA : LeafBatchB;
	if (!Canopy)
	{
		return;
	}

	const float CrownRadius = Height * 0.20f;
	const float CrownZ = GroundHeightAt(Position) + TrunkHeight + CrownRadius * 0.75f;
	const int32 Blobs = InRng.RandRange(4, 5);

	// Шапка из нескольких шаров: один крупный по центру, остальные мельче и вразброс
	for (int32 Blob = 0; Blob < Blobs; ++Blob)
	{
		const float BlobRadius = CrownRadius * ((Blob == 0) ? 0.78f : InRng.FRandRange(0.42f, 0.62f));
		const float OffsetAngle = InRng.FRandRange(0.0f, 2.0f * PI);
		const float OffsetDistance = (Blob == 0) ? 0.0f : CrownRadius * InRng.FRandRange(0.45f, 0.95f);
		const float OffsetZ = (Blob == 0) ? 0.0f : InRng.FRandRange(-0.35f, 0.55f) * CrownRadius;

		const FVector Position3D(
			Position.X + FMath::Cos(OffsetAngle) * OffsetDistance,
			Position.Y + FMath::Sin(OffsetAngle) * OffsetDistance,
			CrownZ + OffsetZ);

		const FTransform Transform(
			FRotator(0.0f, InRng.FRandRange(0.0f, 360.0f), 0.0f),
			Position3D,
			FVector(BlobRadius / 50.0f, BlobRadius / 50.0f, BlobRadius * 0.82f / 50.0f));

		Canopy->AddInstance(Transform);
	}
}


// A separate deterministic, sparse ground detail layer. The same seed always puts
// fungi at the same positions, without changing any tree, grass or encounter RNG.
bool AForestGenerator::MushroomFloorSafe(const FVector2D& P, float& Height) const
{
    if (IsReliefTile(P)) { return false; }
    Height=GroundHeightAt(P);
    for (const FVector2D& D : {FVector2D(18,0),FVector2D(-18,0),FVector2D(0,18),FVector2D(0,-18)})
    {
        if (IsReliefTile(P+D) || FMath::Abs(GroundHeightAt(P+D)-Height)>6.0f) { return false; }
    }
    return true;
}
void AForestGenerator::BuildMushroomDetails()
{
    if (UseReferenceBaseline() || FParse::Param(FCommandLine::Get(),TEXT("RavenNoMushrooms"))) { return; }
    const TCHAR* Assets[]={TEXT("SM_Mushroom_BoleteCluster"),TEXT("SM_Mushroom_HoneyCluster"),TEXT("SM_Mushroom_FunnelCluster"),TEXT("SM_Mushroom_BracketShelf")};
    MushroomMeshes.Reset();
    for (const TCHAR* Name:Assets)
    {
        const FString Path=FString::Printf(TEXT("/Game/Ravenwood/Mushrooms/Meshes/%s.%s"),Name,Name);
        MushroomMeshes.Add(LoadObject<UStaticMesh>(nullptr,*Path));
    }
    if (MushroomMeshes.ContainsByPredicate([](const TObjectPtr<UStaticMesh>& M){return !M;}))
    {
        UE_LOG(LogTemp,Warning,TEXT("RAVENWOOD_MUSHROOMS missing mesh; skip initial and streamed layer"));MushroomMeshes.Reset();return;
    }
    constexpr int32 GroundKinds=3;
    UInstancedStaticMeshComponent* BatchesLocal[GroundKinds]={};
    for(int32 I=0;I<GroundKinds;++I)
    {
        BatchesLocal[I]=CreateBatch(Assets[I],MushroomMeshes[I],nullptr,false,false,true);
        if(BatchesLocal[I]){BatchesLocal[I]->SetCullDistances(1000,1800);BatchesLocal[I]->SetCanEverAffectNavigation(false);}
    }
    const int32 SeedUsed=Rng.GetInitialSeed();
    FRandomStream Fungi(static_cast<int32>(static_cast<uint32>(SeedUsed)^0x4baf2c17u));
    TArray<FVector2D> Accepted;int32 Count[GroundKinds]={};int32 NearCount=0;
    constexpr int32 NearCap=20;
    constexpr double NearRadius=3300.0;
    TArray<int32> NearTrees;
    for (int32 I=0;I<TreeSpots.Num();++I)
    {
        // Even the largest 260 cm offset fits the actual near region.
        if(TreeSpots[I].SizeSquared()<=FMath::Square(NearRadius-260.0)){NearTrees.Add(I);}
    }
    const FCollisionObjectQueryParams GroundObjects(ECC_WorldStatic);
    for(int32 Trial=0;Trial<520 && Accepted.Num()<65;++Trial)
    {
        if(TreeSpots.IsEmpty()){break;}
        const bool bPreferNear=Trial<180&&NearCount<NearCap&&!NearTrees.IsEmpty();
        const int32 Tree=bPreferNear?NearTrees[Fungi.RandRange(0,NearTrees.Num()-1)]:Fungi.RandRange(0,TreeSpots.Num()-1);
        const FVector2D TreeCenter=TreeSpots[Tree];
        const double A=Fungi.FRandRange(0.f,2.f*PI);
        const float R=Fungi.FRandRange(110.f,260.f);
        const FVector2D P=TreeCenter+FVector2D(FMath::Cos(A),FMath::Sin(A))*R;
        const bool bNear=P.SizeSquared()<=FMath::Square(NearRadius);
        if(bNear&&NearCount>=NearCap){continue;}
        if(P.SizeSquared()<FMath::Square(350.0)||P.SizeSquared()>FMath::Square(ForestRadius-55.0f)||MeadowOpenness(P,SeedUsed)>.26f){continue;}
        const ERavenwoodHabitat Zone=HabitatAt(P,SeedUsed);
        if(Zone==ERavenwoodHabitat::RockyBank){continue;}
        if(Zone==ERavenwoodHabitat::PineRidge && Fungi.FRand()>.35f){continue;}
        // Favor little natural gaps in existing grass rather than burying caps in tall tufts.
        if(FMath::PerlinNoise2D(P/230.0+FVector2D(32.7,18.3))>.01f){continue;}
        if(TreeSpots.ContainsByPredicate([&](const FVector2D& Q){return (P-Q).SizeSquared()<FMath::Square(90.0);}) ||
            Accepted.ContainsByPredicate([&](const FVector2D& Q){return (P-Q).SizeSquared()<FMath::Square(140.0);})) {continue;}
        bool bPOI=false;
        for(const FNearLandmark& Landmark:NearLandmarks)
        {
            if(Landmark.bFound && FVector2D(Landmark.Placement.GetLocation().X,Landmark.Placement.GetLocation().Y).Equals(P,650.0)){bPOI=true;break;}
        }
        if(bPOI){continue;}
        float Z=0;if(!MushroomFloorSafe(P,Z)){continue;}
        const FVector W=GetActorLocation()+FVector(P.X,P.Y,Z);
        FCollisionQueryParams Query;FHitResult Hit;
        if(!GetWorld()->LineTraceSingleByObjectType(Hit,W+FVector(0,0,45),W-FVector(0,0,35),GroundObjects,Query)||
            FMath::Abs(Hit.ImpactPoint.Z-W.Z)>4.0||Hit.ImpactNormal.Z<.87){continue;}
        int32 Kind=Zone==ERavenwoodHabitat::PineRidge?0:Zone==ERavenwoodHabitat::WetHollow? (Fungi.FRand()<.68f?1:2):Fungi.RandRange(0,2);
        if(!BatchesLocal[Kind]){continue;}
        const float Scale=Fungi.FRandRange(.82f,1.20f);
        BatchesLocal[Kind]->AddInstance(FTransform(FRotator(0,Fungi.FRandRange(0,360),0),FVector(P.X,P.Y,Hit.ImpactPoint.Z-GetActorLocation().Z-.4),FVector(Scale)));
        Accepted.Add(P);++Count[Kind];if(bNear){++NearCount;}
#if !UE_BUILD_SHIPPING
        if(FParse::Param(FCommandLine::Get(),TEXT("RavenMushroomCheck")))
            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_MUSHROOM_POINT kind=%d position=%s groundError=%.3f"),Kind,*P.ToString(),FMath::Abs(Hit.ImpactPoint.Z-W.Z));
#endif
    }
    for(UInstancedStaticMeshComponent* Batch:BatchesLocal)
    {
        if(UHierarchicalInstancedStaticMeshComponent* H=Cast<UHierarchicalInstancedStaticMeshComponent>(Batch))
        {H->bAutoRebuildTreeOnInstanceChanges=true;if(H->GetInstanceCount()>0){H->BuildTreeIfOutdated(true,true);}}
    }
    // Bracket fungi only on an actual, traced side of an existing deadfall mesh.
    // No ground fallback and no vegetation collision is introduced.
    int32 Brackets=0;
    FRandomStream ShelfRandom(static_cast<int32>(static_cast<uint32>(SeedUsed)^0x7d862a51u));
    TInlineComponentArray<UInstancedStaticMeshComponent*> Existing(this);
    UInstancedStaticMeshComponent* Shelf=CreateBatch(Assets[3],MushroomMeshes[3],nullptr,false,false,true);
    if(Shelf)
    {
        Shelf->SetCullDistances(1000,1800);Shelf->SetCanEverAffectNavigation(false);
        for(UInstancedStaticMeshComponent* Log:Existing)
        {
            if(!Log||Log==Shelf||!Log->GetStaticMesh()||Log->GetCollisionEnabled()==ECollisionEnabled::NoCollision){continue;}
            const FString MeshName=Log->GetStaticMesh()->GetName();
            if(!MeshName.StartsWith(TEXT("SM_Fallen_"))&&!MeshName.StartsWith(TEXT("SM_Scan_Fallen_"))){continue;}
            const FBoxSphereBounds Bounds=Log->GetStaticMesh()->GetBounds();
            const bool bLongX=Bounds.BoxExtent.X>=Bounds.BoxExtent.Y;
            for(int32 I=0;I<Log->GetInstanceCount()&&Brackets<8;++I)
            {
                FTransform T;if(!Log->GetInstanceTransform(I,T,true)||ShelfRandom.FRand()>.48f){continue;}
                if((T.GetLocation()-GetActorLocation()).SizeSquared2D()>FMath::Square(4500.0)){continue;}
                const FVector LocalAlong=bLongX?FVector(1,0,0):FVector(0,1,0),LocalSide=bLongX?FVector(0,1,0):FVector(1,0,0);
                const double LongExtent=bLongX?Bounds.BoxExtent.X:Bounds.BoxExtent.Y;
                const double SideExtent=bLongX?Bounds.BoxExtent.Y:Bounds.BoxExtent.X;
                for(int32 Try=0;Try<3;++Try)
                {
                    const double Sign=ShelfRandom.FRand()<.5f?-1.0:1.0;
                    const FVector Q=Bounds.Origin+LocalAlong*LongExtent*ShelfRandom.FRandRange(-.55f,.55f)+FVector(0,0,Bounds.BoxExtent.Z*ShelfRandom.FRandRange(-.18f,.18f));
                    const FVector From=T.TransformPosition(Q+LocalSide*Sign*(SideExtent+20.0)),To=T.TransformPosition(Q);
                    FHitResult Hit;FCollisionQueryParams Query;Query.bTraceComplex=true;
                    if(!GetWorld()->LineTraceSingleByObjectType(Hit,From,To,GroundObjects,Query)||Hit.GetComponent()!=Log||Hit.Item!=I||FMath::Abs(Hit.ImpactNormal.Z)>.7){continue;}
                    FVector Normal(Hit.ImpactNormal.X,Hit.ImpactNormal.Y,0);Normal.Normalize();if(Normal.IsNearlyZero()){continue;}
                    const FVector At=Hit.ImpactPoint-Normal*.5-GetActorLocation();
                    if(At.Z-GroundHeightAt(FVector2D(At.X,At.Y))<12.0){continue;}
                    Shelf->AddInstance(FTransform(FRotationMatrix::MakeFromXZ(Normal,FVector::UpVector).Rotator(),At,FVector(ShelfRandom.FRandRange(.76f,1.10f))));
                    ++Brackets;break;
                }
            }
        }
        if(auto* H=Cast<UHierarchicalInstancedStaticMeshComponent>(Shelf)){H->bAutoRebuildTreeOnInstanceChanges=true;if(H->GetInstanceCount()>0){H->BuildTreeIfOutdated(true,true);}}
    }
    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_MUSHROOM_INITIAL seed=%d total=%d near=%d bolete=%d honey=%d funnel=%d verifiedBracket=%d"),SeedUsed,Accepted.Num(),NearCount,Count[0],Count[1],Count[2],Brackets);
}

void AForestGenerator::BuildDetails()
{
	UStaticMesh* BushMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/StarterContent/Props/SM_Bush.SM_Bush"));
	UStaticMesh* RockMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/StarterContent/Props/SM_Rock.SM_Rock"));
	UStaticMesh* CylinderMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	UMaterialInterface* BushMaterial = LoadObject<UMaterialInterface>(nullptr,
		TEXT("/Game/StarterContent/Props/Materials/M_Bush.M_Bush"));
	UMaterialInterface* RockMaterial = LoadObject<UMaterialInterface>(nullptr,
		TEXT("/Game/StarterContent/Props/Materials/M_Rock.M_Rock"));
	UMaterialInterface* BarkMaterial = LoadObject<UMaterialInterface>(nullptr,
		TEXT("/Game/StarterContent/Materials/M_Wood_Pine.M_Wood_Pine"));

	BushBatch = CreateBatch(TEXT("BushInstances"), BushMesh, BushMaterial, false, false);
	RockBatch = CreateBatch(TEXT("RockInstances"), RockMesh, RockMaterial, true, true);
	LogBatch = CreateBatch(TEXT("LogInstances"), CylinderMesh, BarkMaterial, true, true);

	auto RandomSpot = [this](float MinRadius, float MaxRadius)
	{
		const float Angle = Rng.FRandRange(0.0f, 2.0f * PI);
		const float Distance = FMath::Sqrt(Rng.FRand()) * (MaxRadius - MinRadius) + MinRadius;
		return FVector2D(FMath::Cos(Angle) * Distance, FMath::Sin(Angle) * Distance);
	};

	// Кусты — по всей поляне и лесу
	    static const TCHAR* ShrubNames[] = {
        TEXT("SM_Understory_Hazel"), TEXT("SM_Understory_Bramble"), TEXT("SM_Understory_Broadleaf")
    };
    static const TCHAR* FallenNames[] = {
        TEXT("SM_Fallen_Spruce_Rootplate"), TEXT("SM_Fallen_Pine_Splintered"), TEXT("SM_Fallen_Deadwood_Forks")
    };
    UInstancedStaticMeshComponent* Understory[3] = {};
    UInstancedStaticMeshComponent* Deadfall[3] = {};
    UInstancedStaticMeshComponent* FernBatch[4] = {};
    UInstancedStaticMeshComponent* MossStone[6] = {};
    auto LoadScan = [](const TCHAR* Name)
    {
        const FString Path = FString::Printf(TEXT("/Game/Ravenwood/ScanProps/Meshes/%s.%s"), Name, Name);
        return LoadObject<UStaticMesh>(nullptr, *Path);
    };
    for (int32 I = 0; I < UE_ARRAY_COUNT(FernBatch); ++I)
    {
        const FString Name = FString::Printf(TEXT("SM_Scan_Fern_%02d"), I + 1);
        FernBatch[I] = CreateBatch(*Name, LoadScan(*Name), nullptr, false, false, !UseReferenceBaseline());
        if (FernBatch[I]) { FernBatch[I]->SetCullDistances(2800, 4400); }
    }
    UInstancedStaticMeshComponent* DryFernBatch=CreateBatch(TEXT("RavenSenescentFern"),LoadSenescentFern(),nullptr,false,false,!UseReferenceBaseline());
    if (DryFernBatch) { DryFernBatch->SetCullDistances(2800,4400); }
    int32 SenescentCount=0;
#if !UE_BUILD_SHIPPING
    int32 FernCaptureMode=INDEX_NONE;
    const bool bFernCapture=FParse::Value(FCommandLine::Get(),TEXT("RavenCapture="),FernCaptureMode)&&FernCaptureMode==11;
    if (bFernCapture) { RavenSenescentCaptureRecords(this).Reset(); }
#endif
    const auto AddFern=[&](int32 Index,const FTransform& T)
    {
        const FVector L=T.GetLocation();
#if !UE_BUILD_SHIPPING
        if (bFernCapture && Index==1 && FernBatch[Index] && RavenSenescentFernNear(FVector2D(L.X,L.Y),Rng.GetInitialSeed()))
        { RavenSenescentCaptureRecords(this).Add(T); }
#endif
        if (Index==1 && DryFernBatch && RavenSenescentFernNear(FVector2D(L.X,L.Y),Rng.GetInitialSeed()))
        { DryFernBatch->AddInstance(T); ++SenescentCount; }
        else if (FernBatch[Index]) { FernBatch[Index]->AddInstance(T); }
    };
    for (int32 I = 0; I < UE_ARRAY_COUNT(MossStone); ++I)
    {
        const FString Name = FString::Printf(TEXT("SM_Scan_MossRock_%02d"), I + 1);
        UStaticMesh* Stone = LoadScan(*Name);
        const UBodySetup* Body = Stone ? Stone->GetBodySetup() : nullptr;
        MossStone[I] = CreateBatch(*Name, Stone, nullptr,
            Body && Body->CollisionTraceFlag == CTF_UseComplexAsSimple, false);
    }
    int32 ScanFernCount = 0;
    int32 ScanRockCount = 0;
    int32 ScanLogCount = 0;
    auto LoadDetail = [](const TCHAR* Name)
    {
        const FString Path = FString::Printf(TEXT("/Game/Ravenwood/ForestFloor/Meshes/%s.%s"), Name, Name);
        return LoadObject<UStaticMesh>(nullptr, *Path);
    };
    for (int32 Index = 0; Index < 3; ++Index)
    {
        Understory[Index] = CreateBatch(ShrubNames[Index], LoadDetail(ShrubNames[Index]), nullptr, false, false, !UseReferenceBaseline());
        if (Understory[Index])
        {
            Understory[Index]->SetCullDistances(3200, 5000);
        }
        UStaticMesh* Scanned = Index == 2 ? LoadScan(TEXT("SM_Scan_Fallen_01")) : nullptr;
        UStaticMesh* FallenMesh = Scanned ? Scanned : LoadDetail(FallenNames[Index]);
        const UBodySetup* FallenBody = FallenMesh ? FallenMesh->GetBodySetup() : nullptr;
        Deadfall[Index] = CreateBatch(Scanned ? TEXT("RavenwoodScannedDeadfall") : FallenNames[Index], FallenMesh, nullptr,
            FallenBody && FallenBody->CollisionTraceFlag == CTF_UseComplexAsSimple, false);
        // Exact proven near splintered deadfall bark slot only, never streamed
        // scans, roots, living bark, splitwood or moss. No collision/layout change.
        if (Index==1 && Deadfall[Index] && FallenMesh && FallenBody &&
            FallenBody->CollisionTraceFlag==CTF_UseComplexAsSimple &&
            FallenMesh->GetPathName()==TEXT("/Game/Ravenwood/ForestFloor/Meshes/SM_Fallen_Pine_Splintered.SM_Fallen_Pine_Splintered") &&
            FallenMesh->GetStaticMaterials().Num()==4 && Deadfall[Index]->GetMaterial(0) &&
            Deadfall[Index]->GetMaterial(0)->GetPathName()==TEXT("/Game/Ravenwood/Materials/M_Bark_Spruce.M_Bark_Spruce") &&
            !UseReferenceBaseline() && !FParse::Param(FCommandLine::Get(),TEXT("RavenNoDarkDeadfall")))
        {
            const FString Package=TEXT("/Game/Ravenwood/ReferenceArt/DarkDeadfall_CD/M_CD_WeatheredSplinteredBark");
            if(FPackageName::DoesPackageExist(Package))
            {
                if(UMaterialInterface* Material=LoadObject<UMaterialInterface>(nullptr,*(Package+TEXT(".M_CD_WeatheredSplinteredBark"))))
                { Deadfall[Index]->SetMaterial(0,Material); }
            }
        }
        // Only the existing rare raised-rootplate batch receives an optional
        // surface override. No new instance, collision object, trace or mesh.
        if (Index==0 && Deadfall[Index] && FallenMesh && FallenBody &&
            FallenBody->CollisionTraceFlag==CTF_UseComplexAsSimple &&
            FallenMesh->GetName()==TEXT("SM_Fallen_Spruce_Rootplate"))
        {
            int32 SoilSlot=INDEX_NONE; int32 Matches=0;
            for (int32 Slot=0;Slot<Deadfall[Index]->GetNumMaterials();++Slot)
            {
                UMaterialInterface* Original=Deadfall[Index]->GetMaterial(Slot);
                if (Original && Original->GetName()==TEXT("M_Floor_DampSoil")) {SoilSlot=Slot;++Matches;}
            }
            // Test default-on with an explicit legacy fallback, before any publication.
            const bool bRequested=!UseReferenceBaseline()&&!FParse::Param(FCommandLine::Get(),TEXT("RavenNoWindthrowSurface"));
            bool bApplied=false;
            if (bRequested && SoilSlot!=INDEX_NONE && Matches==1)
            {
                const FString Package=TEXT("/Game/Ravenwood/ReferenceArt/DeadSnags/M_Raven_Windthrow_RootSoil");
                if(FPackageName::DoesPackageExist(Package))
                {
                    if(UMaterialInterface* Material=LoadObject<UMaterialInterface>(nullptr,*(Package+TEXT(".M_Raven_Windthrow_RootSoil"))))
                    {
                        Deadfall[Index]->SetMaterial(SoilSlot,Material);
                        bApplied=Deadfall[Index]->GetMaterial(SoilSlot)==Material;
                    }
                }
            }
#if !UE_BUILD_SHIPPING
            if (FParse::Param(FCommandLine::Get(),TEXT("RavenWindthrowCheck")))
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_WINDTHROW_SURFACE requested=%d applied=%d soilSlot=%d matches=%d mesh=%s material=%s sameCollision=1"),
                    bRequested?1:0,bApplied?1:0,SoilSlot,Matches,*FallenMesh->GetName(),
                    *GetNameSafe(SoilSlot==INDEX_NONE?nullptr:Deadfall[Index]->GetMaterial(SoilSlot)));
#endif
        }
    }
    const bool bReferenceLook = !UseReferenceBaseline();
    FRandomStream Undergrowth(Rng.GetInitialSeed() ^ 0x1265ab72);
    int32 ScanReplacements = 0;
    int32 ShrubCount = 0;
    for (int32 Clump = 0; Clump < 110; ++Clump)
    {
        const FVector2D Patch = Clump < 26 ? RandomSpot(310.0f, 2600.0f) : RandomSpot(280.0f, ForestRadius * 0.93f);
        const ERavenwoodHabitat BrushZone = HabitatAt(Patch, Rng.GetInitialSeed());
        const int32 Count = (BrushZone == ERavenwoodHabitat::WetHollow || BrushZone == ERavenwoodHabitat::SpruceThicket)
            ? Rng.RandRange(3, 5) : Rng.RandRange(1, 3);
        for (int32 Index = 0; Index < Count; ++Index)
        {
            const int32 Kind = Rng.RandRange(0, 2);
            const FVector2D Position = Patch + FVector2D(Rng.FRandRange(-245, 245), Rng.FRandRange(-245, 245));
            if (!Understory[Kind] || IsReliefTile(Position) || MeadowOpenness(Position, Rng.GetInitialSeed()) > 0.43f ||
                Position.SizeSquared() < FMath::Square(260.0f))
            {
                continue;
            }
            const FTransform T(FRotator(0, Rng.FRandRange(0, 360), 0),
                FVector(Position.X, Position.Y, GroundHeightAt(Position) - 0.8f), FVector(Rng.FRandRange(0.7f, 1.15f)));
            const bool bDamp = BrushZone == ERavenwoodHabitat::WetHollow || BrushZone == ERavenwoodHabitat::SpruceThicket;
            const int32 Fern = Rng.RandRange(0, UE_ARRAY_COUNT(FernBatch) - 1);
            if (FernBatch[Fern] && bDamp && Rng.FRand() < 0.73f)
            {
                AddFern(Fern,T);
                ++ScanFernCount;
            }
            else
            {
                if (bReferenceLook && FernBatch[Fern] && (Kind != 1 || Undergrowth.FRand() < 0.74f))
                {
                    FTransform Low = T;
                    Low.SetScale3D(T.GetScale3D() * FVector(1.28, 1.05, 0.69));
                    AddFern(Fern,Low);
                    ++ScanReplacements;
                    ++ScanFernCount;
                }
                else
                {
                    FTransform Bush = T;
                    if (bReferenceLook) { Bush.SetScale3D(T.GetScale3D() * FVector(1.1, 1.04, 0.62)); }
                    Understory[Kind]->AddInstance(Bush);
                }
            }
            ++ShrubCount;
        }
    }
    // Layer low fronds around taller, irregular mixed silhouettes with gaps between clumps.
    // The local stream does not advance the legacy RNG used by existing grass/log placement.
    FRandomStream TallBrush(Rng.GetInitialSeed() ^ 0x612d7b23);
    TArray<FVector2D> TallCenters;
    int32 TallShrubs = 0, BrushFronds = 0, BankGroups = 0;
    UStaticMesh* DAMesh=LoadRavenDAJuvenile();UInstancedStaticMeshComponent* DABatch=nullptr;
    int32 DASwaps=0,DAPlans=0;const bool bDACheck=RavenDACheck();if(bDACheck){RavenDARecords(this).Reset();}
    for (int32 Trial = 0; Trial < 210 && TallShrubs < 56; ++Trial)
    {
        const bool bNear = Trial < 61;
        if (bNear && TallShrubs >= 17) { continue; }
        const double Angle = TallBrush.FRandRange(0.0f, 2.0f * PI);
        const double Rad = bNear ? TallBrush.FRandRange(660.0f, 2900.0f) :
            FMath::Sqrt(TallBrush.FRandRange(0.13f, 0.88f)) * ForestRadius;
        const FVector2D Candidate(FMath::Cos(Angle) * Rad, FMath::Sin(Angle) * Rad);
        const double Aspect = Angle * 2.71 + Trial * 1.91;
        FVector2D Fan;
        bool bBank = false;
        const FVector2D P = BrushShoulder(Candidate, FVector2D(FMath::Cos(Aspect), FMath::Sin(Aspect)),
            [this](const FVector2D& Q) { return GroundHeightAt(Q); }, Fan, bBank);
        const int32 BrushLayoutSeed = Rng.GetInitialSeed();
        const ERavenwoodHabitat Habitat = HabitatAt(P, BrushLayoutSeed);
        const bool bThicket = Habitat == ERavenwoodHabitat::WetHollow || Habitat == ERavenwoodHabitat::SpruceThicket;
        const double Spacing = bNear ? 480.0 : bThicket ? 625.0 : 815.0;
        if (IsReliefTile(P) || MeadowOpenness(P, BrushLayoutSeed) > 0.19f ||
            TallCenters.ContainsByPredicate([&](const FVector2D& O) { return (P - O).SizeSquared() < FMath::Square(Spacing); }) ||
            TreeSpots.ContainsByPredicate([&](const FVector2D& O) { return (P - O).SizeSquared() < FMath::Square(160.0); }))
        {
            continue;
        }
        const int32 Kind = TallBrush.RandRange(0, 2);
        UInstancedStaticMeshComponent* Batch = Understory[Kind];
        if (!Batch || !Batch->GetStaticMesh()) { continue; }
        TallCenters.Add(P);
        const float Height = TallBrush.FRandRange(bThicket ? 162.0f : 125.0f, bThicket ? 232.0f : 192.0f);
        // Preserve original RNG calls and their original expression evaluation order.
        const FTransform DAOriginal=ForestBrushTransform(Batch->GetStaticMesh(), FVector(P.X, P.Y, GroundHeightAt(P)),
            Height, TallBrush.FRandRange(0, 360), TallBrush.FRandRange(0.78f, 1.26f));
        const bool bDAPlan=RavenDASelect(P,BrushLayoutSeed,Habitat,Height,bBank);if(bDAPlan){++DAPlans;}
        FTransform DAActual=DAOriginal;UInstancedStaticMeshComponent* DAChosen=Batch;
        if(bDAPlan&&DAMesh)
        {
            if(!DABatch){DABatch=CreateBatch(TEXT("RavenwoodDAJuvenileSpruce"),DAMesh,nullptr,false,false,true);if(DABatch){DABatch->SetCullDistances(3200,5000);DABatch->SetCanEverAffectNavigation(false);DABatch->SetGenerateOverlapEvents(false);}}
            if(DABatch)
            {
                DAActual=ForestBrushTransform(DAMesh,FVector(P.X,P.Y,GroundHeightAt(P)),Height,DAOriginal.Rotator().Yaw,DAOriginal.GetScale3D().X/FMath::Max(0.001,DAOriginal.GetScale3D().Y));
                DAChosen=DABatch;++DASwaps;
            }
        }
        const int32 DAIndex=DAChosen->AddInstance(DAActual);
        if(bDACheck&&bDAPlan){FRavenDARecord R;R.Center=P;R.Original=DAOriginal;R.Rendered=DAActual;R.Component=DAChosen;R.Index=DAIndex;R.Height=Height;RavenDARecords(this).Add(R);}

        ++TallShrubs;
        if (bBank) { ++BankGroups; }

        const float Phase = TallBrush.FRandRange(0.0f, 2.0f * PI);
        const int32 Satellites = bThicket || bNear ? TallBrush.RandRange(3, 5) : TallBrush.RandRange(2, 3);
        for (int32 Small = 0; Small < Satellites; ++Small)
        {
            const float Around = Phase + Small * 1.19f + TallBrush.FRandRange(-0.55f, 0.55f);
            const float Scatter = TallBrush.FRandRange(140.0f, 365.0f);
            const FVector2D Offset = bBank ? Fan * (FMath::Cos(Around) * Scatter)
                + FVector2D(-Fan.Y, Fan.X) * (FMath::Sin(Around) * Scatter * 0.42f)
                : FVector2D(FMath::Cos(Around), FMath::Sin(Around)) * Scatter;
            const FVector2D Q = P + Offset;
            if (Q.SizeSquared() < FMath::Square(455.0) || IsReliefTile(Q) || MeadowOpenness(Q, BrushLayoutSeed) > 0.31f) { continue; }
            const int32 Fern = TallBrush.RandRange(0, UE_ARRAY_COUNT(FernBatch) - 1);
            if (!FernBatch[Fern]) { continue; }
            AddFern(Fern,FTransform(FRotator(0.0f, TallBrush.FRandRange(0, 360), 0.0f),
                FVector(Q.X, Q.Y, GroundHeightAt(Q) - 1.5), FVector(TallBrush.FRandRange(0.54f, 1.12f))));
            ++BrushFronds;
        }
    }
    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_TALL_UNDERGROWTH crowns=%d fronds=%d bankGroups=%d"), TallShrubs, BrushFronds, BankGroups);
    if(bDACheck){UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_DA_NEAR plans=%d swaps=%d existing=%d total=%d actualNew=%d"),DAPlans,DASwaps,TallShrubs-DASwaps,TallShrubs,DABatch?DABatch->GetInstanceCount():0);}

    // Small groups in damp hollows add identifiable fronds, not repeated spheres.
    const FVector2D Moist = HabitatCenter(3, Rng.GetInitialSeed());
    for (int32 I = 0; I < 52; ++I)
    {
        const float Angle = Rng.FRandRange(0.0f, 2.0f * PI);
        const FVector2D Pos = Moist + FVector2D(FMath::Cos(Angle), FMath::Sin(Angle)) * Rng.FRandRange(300, 1800);
        const int32 Pick = Rng.RandRange(0, UE_ARRAY_COUNT(FernBatch) - 1);
        if (!FernBatch[Pick] || IsReliefTile(Pos)) { continue; }
        AddFern(Pick,FTransform(FRotator(0, Rng.FRandRange(0, 360), 0),
            FVector(Pos.X, Pos.Y, GroundHeightAt(Pos) - 1.0f), FVector(Rng.FRandRange(0.64f, 1.19f))));
        ++ScanFernCount;
    }
#if !UE_BUILD_SHIPPING
    if (FParse::Param(FCommandLine::Get(),TEXT("RavenSenescentFernCheck")))
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SENESCENT_NEAR dry=%d healthy02=%d total02=%d loaded=%d seed=%d"),SenescentCount,FernBatch[1]?FernBatch[1]->GetInstanceCount():0,SenescentCount+(FernBatch[1]?FernBatch[1]->GetInstanceCount():0),DryFernBatch?1:0,Rng.GetInitialSeed());
#endif
    int32 DeadfallCount = 0;
    TArray<FVector2D> LogCenters;
    for (int32 I = 0; I < 92; ++I)
    {
        const int32 Kind = Rng.RandRange(0, 2);
        const FVector2D Position = I < 18 ? RandomSpot(950.0f, 2900.0f) : RandomSpot(1000.0f, ForestRadius * 0.90f);
        const ERavenwoodHabitat LogZone = HabitatAt(Position, Rng.GetInitialSeed());
        if (LogZone == ERavenwoodHabitat::PineRidge && Rng.FRand() < 0.59f) { continue; }
        const float Yaw = Rng.FRandRange(0, 360);
        const FVector2D Dir(FMath::Cos(FMath::DegreesToRadians(Yaw)), FMath::Sin(FMath::DegreesToRadians(Yaw)));
        const float Scale = Rng.FRandRange(0.73f, 1.24f);
        const float Probe = (Kind == 0 ? 390.0f : Kind == 1 ? 320.0f : 275.0f) * Scale;
        const bool bCrowded = LogCenters.ContainsByPredicate([&](const FVector2D& Other) { return (Position - Other).SizeSquared() < FMath::Square(1100.0); });
        if (!Deadfall[Kind] || bCrowded || MeadowOpenness(Position, Rng.GetInitialSeed()) > 0.34f ||
            MeadowOpenness(Position + Dir * Probe, Rng.GetInitialSeed()) > 0.48f ||
            MeadowOpenness(Position - Dir * Probe, Rng.GetInitialSeed()) > 0.48f || IsReliefTile(Position) || IsReliefTile(Position + Dir * Probe)
            || IsReliefTile(Position - Dir * Probe) || IsReliefTile(Position + Dir * Probe * 0.5f)
            || IsReliefTile(Position - Dir * Probe * 0.5f))
        {
            continue;
        }
        const float Front = GroundHeightAt(Position + Dir * Probe * 0.73f);
        const float Rear = GroundHeightAt(Position - Dir * Probe * 0.73f);
        const float Pitch = FMath::RadiansToDegrees(FMath::Atan2(Front - Rear, Probe * 1.46f));
        if (FMath::Abs(Pitch) > 24.0f) { continue; }
        const float Contact = FMath::Max(GroundHeightAt(Position) - 11.0f, 0.5f * (Front + Rear));
        Deadfall[Kind]->AddInstance(FTransform(FRotator(Pitch, Yaw, 0),
            FVector(Position.X, Position.Y, Contact - 6.0f * Scale), FVector(Scale)));
        LogCenters.Add(Position);
        ++DeadfallCount;
        if (Deadfall[Kind]->GetFName() == TEXT("RavenwoodScannedDeadfall")) { ++ScanLogCount; }
    }
#if !UE_BUILD_SHIPPING
    if(FParse::Param(FCommandLine::Get(),TEXT("RavenDarkDeadfallCheck")))
    {
        for(int32 I=0;I<UE_ARRAY_COUNT(Deadfall);++I)
        {
            UInstancedStaticMeshComponent* Part=Deadfall[I];if(!Part||!Part->GetStaticMesh()){continue;}
            UStaticMesh* Mesh=Part->GetStaticMesh();TArray<FTransform> Actual;
            for(int32 J=0;J<Part->GetInstanceCount();++J){FTransform T;if(Part->GetInstanceTransform(J,T,false)){Actual.Add(T);}}
            FString Slots;
            for(int32 K=0;K<Part->GetNumMaterials();++K){if(K>0){Slots+=TEXT(",");}Slots+=GetNameSafe(Part->GetMaterial(K));}
            const UBodySetup* Body=Mesh->GetBodySetup();
            const bool bApplied=Part->GetMaterial(0)&&Part->GetMaterial(0)->GetPathName()==TEXT("/Game/Ravenwood/ReferenceArt/DarkDeadfall_CD/M_CD_WeatheredSplinteredBark.M_CD_WeatheredSplinteredBark");
            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_CD_BATCH index=%d mesh=%s count=%d read=%d actualCRC=%08x collision=%d complex=%d applied=%d slots=%s"),I,*Mesh->GetPathName(),Part->GetInstanceCount(),Actual.Num(),RavenHookTransformCRC(Actual),static_cast<int32>(Part->GetCollisionEnabled()),Body&&Body->CollisionTraceFlag==CTF_UseComplexAsSimple?1:0,bApplied?1:0,*Slots);
        }
    }
    if(FParse::Param(FCommandLine::Get(),TEXT("RavenWindthrowCheck")))
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_WINDTHROW_COUNTS rootplates=%d deadfall=%d scanned=%d"),
            Deadfall[0]?Deadfall[0]->GetInstanceCount():0,DeadfallCount,ScanLogCount);
#endif
    if (bReferenceLook)
    {
        // Needle litter is in the ground scans; add only silhouette-sized pieces of branch,
        // in irregular groups. One lightweight non-colliding mesh for the entire near area.
        FRandomStream LitterRng(Rng.GetInitialSeed() ^ 0x7d13a4e1);
        TArray<FVector> BarkVerts, BarkNormals;
        TArray<FLinearColor> BarkColors;
        TArray<FVector2D> BarkUV;
        TArray<int32> BarkFaces;
        TArray<FProcMeshTangent> BarkTangents;
        int32 Sticks = 0, LimbEligible=0,LimbApplied=0;
        const bool bLimbOptOut=FParse::Param(FCommandLine::Get(),TEXT("RavenNoSplitLimb"));
        UMaterialInterface* LimbColorMaterial=nullptr;
        if(!bLimbOptOut)
        {
            const FString Package=TEXT("/Game/Ravenwood/ReferenceArt/SplitLimb_BR/M_BR_WeatheredLimbColor");
            if(FPackageName::DoesPackageExist(Package)){LimbColorMaterial=LoadObject<UMaterialInterface>(nullptr,*(Package+TEXT(".M_BR_WeatheredLimbColor")));}
        }
        // Never ship the pale V1 geometry when its isolated color-aware material is missing.
        const bool bLimbControl=bLimbOptOut||!LimbColorMaterial;
#if !UE_BUILD_SHIPPING
        int32 LimbCaptureKind=INDEX_NONE;
        const bool bLimbCapture=FParse::Value(FCommandLine::Get(),TEXT("RavenCapture="),LimbCaptureKind)&&LimbCaptureKind==13;
        const bool bLimbQA=bLimbCapture||FParse::Param(FCommandLine::Get(),TEXT("RavenSplitLimbCheck"));
        uint32 LitterPlacementCRC=0;
        if(bLimbCapture){RavenLimbCapture(this).Records.Reset();RavenLimbCapture(this).Mesh.Reset();}
#endif
        auto AddStick = [&](const FVector2D& Start, const FVector2D& End, float Radius, float Bend,int32 Group,bool bMain)
        {
            constexpr int32 Rings = 4, Faces = 5;
            const FVector2D Delta = End - Start;
            const double Len = Delta.Size();
            if (Len < 14.0 || IsReliefTile(Start) || IsReliefTile(End) || IsReliefTile((Start + End) * 0.5)) { return; }
            const FVector2D Along = Delta / Len;
            const FVector2D Across(-Along.Y, Along.X);
            const float StartZ = GroundHeightAt(Start);
            const float EndZ = GroundHeightAt(End);
            if (FMath::Abs(EndZ - StartZ) > Len * 0.53) { return; }
            const float Spin = LitterRng.FRandRange(0.0f, 4.0f);
            const int32 FirstVert = BarkVerts.Num();
#if !UE_BUILD_SHIPPING
            const int32 FirstIndex=BarkFaces.Num();
            if(bLimbQA){const double Data[]={Start.X,Start.Y,End.X,End.Y,Radius,Bend,Spin,double(Group),bMain?1.0:0.0};LitterPlacementCRC=FCrc::MemCrc32(Data,sizeof(Data),LitterPlacementCRC);}
#endif
            const FVector2D Center=(Start+End)*0.5+Across*Bend;
            const uint32 LimbHash=RavenHookHash(uint32(Rng.GetInitialSeed())^0x8c1f3a79u^(uint32(Group)*0x9e3779b9u));
            bool bEligible=bMain&&Len>=90.0&&LimbEligible<12&&LimbHash%100u<66u&&
                HabitatAt(Center,Rng.GetInitialSeed())!=ERavenwoodHabitat::WetHollow&&MeadowOpenness(Center,Rng.GetInitialSeed())<.39f;
            // Keep selection independent of the opt-out. Require every ring to lie on modest contiguous dry terrain.
            if(bEligible)
            {
                float Low=StartZ,High=StartZ;
                for(int32 K=0;K<=4;++K)
                {
                    const double T=K*.25;const FVector2D XY=FMath::Lerp(Start,End,T)+Across*Bend*FMath::Sin(T*PI);
                    const float G=GroundHeightAt(XY);Low=FMath::Min(Low,G);High=FMath::Max(High,G);
                    if(IsReliefTile(XY)||IsReliefTile(XY+Across*9.0)||IsReliefTile(XY-Across*9.0)){bEligible=false;break;}
                }
                bEligible=bEligible&&High-Low<Len*.26;
            }
            if(bEligible){++LimbEligible;}
            if(bEligible&&!bLimbControl)
            {
                // A rare thick weathered limb in the existing no-collision section. No new location,
                // material, draw batch or RNG. Both cut/fractured ends closed with irregular dark bark.
                constexpr int32 BRings=5,BSides=6;
                const float Base=FMath::Clamp(Radius*2.7f,4.7f,6.6f);
                const double Phase0=double((LimbHash>>8)&255u)/255.0*2.0*PI;
                FVector Centers[BRings];
                for(int32 K=0;K<BRings;++K)
                {
                    const double T=double(K)/(BRings-1);
                    const FVector2D XY=FMath::Lerp(Start,End,T)+Across*Bend*FMath::Sin(T*PI);
                    const double R=Base*(1.0-.54*T)*(1.0+.11*FMath::Sin(T*2.0*PI+Phase0));
                    const double Ground=GroundHeightAt(XY);
                    Centers[K]=FVector(XY.X,XY.Y,Ground+R*.33);
                    for(int32 J=0;J<=BSides;++J)
                    {
                        const int32 Side=J%BSides;
                        const double U=double(J)/BSides;
                        const double A=2.0*PI*double(Side)/BSides-.5*PI;
                        const FVector N(Across.X*FMath::Cos(A),Across.Y*FMath::Cos(A),FMath::Sin(A));
                        const double Rib=1.0+.17*FMath::Sin(3.0*A+Phase0)+.09*FMath::Cos(2.0*A+T*4.0+Phase0);
                        const double Axial=K==0?R*.18*FMath::Sin(2.0*A+Phase0):K==BRings-1?R*.72*FMath::Sin(2.0*A+Phase0)+R*.32*FMath::Cos(A+1.6*Phase0):0.0;
                        BarkVerts.Add(Centers[K]+N*(R*Rib)+FVector(Along.X,Along.Y,0)*Axial);
                        BarkNormals.Add(N.GetSafeNormal());BarkUV.Add(FVector2D(T*Len/105.0+Spin,U));
                        const float Pigment=float(.92+.14*FMath::Sin(2.0*A+Phase0+T*3.0)+.07*FMath::Cos(3.0*A-T*2.0+Phase0));
                        BarkColors.Add(FLinearColor(.25f*Pigment,.22f*Pigment,.19f*Pigment,1));
                        BarkTangents.Add(FProcMeshTangent(FVector(Along.X,Along.Y,(EndZ-StartZ)/Len),false));
                        if(K>0&&J<BSides)
                        {
                            const int32 V=FirstVert+(K-1)*(BSides+1)+J,Far=V+BSides+1;
                            BarkFaces.Append({V,Far,V+1,V+1,Far,Far+1});
                        }
                    }
                }
                for(int32 Cap=0;Cap<2;++Cap)
                {
                    const int32 Ring=Cap==0?0:BRings-1,BaseV=FirstVert+Ring*(BSides+1),Mid=BarkVerts.Num();
                    BarkVerts.Add(Centers[Ring]);BarkNormals.Add(FVector(Along.X,Along.Y,0)*(Cap==0?-1.0:1.0));
                    BarkUV.Add(FVector2D(Spin+double(Ring)*Len/((BRings-1)*105.0),.5));BarkColors.Add(FLinearColor(.22f,.19f,.16f,1));
                    BarkTangents.Add(FProcMeshTangent(FVector(Across.X,Across.Y,0),false));
                    for(int32 J=0;J<BSides;++J)
                    { if(Cap==0){BarkFaces.Append({Mid,BaseV+J,BaseV+J+1});}else{BarkFaces.Append({Mid,BaseV+J+1,BaseV+J});} }
                }
                ++LimbApplied;
            }
            else
            {
            for (int32 K = 0; K < Rings; ++K)
            {
                const float T = static_cast<float>(K) / (Rings - 1);
                const FVector2D XY = FMath::Lerp(Start, End, T) + Across * Bend * FMath::Sin(T * PI);
                const float R = Radius * (1.0f - 0.78f * T);
                const float Ground = GroundHeightAt(XY);
                const float Lift = FMath::Max(Ground + R * 0.32f,
                    FMath::Lerp(StartZ,EndZ,T) + 1.1f * R + FMath::Sin(T * PI) * Radius * 0.55f);
                for (int32 Side = 0; Side <= Faces; ++Side)
                {
                    const float U = static_cast<float>(Side) / Faces;
                    const float Phase = U * (2.0f * PI) - 0.5f * PI;
                    const float X = FMath::Cos(Phase), Z = FMath::Sin(Phase);
                    const FVector N(Across.X * X, Across.Y * X, Z);
                    BarkVerts.Add(FVector(XY.X, XY.Y, Lift) + R * N);
                    BarkNormals.Add(N.GetSafeNormal());
                    BarkUV.Add(FVector2D(T * Len / 105.0 + Spin, U));
                    BarkColors.Add(FLinearColor::White);
                    BarkTangents.Add(FProcMeshTangent(FVector(Along.X, Along.Y, (EndZ - StartZ) / Len), false));
                    if (K > 0 && Side < Faces)
                    {
                        const int32 V = FirstVert + (K - 1) * (Faces + 1) + Side;
                        const int32 Far = V + Faces + 1;
                        BarkFaces.Append({V, Far, V + 1, V + 1, Far, Far + 1});
                    }
                }
            }
            }
#if !UE_BUILD_SHIPPING
            if(bLimbCapture&&bEligible)
            {
                FRavenLimbRecord Record;Record.Start=Start;Record.End=End;Record.Center=Center;
                Record.First=FirstVert;Record.Count=BarkVerts.Num()-FirstVert;Record.FirstIndex=FirstIndex;Record.IndexCount=BarkFaces.Num()-FirstIndex;
                for(int32 I=FirstVert;I<BarkVerts.Num();++I){Record.GeometryCRC=RavenLimbPointCRC(BarkVerts[I],Record.GeometryCRC);}
                for(int32 I=FirstIndex;I<BarkFaces.Num();++I){const uint32 Index=uint32(BarkFaces[I]);Record.GeometryCRC=FCrc::MemCrc32(&Index,sizeof(Index),Record.GeometryCRC);}
                RavenLimbCapture(this).Records.Add(Record);
            }
#endif
            ++Sticks;
        };
        for (int32 Group = 0; Group < 63; ++Group)
        {
            const float Heading = LitterRng.FRandRange(0.0f, 2.0f * PI);
            const float Range = LitterRng.FRandRange(510.0f, 5850.0f);
            const FVector2D Spot = FVector2D(FMath::Cos(Heading), FMath::Sin(Heading)) * Range;
            if (MeadowOpenness(Spot, Rng.GetInitialSeed()) > 0.77f && LitterRng.FRand() < 0.87f) { continue; }
            const float Yaw = LitterRng.FRandRange(0.0f, 2.0f * PI);
            const FVector2D Heading2D(FMath::Cos(Yaw), FMath::Sin(Yaw));
            const float Length = LitterRng.FRandRange(38.0f, 121.0f);
            const float Thickness = LitterRng.FRandRange(0.85f, 2.65f);
            const float Bend = LitterRng.FRandRange(-6.0f, 6.0f);
            AddStick(Spot, Spot + Heading2D * Length, Thickness, Bend,Group,true);
            if (Length > 60.0f && LitterRng.FRand() < 0.64f)
            {
                const float Frac = LitterRng.FRandRange(0.29f, 0.57f);
                const FVector2D Here = Spot + Heading2D * (Length * Frac)
                    + FVector2D(-Heading2D.Y, Heading2D.X) * Bend * FMath::Sin(Frac * PI);
                const float BranchAngle = Yaw + LitterRng.FRandRange(0.32f, 0.82f) * (Bend > 0 ? 1.0f : -1.0f);
                const FVector2D Fork(FMath::Cos(BranchAngle), FMath::Sin(BranchAngle));
                const float ForkLength = Length * LitterRng.FRandRange(0.36f, 0.69f);
                AddStick(Here, Here + Fork * ForkLength, Thickness * 0.61f, -Bend * 0.56f,Group,false);
            }
        }
        if (!BarkFaces.IsEmpty())
        {
            UMaterialInterface* DampBark = LoadObject<UMaterialInterface>(nullptr,
                TEXT("/Game/Ravenwood/ForestFloor/Materials/M_Raven_DampRoots.M_Raven_DampRoots"));
            if (DampBark)
            {
                UProceduralMeshComponent* Litter = NewObject<UProceduralMeshComponent>(this);
                Litter->SetupAttachment(RootComponent);
                Litter->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                Litter->SetCanEverAffectNavigation(false);
                Litter->SetCastShadow(false);
                Litter->SetMaterial(0, LimbApplied>0&&LimbColorMaterial?LimbColorMaterial:DampBark);
                Litter->RegisterComponent();
                Litter->CreateMeshSection_LinearColor(0, BarkVerts, BarkFaces, BarkNormals, BarkUV, BarkColors, BarkTangents, false);
                UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_WOOD_LITTER pieces=%d tris=%d"), Sticks, BarkFaces.Num() / 3);
#if !UE_BUILD_SHIPPING
                if(bLimbCapture){RavenLimbCapture(this).Mesh=Litter;}
                if(bLimbQA)
                {
                    const FProcMeshSection* Actual=Litter->GetProcMeshSection(0);
                    const int32 Count=Actual?Actual->ProcVertexBuffer.Num():0;
                    int32 White=0,Dark=0,Match=0,OldWhite=0,CandidateDark=0;uint32 ColorCRC=0;
                    for(int32 I=0;I<Count;++I)
                    {
                        const FColor ActualColor=Actual->ProcVertexBuffer[I].Color;
                        const bool bWhite=ActualColor==FColor::White;
                        const bool bDark=ActualColor.R<128&&ActualColor.G<128&&ActualColor.B<128&&ActualColor.A==255;
                        White+=bWhite?1:0;Dark+=bDark?1:0;
                        if(BarkColors.IsValidIndex(I))
                        {
                            const bool bSourceWhite=BarkColors[I]==FLinearColor::White;
                            Match+=ActualColor==BarkColors[I].ToFColor(false)?1:0;
                            OldWhite+=bSourceWhite&&bWhite?1:0;CandidateDark+=!bSourceWhite&&bDark?1:0;
                        }
                        ColorCRC=FCrc::MemCrc32(&ActualColor,sizeof(ActualColor),ColorCRC);
                    }
                    const bool bPass=Count==BarkColors.Num()&&Match==Count&&Dark==37*LimbApplied&&CandidateDark==Dark&&White+Dark==Count&&OldWhite==White&&Litter->GetNumSections()==1;
                    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_BR_COLOR_LEDGER pass=%d control=%d vertices=%d white=%d dark=%d sourceMatch=%d oldWhite=%d candidateDark=%d sections=%d colorCRC=%08x material=%s"),bPass?1:0,bLimbControl?1:0,Count,White,Dark,Match,OldWhite,CandidateDark,Litter->GetNumSections(),ColorCRC,*GetNameSafe(Litter->GetMaterial(0)));
                }
                if(bLimbQA){UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SPLIT_LIMB pieces=%d eligible=%d applied=%d control=%d tris=%d placementCRC=%08x litterFinalSeed=%d noCollision=%d"),Sticks,LimbEligible,LimbApplied,bLimbControl,BarkFaces.Num()/3,LitterPlacementCRC,LitterRng.GetCurrentSeed(),Litter->GetCollisionEnabled()==ECollisionEnabled::NoCollision);}
#endif
            }
        }
    }



    int32 TuftCount = 0;
    int32 TallTufts = 0;
    int32 NearTallTufts = 0, FieldTallTufts = 0, FieldShortTufts = 0;
    int32 GrassBatches = 0, FieldFillGroups = 0;
    const int32 SeedUsed = Rng.GetInitialSeed();
    UMaterialInterface* GrassDry = LoadObject<UMaterialInterface>(nullptr,
        TEXT("/Game/Ravenwood/ForestFloor/Materials/M_Raven_GrassDry.M_Raven_GrassDry"));
    UMaterialInterface* GrassFresh = LoadObject<UMaterialInterface>(nullptr,
        TEXT("/Game/Ravenwood/ForestFloor/Materials/M_Raven_GrassFresh.M_Raven_GrassFresh"));
    UMaterialInterface* GrassFallback = (!GrassDry || !GrassFresh)
        ? LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Ravenwood/ForestFloor/Materials/M_Floor_Leaf_forest.M_Floor_Leaf_forest")) : nullptr;
    // One dynamic material per grass type, updated from the actual local pawn, not every blade.
    UMaterialInstanceDynamic* DryContact = GrassDry ? UMaterialInstanceDynamic::Create(GrassDry, this) : nullptr;
    UMaterialInstanceDynamic* FreshContact = GrassFresh ? UMaterialInstanceDynamic::Create(GrassFresh, this) : nullptr;
    if (DryContact) { GrassDry = DryContact; PlainMaterials.Add(DryContact); }
    if (FreshContact) { GrassFresh = FreshContact; PlainMaterials.Add(FreshContact); }
    StreamGrass = GrassFresh ? GrassFresh : GrassFallback;
    if (!UseReferenceBaseline() && (DryContact || FreshContact))
    {
        const TWeakObjectPtr<UMaterialInstanceDynamic> Dry(DryContact), Fresh(FreshContact);
        FTimerHandle ContactTimer;
        FTimerManagerTimerParameters ContactParameters;
        ContactParameters.bLoop = true;
        ContactParameters.bMaxOncePerFrame = true;
        GetWorld()->GetTimerManager().SetTimer(ContactTimer, FTimerDelegate::CreateWeakLambda(this,
            [this, Dry, Fresh, Last = FVector(10000000, 10000000, 0)]() mutable
            {
                const APlayerController* PC = GetWorld()->GetFirstPlayerController();
                const APawn* Pawn = PC ? PC->GetPawn() : nullptr;
                const FVector P = Pawn ? Pawn->GetActorLocation() : FVector(10000000, 10000000, 0);
                if (FVector::DistSquared(P, Last) < 2.25) { return; }
                Last = P;
                static const FName Param(TEXT("RavenPlayerPosition"));
                const FLinearColor Value(static_cast<float>(P.X), static_cast<float>(P.Y), static_cast<float>(P.Z), 1.0f);
                if (UMaterialInstanceDynamic* M = Dry.Get()) { M->SetVectorParameterValue(Param, Value); }
                if (UMaterialInstanceDynamic* M = Fresh.Get()) { M->SetVectorParameterValue(Param, Value); }
            }), 1.0f / 30.0f, ContactParameters);
    }
    for (int32 CX = -4; CX <= 3; ++CX)
    {
        for (int32 CY = -4; CY <= 3; ++CY)
        {
            const FVector2D PatchCenter((CX + 0.5) * 1750.0, (CY + 0.5) * 1750.0);
            if (PatchCenter.Size() > ForestRadius * 0.92f) { continue; }
            ERavenwoodHabitat GrassZone = HabitatAt(PatchCenter, SeedUsed);
            const FVector2D Probe(720.0,720.0);
            const bool bLushPatch =
                (IsHighField(PatchCenter, SeedUsed) && MeadowOpenness(PatchCenter, SeedUsed) > 0.20f) ||
                (IsHighField(PatchCenter + Probe, SeedUsed) && MeadowOpenness(PatchCenter + Probe, SeedUsed) > 0.22f) ||
                (IsHighField(PatchCenter - Probe, SeedUsed) && MeadowOpenness(PatchCenter - Probe, SeedUsed) > 0.22f) ||
                (IsHighField(PatchCenter + FVector2D(Probe.X,-Probe.Y), SeedUsed) &&
                    MeadowOpenness(PatchCenter + FVector2D(Probe.X,-Probe.Y), SeedUsed) > 0.22f) ||
                (IsHighField(PatchCenter + FVector2D(-Probe.X,Probe.Y), SeedUsed) &&
                    MeadowOpenness(PatchCenter + FVector2D(-Probe.X,Probe.Y), SeedUsed) > 0.22f);
            UMaterialInterface* BladeMaterial = (!bLushPatch && (GrassZone == ERavenwoodHabitat::PineRidge || GrassZone == ERavenwoodHabitat::RockyBank))
                ? GrassDry : GrassFresh;
            if (!BladeMaterial) { BladeMaterial = GrassFallback; }
            TArray<FVector> V;
            TArray<FVector> N;
            TArray<FVector2D> UV;
            TArray<FLinearColor> C;
            TArray<FProcMeshTangent> T;
            TArray<int32> I;
            const int32 Attempts = MeadowOpenness(PatchCenter, SeedUsed) > 0.34f && IsHighField(PatchCenter, SeedUsed) ? 630 :
                PatchCenter.SizeSquared() < FMath::Square(5250.0) ? 465 :
                (GrassZone == ERavenwoodHabitat::WetHollow ? 310 :
                 (GrassZone == ERavenwoodHabitat::SpruceThicket ? 220 : (GrassZone == ERavenwoodHabitat::PineRidge ? 155 : 110)));
            const int32 ExpectedBlades = Attempts*6 + (bLushPatch ? 48*48*2 : 0);
            V.Reserve(ExpectedBlades*5); N.Reserve(ExpectedBlades*5); UV.Reserve(ExpectedBlades*5);
            C.Reserve(ExpectedBlades*5); T.Reserve(ExpectedBlades*5); I.Reserve(ExpectedBlades*9);
            for (int32 Sample = 0; Sample < Attempts; ++Sample)
            {
                const FVector2D Pos = PatchCenter + FVector2D(Rng.FRandRange(-875,875),Rng.FRandRange(-875,875));
                if (Pos.SizeSquared() < FMath::Square(210.0f)) { continue; }
                const ERavenwoodHabitat MicroZone = HabitatAt(Pos, SeedUsed);
                const bool bWet = MicroZone == ERavenwoodHabitat::WetHollow;
                const bool bSpruce = MicroZone == ERavenwoodHabitat::SpruceThicket;
                const float patch = FMath::PerlinNoise2D(Pos / 230.0 + FVector2D(32.7, 18.3));
                const float Open = MeadowOpenness(Pos, SeedUsed);
                const bool bNear = Pos.SizeSquared() < FMath::Square(1950.0);
                const bool bCore = Open > 0.76f;
                const bool bRim = Open > 0.16f && !bCore;
                const bool bBroadTall = IsHighField(Pos, SeedUsed) && Open > 0.38f;
                const bool bTall = bBroadTall ? patch > -0.35f : bCore ? patch > 0.20f :
                    (bNear && patch > -0.18f) || (bRim && patch > -0.14f) ||
                    (bWet && patch > -0.03f) || (bSpruce && patch > 0.08f) || patch > 0.28f;
                if (!bTall && Open < 0.12f && (patch < -0.05f || Rng.FRand() < 0.24f) && Rng.FRand() < 0.56f) { continue; }
                float Z = GroundHeightAt(Pos);
                if (IsReliefTile(Pos))
                {
                    if (!bTall) { continue; }
                    const FVector W = GetActorLocation() + FVector(Pos.X, Pos.Y, Z);
                    FHitResult Bank;
                    if (!GetWorld()->LineTraceSingleByChannel(Bank, W + FVector(0,0,45),
                        W - FVector(0,0,37), ECC_Pawn) || Bank.ImpactNormal.Z < 0.64)
                    {
                        continue; // Reed clumps on the bank, not on submerged bottoms or steep walls.
                    }
                    Z = Bank.ImpactPoint.Z - GetActorLocation().Z;
                }
                float H = bTall ? Rng.FRandRange(bBroadTall ? 96.0f : bNear || bRim || bWet ? 83.0f : 65.0f,
                    bBroadTall ? 124.0f : bNear || bRim || bWet ? 122.0f : 99.0f)
                    : Rng.FRandRange(bCore ? 16.0f : 10.0f, bCore ? 36.0f : 30.0f);
                const float Variation = bReferenceLook ? Undergrowth.FRand() : 0.5f;
                if (bReferenceLook)
                {
                    const float Clump = FMath::PerlinNoise2D(Pos / 176.0);
                    H *= bTall ? FMath::Lerp(0.90f, 1.08f, Variation) : FMath::Lerp(0.48f, 1.03f, Variation);
                    H *= FMath::Clamp(0.99f + 0.29f * Clump, 0.82f, 1.15f);
                }
                const FVector Origin(Pos.X, Pos.Y, Z - 1.2f);
                const int32 BladeCount = bTall ? Rng.RandRange(10, 17) : Rng.RandRange(5, 9);
                if (bTall) { ++TallTufts; if (bNear) { ++NearTallTufts; } }
                if (Open > 0.43f) { if (bTall) { ++FieldTallTufts; } else { ++FieldShortTufts; } }
                for (int32 Blade = 0; Blade < BladeCount; ++Blade)
                {
                    const double Theta = Rng.FRandRange(0.0f,2.0f * PI);
                    const FVector Lean(FMath::Cos(Theta), FMath::Sin(Theta), 0.0);
                    const float Width = bTall ? Rng.FRandRange(0.39f, bBroadTall ? 1.24f : 1.15f) : Rng.FRandRange(0.26f, 0.76f);
                    const float Height = H * Rng.FRandRange(bBroadTall ? 0.72f : 0.52f, 1.10f);
                    const FVector Root = Origin + Lean * Rng.FRandRange(1.0f, bBroadTall ? 21.0f : bTall ? 13.0f : 7.0f);
                    const float Tip = Rng.FRandRange(0.25f, 0.76f);
                    const float Arch = bReferenceLook ? Undergrowth.FRandRange(0.61f, 1.24f) : 1.0f;
                    const float Twist = bReferenceLook ? Undergrowth.FRandRange(-0.74f, 0.74f) : 0.0f;
                    const float Dry = FMath::Clamp((bBroadTall || bWet ? 0.15f : bCore ? 0.42f : 0.32f) + Twist * 0.21f +
                        (Variation - 0.5f) * 0.38f, 0.02f, 0.81f);
                    const bool bStem = Blade == 0 && bTall && (bRim || bCore || bWet) && Variation > 0.78f;
                    AppendGrassBlade(V, N, UV, C, T, I, Root, Lean, Height, Width,
                        FMath::Clamp(Tip * Arch, 0.21f, 0.82f), Twist, FMath::Lerp(0.69f, 1.00f, Variation), Dry, bStem);
                }
                ++TuftCount;
            }
            // Jittered overlapping blades fill the open core of only the lush fields,
            // not the understory or the shorter alternate clearing.
            if (bLushPatch)
            {
                constexpr int32 FillGrid = 48;
                constexpr double Cell = 1750.0 / FillGrid;
                const uint32 PatchHash = HashCombineFast(static_cast<uint32>(SeedUsed) ^ 0x5ba31729u, GetTypeHash(FIntPoint(CX, CY)));
                FRandomStream Fill(static_cast<int32>(PatchHash));
                for (int32 FY = 0; FY < FillGrid; ++FY)
                {
                    for (int32 FX = 0; FX < FillGrid; ++FX)
                    {
                        const FVector2D Q = PatchCenter + FVector2D((FX + Fill.FRandRange(0.18f, 0.82f)) * Cell - 875.0,
                            (FY + Fill.FRandRange(0.18f, 0.82f)) * Cell - 875.0);
                        const float Open = MeadowOpenness(Q, SeedUsed);
                        if (Open < 0.44f || !IsHighField(Q, SeedUsed) || IsReliefTile(Q)) { continue; }
                        const float PatchWind = FMath::PerlinNoise2D(Q / 267.0 + FVector2D(59.3, -18.2));
                        const float Coverage = FMath::SmoothStep(0.44f, 0.69f, Open) * FMath::Clamp(0.97f + PatchWind * 0.29f, 0.83f, 1.0f);
                        if (Fill.FRand() > Coverage) { continue; }
                        const float Z = GroundHeightAt(Q) - 1.15f;
                        const float H = FMath::Lerp(51.0f, 107.0f, FMath::Clamp(0.64f + PatchWind * 0.65f, 0.08f, 0.99f));
                        const int32 Count = Fill.RandRange(4, 6);
                        for (int32 Blade = 0; Blade < Count; ++Blade)
                        {
                            const double Angle = Fill.FRandRange(0.0f, 2.0f * PI);
                            const FVector Direction(FMath::Cos(Angle), FMath::Sin(Angle), 0);
                            const FVector Root = FVector(Q.X, Q.Y, Z) + Direction * Fill.FRandRange(0.7f, 16.0f);
                            const float BladeH = H * Fill.FRandRange(0.68f, 1.18f);
                            const float Width = Fill.FRandRange(0.78f, 1.55f);
                            const float Bend = Fill.FRandRange(0.43f, 0.88f);
                            const float Twist = Fill.FRandRange(-0.74f, 0.74f);
                            AppendGrassBlade(V, N, UV, C, T, I, Root, Direction, BladeH, Width, Bend, Twist,
                                Fill.FRandRange(0.70f, 1.02f), Fill.FRandRange(0.015f, 0.22f), false);
                        }
                        ++FieldFillGroups;
                    }
                }
            }

            if (V.IsEmpty()) { continue; }
            UProceduralMeshComponent* Meadow = NewObject<UProceduralMeshComponent>(this);
            Meadow->SetupAttachment(RootComponent);
            Meadow->SetMobility(EComponentMobility::Movable);
            Meadow->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Meadow->SetCanEverAffectNavigation(false);
            Meadow->SetCastShadow(false);
            Meadow->SetCullDistance(5600.0f);
            Meadow->SetMaterial(0, BladeMaterial);
            Meadow->RegisterComponent();
            Meadow->CreateMeshSection_LinearColor(0, V, I, N, UV, C, T, false);
            ++GrassBatches;
        }
    }
    int32 CoverPatches = 0;
    if (!UseReferenceBaseline())
    {
        constexpr double CoverSize = 1750.0;
        const int32 Half = FMath::CeilToInt(ForestRadius / CoverSize);
        for (int32 X = -Half; X < Half; ++X) for (int32 Y = -Half; Y < Half; ++Y)
        {
            const FVector2D Low(X * CoverSize, Y * CoverSize);
            const FVector2D Mid = Low + FVector2D(CoverSize*0.5, CoverSize*0.5);
            const ERavenwoodHabitat Zone = HabitatAt(Mid, SeedUsed);
            UMaterialInterface* Material = (Zone == ERavenwoodHabitat::RockyBank || Zone == ERavenwoodHabitat::PineRidge) ? GrassDry : GrassFresh;
            if (!Material) { Material = GrassFallback; }
            if (BuildGroundCover(this, Material, Low, CoverSize, SeedUsed, Zone,
                [this](const FVector2D& P) { return P.SizeSquared() < FMath::Square(ForestRadius) && !IsReliefTile(P); },
                [this](const FVector2D& P) { return GroundHeightAt(P); })) { ++CoverPatches; }
        }
    }
    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_GRASS_COVER initialPatches=%d"), CoverPatches);
    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_GRASS tufts=%d tall=%d nearTall=%d fieldTall=%d fieldShort=%d denseFill=%d groups=%d"),
        TuftCount, TallTufts, NearTallTufts, FieldTallTufts, FieldShortTufts, FieldFillGroups, GrassBatches);
    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_FOREST_FLOOR shrubs=%d deadfall=%d"), ShrubCount, DeadfallCount);

	if (BushBatch)
	{
		for (int32 Index = 0; Index < (ScanFernCount > 0 ? 0 : (ShrubCount > 0 ? 75 : 420)); ++Index)
		{
			const FVector2D Position = RandomSpot(300.0f, ForestRadius * 0.95f);
			if (IsReliefTile(Position)) { continue; }
			const float Scale = Rng.FRandRange(0.7f, 1.3f);

			const FTransform Transform(
				FRotator(0.0f, Rng.FRandRange(0.0f, 360.0f), 0.0f),
				FVector(Position.X, Position.Y, GroundHeightAt(Position)),
				FVector(Scale));

			BushBatch->AddInstance(Transform);
		}

		// Низкий подлесок: мелкие кустики плотно закрывают землю
		for (int32 Index = 0; Index < (ScanFernCount > 0 ? 140 : (ShrubCount > 0 ? 430 : 1100)); ++Index)
		{
			const FVector2D Position = RandomSpot(300.0f, ForestRadius * 0.95f);
			if (IsReliefTile(Position)) { continue; }
			const float Scale = Rng.FRandRange(0.25f, 0.55f);

			const FTransform Transform(
				FRotator(0.0f, Rng.FRandRange(0.0f, 360.0f), 0.0f),
				FVector(Position.X, Position.Y, GroundHeightAt(Position) - 3.0f),
				FVector(Scale));

            if (bReferenceLook && ScanFernCount > 0)
            {
                const int32 Pick = Undergrowth.RandRange(0, UE_ARRAY_COUNT(FernBatch) - 1);
                if (FernBatch[Pick])
                {
                    FernBatch[Pick]->AddInstance(Transform);
                    ++ScanReplacements;
                    continue;
                }
            }
			BushBatch->AddInstance(Transform);
		}
	}
    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_UNDERSTORY replaced=%d"), ScanReplacements);

	// Камни
	if (RockBatch)
	{
		for (int32 Index = 0; Index < 200; ++Index)
		{
			const FVector2D Position = RandomSpot(900.0f, ForestRadius * 0.95f);
			if (IsReliefTile(Position)) { continue; }
			const ERavenwoodHabitat RockZone = HabitatAt(Position, Rng.GetInitialSeed());
            const float Scale = RockZone == ERavenwoodHabitat::RockyBank
                ? Rng.FRandRange(0.69f, 2.15f) : Rng.FRandRange(0.25f, 0.72f);

			const FTransform Transform(
				FRotator(0.0f, Rng.FRandRange(0.0f, 360.0f), Rng.FRandRange(-8.0f, 8.0f)),
				FVector(Position.X, Position.Y, GroundHeightAt(Position) - 3.0f * Scale),
				FVector(Scale));

            const int32 ScanChoice = Rng.RandRange(0, UE_ARRAY_COUNT(MossStone) - 1);
            if (MossStone[ScanChoice])
            {
                MossStone[ScanChoice]->AddInstance(Transform);
                ++ScanRockCount;
            }
            else
            {
                FTransform Fallback = Transform;
                Fallback.AddToTranslation(FVector(0, 0, -11.0f * Scale));
                RockBatch->AddInstance(Fallback);
            }
		}
	}

	// Поваленные стволы
    // Build spatial clusters once, after all understory instances have been added.
    const auto FinalizeDetailHierarchy = [](UInstancedStaticMeshComponent* Batch)
    {
        if (UHierarchicalInstancedStaticMeshComponent* Hierarchy = Cast<UHierarchicalInstancedStaticMeshComponent>(Batch))
        {
            Hierarchy->bAutoRebuildTreeOnInstanceChanges = true;
            if (Hierarchy->GetInstanceCount() > 0) { Hierarchy->BuildTreeIfOutdated(true, true); }
        }
    };
    for (UInstancedStaticMeshComponent* Batch : FernBatch) { FinalizeDetailHierarchy(Batch); }
    for (UInstancedStaticMeshComponent* Batch : Understory) { FinalizeDetailHierarchy(Batch); }
    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_SCAN_PROPS fern=%d rock=%d fallen=%d"), ScanFernCount, ScanRockCount, ScanLogCount);

	if (LogBatch && DeadfallCount == 0)
	{
		for (int32 Index = 0; Index < 34; ++Index)
		{
			const FVector2D Position = RandomSpot(900.0f, ForestRadius * 0.9f);
			if (IsReliefTile(Position)) { continue; }
			const float Radius = Rng.FRandRange(22.0f, 42.0f);
			const float Length = Rng.FRandRange(320.0f, 650.0f);

			const FTransform Transform(
				FRotator(90.0f, Rng.FRandRange(0.0f, 360.0f), 0.0f),
				FVector(Position.X, Position.Y, GroundHeightAt(Position) + Radius),
				FVector(Radius / 50.0f, Radius / 50.0f, Length / 100.0f));

			LogBatch->AddInstance(Transform);
		}
	}
}
