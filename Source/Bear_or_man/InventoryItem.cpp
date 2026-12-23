// Copyright Epic Games, Inc. All Rights Reserved.

#include "InventoryItem.h"

#include "BearOrManCharacter.h"

AInventoryItem::AInventoryItem()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;

	DisplayName = TEXT("Предмет");
	ShortName = TEXT("?");
	IconColor = FLinearColor(0.55f, 0.55f, 0.60f, 1.0f);
	MaxStackSize = 1;
	OwningCharacter = nullptr;
}

bool AInventoryItem::CanStackWith(const AInventoryItem* Other) const
{
	return Other
		&& Other != this
		&& Other->GetClass() == GetClass()
		&& GetMaxStackSize() > 1;
}

void AInventoryItem::OnEquipped(ABearOrManCharacter* NewCharacter)
{
	OwningCharacter = NewCharacter;
	SetOwner(NewCharacter);

	SetActorHiddenInGame(false);
}

void AInventoryItem::OnUnequipped()
{
	SetActorHiddenInGame(true);
}
