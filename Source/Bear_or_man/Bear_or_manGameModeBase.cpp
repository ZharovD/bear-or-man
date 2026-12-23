// Copyright Epic Games, Inc. All Rights Reserved.

#include "Bear_or_manGameModeBase.h"
#include "BearOrManCharacter.h"
#include "BearOrManHUD.h"

ABear_or_manGameModeBase::ABear_or_manGameModeBase()
{
	// Игрок управляет персонажем от первого лица
	DefaultPawnClass = ABearOrManCharacter::StaticClass();

	// Прицел и подсказки
	HUDClass = ABearOrManHUD::StaticClass();
}
