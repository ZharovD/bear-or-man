// Copyright Epic Games, Inc. All Rights Reserved.

#include "TargetDummy.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"

ATargetDummy::ATargetDummy()
{
	PrimaryActorTick.bCanEverTick = false;

	MaxHealth = 100.0f;
	Health = MaxHealth;
	DynamicMaterial = nullptr;

	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	RootComponent = Mesh;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	if (CubeFinder.Succeeded())
	{
		Mesh->SetStaticMesh(CubeFinder.Object);
	}

	// Красим мишень сами: у дефолтного куба шахматный технический материал
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> MaterialFinder(
		TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	if (MaterialFinder.Succeeded())
	{
		Mesh->SetMaterial(0, MaterialFinder.Object);
	}

	// Мишень 60 x 60 x 140 см
	Mesh->SetRelativeScale3D(FVector(0.6f, 0.6f, 1.4f));
	Mesh->SetCollisionProfileName(TEXT("BlockAll"));
	Mesh->SetGenerateOverlapEvents(false);
}

void ATargetDummy::BeginPlay()
{
	Super::BeginPlay();

	Health = MaxHealth;

	if (UMaterialInstanceDynamic* Material = Mesh->CreateAndSetMaterialInstanceDynamic(0))
	{
		DynamicMaterial = Material;
		UpdateColor();
	}
}

void ATargetDummy::UpdateColor()
{
	if (!DynamicMaterial)
	{
		return;
	}

	const float HealthRatio = MaxHealth > 0.0f ? FMath::Clamp(Health / MaxHealth, 0.0f, 1.0f) : 0.0f;
	const FLinearColor Color = FLinearColor::LerpUsingHSV(FLinearColor::Red, FLinearColor::Green, HealthRatio);
	DynamicMaterial->SetVectorParameterValue(TEXT("Color"), Color);
}

float ATargetDummy::TakeDamage(float DamageAmount, FDamageEvent const& DamageEvent,
	AController* EventInstigator, AActor* DamageCauser)
{
	Super::TakeDamage(DamageAmount, DamageEvent, EventInstigator, DamageCauser);

	if (Health <= 0.0f)
	{
		return 0.0f;
	}

	Health -= DamageAmount;
	UpdateColor();

	if (Health <= 0.0f)
	{
		Destroy();
	}

	return DamageAmount;
}
