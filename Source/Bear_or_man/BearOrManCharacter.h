// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "TimerManager.h"
#include "RavenForestAudio.h"
#include "RavenEscapeObjective.h"
#include "BearOrManCharacter.generated.h"

class UCameraComponent;
class UStaticMeshComponent;
class USceneComponent;
class UInventoryComponent;
class URavenStageComponent;
class AHoldableActor;
class AForestGenerator;

/**
 * Персонаж от первого лица:
 * ходьба (WASD), обзор (мышь), прыжок (Space), спринт (Left Shift, удерживать),
 * руки от первого лица и взаимодействие с предметами (E — взять/бросить, ЛКМ — кинуть).
 */
UCLASS()
class BEAR_OR_MAN_API ABearOrManCharacter : public ACharacter
{
	GENERATED_BODY()

public:
	ABearOrManCharacter();

	virtual void Tick(float DeltaSeconds) override;
    virtual void Landed(const FHitResult& Hit) override;
    virtual void CalcCamera(float DeltaTime, FMinimalViewInfo& OutResult) override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    bool IsEscapeLoopActive() const;
    void GetEscapeJournalLines(TArray<FString>& Out) const;
    FString GetEscapePrompt() const;
    bool HasEscapeWinMessage() const;

	/** Камера от первого лица */
	UFUNCTION(BlueprintPure, Category = "Camera")
	UCameraComponent* GetFirstPersonCamera() const { return FirstPersonCamera; }

	/** Бежит ли персонаж прямо сейчас */
	UFUNCTION(BlueprintPure, Category = "Movement")
	bool IsSprinting() const { return bIsSprinting; }

	/** Держит ли персонаж предмет (не оружие) в руках */
	UFUNCTION(BlueprintPure, Category = "Interaction")
	bool IsHoldingObject() const;

	/** Инвентарь оружия и предметов */
	UInventoryComponent* GetInventory() const { return Inventory; }

	/** Этапы игры (текущий этап, параметры спавна врагов, ручное переключение) */
	UFUNCTION(BlueprintPure, Category = "Stages")
	URavenStageComponent* GetStages() const { return StageComponent; }

	/** Точка крепления оружия в руках */
	USceneComponent* GetWeaponPoint() const { return WeaponPoint; }

	/** Точка, к которой крепится предмет в руках */
	USceneComponent* GetHoldPoint() const { return HoldPoint; }

	/** Предмет из инвентаря, который сейчас в руках (nullptr, если в руках оружие или пусто) */
	AHoldableActor* GetHeldHoldable() const;

	/** Добавить импульс отдачи (градусы). Камера плавно уходит и возвращается. */
	void AddWeaponRecoil(float PitchDegrees, float YawDegrees);

	// --- Здоровье и страх ---

	UFUNCTION(BlueprintPure, Category = "Survival")
	float GetHealth() const { return Health; }

	UFUNCTION(BlueprintPure, Category = "Survival")
	float GetMaxHealth() const { return MaxHealth; }

	/** 0…1 для шкалы */
	UFUNCTION(BlueprintPure, Category = "Survival")
	float GetHealthPercent() const;

	UFUNCTION(BlueprintPure, Category = "Survival")
	float GetFear() const { return Fear; }

	UFUNCTION(BlueprintPure, Category = "Survival")
	float GetMaxFear() const { return MaxFear; }

	/** 0…1 для шкалы */
	UFUNCTION(BlueprintPure, Category = "Survival")
	float GetFearPercent() const;

	UFUNCTION(BlueprintCallable, Category = "Survival")
	void AddFear(float Amount);

	UFUNCTION(BlueprintCallable, Category = "Survival")
	void AddHealth(float Amount);

	/** Вызывается оружием на каждый выстрел — стрельба пугает персонажа */
	void NotifyWeaponFired();

	virtual float TakeDamage(float DamageAmount, struct FDamageEvent const& DamageEvent,
		class AController* EventInstigator, AActor* DamageCauser) override;

	/** Ищет предмет в пределах GrabRange по направлению взгляда (используется HUD и захватом) */
	AHoldableActor* FindHoldableInReach() const;

	/** То же, что нажатие E в игре (BindAction "Interact" -> ToggleGrab); используется QA-фикстурами подбора */
	void InteractGrab();

protected:
	virtual void BeginPlay() override;

	// --- Компоненты ---

	/** Камера от первого лица, прикреплена к капсуле на уровне глаз */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Camera")
	UCameraComponent* FirstPersonCamera;

	/** Корень рук: покачивается при ходьбе и поднимается, когда персонаж что-то держит */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "First Person|Arms")
	USceneComponent* ArmsRoot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "First Person|Arms")
	UStaticMeshComponent* LeftArm;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "First Person|Arms")
	UStaticMeshComponent* RightArm;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "First Person|Arms")
	UStaticMeshComponent* LeftHand;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "First Person|Arms")
	UStaticMeshComponent* RightHand;

	/** Точка, к которой крепится взятый предмет */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "First Person|Interaction")
	USceneComponent* HoldPoint;

	/** Точка крепления оружия в руках */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "First Person|Weapon")
	USceneComponent* WeaponPoint;

	/** Инвентарь на 10 ячеек */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Inventory")
	UInventoryComponent* Inventory;

	/** Этапы игры: список этапов, текущий этап, авто-переключение по времени */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Stages")
	URavenStageComponent* StageComponent;

	// --- Настройки движения (можно менять в конструкторе / Blueprint) ---

	/** Обычная скорость ходьбы, см/с */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Movement|Tuning", meta = (ClampMin = "0.0"))
	float WalkSpeed;

	/** Скорость спринта, см/с */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Movement|Tuning", meta = (ClampMin = "0.0"))
	float SprintSpeed;

	/** Начальная скорость прыжка, см/с */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Movement|Tuning", meta = (ClampMin = "0.0"))
	float JumpZVelocity;

	/** Управление в воздухе: 0 — нет, 1 — полное */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Movement|Tuning", meta = (ClampMin = "0.0", ClampMax = "1.0"))
	float AirControl;

	// --- Настройки камеры ---

	/** Угол обзора в обычном состоянии */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera|Tuning", meta = (ClampMin = "10.0", ClampMax = "170.0"))
	float BaseFOV;

	/** Угол обзора при спринте (лёгкий эффект ускорения) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera|Tuning", meta = (ClampMin = "10.0", ClampMax = "170.0"))
	float SprintFOV;

	/** Скорость сглаживания изменения FOV */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera|Tuning", meta = (ClampMin = "0.0"))
	float FOVInterpSpeed;

	// --- Отдача камеры (пружина: плавный подброс и возврат) ---

	/** Жёсткость пружины отдачи: больше — быстрее подброс и возврат */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera|Recoil", meta = (ClampMin = "1.0"))
	float RecoilSpringStiffness;

	/** Затухание пружины: обычно около 2 * sqrt(Жёсткость) — без раскачки */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera|Recoil", meta = (ClampMin = "0.0"))
	float RecoilSpringDamping;

	/** Насколько градус отдачи оружия превращается в скорость замаха камеры */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera|Recoil", meta = (ClampMin = "0.1"))
	float RecoilKickScale;

	/** Максимальное отклонение камеры от отдачи, градусы */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera|Recoil", meta = (ClampMin = "0.0"))
	float RecoilMaxOffset;

	// --- Здоровье (шкала слева) ---

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival|Health", meta = (ClampMin = "1.0"))
	float MaxHealth;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Survival|Health")
	float Health;

	// --- Страх (шкала справа) ---

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival|Fear", meta = (ClampMin = "1.0"))
	float MaxFear;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Survival|Fear")
	float Fear;

	/** Насколько страх растёт сам по себе каждую секунду */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival|Fear", meta = (ClampMin = "0.0"))
	float FearPerSecond;

	/** Сколько сигарет дать персонажу на старте (если bStartWithCigarettes) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival|Fear", meta = (ClampMin = "0"))
	int32 StartingCigarettes;

	// --- Стартовая выкладка (что лежит в инвентаре на старте) ---
	// Сейчас в руках только телефон; оружие, сигареты и фонарик остаются в игре
	// (классы и логика не удалены) и включаются этими флагами.

	/** Выдавать оружие на старте (пистолет, автомат, дробовик, снайперка) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Start")
	bool bStartWithWeapons;

	/** Выдавать сигареты на старте (в количестве StartingCigarettes) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Start")
	bool bStartWithCigarettes;

	/** Выдавать фонарик на старте */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Start")
	bool bStartWithFlashlight;

	/** Выдавать телефон на старте (открывается по ПКМ в руках) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Start")
	bool bStartWithPhone;

	/** Сколько страха добавляет единица полученного урона */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival|Fear", meta = (ClampMin = "0.0"))
	float FearPerDamage;

	/** Сколько страха добавляет каждый выстрел */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival|Fear", meta = (ClampMin = "0.0"))
	float FearPerShot;

	/** При каком страхе (доля от максимума) начинается паника и уходит здоровье */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival|Fear", meta = (ClampMin = "0.0", ClampMax = "1.0"))
	float PanicFearThreshold;

	/** Сколько здоровья в секунду отнимает паника */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Survival|Fear", meta = (ClampMin = "0.0"))
	float PanicDamagePerSecond;

	// --- Настройки взаимодействия ---

	/** Дальность захвата предметов, см */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Interaction|Tuning", meta = (ClampMin = "50.0"))
	float GrabRange;

	/** Спавнить тестовые кубы рядом с игроком при старте (для проверки захвата) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Interaction|Debug")
	bool bSpawnTestPickups;

	/** Спавнить тестовые мишени для проверки стрельбы */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Interaction|Debug")
	bool bSpawnTestTargets;

	/** Спавнить первых врагов вокруг игрока */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Interaction|Debug")
	bool bSpawnTestEnemies;

private:
	/** Применяет настройки скорости/прыжка к CharacterMovement */
	void ApplyMovementSettings();

	/** Красит процедурные руки (заглушка вместо настоящей модели) */
	void ApplyArmsMaterials();

	/** Покачивание рук при ходьбе и поза удержания предмета */
	void UpdateArms(float DeltaSeconds);

	/** Пружина отдачи: подброс камеры и плавный возврат */
	void UpdateRecoil(float DeltaSeconds);
    float LandingFeedbackTime = 0.0f;
    float LandingFeedbackStrength = 0.0f;

	/** Страх: спад, паника, реакция на здоровье */
	void UpdateFear(float DeltaSeconds);
    bool HasWorkingFlashlightForFear() const;
#if !UE_BUILD_SHIPPING
    void UpdateFearLightQA(float DeltaSeconds,float FearBefore,bool bWorking);
    struct FFearLightQAState
    {
        int32 Phase=-1, LightSlot=INDEX_NONE, EmptySlot=INDEX_NONE, Samples=0, InitialItemCount=0;
        double Elapsed=0.0, FearDelta=0.0;
        float InitialHealth=0.f;
    } FearLightQA;
#endif

	/** Возрождение на PlayerStart после смерти */
	void Respawn();

	/** Спавнит несколько тестовых предметов перед игроком */
	void SpawnTestPickups();

	/** Спавнит тестовые мишени перед игроком */
	void SpawnTestTargets();

	/** Спавнит врагов в случайных точках вокруг игрока */
	void SpawnTestEnemies();
    bool SpawnHumanEnemy(int32 Variant,float Near,float Far,bool bInitial=false);
    bool SpawnPassiveBear(float Near,float Far);
    void MaintainHumanEnemies();
    FTimerHandle HumanSpawnTimer;

	// --- Обработчики ввода ---

	/** Движение вперёд/назад (W/S) */
	void MoveForward(float Value);

	/** Движение влево/вправо (A/D) */
	void MoveRight(float Value);

	/** Нажали Shift — включаем спринт */
	void StartSprint();

	/** Отпустили Shift — выключаем спринт */
	void StopSprint();

	/** E: подобрать предмет в инвентарь */
	void ToggleGrab();

	/** Q: выбросить предмет из рук */
	void DropItem();

	/** Выбрасывает текущий предмет из инвентаря (ячейка не переключается) */
	void DropCurrentItem();

	// --- Оружие ---

	/** Начало стрельбы (ЛКМ) */
	void StartFire();

	/** Конец стрельбы */
	void StopFire();

	/** Перезарядка (R) */
	void ReloadWeapon();

	/** Фонарик в руках: включить/выключить (F или ЛКМ) */
	void ToggleFlashlight();

	/** Телефон в руках: открыть/закрыть экран (ПКМ) */
	void TogglePhone();

	/** Прокрутка колеса мыши для смены ячейки */
	void CycleSlot(float Value);

	/** Выбрать ячейку инвентаря по индексу */
	void SelectInventorySlot(int32 Index);

	// Клавиши 1-9 и 0
	void SelectSlot1();
	void SelectSlot2();
	void SelectSlot3();
	void SelectSlot4();
	void SelectSlot5();
	void SelectSlot6();
	void SelectSlot7();
	void SelectSlot8();
	void SelectSlot9();
	void SelectSlot0();

	/** Идёт ли спринт прямо сейчас */
	bool bIsSprinting;

	/** Фаза покачивания рук */
    void UpdateStepFeedback(float DeltaSeconds);
    FVector LastStepPosition = FVector::ZeroVector;
    float StepPhase = 0.0f;
    float StepWeight = 0.0f;
    float StepDip = 0.0f;
    float StepSide = 0.0f;
    bool bStepSampleReady = false;
    RavenForestAudio::FState HorrorAudio;
    void UpdateEscapeLoop(float DeltaSeconds);
    void ToggleEscapeJournal();
    bool TryEscapeInteract();
    void RefreshEscapeHint();
    RavenEscape::FSession EscapeSession;
    TWeakObjectPtr<AForestGenerator> EscapeForest;
    FString EscapePrompt;
    double NextEscapePromptCheck=0.0;
    double NextEscapeHintRefresh=0.0;
#if !UE_BUILD_SHIPPING
    void UpdateEscapeRouteQA(float DeltaSeconds);
    void UpdateEscapeStateQA();
    struct FEscapeStateQA
    {
        int32 Stage=0;
        bool bDone=false;
        double Since=0.0;
        RavenEscape::FTarget Target;
    } EscapeStateQA;
    struct FEscapeRouteQA
    {
        bool bStarted=false,bDone=false;
        double Start=0.0,NextSteer=0.0,BestSince=0.0,AimSince=-1.0;
        double BestDistance=BIG_NUMBER,Travel=0.0;
        FVector Last=FVector::ZeroVector,Direction=FVector::ZeroVector;
        RavenEscape::EPhase LastPhase=RavenEscape::EPhase::Free;
        TSet<FIntPoint> Tiles;
    } EscapeRouteQA;
#endif
#if !UE_BUILD_SHIPPING
    // Opt-in motion fixture only: no production actor/timer or persistent input.
    void UpdateDirectionalSprintQA();
    struct FDirectionalSprintQAState
    {
        int32 Stage=0, Phase=0, Samples=0, BadGround=0;
        double StageStart=0.0, StableSince=-1.0;
        float SpeedMin=0.f, SpeedMax=0.f, CapMin=0.f, CapMax=0.f;
        float DotSum=0.f, DriveTravel=0.f;
        FVector Start=FVector::ZeroVector, Lane=FVector::ZeroVector;
        FVector ReleasePosition=FVector::ZeroVector;
    } MotionQA;
#endif

	/** Чтобы колесо мыши не переключало несколько ячеек за один щелчок */
	float LastSlotCycleTime;

	/** Текущее отклонение камеры от отдачи (градусы) */
	float RecoilPitchOffset;
	float RecoilYawOffset;

	/** Скорости пружины отдачи */
	float RecoilPitchVelocity;
	float RecoilYawVelocity;
};
