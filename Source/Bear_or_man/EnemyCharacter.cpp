// Copyright Epic Games, Inc. All Rights Reserved.

#include "EnemyCharacter.h"
#include "Components/SkeletalMeshComponent.h"

#include "BearOrManCharacter.h"

#include "Components/CapsuleComponent.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/DamageType.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"

AEnemyCharacter::AEnemyCharacter()
{
	PrimaryActorTick.bCanEverTick = true;

	MaxHealth = 60.0f;
	Health = MaxHealth;

	WanderRadius = 800.0f;
	WanderSpeed = 170.0f;
	ChaseSpeed = 420.0f;
	AggroRadius = 1200.0f;
	DeaggroRadius = 2000.0f;
	AttackRange = 180.0f;
	AttackInterval = 1.2f;
	AttackDamage = 8.0f;

	State = EEnemyState::Wander;
	NextAttackTime = 0.0f;
	WanderPauseRemaining = 0.0f;
	bHasWanderTarget = false;
	DamageFlashRemaining = 0.0f;
	HealthBarHeightOffset = 70.0f;

	// Капсула: медведь крупнее прежней заглушки
	GetCapsuleComponent()->InitCapsuleSize(55.0f, 70.0f);
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);

	// Хитбокс: ловит выстрелы, но не мешает движению (только запросы, без физики)
	// Медведь длинный и низкий — коробка вытянута вперёд и опущена к земле.
	Hitbox = CreateDefaultSubobject<UBoxComponent>(TEXT("Hitbox"));
	Hitbox->SetupAttachment(GetCapsuleComponent());
	Hitbox->SetRelativeLocation(FVector(0.0f, 0.0f, -6.0f));
	Hitbox->SetBoxExtent(FVector(120.0f, 40.0f, 66.0f));
	Hitbox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Hitbox->SetCollisionObjectType(ECC_WorldDynamic);
	Hitbox->SetCollisionResponseToAllChannels(ECR_Ignore);
	Hitbox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	Hitbox->SetGenerateOverlapEvents(false);

	// Движение без AIController
	bUseControllerRotationYaw = false;

	UCharacterMovementComponent* MoveComp = GetCharacterMovement();
	MoveComp->bOrientRotationToMovement = true;
	MoveComp->RotationRate = FRotator(0.0f, 480.0f, 0.0f);
	MoveComp->bRunPhysicsWithNoController = true;
	MoveComp->MaxWalkSpeed = WanderSpeed;
	MoveComp->MaxAcceleration = 1200.0f;
	MoveComp->BrakingDecelerationWalking = 1200.0f;

	// Стандартный скелетный меш не нужен — враг целиком из модели медведя
	GetMesh()->SetVisibility(false);
	GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	// Модель медведя. Импортирована из Blender в масштабе 1 юнит = 1 м,
	// поэтому компонент растянут в 100 раз (1 м -> 100 см UE).
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BearFinder(TEXT("/Game/Models/Bear/SM_BrownBear.SM_BrownBear"));

	BearMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BearMesh"));
	BearMesh->SetupAttachment(GetCapsuleComponent());
	if (BearFinder.Succeeded())
	{
		BearMesh->SetStaticMesh(BearFinder.Object);
	}
	// Модель смотрит в +Y, а актор — в +X: поворачиваем на -90°.
	BearMesh->SetRelativeLocation(FVector(0.0f, 0.0f, -70.0f));
	BearMesh->SetRelativeRotation(FRotator(0.0f, -90.0f, 0.0f));
	BearMesh->SetRelativeScale3D(FVector(100.0f));
	BearMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	BearMesh->SetGenerateOverlapEvents(false);
}

void AEnemyCharacter::SetPassiveBear(bool bPassive)
{
    bPassiveBear=bPassive;
    if(!bPassive)return;
    State=EEnemyState::Wander;
    AttackDamage=0.f;
    AggroRadius=0.f;
    DeaggroRadius=0.f;
    WanderRadius=1800.f;
    WanderSpeed=115.f;
    bHasWanderTarget=false;
    if(GetMesh())GetMesh()->SetVisibility(false);
    if(BearMesh)BearMesh->SetVisibility(true);
}

void AEnemyCharacter::BeginPlay()
{
	Super::BeginPlay();

	Health = MaxHealth;
	HomeLocation = GetActorLocation();

	ApplyEnemyMaterials();
	PickWanderTarget();
	WanderPauseRemaining = FMath::FRandRange(0.0f, 2.0f);
}

void AEnemyCharacter::ApplyEnemyMaterials()
{
	UMaterialInterface* BaseMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	UStaticMesh* MeshAsset = BearMesh ? BearMesh->GetStaticMesh() : nullptr;
	if (!BaseMaterial || !MeshAsset)
	{
		return;
	}

	// Цвета взяты из материалов Blender (линейные значения Base Color)
	const TMap<FName, FLinearColor> Palette =
	{
		{ TEXT("M_Bear_Cinnamon"),	FLinearColor(0.255f, 0.105f, 0.044f) },
		{ TEXT("M_Bear_Dark_Fur"),	FLinearColor(0.105f, 0.038f, 0.019f) },
		{ TEXT("M_Bear_Warm_Fur"),	FLinearColor(0.340f, 0.150f, 0.062f) },
		{ TEXT("M_Bear_Eye"),		FLinearColor(0.012f, 0.006f, 0.003f) },
		{ TEXT("M_Bear_Iris"),		FLinearColor(0.300f, 0.120f, 0.028f) },
		{ TEXT("M_Bear_Muzzle"),	FLinearColor(0.460f, 0.248f, 0.112f) },
		{ TEXT("M_Bear_Nose"),		FLinearColor(0.041f, 0.019f, 0.016f) },
		{ TEXT("M_Bear_Claw"),		FLinearColor(0.135f, 0.090f, 0.061f) }
	};

	PartMaterials.Reset();
	PartBaseColors.Reset();

	const TArray<FStaticMaterial>& Materials = MeshAsset->GetStaticMaterials();
	for (int32 SlotIndex = 0; SlotIndex < Materials.Num(); ++SlotIndex)
	{
		const FLinearColor* FoundColor = Palette.Find(Materials[SlotIndex].MaterialSlotName);
		const FLinearColor BaseColor = FoundColor ? *FoundColor : FLinearColor(0.15f, 0.09f, 0.05f);

		UMaterialInstanceDynamic* Material = UMaterialInstanceDynamic::Create(BaseMaterial, this);
		if (!Material)
		{
			continue;
		}

		Material->SetVectorParameterValue(TEXT("Color"), BaseColor);
		BearMesh->SetMaterial(SlotIndex, Material);

		PartMaterials.Add(Material);
		PartBaseColors.Add(BaseColor);
	}
}

void AEnemyCharacter::UpdateDamageFlash(float DeltaSeconds)
{
	const float Flash = FMath::Clamp(DamageFlashRemaining / 0.15f, 0.0f, 1.0f);
	const FLinearColor FlashColor(0.95f, 0.15f, 0.10f);

	for (int32 Index = 0; Index < PartMaterials.Num() && Index < PartBaseColors.Num(); ++Index)
	{
		if (PartMaterials[Index])
		{
			PartMaterials[Index]->SetVectorParameterValue(TEXT("Color"),
				FLinearColor::LerpUsingHSV(PartBaseColors[Index], FlashColor, Flash));
		}
	}
}

void AEnemyCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	// Подсветка попадания должна гаснуть даже без игрока в мире
	if (DamageFlashRemaining > 0.0f)
	{
		DamageFlashRemaining = FMath::Max(0.0f, DamageFlashRemaining - DeltaSeconds);
		UpdateDamageFlash(DeltaSeconds);
	}

	if (bPassiveBear)
    {
        State=EEnemyState::Wander;
        if(bHasWanderTarget && WanderPauseRemaining<=0.f)
        {
            PassiveWanderBlockedTime=GetVelocity().Size2D()<9.f ? PassiveWanderBlockedTime+DeltaSeconds : 0.f;
            if(PassiveWanderBlockedTime>1.8f){bHasWanderTarget=false;PassiveWanderBlockedTime=0.f;}
        }
        else PassiveWanderBlockedTime=0.f;
        UpdateWander(DeltaSeconds);
        return;
    }
    ABearOrManCharacter* Player = Cast<ABearOrManCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
	if (!Player)
	{
		return;
	}

	const float DistanceToPlayer = FVector::Dist2D(GetActorLocation(), Player->GetActorLocation());
    if (State == EEnemyState::Wander && HoldBeforeChase(Player,DistanceToPlayer,DeltaSeconds)) { return; }

	// Агр с гистерезисом: заметил на AggroRadius, потерял только на DeaggroRadius
	if ((DistanceToPlayer <= AggroRadius && (State != EEnemyState::Wander || CanDetectPlayer(Player))) || (State != EEnemyState::Wander && DistanceToPlayer <= DeaggroRadius))
	{
		bool bReachableAttack = DistanceToPlayer <= AttackRange;
        if (bReachableAttack)
        {
            FCollisionQueryParams Strike(SCENE_QUERY_STAT(BearStrikeObstacle), false, this);
            Strike.AddIgnoredActor(Player);
            FHitResult Barrier;
            bReachableAttack = !GetWorld()->LineTraceSingleByChannel(Barrier, GetActorLocation(),
                Player->GetActorLocation(), ECC_Pawn, Strike);
        }
        State = bReachableAttack ? EEnemyState::Attack : EEnemyState::Chase;
	}
	else if (State != EEnemyState::Wander && DistanceToPlayer > DeaggroRadius)
	{
		State = EEnemyState::Wander;
		bHasWanderTarget = false;
	}

	if (State != EEnemyState::Chase)
	{
		bChaseProbed = false;
		ChaseProbeRemaining = ChaseSideHold = ChaseStall = ChaseRecoverRemaining = 0.0f;
		ChaseHeading = FVector::ZeroVector;
	}

switch (State)
	{
	case EEnemyState::Chase:
		MoveChase(Player, DeltaSeconds);
		break;

	case EEnemyState::Attack:
	{
		// Вплотную: останавливаемся и бьём игрока
		if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
		{
			MoveComp->StopMovementImmediately();
		}

		TryAttack(Player);
		break;
	}

	case EEnemyState::Wander:
	default:
		UpdateWander(DeltaSeconds);
		break;
	}
}

void AEnemyCharacter::MoveTowards(const FVector& TargetLocation, float Speed)
{
	UCharacterMovementComponent* MoveComp = GetCharacterMovement();
	if (!MoveComp)
	{
		return;
	}

	MoveComp->MaxWalkSpeed = Speed;

	FVector Direction = TargetLocation - GetActorLocation();
	Direction.Z = 0.0f;

	if (Direction.SizeSquared() > 1.0f)
	{
		Direction.Normalize();
		AddMovementInput(Direction, 1.0f);
	}
}

void AEnemyCharacter::MoveChase(const ABearOrManCharacter* Player, float DeltaSeconds)
{
	UWorld* World = GetWorld();
	UCharacterMovementComponent* Move = GetCharacterMovement();
	const UCapsuleComponent* Capsule = GetCapsuleComponent();
	if (!World || !Player || !Move || !Capsule) { return; }
	Move->MaxWalkSpeed = ChaseSpeed;

	const FVector Here = GetActorLocation();
	const FVector ToPlayer = Player->GetActorLocation() - Here;
	const FVector Direct = ToPlayer.GetSafeNormal2D();
	if (Direct.IsNearlyZero()) { return; }
	if (!Move->IsMovingOnGround())
	{
		// In air keep the last grounded steering, never try to trace for new footholds.
		AddMovementInput(ChaseHeading.IsNearlyZero() ? Direct : ChaseHeading, 1.0f);
		return;
	}
	ChaseProbeRemaining -= DeltaSeconds;
	ChaseSideHold = FMath::Max(0.0f, ChaseSideHold - DeltaSeconds);
	if (ChaseProbeRemaining <= 0.0f)
	{
		const float Interval = 0.18f;
		const float Travel = FVector::Dist2D(Here, LastChaseProbe);
		if (bChaseProbed)
		{
			ChaseStall = Travel < 13.0f ? ChaseStall + Interval : 0.0f;
		}
		LastChaseProbe = Here;
		bChaseProbed = true;
		ChaseProbeRemaining = Interval;
		if (ChaseStall >= 0.54f)
		{
			ChaseSide = ChaseSide == 0 ? -1 : -ChaseSide;
			ChaseSideHold = 0.85f;
			ChaseRecoverRemaining = 0.67f;
			ChaseStall = 0.0f;
		}
		ChaseRecoverRemaining = FMath::Max(0.0f, ChaseRecoverRemaining - Interval);

		const float Radius = Capsule->GetScaledCapsuleRadius();
		const float Half = Capsule->GetScaledCapsuleHalfHeight();
		const FVector Feet = Here - FVector(0,0,Half);
		const float Reach = FMath::Clamp(95.0f + ChaseSpeed * 0.34f, 130.0f, 280.0f);
		const FCollisionShape Probe = FCollisionShape::MakeCapsule(FMath::Max(9.0f, Radius-2.0f),
			FMath::Max(Radius, Half-14.0f));
		const FVector Elevated = Here + FVector(0,0,11.0f);
		FCollisionQueryParams Query(SCENE_QUERY_STAT(BearChaseProbe), false, this);
		Query.AddIgnoredActor(Player);
		auto Clearance = [&](const FVector& Heading, float Distance)
		{
			FHitResult Hit;
			const bool bHit = World->SweepSingleByChannel(Hit, Elevated, Elevated + Heading * Distance,
				FQuat::Identity, ECC_Pawn, Probe, Query);
			const float Clear = bHit ? FMath::Max(0.0f, Hit.Distance - 4.0f) : Distance;
			if (Clear < Radius + 9.0f) { return 0.0f; }

			// Footing ahead: tolerate steps down a ditch ramp, but not a deep lip or missing chunk.
			const FVector FootAhead = Feet + Heading * FMath::Min(Clear * 0.80f, 155.0f);
			FHitResult Ground;
			if (!World->LineTraceSingleByChannel(Ground, FootAhead + FVector(0,0,57.0f),
				FootAhead - FVector(0,0,83.0f), ECC_Pawn, Query) || Ground.ImpactNormal.Z < 0.57f)
			{
				return 0.0f;
			}
			return Clear;
		};

		const float DirectReach = FMath::Min(Reach, static_cast<float>(ToPlayer.Size2D()));
		const float DirectClear = Clearance(Direct, DirectReach);
		if (ChaseRecoverRemaining <= 0.0f && DirectClear >= DirectReach - 1.0f)
		{
			ChaseHeading = Direct;
			ChaseSideHold = 0.0f;
		}
		else
		{
			static constexpr float Angles[] = {29.0f,-29.0f,53.0f,-53.0f,79.0f,-79.0f,
				108.0f,-108.0f,142.0f,-142.0f,180.0f};
			float BestScore = -1000.0f;
			FVector Best = FVector::ZeroVector;
			int32 BestSide = 0;
			for (float Angle : Angles)
			{
				const FVector Candidate = Direct.RotateAngleAxis(Angle, FVector::UpVector);
				const float Free = Clearance(Candidate, Reach);
				if (Free <= 0.0f) { continue; }
				const int32 Side = Angle > 0.0f ? 1 : -1;
				float Score = 2.45f * Free / Reach + 0.86f * FMath::Cos(FMath::DegreesToRadians(Angle))
					+ 0.24f * FVector::DotProduct(Candidate, ChaseHeading);
				if (ChaseSideHold > 0.0f) { Score += Side == ChaseSide ? 0.46f : -0.22f; }
				if (ChaseRecoverRemaining > 0.0f && FMath::Abs(Angle) < 70.0f) { Score -= 1.25f; }
				if (Score > BestScore) { BestScore = Score; Best = Candidate; BestSide = Side; }
			}
			ChaseHeading = Best;
			if (BestSide != 0 && ChaseSideHold <= 0.0f)
			{
				ChaseSide = BestSide;
				ChaseSideHold = 0.74f;
			}
		}
	}
	if (!ChaseHeading.IsNearlyZero()) { AddMovementInput(ChaseHeading, 1.0f); }
}


void AEnemyCharacter::UpdateWander(float DeltaSeconds)
{
	UCharacterMovementComponent* MoveComp = GetCharacterMovement();
	if (!MoveComp)
	{
		return;
	}

	MoveComp->MaxWalkSpeed = WanderSpeed;

	// Пауза перед выбором следующей точки
	if (WanderPauseRemaining > 0.0f)
	{
		WanderPauseRemaining -= DeltaSeconds;
		return;
	}

	if (!bHasWanderTarget || FVector::Dist2D(GetActorLocation(), WanderTarget) < 70.0f)
	{
		PickWanderTarget();
	}

	MoveTowards(WanderTarget, WanderSpeed);
}

void AEnemyCharacter::PickWanderTarget()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	const float Angle = FMath::FRandRange(0.0f, 2.0f * PI);
	const float Radius = FMath::FRandRange(WanderRadius * 0.25f, WanderRadius);

	FVector Candidate = HomeLocation + FVector(FMath::Cos(Angle) * Radius, FMath::Sin(Angle) * Radius, 0.0f);

	// Ставим точку на пол
	FHitResult GroundHit;
	FCollisionQueryParams QueryParams(FName(TEXT("EnemyWanderTrace")), false, this);
	QueryParams.AddIgnoredActor(this);

	if (World->LineTraceSingleByChannel(GroundHit,
		Candidate + FVector(0.0f, 0.0f, 600.0f),
		Candidate - FVector(0.0f, 0.0f, 600.0f),
		ECC_Visibility, QueryParams))
	{
		Candidate.Z = GroundHit.ImpactPoint.Z + 75.0f;
	}
	else
	{
		Candidate.Z = GetActorLocation().Z;
	}

	WanderTarget = Candidate;
	bHasWanderTarget = true;
	WanderPauseRemaining = FMath::FRandRange(1.0f, 3.0f);
}

void AEnemyCharacter::TryAttack(ABearOrManCharacter* Player)
{
	UWorld* World = GetWorld();
	if (!World || !Player)
	{
		return;
	}

	// Медленно доворачиваемся на игрока, чтобы удар было видно
	FVector ToPlayer = Player->GetActorLocation() - GetActorLocation();
	ToPlayer.Z = 0.0f;

	if (!ToPlayer.IsNearlyZero())
	{
		const FRotator TargetRotation(0.0f, ToPlayer.Rotation().Yaw, 0.0f);
		SetActorRotation(FMath::RInterpTo(GetActorRotation(), TargetRotation, World->GetDeltaSeconds(), 10.0f));
	}

	const float Now = World->GetTimeSeconds();
	if (Now < NextAttackTime)
	{
		return;
	}

	NextAttackTime = Now + AttackInterval;

	UGameplayStatics::ApplyDamage(Player, AttackDamage, GetController(), this, UDamageType::StaticClass());
}

float AEnemyCharacter::GetHealthPercent() const
{
	return MaxHealth > 0.0f ? FMath::Clamp(Health / MaxHealth, 0.0f, 1.0f) : 0.0f;
}

FVector AEnemyCharacter::GetHealthBarWorldLocation() const
{
	return GetActorLocation() + FVector(0.0f, 0.0f, HealthBarHeightOffset);
}

float AEnemyCharacter::TakeDamage(float DamageAmount, FDamageEvent const& DamageEvent,
	AController* EventInstigator, AActor* DamageCauser)
{
	Super::TakeDamage(DamageAmount, DamageEvent, EventInstigator, DamageCauser);

	if (DamageAmount <= 0.0f || Health <= 0.0f)
	{
		return 0.0f;
	}

	Health = FMath::Max(0.f, Health - DamageAmount);

	// Красная вспышка — видно, что попадание засчитано
	DamageFlashRemaining = 0.15f;
	UpdateDamageFlash(0.0f);

	// От боли сразу бросается на обидчика
	bHasWanderTarget = false;
	State = bPassiveBear ? EEnemyState::Wander : EEnemyState::Chase;

	if (Health <= 0.0f)
	{
		HandleDeath();
	}

	return DamageAmount;
}

void AEnemyCharacter::HandleDeath() { Destroy(); }
