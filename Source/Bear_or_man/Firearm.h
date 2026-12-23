// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "InventoryItem.h"
#include "Firearm.generated.h"

class USceneComponent;
class UStaticMeshComponent;
class UPointLightComponent;
class USoundBase;
class UParticleSystem;

/** Режим стрельбы */
UENUM(BlueprintType)
enum class EFireMode : uint8
{
	Single		UMETA(DisplayName = "Одиночный"),
	Burst		UMETA(DisplayName = "Очередь"),
	Automatic	UMETA(DisplayName = "Автоматический")
};

/**
 * Базовый класс огнестрельного оружия (это предмет инвентаря).
 * Механика: магазин/запас патронов, перезарядка, режимы стрельбы,
 * разброс, отдача, hitscan-урон. Наследники задают только характеристики.
 */
UCLASS(Abstract)
class BEAR_OR_MAN_API AFirearm : public AInventoryItem
{
	GENERATED_BODY()

    UPROPERTY(Transient)
    TArray<TObjectPtr<USoundBase>> LocalShotSounds;

    UPROPERTY(Transient)
    TObjectPtr<UParticleSystem> ShotFlashFX;

    UPROPERTY(Transient)
    TObjectPtr<UParticleSystem> ShotSmokeFX;

    UPROPERTY(Transient)
    TObjectPtr<UParticleSystem> SurfaceImpactFX;

public:
	AFirearm();

	virtual void Tick(float DeltaSeconds) override;
	virtual void BeginPlay() override;

	virtual void OnEquipped(ABearOrManCharacter* NewCharacter) override;
	virtual void OnUnequipped() override;

	virtual bool IsFirearm() const override { return true; }

	void StartFire();
	void StopFire();
	void StartReload();

	UFUNCTION(BlueprintPure, Category = "Weapon")
	int32 GetAmmoInMagazine() const { return AmmoInMagazine; }

	UFUNCTION(BlueprintPure, Category = "Weapon")
	int32 GetReserveAmmo() const { return ReserveAmmo; }

	UFUNCTION(BlueprintPure, Category = "Weapon")
	int32 GetMagazineSize() const { return MagazineSize; }

	UFUNCTION(BlueprintPure, Category = "Weapon")
	bool IsReloading() const { return bIsReloading; }
    float GetReloadProgress() const;

	UFUNCTION(BlueprintPure, Category = "Weapon")
	EFireMode GetFireMode() const { return FireMode; }

protected:
	// --- Компоненты (процедурная заглушка вместо модели оружия) ---

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Weapon|Components")
	USceneComponent* WeaponRoot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Weapon|Components")
	UStaticMeshComponent* BodyMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Weapon|Components")
	UStaticMeshComponent* BarrelMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Weapon|Components")
	UStaticMeshComponent* GripMesh;

	/** Точка вылета: от неё рисуется трассер и вспышка */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Weapon|Components")
	USceneComponent* MuzzlePoint;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Weapon|Components")
	UPointLightComponent* MuzzleLight;

	/** Как оружие стоит в руках относительно WeaponPoint персонажа */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Weapon|View")
	FTransform HoldRelativeTransform;

	// --- Характеристики ---

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Weapon|Stats")
	EFireMode FireMode;

	/** Урон за одну дробинку */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Weapon|Stats", meta = (ClampMin = "0.0"))
	float Damage;

	/** Дальность трассировки, см */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Weapon|Stats", meta = (ClampMin = "100.0"))
	float Range;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Weapon|Stats", meta = (ClampMin = "1.0"))
	float RoundsPerMinute;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Weapon|Stats", meta = (ClampMin = "1"))
	int32 MagazineSize;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Weapon|Stats", meta = (ClampMin = "0"))
	int32 StartingReserveAmmo;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Weapon|Stats", meta = (ClampMin = "0.1"))
	float ReloadTime;

	/** Половина угла разброса в градусах */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Weapon|Stats", meta = (ClampMin = "0.0"))
	float SpreadDegrees;

	/** Количество дробинок за выстрел (дробовик > 1) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Weapon|Stats", meta = (ClampMin = "1"))
	int32 PelletsPerShot;

	/** Сколько выстрелов в очереди */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Weapon|Stats", meta = (ClampMin = "1"))
	int32 BurstCount;

	/** Подброс камеры вверх за выстрел, градусы */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Weapon|Stats")
	float RecoilPitch;

	/** Случайное горизонтальное отклонение, градусы */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Weapon|Stats")
	float RecoilYaw;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Weapon|Stats")
	FLinearColor WeaponColor;

	/** Рисовать отладочные трассеры (для теста, пока нет VFX) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Weapon|Debug")
	bool bDrawDebugTracers;

	// --- Внутренняя логика ---

	void TryFire();
	void FireShot();
	void FinishReload();
	void HideMuzzleFlash();

	/** Раскраска оружия: наследники могут подменить модель и палитру */
	virtual void ApplyWeaponMaterials();

	/** Раскрасить слоты меша по именам материалов (BasicShapeMaterial + цвет) */
	void ApplyMaterialPalette(UStaticMeshComponent* MeshComponent, const TMap<FName, FLinearColor>& Palette);

	int32 AmmoInMagazine;
	int32 ReserveAmmo;
	bool bIsReloading;
	bool bTriggerHeld;
	int32 BurstShotsRemaining;
	float NextFireTime;

	FTimerHandle ReloadTimerHandle;
	UPROPERTY()
    TObjectPtr<USceneComponent> ViewmodelPivot;
    float VisualKickRemaining = 0.0f;
    float VisualEmptyRemaining = 0.0f;
    bool bVisualFeedbackActive = false;

    FTimerHandle MuzzleFlashTimerHandle;
};
