// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "HoldableActor.h"
#include "WeaponTypes.h"
#include "RavenLootPickup.generated.h"

class AForestGenerator;

/**
 * Подбираемая находка в мире (пачка сигарет, дробовик, фонарик).
 * Внешне — предмет на полу/лавке; подбирается на E как обычный предмет,
 * но не кладётся в слот, а сразу выдаёт содержимое в инвентарь и исчезает с карты.
 * Наследник AHoldableActor, чтобы работали существующий поиск в радиусе и подсказка HUD.
 */
UCLASS()
class BEAR_OR_MAN_API ARavenLootPickup : public AHoldableActor
{
	GENERATED_BODY()

public:
	ARavenLootPickup();

	virtual void BeginPlay() override;

	/** Виды визуала находки */
	enum ELootVisual : uint8
	{
		CigarettePack = 0,
		HunterShotgun = 1,
		Flashlight = 2,
	};

	/** Задать, что выдаётся при подборе (вызывать до FinishSpawning) */
	void InitLoot(TSubclassOf<AInventoryItem> InItemClass, int32 InCount, uint8 InVisualKind, int32 InLootSlot, AForestGenerator* InQuestOwner);

	/** Забрать содержимое в инвентарь персонажа и уничтожить объект (если инвентарь принял предмет) */
	void Collect(ABearOrManCharacter* Character);

	UFUNCTION(BlueprintPure, Category = "Loot")
	bool IsCigarettePack() const { return VisualKind == CigarettePack; }

	UFUNCTION(BlueprintPure, Category = "Loot")
	uint8 GetVisualKind() const { return VisualKind; }

protected:
	UPROPERTY(EditAnywhere, Category = "Loot")
	TSubclassOf<AInventoryItem> GrantItemClass;

	UPROPERTY(EditAnywhere, Category = "Loot", meta = (ClampMin = "1"))
	int32 GrantCount = 1;

	/** Визуал: 0 — пачка сигарет, 1 — дробовик, 2 — фонарик */
	UPROPERTY(EditAnywhere, Category = "Loot")
	uint8 VisualKind = CigarettePack;

	/** Слот находки в домике охотника (чтобы подобранное не возрождалось при пересборке тайла) */
	int32 LootSlot = -1;
	TWeakObjectPtr<AForestGenerator> QuestOwner;

private:
	void BuildVisual();
	UStaticMeshComponent* AddPart(const TCHAR* Name, UStaticMesh* PartMesh, const FVector& Offset,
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
