// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "BearOrManHUD.generated.h"

/**
 * Простой HUD: прицел и подсказки по взаимодействию.
 */
UCLASS()
class BEAR_OR_MAN_API ABearOrManHUD : public AHUD
{
	GENERATED_BODY()

public:
	virtual void DrawHUD() override;
    void NotifyShotFeedback(bool bConfirmedHit);

private:
    float LastShotTime = -100.0f;
    float LastHitTime = -100.0f;
};
