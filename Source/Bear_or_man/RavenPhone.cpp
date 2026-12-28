// Copyright Epic Games, Inc. All Rights Reserved.

#include "RavenPhone.h"
#include "RavenPhoneWidget.h"
#include "BearOrManCharacter.h"

#include "Blueprint/UserWidget.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"

ARavenPhone::ARavenPhone()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;

	DisplayName = TEXT("Телефон");
	ShortName = TEXT("ТЕЛ");
	IconColor = FLinearColor(0.42f, 0.80f, 0.92f);
	MaxStackSize = 1;
	bIsOpen = false;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	UStaticMesh* CubeMesh = CubeFinder.Succeeded() ? CubeFinder.Object : nullptr;
	if (CubeMesh)
	{
		Mesh->SetStaticMesh(CubeMesh);
	}
	// Корпус: 15.5 см в высоту (Z), 7.4 см в ширину (Y), 0.9 см толщиной (X).
	// Актор-телефон масштабируется этой величиной (куб движка 100 см -> 0.9 x 7.4 x 15.5 см).
	// ВАЖНО: SetActorRelativeTransform задаёт и масштаб корня, поэтому он передаётся в GripRest/GripOpen.
	const FVector BodyScale(0.009f, 0.074f, 0.155f);
	Mesh->SetRelativeScale3D(BodyScale);
	Mesh->SetCastShadow(false);

	// Экран на лицевой стороне (нормаль — к игроку, то есть в -X).
	ScreenMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ScreenMesh"));
	ScreenMesh->SetupAttachment(Mesh);
	if (CubeMesh)
	{
		ScreenMesh->SetStaticMesh(CubeMesh);
	}
	// Локальные единицы родителя = 0.009/0.074/0.155 см.
	ScreenMesh->SetRelativeLocation(FVector(-52.0f, 0.0f, 0.0f));
	ScreenMesh->SetRelativeScale3D(FVector(0.055f, 0.86f, 0.87f));
	ScreenMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	ScreenMesh->SetGenerateOverlapEvents(false);
	ScreenMesh->SetCastShadow(false);

	// Слабый свет от экрана: маленький радиус, без теней, в обычной игре не виден,
	// пока телефон не в руках (включается в SetOpen/OnEquipped).
	ScreenGlow = CreateDefaultSubobject<UPointLightComponent>(TEXT("ScreenGlow"));
	ScreenGlow->SetupAttachment(Mesh);
	ScreenGlow->SetRelativeLocation(FVector(-92.0f, 0.0f, 0.0f));
	ScreenGlow->SetMobility(EComponentMobility::Movable);
	ScreenGlow->SetIntensityUnits(ELightUnits::Candelas);
	ScreenGlow->SetIntensity(0.09f);
	ScreenGlow->SetAttenuationRadius(60.0f);
	ScreenGlow->SetLightColor(FLinearColor(0.48f, 0.72f, 1.0f));
	ScreenGlow->SetCastShadows(false);
	ScreenGlow->SetVisibility(false);
}

void ARavenPhone::BeginPlay()
{
	// AHoldableActor::BeginPlay красит корпус случайным цветом — здесь своя палитра
	UMaterialInterface* BaseMaterial = LoadObject<UMaterialInterface>(nullptr,
		TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));

	if (BaseMaterial)
	{
		if (UMaterialInstanceDynamic* Body = UMaterialInstanceDynamic::Create(BaseMaterial, this))
		{
			Body->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.10f, 0.11f, 0.13f));
			Mesh->SetMaterial(0, Body);
		}
		ScreenMaterial = UMaterialInstanceDynamic::Create(BaseMaterial, this);
		if (ScreenMaterial)
		{
			ScreenMaterial->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.20f, 0.32f, 0.40f));
			ScreenMesh->SetMaterial(0, ScreenMaterial);
		}
	}
}

void ARavenPhone::OnEquipped(ABearOrManCharacter* NewCharacter)
{
	AHoldableActor::OnEquipped(NewCharacter);
	if (!NewCharacter)
	{
		return;
	}

	// Закрытый телефон виден в правой руке внизу кадра; при открытии 3D-модель уходит
	// из кадра, а перед лицом появляется полноэкранный интерфейс телефона (URavenPhoneWidget).
	// Координаты — относительно HoldPoint (камера + (52, 0, -13) см).
	const FVector BodyScale(0.009f, 0.074f, 0.155f);
	GripRest = FTransform(FRotator(-18.0f, 12.0f, 5.0f), FVector(-10.0f, 12.0f, 0.0f), BodyScale);
	GripOpen = FTransform(FRotator(-10.0f, 0.0f, 0.0f), FVector(-12.0f, 2.0f, -30.0f), BodyScale);

	HeldTime = StepPhase = GaitBlend = 0.0f;
	SetOpen(false);
	SetActorRelativeTransform(GripRest);
	SetActorTickEnabled(true);
}

void ARavenPhone::OnUnequipped()
{
	SetOpen(false);
	if (ScreenGlow)
	{
		ScreenGlow->SetVisibility(false);
	}
	SetActorTickEnabled(false);
	Super::OnUnequipped();
}

void ARavenPhone::DropIntoWorld(const FVector& ThrowVelocity)
{
	SetOpen(false);
	if (ScreenGlow)
	{
		ScreenGlow->SetVisibility(false);
	}
	SetActorTickEnabled(false);
	Super::DropIntoWorld(ThrowVelocity);
}

void ARavenPhone::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const ABearOrManCharacter* Holder = GetOwningCharacter();
	if (!Holder || !IsHeld() || !Holder->IsLocallyControlled())
	{
		return;
	}
	// Мягкое дыхание и покачивание походки; открыт — чуть стабильнее (его читают).
	const UCharacterMovementComponent* Move = Holder->GetCharacterMovement();
	const float Speed = static_cast<float>(Holder->GetVelocity().Size2D());
	const bool bStepping = Move && Move->IsMovingOnGround() && Speed > 22.0f;
	const float Weight = bStepping ? FMath::Clamp(Speed / 430.0f, 0.0f, 1.0f) : 0.0f;
	HeldTime += DeltaSeconds;
	GaitBlend = FMath::FInterpTo(GaitBlend, Weight, DeltaSeconds, 6.0f);
	if (bStepping)
	{
		StepPhase = FMath::Fmod(StepPhase + Speed * DeltaSeconds * static_cast<float>(2.0 * PI / 150.0), static_cast<float>(2.0 * PI));
	}
	const float Breath = FMath::Sin(HeldTime * 1.5f);
	const float Side = FMath::Sin(StepPhase) * GaitBlend;
	const float Rise = FMath::Sin(2.0f * StepPhase - 0.4f) * GaitBlend;
	const float Steady = bIsOpen ? 0.35f : 1.0f;
	const FVector Drift(-0.30f * GaitBlend * Steady, 0.45f * Side * Steady, -0.18f * Steady + (0.55f * Rise + 0.10f * Breath) * Steady);
	const FRotator Angle((0.30f * Rise + 0.12f * Breath) * Steady, (0.30f * Side) * Steady, (-0.55f * Side) * Steady);
	const FTransform& Base = bIsOpen ? GripOpen : GripRest;
	SetActorRelativeTransform(FTransform(Base.Rotator() + Angle, Base.GetLocation() + Drift, Base.GetScale3D()));
}

void ARavenPhone::Toggle()
{
	SetOpen(!bIsOpen);
}

void ARavenPhone::SetOpen(bool bNewOpen)
{
	bIsOpen = bNewOpen;
	UE_LOG(LogTemp, Display, TEXT("RAVEN_PHONE open=%d"), bIsOpen ? 1 : 0);

	if (ScreenGlow)
	{
		ScreenGlow->SetVisibility(!bIsOpen && IsHeld());
	}

	if (ScreenMaterial)
	{
		ScreenMaterial->SetVectorParameterValue(TEXT("Color"),
			bIsOpen ? FLinearColor(0.30f, 0.55f, 0.70f) : FLinearColor(0.20f, 0.32f, 0.40f));
	}

	UWorld* World = GetWorld();
	if (bIsOpen && IsHeld())
	{
		if (!PhoneUI && World)
		{
			PhoneUI = CreateWidget<URavenPhoneWidget>(World, URavenPhoneWidget::StaticClass());
			if (PhoneUI)
			{
				// Клики/колесо должны и дальше доходить до игры
				PhoneUI->SetVisibility(ESlateVisibility::HitTestInvisible);
			}
		}
		if (PhoneUI && !PhoneUI->IsInViewport())
		{
			PhoneUI->AddToViewport(20);
		}
		if (GetRootComponent())
		{
			SetActorRelativeTransform(GripOpen);
		}
	}
	else
	{
		if (PhoneUI)
		{
			PhoneUI->RemoveFromViewport();
		}
		if (IsHeld() && GetRootComponent())
		{
			SetActorRelativeTransform(GripRest);
		}
	}
}
