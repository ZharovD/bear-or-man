// Copyright Epic Games, Inc. All Rights Reserved.

#include "Firearm.h"
#include "RavenHands.h"
#include "ProceduralMeshComponent.h"
#include "WeaponTypes.h"

#include "BearOrManCharacter.h"
#include "BearOrManHUD.h"
#include "TargetDummy.h"
#include "GameFramework/PlayerController.h"

#include "Camera/CameraComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "DrawDebugHelpers.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Controller.h"
#include "GameFramework/DamageType.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "TimerManager.h"
#include "Sound/SoundBase.h"
#include "Particles/ParticleSystem.h"
#include "Particles/ParticleSystemComponent.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
    // Bounded cosmetic particle burst, never an ongoing environmental emitter.
    void RavenShotParticle(UWorld* World, UParticleSystem* Template, const FVector& Position,
        const FRotator& Rotation, const FVector& Scale, float EmitTime, float MaxLife)
    {
        if (!World || !Template || World->GetNetMode() == NM_DedicatedServer) return;
        UParticleSystemComponent* FX = UGameplayStatics::SpawnEmitterAtLocation(
            World, Template, Position, Rotation, Scale, true, EPSCPoolMethod::None, true);
        if (!FX) return;
        FTimerHandle StopTimer, DestroyTimer;
        World->GetTimerManager().SetTimer(StopTimer,
            FTimerDelegate::CreateWeakLambda(FX, [FX]() { FX->DeactivateSystem(); }), EmitTime, false);
        World->GetTimerManager().SetTimer(DestroyTimer,
            FTimerDelegate::CreateWeakLambda(FX, [FX]() { FX->DestroyComponent(); }), MaxLife, false);
    }
}

AFirearm::AFirearm()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;

	DisplayName = TEXT("Оружие");
	ShortName = TEXT("?");
	IconColor = FLinearColor(0.25f, 0.28f, 0.32f);
	FireMode = EFireMode::Single;
	Damage = 20.0f;
	Range = 10000.0f;
	RoundsPerMinute = 500.0f;
	MagazineSize = 15;
	StartingReserveAmmo = 60;
	ReloadTime = 2.0f;
	SpreadDegrees = 0.5f;
	PelletsPerShot = 1;
	BurstCount = 3;
	RecoilPitch = 0.8f;
	RecoilYaw = 0.2f;
	WeaponColor = FLinearColor(0.10f, 0.10f, 0.12f);
	bDrawDebugTracers = false;

	AmmoInMagazine = 0;
	ReserveAmmo = 0;
	bIsReloading = false;
	bTriggerHeld = false;
	BurstShotsRemaining = 0;
	NextFireTime = 0.0f;

	WeaponRoot = CreateDefaultSubobject<USceneComponent>(TEXT("WeaponRoot"));
	RootComponent = WeaponRoot;
    ViewmodelPivot = CreateDefaultSubobject<USceneComponent>(TEXT("ViewmodelPivot"));
    ViewmodelPivot->SetupAttachment(WeaponRoot);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylinderFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));

	auto CreatePart = [this](const TCHAR* Name, UStaticMesh* Asset, const FVector& Location, const FRotator& Rotation, const FVector& Scale)
	{
		UStaticMeshComponent* Part = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		Part->SetupAttachment(ViewmodelPivot);
		if (Asset)
		{
			Part->SetStaticMesh(Asset);
		}
		Part->SetRelativeLocation(Location);
		Part->SetRelativeRotation(Rotation);
		Part->SetRelativeScale3D(Scale);
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetGenerateOverlapEvents(false);
		Part->SetCastShadow(false);
		Part->bCastDynamicShadow = false;
		Part->SetOnlyOwnerSee(true);
		return Part;
	};

	BodyMesh = CreatePart(TEXT("BodyMesh"), CubeFinder.Succeeded() ? CubeFinder.Object : nullptr,
		FVector(0.0f, 0.0f, 0.0f), FRotator::ZeroRotator, FVector(0.22f, 0.06f, 0.07f));

	BarrelMesh = CreatePart(TEXT("BarrelMesh"), CylinderFinder.Succeeded() ? CylinderFinder.Object : nullptr,
		FVector(14.0f, 0.0f, 0.0f), FRotator(-90.0f, 0.0f, 0.0f), FVector(0.035f, 0.035f, 0.16f));

	GripMesh = CreatePart(TEXT("GripMesh"), CubeFinder.Succeeded() ? CubeFinder.Object : nullptr,
		FVector(-6.0f, 0.0f, -8.0f), FRotator(-15.0f, 0.0f, 0.0f), FVector(0.045f, 0.04f, 0.1f));

	MuzzlePoint = CreateDefaultSubobject<USceneComponent>(TEXT("MuzzlePoint"));
	MuzzlePoint->SetupAttachment(ViewmodelPivot);
	MuzzlePoint->SetRelativeLocation(FVector(24.0f, 0.0f, 0.0f));

	MuzzleLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("MuzzleLight"));
	MuzzleLight->SetupAttachment(MuzzlePoint);
	MuzzleLight->SetIntensity(0.0f);
	MuzzleLight->SetAttenuationRadius(420.0f);
	MuzzleLight->SetLightColor(FLinearColor(1.0f, 0.7f, 0.3f));
	MuzzleLight->SetCastShadows(false);

	HoldRelativeTransform = FTransform(FRotator::ZeroRotator, FVector::ZeroVector, FVector::OneVector);
}

void AFirearm::BeginPlay()
{
	Super::BeginPlay();

	AmmoInMagazine = MagazineSize;
	ReserveAmmo = StartingReserveAmmo;

	ApplyWeaponMaterials();
    ShotFlashFX = LoadObject<UParticleSystem>(nullptr, TEXT("/Game/StarterContent/Particles/P_Explosion.P_Explosion"));
    ShotSmokeFX = LoadObject<UParticleSystem>(nullptr, TEXT("/Game/StarterContent/Particles/P_Smoke.P_Smoke"));
    SurfaceImpactFX = LoadObject<UParticleSystem>(nullptr, TEXT("/Game/StarterContent/Particles/P_Ambient_Dust.P_Ambient_Dust"));
    static const TCHAR* SoundPaths[] = {
        TEXT("/Game/Ravenwood/ReferenceArt/Audio/S_Raven_Shot_DryA.S_Raven_Shot_DryA"),
        TEXT("/Game/Ravenwood/ReferenceArt/Audio/S_Raven_Shot_DryB.S_Raven_Shot_DryB"),
        TEXT("/Game/Ravenwood/ReferenceArt/Audio/S_Raven_Shot_DryC.S_Raven_Shot_DryC")
    };
    for (const TCHAR* Path : SoundPaths)
    {
        if (USoundBase* Sound = LoadObject<USoundBase>(nullptr, Path)) { LocalShotSounds.Add(Sound); }
    }
}

void AFirearm::ApplyWeaponMaterials()
{
	UMaterialInterface* BaseMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	if (!BaseMaterial)
	{
		return;
	}

	auto ColorPart = [this, BaseMaterial](UStaticMeshComponent* Part, const FLinearColor& Color)
	{
		if (!Part)
		{
			return;
		}

		UMaterialInstanceDynamic* Material = UMaterialInstanceDynamic::Create(BaseMaterial, this);
		if (Material)
		{
			Material->SetVectorParameterValue(TEXT("Color"), Color);
			Part->SetMaterial(0, Material);
		}
	};

	ColorPart(BodyMesh, WeaponColor);
	ColorPart(BarrelMesh, FLinearColor(0.035f, 0.035f, 0.04f));
	ColorPart(GripMesh, FLinearColor(0.02f, 0.015f, 0.01f));
}

void AFirearm::ApplyMaterialPalette(UStaticMeshComponent* MeshComponent, const TMap<FName, FLinearColor>& Palette)
{
	if (!MeshComponent || !MeshComponent->GetStaticMesh())
	{
		return;
	}

	UMaterialInterface* BaseMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	if (!BaseMaterial)
	{
		return;
	}

	const TArray<FStaticMaterial>& Materials = MeshComponent->GetStaticMesh()->GetStaticMaterials();
	for (int32 SlotIndex = 0; SlotIndex < Materials.Num(); ++SlotIndex)
	{
		const FLinearColor* FoundColor = Palette.Find(Materials[SlotIndex].MaterialSlotName);
		const FLinearColor BaseColor = FoundColor ? *FoundColor : FLinearColor(0.08f, 0.08f, 0.09f);

		UMaterialInstanceDynamic* Material = UMaterialInstanceDynamic::Create(BaseMaterial, this);
		if (Material)
		{
			Material->SetVectorParameterValue(TEXT("Color"), BaseColor);
			MeshComponent->SetMaterial(SlotIndex, Material);
		}
	}
}

void AFirearm::OnEquipped(ABearOrManCharacter* NewCharacter)
{
	Super::OnEquipped(NewCharacter);
    if (NewCharacter)
    {
        UProceduralMeshComponent* Hands = FindComponentByClass<UProceduralMeshComponent>();
        if (!Hands)
            Hands = RavenHands::Create(this, ViewmodelPivot, false, IsA<AShotgun>(), IsA<APistol>());
        if (Hands) Hands->SetVisibility(true);
    }

	if (NewCharacter)
	{
		if (USceneComponent* WeaponPoint = NewCharacter->GetWeaponPoint())
		{
			// Крепим к точке в руках и ставим ровно в неё:
			// иначе оружие осталось бы там, где его заспавнили (у ног).
			AttachToComponent(WeaponPoint, FAttachmentTransformRules::KeepWorldTransform);
			SetActorRelativeTransform(HoldRelativeTransform);
		}
	}

	bTriggerHeld = false;
	BurstShotsRemaining = 0;

	SetActorTickEnabled(true);
}

void AFirearm::OnUnequipped()
{
	StopFire();
	SetActorTickEnabled(false);
    VisualKickRemaining = 0.0f;
    VisualEmptyRemaining = 0.0f;
    bVisualFeedbackActive = false;
    ViewmodelPivot->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator::ZeroRotator);

	Super::OnUnequipped();
}

void AFirearm::StartFire()
{
	if (!GetOwningCharacter() || bIsReloading)
	{
		return;
	}

	bTriggerHeld = true;

	if (FireMode == EFireMode::Burst)
	{
		BurstShotsRemaining = BurstCount;
	}

	TryFire();
}

void AFirearm::StopFire()
{
	bTriggerHeld = false;
	BurstShotsRemaining = 0;
}

void AFirearm::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
    VisualKickRemaining = FMath::Max(0.0f, VisualKickRemaining - DeltaSeconds);
    VisualEmptyRemaining = FMath::Max(0.0f, VisualEmptyRemaining - DeltaSeconds);
    const bool bHeavy = PelletsPerShot > 1;
    const bool bRapid = FireMode != EFireMode::Single;
    const float Duration = bHeavy ? 0.235f : bRapid ? 0.155f : 0.190f;
    const float Rise = FMath::Clamp((Duration - VisualKickRemaining) / 0.024f, 0.0f, 1.0f);
    const float Recovery = FMath::Clamp(VisualKickRemaining / (Duration - 0.024f), 0.0f, 1.0f);
    const float Kick = FMath::SmoothStep(0.0f, 1.0f, Rise) * FMath::SmoothStep(0.0f, 1.0f, Recovery);
    const float EmptyPhase = 1.0f - FMath::Clamp(VisualEmptyRemaining / 0.115f, 0.0f, 1.0f);
    const float Empty = FMath::Sin(EmptyPhase * PI) * (VisualEmptyRemaining > 0.0f ? 1.0f : 0.0f);
    const float Progress = GetReloadProgress();
    const float Reload = bIsReloading ?
        FMath::SmoothStep(0.0f, 0.19f, Progress) * (1.0f - FMath::SmoothStep(0.64f, 1.0f, Progress)) : 0.0f;
    if (bVisualFeedbackActive || Kick > 0.0f || Empty > 0.0f || Reload > 0.0f)
    {
        ViewmodelPivot->SetRelativeLocationAndRotation(
            FVector(-(bHeavy ? 4.3f : bRapid ? 2.45f : 3.2f) * Kick - 0.28f * Empty,
                1.85f * Reload, -6.2f * Reload - 0.72f * Kick),
            FRotator((bHeavy ? 4.1f : bRapid ? 2.05f : 3.1f) * Kick - 2.7f * Reload + 0.70f * Empty,
                3.2f * Reload, 9.0f * Reload + 1.55f * Kick));
        bVisualFeedbackActive = Kick > 0.0f || Empty > 0.0f || Reload > 0.0f;
    }

	if (!bTriggerHeld || !GetOwningCharacter() || bIsReloading)
	{
		return;
	}

	// Одиночный режим стреляет только по нажатию, в тике не повторяется
	if (FireMode == EFireMode::Single)
	{
		return;
	}

	if (FireMode == EFireMode::Burst && BurstShotsRemaining <= 0)
	{
		return;
	}

	if (GetWorld() && GetWorld()->GetTimeSeconds() >= NextFireTime)
	{
		TryFire();
	}
}

void AFirearm::TryFire()
{
	if (!GetOwningCharacter() || bIsReloading || !GetWorld())
	{
		return;
	}

	if (GetWorld()->GetTimeSeconds() < NextFireTime)
	{
		return;
	}

	if (AmmoInMagazine <= 0)
	{
		bTriggerHeld = false;
		if (ReserveAmmo > 0)
		{
			StartReload();
		}
        else if (GetOwningCharacter()->IsLocallyControlled() && VisualEmptyRemaining <= 0.0f)
        {
            VisualEmptyRemaining = 0.115f;
        }
		return;
	}

	if (FireMode == EFireMode::Burst)
	{
		if (BurstShotsRemaining <= 0)
		{
			bTriggerHeld = false;
			return;
		}
		--BurstShotsRemaining;
	}

	--AmmoInMagazine;
	NextFireTime = GetWorld()->GetTimeSeconds() + 60.0f / FMath::Max(RoundsPerMinute, 1.0f);

	FireShot();

	if (AmmoInMagazine <= 0 && ReserveAmmo > 0)
	{
		StartReload();
	}
}

void AFirearm::FireShot()
{
	ABearOrManCharacter* Shooter = GetOwningCharacter();
	UCameraComponent* Camera = Shooter ? Shooter->GetFirstPersonCamera() : nullptr;
	if (!Camera || !GetWorld())
	{
		return;
	}

	AController* InstigatorController = Shooter->GetController();
	const FVector ShotOrigin = Camera->GetComponentLocation();
	const FVector CameraForward = Camera->GetForwardVector();
	const float SpreadRadians = FMath::DegreesToRadians(FMath::Max(SpreadDegrees, 0.0f));

	const int32 PelletCount = FMath::Max(PelletsPerShot, 1);
    bool bConfirmedHit = false;
    bool bSurfaceEffectSpawned = false;

	for (int32 PelletIndex = 0; PelletIndex < PelletCount; ++PelletIndex)
	{
		FVector ShotDirection = CameraForward;
		if (SpreadRadians > 0.0f)
		{
			ShotDirection = FMath::VRandCone(CameraForward, SpreadRadians);
		}

		const FVector TraceEnd = ShotOrigin + ShotDirection * Range;

		FCollisionQueryParams QueryParams(FName(TEXT("WeaponTrace")), false, this);
		QueryParams.AddIgnoredActor(this);
		QueryParams.AddIgnoredActor(Shooter);

		FHitResult Hit;
		const bool bHit = GetWorld()->LineTraceSingleByChannel(Hit, ShotOrigin, TraceEnd, ECC_Visibility, QueryParams);
		const FVector ImpactPoint = bHit ? Hit.ImpactPoint : TraceEnd;

		if (bHit && Hit.GetActor())
		{
			const bool bFeedbackTarget = Hit.GetActor()->IsA<APawn>() || Hit.GetActor()->IsA<ATargetDummy>();
            const float AppliedDamage = UGameplayStatics::ApplyPointDamage(Hit.GetActor(), Damage, ShotDirection, Hit,
                InstigatorController, this, UDamageType::StaticClass());
            bConfirmedHit |= bFeedbackTarget && AppliedDamage > 0.0f;
            if (!bFeedbackTarget && !bSurfaceEffectSpawned)
            {
                RavenShotParticle(GetWorld(), SurfaceImpactFX, Hit.ImpactPoint + Hit.ImpactNormal * 4.0f,
                    Hit.ImpactNormal.Rotation(), FVector(0.18f), 0.10f, 0.65f);
                bSurfaceEffectSpawned = true;
            }

			// Немного толкаем физические объекты, чтобы попадание ощущалось
			if (UPrimitiveComponent* HitComponent = Hit.GetComponent())
			{
				if (HitComponent->IsSimulatingPhysics())
				{
					HitComponent->AddImpulseAtLocation(ShotDirection * 2000.0f, Hit.ImpactPoint);
				}
			}
		}

		if (bDrawDebugTracers && MuzzlePoint)
		{
			DrawDebugLine(GetWorld(), MuzzlePoint->GetComponentLocation(), ImpactPoint,
				FColor(255, 180, 40), false, 0.35f, 0, 1.0f);

			if (bHit)
			{
				DrawDebugPoint(GetWorld(), ImpactPoint, 6.0f, FColor::Red, false, 0.35f);
			}
		}
	}

	// Отдача: плавный подброс камеры на пружине (без рывка и без «замирания» взгляда)
	if (Shooter)
	{
		Shooter->AddWeaponRecoil(RecoilPitch, FMath::FRandRange(-RecoilYaw, RecoilYaw));
		Shooter->NotifyWeaponFired();
        if (Shooter->IsLocallyControlled())
        {
            VisualKickRemaining = PelletsPerShot > 1 ? 0.235f : FireMode != EFireMode::Single ? 0.155f : 0.190f;
        }
        if (APlayerController* PC = Cast<APlayerController>(InstigatorController))
        {
            if (PC->IsLocalController())
            {
                if (!LocalShotSounds.IsEmpty())
                {
                    const int32 Pick = FMath::Max(0, AmmoInMagazine) % LocalShotSounds.Num();
                    const bool bHeavy = PelletsPerShot > 1;
                    const bool bRapid = FireMode != EFireMode::Single;
                    const float Pitch = (bHeavy ? 0.82f : bRapid ? 1.13f : 1.02f) + 0.035f * (Pick % 3 - 1);
                    UGameplayStatics::PlaySound2D(this, LocalShotSounds[Pick], bHeavy ? 0.85f : bRapid ? 0.61f : 0.74f, Pitch);
                }
                if (ABearOrManHUD* HUD = Cast<ABearOrManHUD>(PC->GetHUD()))
                {
                    HUD->NotifyShotFeedback(bConfirmedHit);
                }
            }
        }
	}

	// Вспышка
	if (MuzzleLight && GetWorld())
	{
        const float FXScale = PelletsPerShot > 1 ? 0.095f : 0.072f;
        const FVector FXPosition = MuzzlePoint->GetComponentLocation() + MuzzlePoint->GetForwardVector() * 5.0f;
        RavenShotParticle(GetWorld(), ShotFlashFX, FXPosition,
            MuzzlePoint->GetComponentRotation(), FVector(FXScale), 0.035f, 0.20f);
        RavenShotParticle(GetWorld(), ShotSmokeFX, FXPosition,
            MuzzlePoint->GetComponentRotation(), FVector(0.12f), 0.18f, 0.85f);
        MuzzleLight->SetIntensity(PelletsPerShot > 1 ? 1800.0f : 1250.0f);
		GetWorldTimerManager().SetTimer(MuzzleFlashTimerHandle, this, &AFirearm::HideMuzzleFlash, 0.075f, false);
	}
}

void AFirearm::HideMuzzleFlash()
{
	if (MuzzleLight)
	{
		MuzzleLight->SetIntensity(0.0f);
	}
}

float AFirearm::GetReloadProgress() const
{
    const UWorld* World = GetWorld();
    if (!World || !bIsReloading) { return 0.0f; }
    const float Remaining = World->GetTimerManager().GetTimerRemaining(ReloadTimerHandle);
    return FMath::Clamp(1.0f - Remaining / FMath::Max(ReloadTime, 0.01f), 0.0f, 1.0f);
}

void AFirearm::StartReload()
{
	if (!GetWorld() || bIsReloading)
	{
		return;
	}

	if (AmmoInMagazine >= MagazineSize || ReserveAmmo <= 0)
	{
		return;
	}

	bIsReloading = true;
	bTriggerHeld = false;
	BurstShotsRemaining = 0;

	GetWorldTimerManager().SetTimer(ReloadTimerHandle, this, &AFirearm::FinishReload, ReloadTime, false);
}

void AFirearm::FinishReload()
{
	const int32 Needed = MagazineSize - AmmoInMagazine;
	const int32 Taken = FMath::Min(FMath::Max(Needed, 0), ReserveAmmo);

	AmmoInMagazine += Taken;
	ReserveAmmo -= Taken;
	bIsReloading = false;
}
