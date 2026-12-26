// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "HoldableActor.h"
#include "Flashlight.generated.h"

class UStaticMeshComponent;
class USpotLightComponent;
class UPointLightComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;

/**
 * Фонарик — предмет инвентаря.
 *
 * Лежит в мире как физический предмет, подбирается на E в любую свободную ячейку.
 * В руках висит слева от камеры и светит вперёд. F (или ЛКМ, когда он в руках) —
 * включить/выключить. При убирании в инвентарь и при выбрасывании свет гаснет.
 */
UCLASS()
class BEAR_OR_MAN_API AFlashlight : public AHoldableActor
{
	GENERATED_BODY()

public:
	AFlashlight();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void OnEquipped(ABearOrManCharacter* NewCharacter) override;
	virtual void OnUnequipped() override;
	virtual void DropIntoWorld(const FVector& ThrowVelocity) override;

	/** Переключить луч */
	void Toggle();

	void SetOn(bool bNewOn);

	UFUNCTION(BlueprintPure, Category = "Flashlight")
	bool IsOn() const { return bIsOn; }

    // Read-only actual held beam state, not a photometric exposure estimate.
    bool HasWorkingHeldBeam() const;

protected:
	/** Голова фонаря */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Flashlight")
	UStaticMeshComponent* HeadMesh;

	/** Стекло: меняет цвет при включении */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Flashlight")
	UStaticMeshComponent* LensMesh;

	/** Основной луч */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Flashlight")
	USpotLightComponent* BeamLight;

	/** Мягкая подсветка вокруг фонаря, чтобы рука не тонула в темноте */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Flashlight")
	UPointLightComponent* SpillLight;

	UPROPERTY(Transient)
	UMaterialInstanceDynamic* LensMaterial;

private:
    void ApplyNearBeamSoft(ABearOrManCharacter* Holder);
    void RestoreNearBeamSoft();
    void LogNearBeamState(const TCHAR* Phase) const;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> NearBeamAppliedMaterial;
    float OriginalNearBeamFade=100000.f;
    float OriginalNearBeamDisabled=.5f;
	bool bIsOn;
    float HeldTime = 0.0f;
    float StepPhase = 0.0f;
    float GaitBlend = 0.0f;
    FTransform GripRest;

	/** Масштаб корпуса (куб движка 100 см → 7 см) */
	static constexpr float BodyScale = 0.07f;
};
