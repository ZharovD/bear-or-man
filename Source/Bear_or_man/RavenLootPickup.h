// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "HoldableActor.h"
#include "WeaponTypes.h"
#include "RavenLootPickup.generated.h"

/**
 * Подбираемая находка в мире (пачка сигарет, дробовик и т.п.).
 * Внешне — предмет на полу/столе; подбирается на E как обычный предмет,
 * но не кладётся в слот, а сразу выдаёт содержимое в инвентарь и исчезает.
 * Наследник AHoldableActor, чтобы работали существующий поиск в радиусе и подсказка HUD.
 */
UCLASS()
class BEAR_OR_MAN_API ARavenLootPickup : public AHoldableActor
{
	GENERATED_BODY()

public:
	ARavenLootPickup();

	virtual void BeginPlay() override;

	/** Задать, что выдаётся при подборе (вызывать сразу после SpawnActor / до FinishSpawning) */
	void InitLoot(TSubclassOf<AInventoryItem> InItemClass, int32 InCount, bool bInCigarettePackVisual);

	/** Забрать содержимое в инвентарь персонажа и уничтожить объект */
	void Collect(ABearOrManCharacter* Character);

	UFUNCTION(BlueprintPure, Category = "Loot")
	bool IsCigarettePack() const { return bCigarettePackVisual; }

protected:
	UPROPERTY(EditAnywhere, Category = "Loot")
	TSubclassOf<AInventoryItem> GrantItemClass;

	UPROPERTY(EditAnywhere, Category = "Loot", meta = (ClampMin = "1"))
	int32 GrantCount = 1;

	/** true — визуал пачки сигарет, false — визуал дробовика */
	UPROPERTY(EditAnywhere, Category = "Loot")
	bool bCigarettePackVisual = false;

private:
	void BuildVisual();
	UStaticMeshComponent* AddPart(const TCHAR* Name, UStaticMesh* CubeMesh, const FVector& Offset,
		const FRotator& Rotation, const FVector& Scale, const FLinearColor& Color);

	bool bVisualBuilt = false;
};

/**
 * Дробовик из домика охотника: тот же AShotgun, но с большим запасом патронов
 * (60 в запасе + 6 в магазине вместо 24 + 6 у обычного).
 */
UCLASS()
class BEAR_OR_MAN_API ARavenHunterShotgun : public AShotgun
{
	GENERATED_BODY()

public:
	ARavenHunterShotgun();
};

/** Запас патронов дробовика из домика (в дополнение к магазину) — для логов и проверок */
constexpr int32 RavenHunterShotgunReserveAmmo = 60;
