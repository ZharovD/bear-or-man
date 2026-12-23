// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "Bear_or_manGameModeBase.generated.h"

/**
 * Игровой режим проекта: спавнит персонажа от первого лица (ABearOrManCharacter).
 */
UCLASS()
class BEAR_OR_MAN_API ABear_or_manGameModeBase : public AGameModeBase
{
	GENERATED_BODY()

public:
	ABear_or_manGameModeBase();
};
