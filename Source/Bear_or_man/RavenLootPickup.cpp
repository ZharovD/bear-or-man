// Copyright Epic Games, Inc. All Rights Reserved.

#include "RavenLootPickup.h"

#include "BearOrManCharacter.h"
#include "InventoryComponent.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

ARavenLootPickup::ARavenLootPickup()
{
	PrimaryActorTick.bCanEverTick = false;
	DisplayName = TEXT("Находка");
	ShortName = TEXT("?");
	IconColor = FLinearColor(0.85f, 0.82f, 0.7f);
	MaxStackSize = 1;

	// Это не физический предмет для переноски, а статичная находка: не падает, не толкает,
	// но ловит луч взгляда (ECC_Visibility), чтобы работали E и подсказка HUD.
	Mesh->SetSimulatePhysics(false);
	Mesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Mesh->SetCollisionObjectType(ECC_WorldDynamic);
	Mesh->SetCollisionResponseToAllChannels(ECR_Ignore);
	Mesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	Mesh->SetGenerateOverlapEvents(false);
	Mesh->SetCastShadow(false);
	Mesh->SetMobility(EComponentMobility::Movable);
	Mesh->SetRelativeLocation(FVector::ZeroVector);
	Mesh->SetRelativeRotation(FRotator::ZeroRotator);
}

void ARavenLootPickup::InitLoot(TSubclassOf<AInventoryItem> InItemClass, int32 InCount, bool bInCigarettePackVisual)
{
	GrantItemClass = InItemClass;
	GrantCount = FMath::Max(1, InCount);
	bCigarettePackVisual = bInCigarettePackVisual;
	// Визуал строится в BeginPlay; если объект уже в мире — перестроим сейчас.
	if (bVisualBuilt || HasActorBegunPlay())
	{
		BuildVisual();
	}
}

void ARavenLootPickup::BeginPlay()
{
	BuildVisual();
}

UStaticMeshComponent* ARavenLootPickup::AddPart(const TCHAR* Name, UStaticMesh* CubeMesh, const FVector& Offset,
	const FRotator& Rotation, const FVector& Scale, const FLinearColor& Color)
{
	UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this, Name);
	Part->SetupAttachment(Mesh);
	if (CubeMesh)
	{
		Part->SetStaticMesh(CubeMesh);
	}
	Part->SetMobility(EComponentMobility::Movable);
	Part->SetRelativeLocation(Offset);
	Part->SetRelativeRotation(Rotation);
	Part->SetRelativeScale3D(Scale);
	Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Part->SetGenerateOverlapEvents(false);
	Part->SetCastShadow(false);
	if (UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial")))
	{
		if (UMaterialInstanceDynamic* Material = UMaterialInstanceDynamic::Create(Base, this))
		{
			Material->SetVectorParameterValue(TEXT("Color"), Color);
			Part->SetMaterial(0, Material);
		}
	}
	Part->RegisterComponent();
	return Part;
}

void ARavenLootPickup::BuildVisual()
{
	if (bVisualBuilt)
	{
		return;
	}
	UStaticMesh* CubeMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	if (!CubeMesh)
	{
		return;
	}
	bVisualBuilt = true;
	Mesh->SetStaticMesh(CubeMesh);

	UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	auto Paint = [this, Base](UStaticMeshComponent* Part, const FLinearColor& Color)
	{
		if (!Part || !Base) return;
		if (UMaterialInstanceDynamic* Material = UMaterialInstanceDynamic::Create(Base, this))
		{
			Material->SetVectorParameterValue(TEXT("Color"), Color);
			Part->SetMaterial(0, Material);
		}
	};

	if (bCigarettePackVisual)
	{
		// Пачка сигарет: 9 x 6 x 2 см, светлая с красной полосой
		DisplayName = TEXT("Пачка сигарет");
		ShortName = TEXT("СИГ");
		Mesh->SetRelativeScale3D(FVector(0.09f, 0.06f, 0.022f));
		Paint(Mesh, FLinearColor(0.86f, 0.84f, 0.78f));
		// Полоса на пачке (дочерний куб в системе координат корня; по высоте — на всю пачку)
		AddPart(TEXT("PackBand"), CubeMesh, FVector(0.0f, 0.0f, 0.0f), FRotator::ZeroRotator,
			FVector(1.03f, 1.03f, 1.02f), FLinearColor(0.55f, 0.08f, 0.06f));
	}
	else
	{
		// Дробовик: длинный ствол, приклад и цевьё (лежит горизонтально, вдоль локальной X)
		DisplayName = TEXT("Дробовик");
		ShortName = TEXT("ДРБ");
		Mesh->SetRelativeScale3D(FVector(0.78f, 0.028f, 0.030f));
		Paint(Mesh, FLinearColor(0.055f, 0.06f, 0.068f));
		// Приклад (дерево) — сзади ствола
		AddPart(TEXT("Stock"), CubeMesh, FVector(-64.0f, 0.0f, -4.0f), FRotator(0.0f, 0.0f, 0.0f),
			FVector(0.36f, 1.75f, 2.35f), FLinearColor(0.26f, 0.145f, 0.07f));
		// Цевьё (дерево) — под стволом (смещение в локальных единицах корня: -90 * 0.030 = -2.7 см)
		AddPart(TEXT("Pump"), CubeMesh, FVector(10.0f, 0.0f, -90.0f), FRotator::ZeroRotator,
			FVector(0.24f, 1.5f, 1.35f), FLinearColor(0.20f, 0.11f, 0.055f));
		// Затвор/коробка — сверху у приклада (+45 * 0.030 = +1.35 см)
		AddPart(TEXT("Receiver"), CubeMesh, FVector(-26.0f, 0.0f, 45.0f), FRotator::ZeroRotator,
			FVector(0.18f, 1.25f, 1.35f), FLinearColor(0.075f, 0.08f, 0.09f));
	}
}

void ARavenLootPickup::Collect(ABearOrManCharacter* Character)
{
	if (!Character)
	{
		return;
	}
	UInventoryComponent* Inventory = Character->GetInventory();
	if (!Inventory || !GrantItemClass)
	{
		return;
	}
	int32 Added = 0;
	for (int32 Index = 0; Index < GrantCount; ++Index)
	{
		if (Inventory->AddItem(GrantItemClass))
		{
			++Added;
		}
	}
	UE_LOG(LogTemp, Display, TEXT("RAVEN_LOOT collected=%s count=%d added=%d"), *GrantItemClass->GetName(), GrantCount, Added);
	Destroy();
}

ARavenHunterShotgun::ARavenHunterShotgun()
{
	// Больше патронов, чем у обычного дробовика (24): 60 в запасе + 6 в магазине.
	StartingReserveAmmo = RavenHunterShotgunReserveAmmo;
}
