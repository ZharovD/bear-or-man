// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once

#include "CoreMinimal.h"
#include "Firearm.h"
#include "WeaponTypes.generated.h"

/** Пистолет: одиночный огонь, небольшой магазин */
UCLASS()
class BEAR_OR_MAN_API APistol : public AFirearm
{
	GENERATED_BODY()

public:
	APistol();
};

/** Автомат: автоматический огонь, большой магазин */
UCLASS()
class BEAR_OR_MAN_API ARifle : public AFirearm
{
	GENERATED_BODY()

public:
	ARifle();
};

/** Дробовик: несколько дробинок за выстрел, сильная отдача */
UCLASS()
class BEAR_OR_MAN_API AShotgun : public AFirearm
{
	GENERATED_BODY()

public:
	AShotgun();

protected:
	virtual void ApplyWeaponMaterials() override;
};

/** Снайперская винтовка: высокий урон, низкий темп, маленький магазин */
UCLASS()
class BEAR_OR_MAN_API ASniperRifle : public AFirearm
{
	GENERATED_BODY()

public:
	ASniperRifle();
};
