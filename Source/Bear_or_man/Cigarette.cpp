// Copyright Epic Games, Inc. All Rights Reserved.

#include "Cigarette.h"

#include "BearOrManCharacter.h"
#include "InventoryComponent.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	// Цилиндр движка — 100 см в высоту и в диаметре.
	// Сигарета: ~8.5 см длиной, 1.4 см в диаметре.
	constexpr float BodyScaleXY = 0.007f;
	constexpr float BodyScaleZ = 0.045f;
}

ACigarette::ACigarette()
{
    DisplayName = TEXT("Сигареты");
    ShortName = TEXT("СИГ");
    IconColor = FLinearColor(0.93f, 0.88f, 0.78f);
    MaxStackSize = 20;

    FearRelief = 25.0f;
    UseCooldown = 0.4f;
    LastUseTime = -1000.0f;

    static ConstructorHelpers::FObjectFinder<UStaticMesh> CylinderFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
    UStaticMesh* CylinderMesh = CylinderFinder.Succeeded() ? CylinderFinder.Object : nullptr;

    if (CylinderMesh)
    {
        Mesh->SetStaticMesh(CylinderMesh);
    }
    Mesh->SetRelativeScale3D(FVector(BodyScaleXY, BodyScaleXY, BodyScaleZ));

    // Фильтр: нижняя часть сигареты (~2.5 см)
    FilterMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FilterMesh"));
    FilterMesh->SetupAttachment(Mesh);
    if (CylinderMesh)
    {
        FilterMesh->SetStaticMesh(CylinderMesh);
    }
    // Смещение и размер задаём в системе координат корпуса (он масштабирован)
    FilterMesh->SetRelativeLocation(FVector(0.0f, 0.0f, -35.0f));      // -3 см
    FilterMesh->SetRelativeScale3D(FVector(1.0f, 1.0f, 0.29f));         // ~1.3 см в длину
    FilterMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    FilterMesh->SetGenerateOverlapEvents(false);
    FilterMesh->SetCastShadow(false);
}

void ACigarette::BeginPlay()
{
    // AHoldableActor::BeginPlay красит корпус случайным цветом — здесь своя палитра
    UMaterialInterface* BaseMaterial = LoadObject<UMaterialInterface>(nullptr,
        TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));

    if (BaseMaterial)
    {
        auto Paint = [this, BaseMaterial](UStaticMeshComponent* Part, const FLinearColor& Color)
        {
            if (!Part)
            {
                return;
            }

            if (UMaterialInstanceDynamic* Material = UMaterialInstanceDynamic::Create(BaseMaterial, this))
            {
                Material->SetVectorParameterValue(TEXT("Color"), Color);
                Part->SetMaterial(0, Material);
            }
        };

        Paint(Mesh, FLinearColor(0.92f, 0.90f, 0.84f));       // бумага
        Paint(FilterMesh, FLinearColor(0.62f, 0.32f, 0.12f)); // фильтр
    }
}

void ACigarette::OnEquipped(ABearOrManCharacter* NewCharacter)
{
    AHoldableActor::OnEquipped(NewCharacter);

    if (!NewCharacter)
    {
        return;
    }

    LastUseTime = -1000.0f;

    // В руках: компактная сигарета в правом нижнем углу кадра (относительно HoldPoint).
    // Масштаб корня задаём явно: SetActorRelativeTransform перезаписывает и масштаб.
    SetActorRelativeTransform(FTransform(FRotator(-24.0f, 16.0f, 30.0f), FVector(-4.0f, 13.0f, -4.0f),
        FVector(BodyScaleXY, BodyScaleXY, BodyScaleZ)));
}

void ACigarette::Use()
{
    ABearOrManCharacter* Character = GetOwningCharacter();
    if (!Character || !IsHeld())
    {
        return;
    }

    UWorld* World = GetWorld();
    if (World && World->GetTimeSeconds() - LastUseTime < UseCooldown)
    {
        return;
    }
    if (World)
    {
        LastUseTime = World->GetTimeSeconds();
    }

    const float FearBefore = Character->GetFear();
    Character->AddFear(-FearRelief);

    UInventoryComponent* Inventory = Character->GetInventory();
    const int32 Left = Inventory ? FMath::Max(0, Inventory->GetSelectedSlotCount() - 1) : 0;
    UE_LOG(LogTemp, Display, TEXT("RAVEN_CIGARETTE used fear=%.1f->%.1f relief=%.1f left=%d"),
        FearBefore, Character->GetFear(), FearRelief, Left);

    if (Inventory)
    {
        // Последняя сигарета уничтожает сам предмет, поэтому это последнее действие в методе
        Inventory->ConsumeSelectedItem(1);
    }
}
