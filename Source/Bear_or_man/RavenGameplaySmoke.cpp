// Development-only runtime smoke. Opt in with -RavenGameplaySmoke; no regular-play hooks beyond the flag check.
#include "BearOrManCharacter.h"

#if !UE_BUILD_SHIPPING
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "EnemyCharacter.h"
#include "Engine/World.h"
#include "Firearm.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformMisc.h"
#include "InventoryComponent.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "TargetDummy.h"
#include "Templates/SharedPointer.h"
#include "TimerManager.h"
#include "UObject/UnrealType.h"
#include "WeaponTypes.h"

namespace
{
    void SmokeExit(bool bPass)
    {
        UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_GAMEPLAY_SMOKE %s"), bPass ? TEXT("PASS") : TEXT("FAIL"));
        FPlatformMisc::RequestExitWithStatus(false, bPass ? 0 : 1);
    }

    AActor* AddFixtureBlock(UWorld* World, const FVector& At, const FVector& Extent)
    {
        AActor* Block = World->SpawnActor<AActor>();
        if (!Block) { return nullptr; }
        UBoxComponent* Box = NewObject<UBoxComponent>(Block);
        Block->SetRootComponent(Box);
        Block->AddInstanceComponent(Box);
        Box->SetMobility(EComponentMobility::Movable);
        Box->InitBoxExtent(Extent);
        Box->SetCollisionProfileName(TEXT("BlockAll"));
        Box->SetCanEverAffectNavigation(false);
        Box->SetWorldLocation(At);
        Box->RegisterComponent();
        return Block;
    }

    void PlaceGrounded(ACharacter* Actor, const FVector& FloorPoint)
    {
        Actor->SetActorLocation(FloorPoint + FVector::UpVector *
            (Actor->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 2.0f), false, nullptr, ETeleportType::TeleportPhysics);
        Actor->GetCharacterMovement()->StopMovementImmediately();
        Actor->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
    }

    struct FGameplaySmoke
    {
        TWeakObjectPtr<ABearOrManCharacter> Player;
        TWeakObjectPtr<AFirearm> Weapon;
        TWeakObjectPtr<AEnemyCharacter> Bear;
        FTimerHandle Poll;
        FVector Origin = FVector::ZeroVector;
        FVector StartChase = FVector::ZeroVector;
        double Started = 0.0;
        double ExpectedReload = 0.0;
        double ReloadElapsed = -1.0;
        float PriorProgress = 0.0f;
        float PlayerHealth = 0.0f;
        int32 AmmoBefore = 0;
        int32 ReserveBefore = 0;
        bool bShot = false;
        bool bTracerOff = false;
        bool bReloadStarted = false;
        bool bProgressSeen = false;
        bool bProgressMonotone = true;
        bool bReloadOK = false;
        bool bBlocked = false;
        bool bChaseStarted = false;
        bool bBearDetour = false;
        double MaxSide = 0.0;

        void Begin(ABearOrManCharacter* P)
        {
            UWorld* World = P->GetWorld();
            APlayerController* PC = Cast<APlayerController>(P->GetController());
            UInventoryComponent* Inv = P->GetInventory();
            if (!World || !PC || !Inv)
            {
                UE_LOG(LogTemp, Error, TEXT("RAVENWOOD_SMOKE_SETUP no possessed player or inventory"));
                SmokeExit(false);
                return;
            }

            // Isolated above the loaded map: real physics, deterministic floor and trunk-sized blocker.
            Origin = FVector(P->GetActorLocation().X, P->GetActorLocation().Y, 22000.0);
            if (!AddFixtureBlock(World, Origin - FVector(0,0,45), FVector(1900,1500,45)) ||
                !AddFixtureBlock(World, Origin + FVector(0,0,180), FVector(22,67,180)))
            {
                UE_LOG(LogTemp, Error, TEXT("RAVENWOOD_SMOKE_SETUP failed collision fixtures"));
                SmokeExit(false);
                return;
            }
            PlaceGrounded(P, Origin + FVector(90,0,0));
            PC->SetIgnoreMoveInput(true);
            PC->SetIgnoreLookInput(true);
            PC->SetControlRotation(FRotator(0,90,0));
            P->GetFirstPersonCamera()->SetWorldRotation(FRotator(0,90,0));

            for (int32 I = 0; I < Inv->GetSlots().Num(); ++I)
            {
                if (Cast<APistol>(Inv->GetSlots()[I].Item) && Inv->SelectSlot(I))
                {
                    Weapon = Inv->GetCurrentFirearm();
                    break;
                }
            }
            AFirearm* W = Weapon.Get();
            FActorSpawnParameters Spawn;
            Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
            ATargetDummy* Dummy = World->SpawnActor<ATargetDummy>(
                P->GetFirstPersonCamera()->GetComponentLocation() + FVector(0,280,0), FRotator::ZeroRotator, Spawn);
            AEnemyCharacter* B = World->SpawnActor<AEnemyCharacter>(Origin + FVector(-80,0,75), FRotator::ZeroRotator, Spawn);
            if (!W || !B || !Dummy || W->GetAmmoInMagazine() < 2 || W->GetReserveAmmo() < 1)
            {
                UE_LOG(LogTemp, Error, TEXT("RAVENWOOD_SMOKE_SETUP failed weapon, target or bear"));
                SmokeExit(false);
                return;
            }
            Bear = B;
            PlaceGrounded(B, Origin + FVector(-80,0,0));
            Player = P;
            PlayerHealth = P->GetHealth();
            AmmoBefore = W->GetAmmoInMagazine();
            ReserveBefore = W->GetReserveAmmo();
            const FBoolProperty* Tracer = FindFProperty<FBoolProperty>(AFirearm::StaticClass(), TEXT("bDrawDebugTracers"));
            const FFloatProperty* ReloadSec = FindFProperty<FFloatProperty>(AFirearm::StaticClass(), TEXT("ReloadTime"));
            if (ReloadSec) { ExpectedReload = ReloadSec->GetPropertyValue_InContainer(W); }
            bTracerOff = Tracer && !Tracer->GetPropertyValue_InContainer(W);
            const float TargetBefore = Dummy->GetHealth();
            W->StartFire();
            W->StopFire();
            bShot = W->GetAmmoInMagazine() == AmmoBefore - 1 && Dummy->GetHealth() < TargetBefore;
            W->StartReload();
            bReloadStarted = W->IsReloading() && W->GetReloadProgress() < 0.1f;
            Started = World->GetTimeSeconds();
        }

        bool Tick()
        {
            ABearOrManCharacter* P = Player.Get();
            AEnemyCharacter* B = Bear.Get();
            AFirearm* W = Weapon.Get();
            if (!P || !B || !W)
            {
                UE_LOG(LogTemp, Error, TEXT("RAVENWOOD_SMOKE ran out of fixture actors"));
                SmokeExit(false);
                return false;
            }
            const double Elapsed = P->GetWorld()->GetTimeSeconds() - Started;
            if (W->IsReloading())
            {
                const float Progress = W->GetReloadProgress();
                bProgressSeen |= Progress > 0.12f && Progress < 0.91f;
                bProgressMonotone &= Progress + 0.025f >= PriorProgress && W->GetAmmoInMagazine() == AmmoBefore - 1;
                PriorProgress = Progress;
            }
            else if (ReloadElapsed < 0.0)
            {
                ReloadElapsed = Elapsed;
                bReloadOK = ExpectedReload > 0.0 && bReloadStarted && bProgressSeen && bProgressMonotone &&
                    (ReloadElapsed >= ExpectedReload - 0.10 && ReloadElapsed <= ExpectedReload + 0.35) &&
                    W->GetAmmoInMagazine() == AmmoBefore && W->GetReserveAmmo() == ReserveBefore - 1;
            }

            if (!bChaseStarted && Elapsed >= 0.28)
            {
                bBlocked = B->GetState() == EEnemyState::Chase && FMath::IsNearlyEqual(P->GetHealth(), PlayerHealth)
                    && B->GetActorLocation().X < Origin.X;
                PlaceGrounded(P, Origin + FVector(440,0,0));
                PlaceGrounded(B, Origin + FVector(-475,0,0));
                StartChase = B->GetActorLocation();
                bChaseStarted = true;
            }
            else if (bChaseStarted)
            {
                const FVector Current = B->GetActorLocation();
                if (FMath::Abs(Current.X - Origin.X) < 225.0)
                {
                    MaxSide = FMath::Max(MaxSide, FMath::Abs(Current.Y - Origin.Y));
                }
                bBearDetour |= MaxSide > 100.0 && Current.X > Origin.X + 145.0 &&
                    FVector::Dist2D(Current, P->GetActorLocation()) + 390.0 < FVector::Dist2D(StartChase, P->GetActorLocation());
            }
            if (Elapsed < 7.0 && !(bBearDetour && ReloadElapsed > 0.0)) { return true; }
            UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_SMOKE_SHOOT hitAndConsumed=%d debugTracerOff=%d reload=%d elapsed=%.3f expected=%.3f monotone=%d"),
                bShot, bTracerOff, bReloadOK, ReloadElapsed, ExpectedReload, bProgressMonotone);
            UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_SMOKE_BEAR blockedAttack=%d traversed=%d maxLateral=%.1f bear=%s"),
                bBlocked, bBearDetour, MaxSide, *B->GetActorLocation().ToCompactString());
            SmokeExit(bShot && bTracerOff && bReloadOK && bBlocked && bBearDetour);
            return false;
        }
    };
}

void ScheduleRavenGameplaySmoke(ABearOrManCharacter* Player)
{
    if (!FParse::Param(FCommandLine::Get(), TEXT("RavenGameplaySmoke"))) { return; }
    FTimerHandle Startup;
    Player->GetWorldTimerManager().SetTimer(Startup, FTimerDelegate::CreateWeakLambda(Player, [Player]()
    {
        const TSharedRef<FGameplaySmoke> State = MakeShared<FGameplaySmoke>();
        State->Begin(Player);
        if (!State->Player.IsValid()) { return; }
        Player->GetWorldTimerManager().SetTimer(State->Poll, FTimerDelegate::CreateWeakLambda(Player, [State]()
        {
            if (!State->Tick())
            {
                if (ABearOrManCharacter* P = State->Player.Get()) { P->GetWorldTimerManager().ClearTimer(State->Poll); }
            }
        }), 0.06f, true);
    }), 2.0f, false);
}
#endif
