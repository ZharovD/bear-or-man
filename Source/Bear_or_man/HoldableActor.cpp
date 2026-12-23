// Copyright Epic Games, Inc. All Rights Reserved.

#include "HoldableActor.h"

#include "BearOrManCharacter.h"

#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/ConstructorHelpers.h"

AHoldableActor::AHoldableActor()
{
	PrimaryActorTick.bCanEverTick = false;
	bIsHeld = false;

	DisplayName = TEXT("Тестовый куб");
	ShortName = TEXT("КУБ");
	IconColor = FLinearColor(0.85f, 0.45f, 0.15f);
	MaxStackSize = 10;

	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	RootComponent = Mesh;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	if (CubeFinder.Succeeded())
	{
		Mesh->SetStaticMesh(CubeFinder.Object);
	}

	Mesh->SetRelativeScale3D(FVector(0.2f)); // куб 20 x 20 x 20 см
	Mesh->SetCollisionProfileName(TEXT("PhysicsActor"));
	Mesh->SetSimulatePhysics(true);
	Mesh->SetLinearDamping(0.2f);
	Mesh->SetAngularDamping(0.5f);
}

void AHoldableActor::BeginPlay()
{
	Super::BeginPlay();

	// Разные цвета, чтобы тестовые кубы было проще различать
	if (UMaterialInstanceDynamic* Material = Mesh->CreateAndSetMaterialInstanceDynamic(0))
	{
		Material->SetVectorParameterValue(TEXT("Color"), FLinearColor::MakeRandomColor());
	}
}

void AHoldableActor::OnEquipped(ABearOrManCharacter* NewCharacter)
{
	Super::OnEquipped(NewCharacter);

	if (!NewCharacter)
	{
		return;
	}

	bIsHeld = true;

	// В руках: физика и столкновения выключены, предмет жёстко следует за камерой
	Mesh->SetSimulatePhysics(false);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	if (USceneComponent* HoldPoint = NewCharacter->GetHoldPoint())
	{
		AttachToComponent(HoldPoint, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
	}
}

void AHoldableActor::OnUnequipped()
{
	// Предмет остаётся в ячейке инвентаря: прячем, физику не включаем
	bIsHeld = false;
	Mesh->SetSimulatePhysics(false);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	Super::OnUnequipped();
}

void AHoldableActor::DropIntoWorld(const FVector& ThrowVelocity)
{
	bIsHeld = false;

	DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	SetActorHiddenInGame(false);

	Mesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	Mesh->SetSimulatePhysics(true);

	if (!ThrowVelocity.IsNearlyZero())
	{
		// bVelChange = true — задаём скорость напрямую, независимо от массы
		Mesh->AddImpulse(ThrowVelocity, NAME_None, true);
	}
}
