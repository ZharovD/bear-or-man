// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "RavenStages.generated.h"

/**
 * Описание одного этапа игры.
 * Список этапов задаётся в одном месте — RavenStages::MakeDefaultStages() (RavenStages.cpp):
 * количество этапов, их длительности и параметры врагов можно менять свободно.
 */
USTRUCT(BlueprintType)
struct FRavenStageDef
{
	GENERATED_BODY()

	/** Название этапа (для логов и будущего UI) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stage")
	FString Title;

	/** Через сколько секунд автоматически перейти к следующему этапу. 0 — не переключать по времени (этап держится, пока его не сменят вручную/по событию). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stage", meta = (ClampMin = "0.0"))
	float DurationSeconds = 0.0f;

	/** Сколько людей-врагов появляется при входе в этап (вне поля зрения игрока) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stage|Enemies", meta = (ClampMin = "0"))
	int32 InitialHumans = 0;

	/** Сколько людей-врагов держим рядом с игроком (в радиусе 48 м) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stage|Enemies", meta = (ClampMin = "0"))
	int32 TargetNearHumans = 0;

	/** Максимум одновременно живых людей-врагов */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stage|Enemies", meta = (ClampMin = "0"))
	int32 MaxAliveHumans = 0;

	/** Минимальная пауза между попытками подспавна, сек */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stage|Enemies", meta = (ClampMin = "0.5"))
	float MinSpawnInterval = 25.0f;

	/** Максимальная пауза между попытками подспавна, сек */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stage|Enemies", meta = (ClampMin = "0.5"))
	float MaxSpawnInterval = 45.0f;

	/** Шанс, что очередная попытка подспавна сработает (0..1). 1 — срабатывает всегда */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stage|Enemies", meta = (ClampMin = "0.0", ClampMax = "1.0"))
	float SpawnChance = 0.6f;

	/** Нужен ли на этом этапе пассивный медведь */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stage|Enemies")
	bool bPassiveBear = true;
};

namespace RavenStages
{
	/** Список этапов игры по умолчанию (единственное место, где он задаётся) */
	TArray<FRavenStageDef> MakeDefaultStages();

	/** Этап-заглушка для QA-режимов: сохраняет прежнее поведение (3 стартовых человека, 7 рядом / 10 всего, попытка раз в 4 с) */
	FRavenStageDef MakeLegacyQAStage();

	/** true, если в командной строке есть любой QA-флаг -Raven* (кроме служебного -RavenStage=) */
	bool HasQACommandLineFlags();
}

/**
 * Компонент этапов игры на персонаже: хранит список этапов, текущий этап,
 * автоматически переключает этапы по времени (если DurationSeconds > 0)
 * и выдаёт параметры спавна врагов для текущего этапа.
 */
UCLASS(ClassGroup = (BearOrMan), meta = (BlueprintSpawnableComponent))
class BEAR_OR_MAN_API URavenStageComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	URavenStageComponent();

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	/** Список этапов (заполняется в конструкторе из RavenStages::MakeDefaultStages) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stages")
	TArray<FRavenStageDef> Stages;

	/** Текущий этап (0-based) */
	UFUNCTION(BlueprintPure, Category = "Stages")
	int32 GetStageIndex() const { return CurrentStage; }

	/** Номер этапа для людей (1-based) */
	UFUNCTION(BlueprintPure, Category = "Stages")
	int32 GetStageNumber() const { return CurrentStage + 1; }

	UFUNCTION(BlueprintPure, Category = "Stages")
	int32 GetStageCount() const { return Stages.Num(); }

	/** Время, проведённое в текущем этапе, сек */
	UFUNCTION(BlueprintPure, Category = "Stages")
	float GetStageElapsed() const { return StageElapsed; }

	/** Описание текущего этапа (nullptr, если список пуст) */
	const FRavenStageDef* GetStage() const;

	/** Перейти на этап (0-based). false — если такого этапа нет. Сбрасывает таймеры этапа и подспавна. */
	UFUNCTION(BlueprintCallable, Category = "Stages")
	bool SetStageIndex(int32 NewIndex);

	/** Перейти к следующему этапу, если он есть */
	UFUNCTION(BlueprintCallable, Category = "Stages")
	bool AdvanceStage();

	/** QA-режимы: заморозить этапы и использовать прежний полный спавн (см. RavenStages::MakeLegacyQAStage) */
	void EnableLegacyQAStage();

	/** Для спавна: пора ли пробовать подспавнить врага (интервал + шанс из текущего этапа) */
	bool ShouldAttemptSpawn(float Now);

	/** Сбросить таймер следующей попытки подспавна */
	void ResetSpawnTimer() { NextSpawnAttemptTime = -1.0f; }

private:
	void LogCurrentStage(const TCHAR* Reason) const;

	/** Текущий этап (0-based) */
	UPROPERTY(VisibleAnywhere, Category = "Stages")
	int32 CurrentStage = 0;

	float StageElapsed = 0.0f;
	float NextSpawnAttemptTime = -1.0f;
	bool bLegacyQAStage = false;
	FRavenStageDef LegacyQAStage;
};
