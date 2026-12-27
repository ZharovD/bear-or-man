// Copyright Epic Games, Inc. All Rights Reserved.

#include "RavenThreadProbe.h"

#if !UE_BUILD_SHIPPING

#include "BearOrManCharacter.h"
#include "Containers/Ticker.h"
#include "HAL/PlatformTime.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "RenderTimer.h"

namespace
{
	struct FThreadStatsProbe
	{
		double Start = 0.0;
		double Last = 0.0;
		bool bMeasuring = false;
		TArray<float> GameMs;
		TArray<float> RenderMs;
		TArray<float> FrameMs;

		static float Percentile(TArray<float>& Values, double P)
		{
			if (Values.Num() == 0) { return 0.0f; }
			Values.Sort();
			const int32 Index = FMath::Clamp(FMath::CeilToInt(static_cast<float>(P * Values.Num())) - 1, 0, Values.Num() - 1);
			return Values[Index];
		}

		bool Tick()
		{
			const double Now = FPlatformTime::Seconds();
			if (Start == 0.0) { Start = Now; }
			const double Elapsed = Now - Start;
			if (Elapsed < 12.0) { Last = 0.0; return true; }
			if (!bMeasuring)
			{
				bMeasuring = true;
				GameMs.Reset();
				RenderMs.Reset();
				FrameMs.Reset();
				GameMs.Reserve(3000);
				RenderMs.Reserve(3000);
				FrameMs.Reserve(3000);
				Last = Now;
			}
			// GGameThreadTime / GRenderThreadTime обновляются рендер-потоком раз в кадр (циклы FPlatformTime).
			if (Last != 0.0)
			{
				GameMs.Add(static_cast<float>(FPlatformTime::ToMilliseconds(GGameThreadTime)));
				RenderMs.Add(static_cast<float>(FPlatformTime::ToMilliseconds(GRenderThreadTime)));
				FrameMs.Add(static_cast<float>((Now - Last) * 1000.0));
			}
			Last = Now;
			if (Elapsed < 42.0) { return true; }

			const int32 Count = GameMs.Num();
			if (Count > 0)
			{
				double GameSum = 0.0, RenderSum = 0.0, FrameSum = 0.0;
				for (int32 Index = 0; Index < Count; ++Index)
				{
					GameSum += GameMs[Index];
					RenderSum += RenderMs[Index];
					FrameSum += FrameMs[Index];
				}
				// Копии для сортировки/перцентилей, средние — по исходным значениям.
				TArray<float> GameSorted = GameMs;
				TArray<float> RenderSorted = RenderMs;
				TArray<float> FrameSorted = FrameMs;
				UE_LOG(LogTemp, Display,
					TEXT("RAVENWOOD_THREAD_STATS n=%d gameAvgMs=%.3f gameP50Ms=%.3f gameP95Ms=%.3f gameP99Ms=%.3f renderAvgMs=%.3f renderP99Ms=%.3f frameAvgMs=%.3f frameP95Ms=%.3f frameP99Ms=%.3f"),
					Count, GameSum / Count, Percentile(GameSorted, 0.50), Percentile(GameSorted, 0.95), Percentile(GameSorted, 0.99),
					RenderSum / Count, Percentile(RenderSorted, 0.99), FrameSum / Count, Percentile(FrameSorted, 0.95), Percentile(FrameSorted, 0.99));
			}
			return false;
		}
	};
}

void ScheduleRavenThreadProbe(ABearOrManCharacter* Player)
{
	if (!FParse::Param(FCommandLine::Get(), TEXT("RavenThreadStats")) || !Player)
	{
		return;
	}
	const TSharedRef<FThreadStatsProbe> Probe = MakeShared<FThreadStatsProbe>();
	FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Probe](float) { return Probe->Tick(); }), 0.0f);
}

#else

void ScheduleRavenThreadProbe(ABearOrManCharacter* Player) {}

#endif
