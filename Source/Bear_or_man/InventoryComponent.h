// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Firearm.h"
#include "InventoryComponent.generated.h"

class ABearOrManCharacter;

/** Одна ячейка инвентаря: оружие или обычный предмет */
USTRUCT(BlueprintType)
struct FInventorySlot
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Inventory")
	AInventoryItem* Item;

	/** Сколько таких предметов в ячейке (оружие всегда 1) */
	UPROPERTY(BlueprintReadOnly, Category = "Inventory")
	int32 Count;

	FInventorySlot()
		: Item(nullptr)
		, Count(0)
	{
	}
};

/**
 * Инвентарь на 10 ячеек (по умолчанию).
 * Хранит заспавненные экземпляры предметов, чтобы у каждого сохранялось состояние
 * (патроны у оружия, сам предмет у подобранного куба).
 */
UCLASS(ClassGroup = (BearOrMan), meta = (BlueprintSpawnableComponent))
class BEAR_OR_MAN_API UInventoryComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UInventoryComponent();

	virtual void BeginPlay() override;

	/** Сколько ячеек создавать */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Inventory")
	int32 SlotCount;

	/** С чем персонаж начинает игру */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Inventory")
	TArray<TSubclassOf<AInventoryItem>> StartingItems;

	/** Создать новый предмет и положить его в первую свободную ячейку */
	UFUNCTION(BlueprintCallable, Category = "Inventory")
	bool AddItem(TSubclassOf<AInventoryItem> ItemClass);

	/** Положить уже существующий предмет из мира в первую свободную ячейку */
	UFUNCTION(BlueprintCallable, Category = "Inventory")
	bool AddItemInstance(AInventoryItem* Item);

	/**
	 * Достать один предмет из выбранной ячейки, чтобы выбросить его в мир.
	 * Если в стопке их несколько — создаётся новый экземпляр, стопка остаётся в руках.
	 * Ячейка при этом не переключается.
	 */
	UFUNCTION(BlueprintCallable, Category = "Inventory")
	AInventoryItem* TakeOneFromSelectedSlot();

	/**
	 * Израсходовать Amount предметов из выбранной ячейки (например, сигареты).
	 * Если стопка опустела — ячейка очищается, предмет уничтожается, руки пустеют.
	 */
	UFUNCTION(BlueprintCallable, Category = "Inventory")
	bool ConsumeSelectedItem(int32 Amount = 1);

	/** Сколько предметов в выбранной ячейке */
	UFUNCTION(BlueprintPure, Category = "Inventory")
	int32 GetSelectedSlotCount() const;

	/** Выбрать ячейку (пустая ячейка = пустые руки) */
	UFUNCTION(BlueprintCallable, Category = "Inventory")
	bool SelectSlot(int32 Index);

	UFUNCTION(BlueprintCallable, Category = "Inventory")
	void NextSlot();

	UFUNCTION(BlueprintCallable, Category = "Inventory")
	void PreviousSlot();

	/** Что сейчас в руках (оружие или предмет) */
	UFUNCTION(BlueprintPure, Category = "Inventory")
	AInventoryItem* GetCurrentItem() const { return CurrentItem; }

	/** Текущее оружие в руках (nullptr, если в руках не оружие) */
	UFUNCTION(BlueprintPure, Category = "Inventory")
	AFirearm* GetCurrentFirearm() const;

	UFUNCTION(BlueprintPure, Category = "Inventory")
	int32 GetSelectedSlot() const { return SelectedSlot; }

	/** Есть ли в инвентаре предмет указанного класса */
	UFUNCTION(BlueprintPure, Category = "Inventory")
	bool HasItemOfClass(TSubclassOf<AInventoryItem> ItemClass) const;

	/** Первая свободная ячейка или INDEX_NONE */
	UFUNCTION(BlueprintPure, Category = "Inventory")
	int32 FindFreeSlot() const;

	UFUNCTION(BlueprintPure, Category = "Inventory")
	bool HasFreeSlot() const { return FindFreeSlot() != INDEX_NONE; }

	/** Для HUD: все ячейки */
	const TArray<FInventorySlot>& GetSlots() const { return Slots; }

protected:
	void InitializeInventory();

	ABearOrManCharacter* GetOwningCharacter() const;

	UPROPERTY(BlueprintReadOnly, Category = "Inventory")
	TArray<FInventorySlot> Slots;

	UPROPERTY(BlueprintReadOnly, Category = "Inventory")
	int32 SelectedSlot;

	UPROPERTY(BlueprintReadOnly, Category = "Inventory")
	AInventoryItem* CurrentItem;
};
