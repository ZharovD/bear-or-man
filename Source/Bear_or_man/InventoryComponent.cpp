// Copyright Epic Games, Inc. All Rights Reserved.

#include "InventoryComponent.h"

#include "BearOrManCharacter.h"
#include "Engine/World.h"

UInventoryComponent::UInventoryComponent()
{
	PrimaryComponentTick.bCanEverTick = false;

	SlotCount = 10;
	SelectedSlot = INDEX_NONE;
	CurrentItem = nullptr;
}

void UInventoryComponent::BeginPlay()
{
	Super::BeginPlay();

	InitializeInventory();
}

void UInventoryComponent::InitializeInventory()
{
	Slots.Empty();
	Slots.SetNum(FMath::Max(SlotCount, 1));

	SelectedSlot = INDEX_NONE;
	CurrentItem = nullptr;

	for (const TSubclassOf<AInventoryItem>& ItemClass : StartingItems)
	{
		if (ItemClass)
		{
			AddItem(ItemClass);
		}
	}

	if (Slots.Num() > 0)
	{
		SelectSlot(0);
	}
}

ABearOrManCharacter* UInventoryComponent::GetOwningCharacter() const
{
	return Cast<ABearOrManCharacter>(GetOwner());
}

bool UInventoryComponent::HasItemOfClass(TSubclassOf<AInventoryItem> ItemClass) const
{
	if (!ItemClass)
	{
		return false;
	}

	for (const FInventorySlot& Slot : Slots)
	{
		if (Slot.Item && Slot.Item->IsA(ItemClass))
		{
			return true;
		}
	}

	return false;
}

int32 UInventoryComponent::FindFreeSlot() const
{
	for (int32 Index = 0; Index < Slots.Num(); ++Index)
	{
		if (!Slots[Index].Item)
		{
			return Index;
		}
	}

	return INDEX_NONE;
}

AFirearm* UInventoryComponent::GetCurrentFirearm() const
{
	return Cast<AFirearm>(CurrentItem);
}

bool UInventoryComponent::AddItem(TSubclassOf<AInventoryItem> ItemClass)
{
	ABearOrManCharacter* Character = GetOwningCharacter();
	UWorld* World = GetWorld();

	if (!Character || !World || !ItemClass)
	{
		return false;
	}

	if (Slots.Num() == 0)
	{
		Slots.SetNum(FMath::Max(SlotCount, 1));
	}

	FActorSpawnParameters SpawnParams;
	SpawnParams.Owner = Character;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	AInventoryItem* Item = World->SpawnActor<AInventoryItem>(ItemClass, Character->GetActorLocation(), Character->GetActorRotation(), SpawnParams);
	if (!Item)
	{
		return false;
	}

	return AddItemInstance(Item);
}

bool UInventoryComponent::AddItemInstance(AInventoryItem* Item)
{
	if (!Item)
	{
		return false;
	}

	ABearOrManCharacter* Character = GetOwningCharacter();
	if (!Character)
	{
		return false;
	}

	if (Slots.Num() == 0)
	{
		Slots.SetNum(FMath::Max(SlotCount, 1));
	}

	// Сначала пробуем доложить в существующую стопку одинаковых предметов
	for (FInventorySlot& Slot : Slots)
	{
		if (Slot.Item
			&& Slot.Item->CanStackWith(Item)
			&& Slot.Count < Slot.Item->GetMaxStackSize())
		{
			++Slot.Count;
			Item->Destroy();
			return true;
		}
	}

	const int32 FreeIndex = FindFreeSlot();
	if (FreeIndex == INDEX_NONE)
	{
		return false;
	}

	Item->SetOwner(Character);
	Slots[FreeIndex].Item = Item;
	Slots[FreeIndex].Count = 1;

	// Сразу берём подобранное в руки
	return SelectSlot(FreeIndex);
}

bool UInventoryComponent::SelectSlot(int32 Index)
{
	if (!Slots.IsValidIndex(Index))
	{
		return false;
	}

	ABearOrManCharacter* Character = GetOwningCharacter();
	if (!Character)
	{
		return false;
	}

	// Эта ячейка уже выбрана и предмет в руках
	if (SelectedSlot == Index && CurrentItem)
	{
		return true;
	}

	if (CurrentItem)
	{
		CurrentItem->OnUnequipped();
		CurrentItem = nullptr;
	}

	SelectedSlot = Index;

	if (Slots[Index].Item)
	{
		CurrentItem = Slots[Index].Item;
		CurrentItem->OnEquipped(Character);
	}

	return true;
}

AInventoryItem* UInventoryComponent::TakeOneFromSelectedSlot()
{
	if (!Slots.IsValidIndex(SelectedSlot))
	{
		return nullptr;
	}

	FInventorySlot& Slot = Slots[SelectedSlot];
	if (!Slot.Item)
	{
		return nullptr;
	}

	// В стопке несколько — отдаём новый экземпляр, а стопка остаётся в руках
	if (Slot.Count > 1)
	{
		ABearOrManCharacter* Character = GetOwningCharacter();
		UWorld* World = GetWorld();
		if (!Character || !World)
		{
			return nullptr;
		}

		--Slot.Count;

		FActorSpawnParameters SpawnParams;
		SpawnParams.Owner = Character;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

		return World->SpawnActor<AInventoryItem>(Slot.Item->GetClass(),
			Character->GetActorLocation(), Character->GetActorRotation(), SpawnParams);
	}

	// Последний экземпляр: ячейка пустеет, руки тоже (без переключения на другие слоты)
	AInventoryItem* Item = Slot.Item;

	if (CurrentItem == Item)
	{
		CurrentItem->OnUnequipped();
		CurrentItem = nullptr;
	}

	Slot.Item = nullptr;
	Slot.Count = 0;

	return Item;
}

bool UInventoryComponent::ConsumeSelectedItem(int32 Amount)
{
	if (Amount <= 0 || !Slots.IsValidIndex(SelectedSlot))
	{
		return false;
	}

	FInventorySlot& Slot = Slots[SelectedSlot];
	if (!Slot.Item)
	{
		return false;
	}

	Slot.Count = FMath::Max(0, Slot.Count - Amount);
	if (Slot.Count > 0)
	{
		return true;
	}

	// Стопка закончилась: ячейка пустеет, предмет уничтожается, руки свободны
	AInventoryItem* Item = Slot.Item;
	if (CurrentItem == Item)
	{
		CurrentItem->OnUnequipped();
		CurrentItem = nullptr;
	}

	Slot.Item = nullptr;
	Item->Destroy();
	return true;
}

int32 UInventoryComponent::GetSelectedSlotCount() const
{
	return Slots.IsValidIndex(SelectedSlot) ? Slots[SelectedSlot].Count : 0;
}

void UInventoryComponent::NextSlot()
{
	if (Slots.Num() == 0)
	{
		return;
	}

	// Пустые ячейки пропускаем: колесо мыши листает только занятые
	const int32 StartIndex = SelectedSlot >= 0 ? SelectedSlot : -1;
	for (int32 Step = 1; Step <= Slots.Num(); ++Step)
	{
		const int32 Candidate = (StartIndex + Step + Slots.Num()) % Slots.Num();
		if (Candidate == SelectedSlot)
		{
			continue;
		}

		if (Slots[Candidate].Item)
		{
			SelectSlot(Candidate);
			return;
		}
	}
}

void UInventoryComponent::PreviousSlot()
{
	if (Slots.Num() == 0)
	{
		return;
	}

	const int32 StartIndex = SelectedSlot >= 0 ? SelectedSlot : Slots.Num();
	for (int32 Step = 1; Step <= Slots.Num(); ++Step)
	{
		const int32 Candidate = (StartIndex - Step + Slots.Num() * 2) % Slots.Num();
		if (Candidate == SelectedSlot)
		{
			continue;
		}

		if (Slots[Candidate].Item)
		{
			SelectSlot(Candidate);
			return;
		}
	}
}
