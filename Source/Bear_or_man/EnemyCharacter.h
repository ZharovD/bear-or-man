// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "EnemyCharacter.generated.h"

class ABearOrManCharacter;
class UStaticMeshComponent;
class UBoxComponent;
class UMaterialInstanceDynamic;
class USkeletalMesh;
class UBlendSpace;

/** Что враг делает прямо сейчас */
UENUM(BlueprintType)
enum class EEnemyState : uint8
{
	Wander	UMETA(DisplayName = "Бродит"),
	Chase	UMETA(DisplayName = "Преследует"),
	Attack	UMETA(DisplayName = "Атакует"),
    Dead UMETA(DisplayName = "Dead")
};

/**
 * Первый враг: бродит по площадке, при подходе игрока в радиус агра бросается в погоню,
 * а вплотную бьёт с заданным интервалом.
 * AI работает без AIController: движение напрямую через CharacterMovement.
 */
UCLASS()
class BEAR_OR_MAN_API AEnemyCharacter : public ACharacter
{
	GENERATED_BODY()

public:
	AEnemyCharacter();
    void SetPassiveBear(bool bPassive);
    bool IsPassiveBear() const { return bPassiveBear; }

	/** Все зарегистрированные в мире враги (weak-ссылки; невалидные записи чистятся при обращении) */
	static const TArray<TWeakObjectPtr<AEnemyCharacter>>& GetAllEnemies();

	virtual void Tick(float DeltaSeconds) override;

	virtual float TakeDamage(float DamageAmount, struct FDamageEvent const& DamageEvent,
		class AController* EventInstigator, AActor* DamageCauser) override;

	UFUNCTION(BlueprintPure, Category = "Enemy")
	EEnemyState GetState() const { return State; }

	UFUNCTION(BlueprintPure, Category = "Enemy")
	float GetHealthPercent() const;

	/** Точка над головой, где HUD рисует полоску здоровья */
	UFUNCTION(BlueprintPure, Category = "Enemy")
	FVector GetHealthBarWorldLocation() const;

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	/** Локальный игрок из кэша (не ищем pawn каждый Tick) */
	ABearOrManCharacter* GetCachedPlayer();

	/** Дальние спокойные NPC обновляют перемещение реже (0 — каждый кадр) */
	void UpdateMoveTickInterval(float DistanceToPlayer);

	/** Блуждание: выбор точки и движение к ней */
	void UpdateWander(float DeltaSeconds);

	/** Идти к точке (направление через AddMovementInput) */
	void MoveTowards(const FVector& TargetLocation, float Speed);

	/** Случайная точка в радиусе блуждания с посадкой на пол */
	void PickWanderTarget();

	/** Повернуться к игроку и ударить, если откат прошёл */
	virtual void TryAttack(ABearOrManCharacter* Player);
    virtual void HandleDeath();
    virtual bool CanDetectPlayer(const ABearOrManCharacter* Player) const { return true; }
    /** Начинать ли погоню из состояния Wander (по умолчанию — по зрению в пределах AggroRadius) */
    virtual bool ShouldStartChase(ABearOrManCharacter* Player, float Distance) const;
    /** Продолжать ли погоню, когда игрок дальше DeaggroRadius (по умолчанию — нет) */
    virtual bool ShouldKeepChase(ABearOrManCharacter* Player, float Distance) const { return false; }
    /** Погоня/атака закончились, враг вернулся в Wander */
    virtual void OnChaseEnded() {}
    // Optional human-only anticipation; passive bear returns before this hook.
    virtual bool HoldBeforeChase(ABearOrManCharacter* Player,float Distance,float DeltaSeconds) { return false; }

	void ApplyEnemyMaterials();

	/** Подсветка при попадании: кратко краснеет и возвращает цвет */
	void UpdateDamageFlash(float DeltaSeconds);

	// --- Компоненты ---

	/** Хитбокс для выстрелов: только трассировка, движению не мешает */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Enemy|Components")
	UBoxComponent* Hitbox;

	/** Модель медведя */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Enemy|Components")
	UStaticMeshComponent* BearMesh;

	// --- Характеристики ---

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Enemy|Stats", meta = (ClampMin = "1.0"))
	float MaxHealth;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Enemy|Stats")
	float Health;

	/** Радиус блуждания вокруг точки появления, см */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Enemy|Movement", meta = (ClampMin = "0.0"))
	float WanderRadius;

	/** Скорость спокойного блуждания, см/с */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Enemy|Movement", meta = (ClampMin = "0.0"))
	float WanderSpeed;

	/** Скорость погони, см/с */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Enemy|Movement", meta = (ClampMin = "0.0"))
	float ChaseSpeed;

	/** С этого расстояния враг замечает игрока, см */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Enemy|Movement", meta = (ClampMin = "0.0"))
	float AggroRadius;

	/** Дальше этого расстояния враг теряет игрока, см */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Enemy|Movement", meta = (ClampMin = "0.0"))
	float DeaggroRadius;

	/** С этого расстояния враг бьёт, см */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Enemy|Combat", meta = (ClampMin = "0.0"))
	float AttackRange;

	/** Пауза между ударами, сек */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Enemy|Combat", meta = (ClampMin = "0.1"))
	float AttackInterval;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Enemy|Combat", meta = (ClampMin = "0.0"))
	float AttackDamage;

	/** Высота полоски здоровья над точкой центра врага, см */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Enemy|Stats")
	float HealthBarHeightOffset;

	// --- Состояние ---

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Enemy")
	EEnemyState State;

	float NextAttackTime;
	float WanderPauseRemaining;
	FVector HomeLocation;
	FVector WanderTarget;
	bool bHasWanderTarget;

	/** Материалы для подсветки попадания */
	UPROPERTY(Transient)
	TArray<UMaterialInstanceDynamic*> PartMaterials;

	UPROPERTY(Transient)
	TArray<FLinearColor> PartBaseColors;

    // DD: optional non-colliding cosmetic rig for the passive bear only.
    UPROPERTY()
    TObjectPtr<USkeletalMesh> PassiveVisualMeshDD = nullptr;
    UPROPERTY()
    TObjectPtr<UBlendSpace> PassiveVisualBlendDD = nullptr;
    bool bPassiveVisualDD = false;
    float PassiveVisualSpeedDD = 0.f;
    float NextPassiveVisualQA = 0.f;
    void ActivatePassiveVisualDD();
    void UpdatePassiveVisualDD(float DeltaSeconds);

	void MoveChase(const ABearOrManCharacter* Player, float DeltaSeconds);
	FVector ChaseHeading = FVector::ZeroVector;
	FVector LastChaseProbe = FVector::ZeroVector;
	float ChaseProbeRemaining = 0.0f;
	float ChaseSideHold = 0.0f;
	float ChaseStall = 0.0f;
	float ChaseRecoverRemaining = 0.0f;
	int32 ChaseSide = 0;
	bool bChaseProbed = false;
	float DamageFlashRemaining;
    bool bPassiveBear = false;
    float PassiveWanderBlockedTime = 0.f;

	/** Кэш локального игрока и проверки достижимости удара (дорогие проверки не каждый кадр) */
	TWeakObjectPtr<ABearOrManCharacter> CachedPlayer;
	double NextPlayerLookupTime = 0.0;
	bool bReachableCached = false;
	double NextReachCheckTime = 0.0;
	float AppliedMoveTickInterval = 0.0f;
};
