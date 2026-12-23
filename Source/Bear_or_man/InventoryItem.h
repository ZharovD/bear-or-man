// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "InventoryItem.generated.h"

class ABearOrManCharacter;

/**
 * Базовый предмет инвентаря.
 * Наследники: AFirearm (оружие) и AHoldableActor (физические предметы вроде кубов).
 * Оружие и предметы лежат в одних и тех же 10 ячейках.
 */
UCLASS(Abstract, Blueprintable)
class BEAR_OR_MAN_API AInventoryItem : public AActor
{
	GENERATED_BODY()

public:
	AInventoryItem();

	/** Предмет взяли в руки (выбрали его ячейку) */
	virtual void OnEquipped(ABearOrManCharacter* NewCharacter);

	/** Предмет убрали в инвентарь: он остаётся в ячейке, но не в руках */
	virtual void OnUnequipped();

	/** Это оружие? Тогда ЛКМ стреляет, R перезаряжает */
	UFUNCTION(BlueprintPure, Category = "Item")
	virtual bool IsFirearm() const { return false; }

	UFUNCTION(BlueprintPure, Category = "Item")
	const FString& GetDisplayName() const { return DisplayName; }

	/** Короткое имя для ячейки инвентаря */
	UFUNCTION(BlueprintPure, Category = "Item")
	const FString& GetShortName() const { return ShortName; }

	/** Цвет плашки предмета в ячейке инвентаря */
	UFUNCTION(BlueprintPure, Category = "Item")
	FLinearColor GetIconColor() const { return IconColor; }

	UFUNCTION(BlueprintPure, Category = "Item")
	ABearOrManCharacter* GetOwningCharacter() const { return OwningCharacter; }

	/** Сколько таких предметов помещается в одну ячейку */
	UFUNCTION(BlueprintPure, Category = "Item")
	int32 GetMaxStackSize() const { return MaxStackSize; }

	/** Можно ли сложить этот предмет в стопку с другим */
	UFUNCTION(BlueprintPure, Category = "Item")
	bool CanStackWith(const AInventoryItem* Other) const;

protected:
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Item")
	FString DisplayName;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Item")
	FString ShortName;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Item")
	FLinearColor IconColor;

	/** 1 — не стакается (оружие), больше — одинаковые предметы складываются в стопку */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Item", meta = (ClampMin = "1"))
	int32 MaxStackSize;

	/** Персонаж, который носит этот предмет */
	UPROPERTY(Transient)
	ABearOrManCharacter* OwningCharacter;
};
