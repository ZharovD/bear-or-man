// Copyright Epic Games, Inc. All Rights Reserved.

#include "WeaponTypes.h"

#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "UObject/ConstructorHelpers.h"

APistol::APistol()
{
	DisplayName = TEXT("Пистолет");
	ShortName = TEXT("ПМ");

	FireMode = EFireMode::Single;
	Damage = 24.0f;
	Range = 8000.0f;
	RoundsPerMinute = 400.0f;
	MagazineSize = 12;
	StartingReserveAmmo = 60;
	ReloadTime = 1.4f;
	SpreadDegrees = 0.55f;
	PelletsPerShot = 1;
	RecoilPitch = 1.0f;
	RecoilYaw = 0.25f;
	WeaponColor = FLinearColor(0.18f, 0.18f, 0.20f);

	BodyMesh->SetRelativeScale3D(FVector(0.16f, 0.05f, 0.06f));
	BarrelMesh->SetRelativeLocation(FVector(12.0f, 0.0f, 0.0f));
	BarrelMesh->SetRelativeScale3D(FVector(0.03f, 0.03f, 0.10f));
	MuzzlePoint->SetRelativeLocation(FVector(18.0f, 0.0f, 0.0f));
}

ARifle::ARifle()
{
	DisplayName = TEXT("Автомат");
	ShortName = TEXT("АК");

	FireMode = EFireMode::Automatic;
	Damage = 18.0f;
	Range = 12000.0f;
	RoundsPerMinute = 650.0f;
	MagazineSize = 30;
	StartingReserveAmmo = 120;
	ReloadTime = 2.1f;
	SpreadDegrees = 0.9f;
	PelletsPerShot = 1;
	RecoilPitch = 0.55f;
	RecoilYaw = 0.3f;
	WeaponColor = FLinearColor(0.06f, 0.09f, 0.05f);

	BodyMesh->SetRelativeScale3D(FVector(0.28f, 0.055f, 0.07f));
	BarrelMesh->SetRelativeLocation(FVector(16.0f, 0.0f, 0.0f));
	BarrelMesh->SetRelativeScale3D(FVector(0.03f, 0.03f, 0.24f));
	MuzzlePoint->SetRelativeLocation(FVector(30.0f, 0.0f, 0.0f));
}

AShotgun::AShotgun()
{
	DisplayName = TEXT("Дробовик");
	ShortName = TEXT("ДРБ");
	IconColor = FLinearColor(0.31f, 0.11f, 0.05f);

	FireMode = EFireMode::Single;
	Damage = 9.0f;
	Range = 4000.0f;
	RoundsPerMinute = 80.0f;
	MagazineSize = 6;
	StartingReserveAmmo = 24;
	ReloadTime = 2.6f;
	SpreadDegrees = 4.5f;
	PelletsPerShot = 8;
	RecoilPitch = 2.8f;
	RecoilYaw = 0.5f;
	WeaponColor = FLinearColor(0.22f, 0.12f, 0.05f);

	// Настоящая модель: двустволка «Bearclaw» из Blender.
	// Импортирована в масштабе 1 юнит = 1 м, поэтому растягиваем компонент в 100 раз.
	static ConstructorHelpers::FObjectFinder<UStaticMesh> ShotgunFinder(TEXT("/Game/Models/Shotgun/SM_Bearclaw_Prop.SM_Bearclaw_Prop"));
	if (ShotgunFinder.Succeeded())
	{
		BodyMesh->SetStaticMesh(ShotgunFinder.Object);
		BodyMesh->SetRelativeLocation(FVector(-2.0f, 0.0f, -6.0f));
		BodyMesh->SetRelativeRotation(FRotator(0.0f, -90.0f, 0.0f)); // модель смотрит в +Y -> вперёд +X
		BodyMesh->SetRelativeScale3D(FVector(100.0f));

		// Примитивы-заглушки больше не нужны
		BarrelMesh->SetVisibility(false);
		GripMesh->SetVisibility(false);

		// Дуло модели: +32.8 см вперёд и 13.8 см вверх от центра, с учётом смещения меша
		MuzzlePoint->SetRelativeLocation(FVector(30.8f, 0.0f, 7.8f));

		// В руках: ствол вынесен вперёд и чуть влево, с небольшим доворотом внутрь
		HoldRelativeTransform = FTransform(FRotator(0.0f, -3.0f, 0.0f), FVector(26.0f, -4.0f, 0.0f), FVector::OneVector);
	}
	else
	{
		// Запасной вариант — прежняя процедурная заглушка
		BodyMesh->SetRelativeScale3D(FVector(0.26f, 0.07f, 0.075f));
		BarrelMesh->SetRelativeLocation(FVector(16.0f, 0.0f, 0.0f));
		BarrelMesh->SetRelativeScale3D(FVector(0.05f, 0.05f, 0.24f));
		MuzzlePoint->SetRelativeLocation(FVector(30.0f, 0.0f, 0.0f));
	}
}

void AShotgun::ApplyWeaponMaterials()
{
	// Цвета из материалов Blender (дерево, сталь, бронза, нефрит)
	const TMap<FName, FLinearColor> Palette =
	{
		{ TEXT("M_CinnamonWood"),	FLinearColor(0.310f, 0.113f, 0.048f) },
		{ TEXT("M_RoastedUmber"),	FLinearColor(0.129f, 0.043f, 0.022f) },
		{ TEXT("M_InkSteel"),		FLinearColor(0.067f, 0.080f, 0.094f) },
		{ TEXT("M_HoneyBronze"),	FLinearColor(0.620f, 0.313f, 0.107f) },
		{ TEXT("M_JadeEnamel"),		FLinearColor(0.070f, 0.320f, 0.280f) },
		{ TEXT("M_SatinSteel"),		FLinearColor(0.151f, 0.182f, 0.199f) },
		{ TEXT("M_PaleGold"),		FLinearColor(0.930f, 0.650f, 0.260f) }
	};

	if (BodyMesh && BodyMesh->GetStaticMesh())
	{
		ApplyMaterialPalette(BodyMesh, Palette);
	}
	else
	{
		AFirearm::ApplyWeaponMaterials();
	}
}

ASniperRifle::ASniperRifle()
{
	DisplayName = TEXT("Снайперская винтовка");
	ShortName = TEXT("СВ");

	FireMode = EFireMode::Single;
	Damage = 85.0f;
	Range = 20000.0f;
	RoundsPerMinute = 45.0f;
	MagazineSize = 5;
	StartingReserveAmmo = 15;
	ReloadTime = 3.0f;
	SpreadDegrees = 0.08f;
	PelletsPerShot = 1;
	RecoilPitch = 3.2f;
	RecoilYaw = 0.2f;
	WeaponColor = FLinearColor(0.04f, 0.06f, 0.04f);

	BodyMesh->SetRelativeScale3D(FVector(0.36f, 0.05f, 0.06f));
	BarrelMesh->SetRelativeLocation(FVector(18.0f, 0.0f, 0.0f));
	BarrelMesh->SetRelativeScale3D(FVector(0.025f, 0.025f, 0.32f));
	MuzzlePoint->SetRelativeLocation(FVector(36.0f, 0.0f, 0.0f));
}
