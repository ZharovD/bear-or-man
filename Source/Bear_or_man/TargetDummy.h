// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TargetDummy.generated.h"

class UStaticMeshComponent;
class UMaterialInstanceDynamic;

/**
 * Тестовая мишень: куб с запасом здоровья.
 * Меняет цвет по мере получения урона и исчезает, когда здоровье кончилось.
 */
UCLASS()
class BEAR_OR_MAN_API ATargetDummy : public AActor
{
	GENERATED_BODY()

public:
	ATargetDummy();

	virtual float TakeDamage(float DamageAmount, struct FDamageEvent const& DamageEvent,
		class AController* EventInstigator, AActor* DamageCauser) override;

	UFUNCTION(BlueprintPure, Category = "Target")
	float GetHealth() const { return Health; }

protected:
	virtual void BeginPlay() override;

	void UpdateColor();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Target")
	UStaticMeshComponent* Mesh;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Target", meta = (ClampMin = "1.0"))
	float MaxHealth;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Target")
	float Health;

	UPROPERTY(Transient)
	UMaterialInstanceDynamic* DynamicMaterial;
};
