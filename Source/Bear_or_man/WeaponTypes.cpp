// Copyright Epic Games, Inc. All Rights Reserved.

#include "WeaponTypes.h"

#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "UObject/ConstructorHelpers.h"
#include "Materials/MaterialInterface.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

namespace
{
    // Shared presentation-only setup for the two new fictional decorative
    // shells. Existing virtual components/poses/behavior remain intact.
    void SetupLongDecorativeArt(UStaticMeshComponent* Art,UStaticMeshComponent* Body,
        UStaticMeshComponent* OldSecond,UStaticMeshComponent* OldGrip,UStaticMesh* Mesh,const TCHAR* ExpectedPath)
    {
        Art->SetupAttachment(Body->GetAttachParent());Art->SetRelativeTransform(FTransform::Identity);
        Art->SetCollisionEnabled(ECollisionEnabled::NoCollision);Art->SetCollisionResponseToAllChannels(ECR_Ignore);
        Art->SetGenerateOverlapEvents(false);Art->SetCanEverAffectNavigation(false);
        Art->SetCastShadow(false);Art->bCastDynamicShadow=false;
        Art->SetOnlyOwnerSee(true);Art->SetVisibility(false);
        if (!Body->GetAttachParent() || !Mesh || Mesh->GetPathName()!=ExpectedPath || Mesh->GetStaticMaterials().Num()!=4) { return; }
        TSet<FString> ExpectedMaterials={
            TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/M_BT_Graphite.M_BT_Graphite"),
            TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/M_BT_DarkComposite.M_BT_DarkComposite"),
            TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/M_BT_SatinEdge.M_BT_SatinEdge"),
            TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/M_BT_DullBadge.M_BT_DullBadge")};
        for (const FStaticMaterial& ArtSlot:Mesh->GetStaticMaterials())
        {
            if (ArtSlot.MaterialInterface) { ExpectedMaterials.Remove(ArtSlot.MaterialInterface->GetPathName()); }
        }
        if (!ExpectedMaterials.IsEmpty()) { return; }
        Art->SetStaticMesh(Mesh);Art->SetVisibility(true);
        // Presentation visibility only; do not remove or reparent old components.
        Body->SetVisibility(false);OldSecond->SetVisibility(false);OldGrip->SetVisibility(false);
    }
}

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

    // Original nonfunctional ornamental artwork, purely first-person visuals.
    // Attach to the identical existing art pivot, not to an independently moved
    // or scaled component. Keep the old parts and all their interfaces intact.
    UStaticMeshComponent* CompactArt=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BTCompactArt"));
    CompactArt->SetupAttachment(BodyMesh->GetAttachParent());
    CompactArt->SetRelativeTransform(FTransform::Identity);
    CompactArt->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    CompactArt->SetCollisionResponseToAllChannels(ECR_Ignore);
    CompactArt->SetGenerateOverlapEvents(false);
    CompactArt->SetCanEverAffectNavigation(false);
    CompactArt->SetCastShadow(false);CompactArt->bCastDynamicShadow=false;
    CompactArt->SetOnlyOwnerSee(true);CompactArt->SetVisibility(false);
    if (!FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyCompactVisual")) && BodyMesh->GetAttachParent())
    {
        const auto IsValidCompactArt=[](const UStaticMesh* Art,const TCHAR* ExpectedPath)->bool
        {
            if (!Art || Art->GetPathName()!=ExpectedPath || Art->GetStaticMaterials().Num()!=4) { return false; }
            TSet<FString> ExpectedMaterials={
                TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/M_BT_Graphite.M_BT_Graphite"),
                TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/M_BT_DarkComposite.M_BT_DarkComposite"),
                TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/M_BT_SatinEdge.M_BT_SatinEdge"),
                TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/M_BT_DullBadge.M_BT_DullBadge")};
            for (const FStaticMaterial& ArtSlot:Art->GetStaticMaterials())
            {
                if (ArtSlot.MaterialInterface) { ExpectedMaterials.Remove(ArtSlot.MaterialInterface->GetPathName()); }
            }
            return ExpectedMaterials.IsEmpty();
        };
        UStaticMesh* CompactMesh=nullptr;
        // BV is only a cosmetic exterior preference. Missing/invalid asset or
        // explicit previous-art mode retains the accepted BT visual shell.
        if (!FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyCompactDetail")))
        {
            static ConstructorHelpers::FObjectFinderOptional<UStaticMesh> DetailFinder(
                TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/SM_BV_CompactProp_Solid.SM_BV_CompactProp_Solid"),LOAD_Quiet|LOAD_NoWarn);
            UStaticMesh* DetailArt=DetailFinder.Get();
            if (IsValidCompactArt(DetailArt,TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/SM_BV_CompactProp_Solid.SM_BV_CompactProp_Solid"))) { CompactMesh=DetailArt; }
        }
        if (!CompactMesh)
        {
            static ConstructorHelpers::FObjectFinderOptional<UStaticMesh> CompactFinder(
                TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/SM_BT_CompactProp_Solid.SM_BT_CompactProp_Solid"),LOAD_Quiet|LOAD_NoWarn);
            UStaticMesh* PreviousArt=CompactFinder.Get();
            if (IsValidCompactArt(PreviousArt,TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/SM_BT_CompactProp_Solid.SM_BT_CompactProp_Solid"))) { CompactMesh=PreviousArt; }
        }
        if (CompactMesh)
        {
            CompactArt->SetStaticMesh(CompactMesh);CompactArt->SetVisibility(true);
            // Preserve the accepted cosmetic component and old fallback parts.
            BodyMesh->SetVisibility(false);BarrelMesh->SetVisibility(false);GripMesh->SetVisibility(false);
        }
    }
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

    UStaticMeshComponent* DecorativeArt=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BTLongOliveArt"));
    UStaticMesh* DecorativeMesh=nullptr;
    if (!FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyLongVisual")) && BodyMesh->GetAttachParent())
    {
        static ConstructorHelpers::FObjectFinderOptional<UStaticMesh> DecorativeFinder(TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/SM_BT_LongOliveProp_Solid.SM_BT_LongOliveProp_Solid"),LOAD_Quiet|LOAD_NoWarn);
        DecorativeMesh=DecorativeFinder.Get();
    }
    SetupLongDecorativeArt(DecorativeArt,BodyMesh,BarrelMesh,GripMesh,DecorativeMesh,TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/SM_BT_LongOliveProp_Solid.SM_BT_LongOliveProp_Solid"));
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
    // Presentation only: an original subdued external decorative finish.
    // All six actual old material slots must match and every new asset must
    // load before ANY visual override; otherwise keep the entire old palette.
    if (!FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyHeavyVisual")) && BodyMesh && BodyMesh->GetStaticMesh() &&
        BodyMesh->GetStaticMesh()->GetPathName()==TEXT("/Game/Models/Shotgun/SM_Bearclaw_Prop.SM_Bearclaw_Prop"))
    {
        const TMap<FName,FString> FinishPaths={
            { TEXT("M_CinnamonWood"),TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/HeavyFinish/M_BT_Heavy_WarmWood.M_BT_Heavy_WarmWood") },
            { TEXT("M_RoastedUmber"),TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/HeavyFinish/M_BT_Heavy_DarkWood.M_BT_Heavy_DarkWood") },
            { TEXT("M_InkSteel"),TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/HeavyFinish/M_BT_Heavy_DarkSteel.M_BT_Heavy_DarkSteel") },
            { TEXT("M_HoneyBronze"),TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/HeavyFinish/M_BT_Heavy_OxidizedBronze.M_BT_Heavy_OxidizedBronze") },
            { TEXT("M_JadeEnamel"),TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/HeavyFinish/M_BT_Heavy_MutedGreen.M_BT_Heavy_MutedGreen") },
            { TEXT("M_SatinSteel"),TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/HeavyFinish/M_BT_Heavy_SatinGrey.M_BT_Heavy_SatinGrey") }
        };
        const TArray<FStaticMaterial>& ArtSlots=BodyMesh->GetStaticMesh()->GetStaticMaterials();
        if (ArtSlots.Num()==FinishPaths.Num())
        {
            TArray<UMaterialInterface*> Loaded;TSet<FName> Seen;
            for (const FStaticMaterial& ArtSlot:ArtSlots)
            {
                const FString* Path=FinishPaths.Find(ArtSlot.MaterialSlotName);
                if (!Path || Seen.Contains(ArtSlot.MaterialSlotName)) { break; }
                UMaterialInterface* Finish=LoadObject<UMaterialInterface>(nullptr,**Path);
                if (!Finish || Finish->GetPathName()!=*Path) { break; }
                Seen.Add(ArtSlot.MaterialSlotName);Loaded.Add(Finish);
            }
            if (Loaded.Num()==ArtSlots.Num())
            {
                for (int32 Index=0;Index<Loaded.Num();++Index) { BodyMesh->SetMaterial(Index,Loaded[Index]); }
                return;
            }
        }
    }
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

    UStaticMeshComponent* DecorativeArt=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BTLongColdArt"));
    UStaticMesh* DecorativeMesh=nullptr;
    if (!FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyLongVisual")) && BodyMesh->GetAttachParent())
    {
        static ConstructorHelpers::FObjectFinderOptional<UStaticMesh> DecorativeFinder(TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/SM_BT_LongColdProp_Solid.SM_BT_LongColdProp_Solid"),LOAD_Quiet|LOAD_NoWarn);
        DecorativeMesh=DecorativeFinder.Get();
    }
    SetupLongDecorativeArt(DecorativeArt,BodyMesh,BarrelMesh,GripMesh,DecorativeMesh,TEXT("/Game/Ravenwood/ReferenceArt/ViewmodelArt/SM_BT_LongColdProp_Solid.SM_BT_LongColdProp_Solid"));
	MuzzlePoint->SetRelativeLocation(FVector(36.0f, 0.0f, 0.0f));
}
