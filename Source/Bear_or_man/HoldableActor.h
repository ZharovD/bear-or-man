// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "InventoryItem.h"
#include "HoldableActor.generated.h"

class UStaticMeshComponent;

/**
 * Физический предмет, который можно подобрать.
 * Пока это простой куб: подбирается в инвентарь, в руках висит перед камерой,
 * E/LMB — выбросить обратно в мир.
 */
UCLASS()
class BEAR_OR_MAN_API AHoldableActor : public AInventoryItem
{
	GENERATED_BODY()

public:
	AHoldableActor();

	virtual void OnEquipped(ABearOrManCharacter* NewCharacter) override;
	virtual void OnUnequipped() override;

	/** Выбросить предмет в мир: включаем физику, возвращаем в сцену */
	virtual void DropIntoWorld(const FVector& ThrowVelocity);

	UFUNCTION(BlueprintPure, Category = "Hold")
	bool IsHeld() const { return bIsHeld; }

	UFUNCTION(BlueprintPure, Category = "Hold")
	UStaticMeshComponent* GetMeshComponent() const { return Mesh; }

protected:
	virtual void BeginPlay() override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Hold")
	UStaticMeshComponent* Mesh;

private:
	bool bIsHeld;
};
