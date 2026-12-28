// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "HoldableActor.h"
#include "RavenPhone.generated.h"

class UStaticMeshComponent;
class UPointLightComponent;
class UMaterialInstanceDynamic;
class URavenPhoneWidget;

/**
 * Телефон — предмет инвентаря в отдельном слоте.
 * Лежит в мире как физический предмет (E — подобрать, Q — выбросить).
 * В руках: ПКМ — открыть/закрыть интерфейс телефона перед глазами.
 * Экран собирается кодом (URavenPhoneWidget), без бинарных UMG-ассетов.
 */
UCLASS()
class BEAR_OR_MAN_API ARavenPhone : public AHoldableActor
{
	GENERATED_BODY()

public:
	ARavenPhone();

	virtual void BeginPlay() override;
	virtual void OnEquipped(ABearOrManCharacter* NewCharacter) override;
	virtual void OnUnequipped() override;
	virtual void DropIntoWorld(const FVector& ThrowVelocity) override;
	virtual void Tick(float DeltaSeconds) override;

	/** Открыть/закрыть экран */
	void Toggle();
	void SetOpen(bool bNewOpen);

	UFUNCTION(BlueprintPure, Category = "Phone")
	bool IsOpen() const { return bIsOpen; }

protected:
	/** Светящаяся панель экрана (лицевая сторона корпуса) */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Phone")
	TObjectPtr<UStaticMeshComponent> ScreenMesh;

	/** Слабый холодный свет от экрана — чтобы телефон в руке читался в темноте */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Phone")
	TObjectPtr<UPointLightComponent> ScreenGlow;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> ScreenMaterial;

	/** UI телефона; создаётся один раз и переиспользуется */
	UPROPERTY(Transient)
	TObjectPtr<URavenPhoneWidget> PhoneUI;

private:
	bool bIsOpen = false;

	// Поза в руках: закрытый / открытый экран
	FTransform GripRest = FTransform::Identity;
	FTransform GripOpen = FTransform::Identity;
	float HeldTime = 0.0f;
	float StepPhase = 0.0f;
	float GaitBlend = 0.0f;
};
