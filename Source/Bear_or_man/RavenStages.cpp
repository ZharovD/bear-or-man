// Copyright Epic Games, Inc. All Rights Reserved.

#include "RavenStages.h"

#include "Misc/CommandLine.h"

namespace RavenStages
{
	bool HasQACommandLineFlags()
	{
		const TCHAR* Cmd = FCommandLine::Get();
		if (!Cmd) return false;
		for (const TCHAR* At = FCString::Stristr(Cmd, TEXT("-Raven")); At; At = FCString::Stristr(At + 6, TEXT("-Raven")))
		{
			if (FCString::Strnicmp(At, TEXT("-RavenStage="), 12) == 0) continue;
			static const TCHAR* const CabinCheckFlag = TEXT("-RavenHunterCabinCheck");
			if (FCString::Strnicmp(At, CabinCheckFlag, FCString::Strlen(CabinCheckFlag)) == 0) continue;
			static const TCHAR* const CabinRelocateFlag = TEXT("-RavenHunterCabinRelocateCheck");
			if (FCString::Strnicmp(At, CabinRelocateFlag, FCString::Strlen(CabinRelocateFlag)) == 0) continue;
			static const TCHAR* const CabinViewFlag = TEXT("-RavenHunterCabinViewCheck");
			if (FCString::Strnicmp(At, CabinViewFlag, FCString::Strlen(CabinViewFlag)) == 0) continue;
			return true;
		}
		return false;
	}

	TArray<FRavenStageDef> MakeDefaultStages()
	{
		// ============================================================================
		//  СПИСОК ЭТАПОВ ИГРЫ
		//  Этапы идут по порядку: 0-й — начальный, затем 1-й и т.д. Последний держится,
		//  пока его не сменят. Количество этапов и их параметры меняются здесь:
		//    DurationSeconds — через сколько секунд автоматически перейти к следующему
		//                      (0 — не переключать по времени, ждать ручного/событийного вызова);
		//    InitialHumans   — сколько людей-врагов появляется при входе в этап;
		//    TargetNearHumans/MaxAliveHumans — сколько врагов держим рядом / максимум живых;
		//    Min/MaxSpawnInterval, SpawnChance — как редко/часто подспавниваются новые;
		//    bPassiveBear    — нужен ли пассивный медведь.
		//  Сменить этап из кода: Character->GetStages()->AdvanceStage() / SetStageIndex(N).
		//  Старт с нужного этапа для проверки: флаг -RavenStage=N (1-based).
		// ============================================================================
		TArray<FRavenStageDef> Result;

		// Этап 1 — начальный: враги появляются редко.
		// 1 человек на старте, подспавн не чаще раза в 30–55 секунд и только с шансом 60%,
		// рядом держим максимум 1, всего живых не больше 2.
		{
			FRavenStageDef S;
			S.Title = TEXT("Начальный этап");
			S.DurationSeconds = 180.0f;
			S.InitialHumans = 1;
			S.TargetNearHumans = 1;
			S.MaxAliveHumans = 2;
			S.MinSpawnInterval = 30.0f;
			S.MaxSpawnInterval = 55.0f;
			S.SpawnChance = 0.6f;
			S.bPassiveBear = true;
			Result.Add(S);
		}

		// Этап 2 — врагов становится больше, появляются чаще.
		{
			FRavenStageDef S;
			S.Title = TEXT("Второй этап");
			S.DurationSeconds = 180.0f;
			S.InitialHumans = 2;
			S.TargetNearHumans = 3;
			S.MaxAliveHumans = 5;
			S.MinSpawnInterval = 15.0f;
			S.MaxSpawnInterval = 28.0f;
			S.SpawnChance = 0.8f;
			S.bPassiveBear = true;
			Result.Add(S);
		}

		// Этап 3 — пока последний (DurationSeconds = 0 — держится до конца/ручной смены):
		// плотность как в прежней игре (до 7 рядом, максимум 10 живых, подспавн каждые 4–9 с).
		{
			FRavenStageDef S;
			S.Title = TEXT("Третий этап");
			S.DurationSeconds = 0.0f;
			S.InitialHumans = 3;
			S.TargetNearHumans = 7;
			S.MaxAliveHumans = 10;
			S.MinSpawnInterval = 4.0f;
			S.MaxSpawnInterval = 9.0f;
			S.SpawnChance = 1.0f;
			S.bPassiveBear = true;
			Result.Add(S);
		}

		return Result;
	}

	FRavenStageDef MakeLegacyQAStage()
	{
		// Прежнее поведение спавна для QA-прогонов (RavenHumanSmoke/Lifecycle/PerfCapture и т.п.):
		// 3 стартовых человека, до 7 рядом / 10 всего, попытка каждые 4 секунды, шанс 100%.
		FRavenStageDef S;
		S.Title = TEXT("QA legacy");
		S.DurationSeconds = 0.0f;
		S.InitialHumans = 3;
		S.TargetNearHumans = 7;
		S.MaxAliveHumans = 10;
		S.MinSpawnInterval = 4.0f;
		S.MaxSpawnInterval = 4.0f;
		S.SpawnChance = 1.0f;
		S.bPassiveBear = true;
		return S;
	}
}

URavenStageComponent::URavenStageComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = true;
	Stages = RavenStages::MakeDefaultStages();
	LegacyQAStage = RavenStages::MakeLegacyQAStage();
}

const FRavenStageDef* URavenStageComponent::GetStage() const
{
	if (bLegacyQAStage)
	{
		return &LegacyQAStage;
	}
	return Stages.IsValidIndex(CurrentStage) ? &Stages[CurrentStage] : nullptr;
}

bool URavenStageComponent::SetStageIndex(int32 NewIndex)
{
	if (!Stages.IsValidIndex(NewIndex))
	{
		return false;
	}
	CurrentStage = NewIndex;
	StageElapsed = 0.0f;
	ResetSpawnTimer();
	LogCurrentStage(TEXT("set"));
	return true;
}

bool URavenStageComponent::AdvanceStage()
{
	return SetStageIndex(CurrentStage + 1);
}

void URavenStageComponent::EnableLegacyQAStage()
{
	bLegacyQAStage = true;
	StageElapsed = 0.0f;
	ResetSpawnTimer();
	LogCurrentStage(TEXT("qa_legacy"));
}

void URavenStageComponent::LogCurrentStage(const TCHAR* Reason) const
{
	const FRavenStageDef* S = GetStage();
	if (!S)
	{
		UE_LOG(LogTemp, Display, TEXT("RAVEN_STAGE reason=%s index=%d/%d title=none"), Reason, CurrentStage + 1, Stages.Num());
		return;
	}
	UE_LOG(LogTemp, Display, TEXT("RAVEN_STAGE reason=%s index=%d/%d title=%s duration=%.0f initial=%d targetNear=%d maxAlive=%d spawn=%.0f-%.0fs chance=%.2f bear=%d"),
		Reason, CurrentStage + 1, Stages.Num(), *S->Title, S->DurationSeconds, S->InitialHumans, S->TargetNearHumans, S->MaxAliveHumans,
		S->MinSpawnInterval, S->MaxSpawnInterval, S->SpawnChance, S->bPassiveBear ? 1 : 0);
}

void URavenStageComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	if (bLegacyQAStage || !Stages.IsValidIndex(CurrentStage))
	{
		return;
	}
	const FRavenStageDef& S = Stages[CurrentStage];
	if (S.DurationSeconds <= 0.0f)
	{
		return;
	}
	StageElapsed += DeltaTime;
	if (StageElapsed >= S.DurationSeconds && CurrentStage + 1 < Stages.Num())
	{
		SetStageIndex(CurrentStage + 1);
	}
}

bool URavenStageComponent::ShouldAttemptSpawn(float Now)
{
	const FRavenStageDef* S = GetStage();
	if (!S || (S->TargetNearHumans <= 0 && S->MaxAliveHumans <= 0))
	{
		return false;
	}
	const float MinInterval = FMath::Min(S->MinSpawnInterval, S->MaxSpawnInterval);
	const float MaxInterval = FMath::Max(S->MinSpawnInterval, S->MaxSpawnInterval);
	if (NextSpawnAttemptTime < 0.0f)
	{
		// Первая попытка — после паузы этапа, а не мгновенно
		NextSpawnAttemptTime = Now + FMath::FRandRange(MinInterval, MaxInterval);
		return false;
	}
	if (Now < NextSpawnAttemptTime)
	{
		return false;
	}
	NextSpawnAttemptTime = Now + FMath::FRandRange(MinInterval, MaxInterval);
	return FMath::FRand() <= S->SpawnChance;
}
