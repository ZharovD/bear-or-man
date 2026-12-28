// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

class ABearOrManCharacter;

/**
 * QA-только: опциональный замер времени игрового/рендер-потока (-RavenThreadStats).
 * Пишет в лог RAVENWOOD_THREAD_STATS со средними и перцентилями GameThread/RenderThread/кадра
 * за то же окно, что и -RavenPerfCapture (12 с прогрев, 30 с замер). В обычной игре не активен.
 */
void ScheduleRavenThreadProbe(ABearOrManCharacter* Player);
