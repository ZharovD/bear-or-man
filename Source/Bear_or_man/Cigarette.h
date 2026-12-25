// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "HoldableActor.h"
#include "Cigarette.generated.h"

class UStaticMeshComponent;

/**
 * Сигареты — предмет инвентаря (стопка).
 * Лежат в мире как физический предмет, подбираются на E в свободную ячейку.
 * В руках: ЛКМ — затянуться (тратит одну сигарету и снижает страх), Q — выбросить.
 */
UCLASS()
class BEAR_OR_MAN_API ACigarette : public AHoldableActor
{
	GENERATED_BODY()

public:
	ACigarette();

	virtual void BeginPlay() override;
	virtual void OnEquipped(ABearOrManCharacter* NewCharacter) override;

	/** Затянуться: снижает страх и расходует одну сигарету из стопки */
	void Use();

	UFUNCTION(BlueprintPure, Category = "Cigarette")
	float GetFearRelief() const { return FearRelief; }

protected:
	/** Фильтр сигареты (оранжевая часть у основания) */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Cigarette")
	UStaticMeshComponent* FilterMesh;

	/** Насколько снижается страх за одну затяжку */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cigarette", meta = (ClampMin = "0.0"))
	float FearRelief;

	/** Пауза между затяжками, сек */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Cigarette", meta = (ClampMin = "0.0"))
	float UseCooldown;

private:
	float LastUseTime;
};
