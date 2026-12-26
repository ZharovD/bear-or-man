// Copyright Epic Games, Inc. All Rights Reserved.

#include "Flashlight.h"
#include "RavenHands.h"
#include "ProceduralMeshComponent.h"

#include "BearOrManCharacter.h"

#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Materials/Material.h"
#include "UObject/ConstructorHelpers.h"

AFlashlight::AFlashlight()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = false;
	DisplayName = TEXT("Фонарик");
	ShortName = TEXT("ФОН");
	IconColor = FLinearColor(1.0f, 0.86f, 0.35f);
	MaxStackSize = 1;
	bIsOn = false;
	LensMaterial = nullptr;

	// Корпус — тот же Mesh из AHoldableActor, но меньше: куб 7 x 7 x 7 см.
	// Луч смотрит вдоль +X актора.
	Mesh->SetRelativeScale3D(FVector(BodyScale));
	Mesh->SetCastShadow(false);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylinderFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));

	// Дети крепятся к корпусу, у которого масштаб 0.07:
	// размеры и смещения задаём в сантиметрах и делим на масштаб родителя.
	const float Inv = 1.0f / BodyScale;

	auto AddPart = [this, Inv](const TCHAR* Name, UStaticMesh* Asset,
		const FVector& Offset, const FRotator& Rotation, const FVector& Size)
	{
		UStaticMeshComponent* Part = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		Part->SetupAttachment(Mesh);
		if (Asset)
		{
			Part->SetStaticMesh(Asset);
		}
		Part->SetMobility(EComponentMobility::Movable);
		Part->SetRelativeLocation(Offset * Inv);
		Part->SetRelativeRotation(Rotation);
		Part->SetRelativeScale3D(Size * Inv);
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetGenerateOverlapEvents(false);
		Part->SetCastShadow(false);
		return Part;
	};

	UStaticMesh* CylinderMesh = CylinderFinder.Succeeded() ? CylinderFinder.Object : nullptr;

	// Голова: диаметр 12 см, длина 5 см
	HeadMesh = AddPart(TEXT("HeadMesh"), CylinderMesh,
		FVector(6.0f, 0.0f, 0.0f), FRotator(-90.0f, 0.0f, 0.0f), FVector(0.12f, 0.12f, 0.05f));

	// Стекло: диаметр 10 см, толщина 1.2 см
	LensMesh = AddPart(TEXT("LensMesh"), CylinderMesh,
		FVector(8.8f, 0.0f, 0.0f), FRotator(-90.0f, 0.0f, 0.0f), FVector(0.10f, 0.10f, 0.012f));

	// Основной луч
	BeamLight = CreateDefaultSubobject<USpotLightComponent>(TEXT("BeamLight"));
	BeamLight->SetupAttachment(Mesh);
	BeamLight->SetMobility(EComponentMobility::Movable);
	BeamLight->SetRelativeLocation(FVector(9.5f * Inv, 0.0f, 0.0f));
	BeamLight->SetRelativeRotation(FRotator::ZeroRotator);
	BeamLight->SetIntensityUnits(ELightUnits::Candelas);
	BeamLight->SetIntensity(350.0f);
	BeamLight->SetAttenuationRadius(3200.0f);
	BeamLight->SetInnerConeAngle(5.0f);
	BeamLight->SetOuterConeAngle(31.5f);
	BeamLight->SetLightColor(FLinearColor(1.0f, 0.982f, 0.93f));
	BeamLight->SetCastShadows(true);
	BeamLight->SetVolumetricScatteringIntensity(1.80f);
	BeamLight->SetSourceRadius(1.5f);
	BeamLight->SetSoftSourceRadius(3.0f);
	BeamLight->SetVisibility(false);

	// Мягкий свет вокруг фонаря: подсвечивает руку и ближнюю землю
	SpillLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("SpillLight"));
	SpillLight->SetupAttachment(Mesh);
	SpillLight->SetMobility(EComponentMobility::Movable);
	SpillLight->SetRelativeLocation(FVector(6.0f * Inv, 0.0f, 0.0f));
	SpillLight->SetIntensityUnits(ELightUnits::Candelas);
	SpillLight->SetIntensity(1.8f);
	SpillLight->SetAttenuationRadius(65.0f);
	SpillLight->SetLightColor(FLinearColor(1.0f, 0.90f, 0.75f));
	SpillLight->SetCastShadows(false);
	SpillLight->SetVisibility(false);
}

void AFlashlight::BeginPlay()
{
	// AHoldableActor::BeginPlay красит корпус случайным цветом — здесь своя палитра
	UMaterialInterface* BaseMaterial = LoadObject<UMaterialInterface>(nullptr,
		TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));

	if (BaseMaterial)
	{
		auto Paint = [this, BaseMaterial](UStaticMeshComponent* Part, const FLinearColor& Color) -> UMaterialInstanceDynamic*
		{
			if (!Part)
			{
				return nullptr;
			}

			UMaterialInstanceDynamic* Material = UMaterialInstanceDynamic::Create(BaseMaterial, this);
			if (Material)
			{
				Material->SetVectorParameterValue(TEXT("Color"), Color);
				Part->SetMaterial(0, Material);
			}
			return Material;
		};

		Paint(Mesh, FLinearColor(0.055f, 0.060f, 0.068f));
		Paint(HeadMesh, FLinearColor(0.030f, 0.032f, 0.036f));
		LensMaterial = Paint(LensMesh, FLinearColor(0.10f, 0.09f, 0.06f));
	}

    // Show the real R18 mesh without changing the scaled physics root or the beam attachment.
    if (UStaticMesh* R18 = LoadObject<UStaticMesh>(nullptr,
        TEXT("/Game/Ravenwood/Props/SM_R18_Flashlight.SM_R18_Flashlight")))
    {
        UStaticMeshComponent* Model = NewObject<UStaticMeshComponent>(this, TEXT("R18Visual"));
        Model->SetupAttachment(Mesh);
        Model->SetStaticMesh(R18);
        Model->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Model->SetCastShadow(false);
        Model->SetRelativeScale3D(FVector(1.0f / BodyScale));
        const FBoxSphereBounds Bounds = R18->GetBounds();
        float Yaw = 0.0f;
        if (Bounds.BoxExtent.Y > Bounds.BoxExtent.X)
        {
            Yaw = Bounds.Origin.Y <= 0.0f ? -90.0f : 90.0f;
        }
        else if (Bounds.Origin.X > 0.0f)
        {
            Yaw = 180.0f;
        }
        Model->SetRelativeRotation(FRotator(0.0f, Yaw, 0.0f));
        Model->RegisterComponent();
        Mesh->SetVisibility(false, false);
        HeadMesh->SetVisibility(false);
        LensMesh->SetVisibility(false);
        UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_R18 visual=%s yaw=%.0f"), *GetNameSafe(R18), Yaw);
    }

	SetOn(false);
}

void AFlashlight::OnEquipped(ABearOrManCharacter* NewCharacter)
{
	AHoldableActor::OnEquipped(NewCharacter);
    if (NewCharacter)
    {
        UProceduralMeshComponent* Hands = FindComponentByClass<UProceduralMeshComponent>();
        if (!Hands) Hands = RavenHands::Create(this, Mesh, true, false, false, BodyScale);
        if (Hands) Hands->SetVisibility(true);
    }

	if (!NewCharacter)
	{
		return;
	}

	// В левой руке, чуть ниже уровня глаз; корпус смотрит вперёд
    GripRest = FTransform(FRotator(0.0f, -2.0f, 0.0f), FVector(-6.0f, 14.0f, -10.0f), FVector(BodyScale));
    SetActorRelativeTransform(GripRest);
    HeldTime = StepPhase = GaitBlend = 0.0f;
    ApplyNearBeamSoft(NewCharacter);
    LogNearBeamState(TEXT("equip"));
    int32 ReferenceCapture = INDEX_NONE;
    if (!FParse::Value(FCommandLine::Get(), TEXT("RavenCapture="), ReferenceCapture))
    {
        SetActorTickEnabled(true);
    }
}

void AFlashlight::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    const ABearOrManCharacter* Holder = GetOwningCharacter();
    if (!Holder || !IsHeld() || !Holder->IsLocallyControlled()) { return; }
    const UCharacterMovementComponent* Move = Holder->GetCharacterMovement();
    const float Speed = static_cast<float>(Holder->GetVelocity().Size2D());
    const bool bStepping = Move && Move->IsMovingOnGround() && Speed > 22.0f;
    const float Weight = bStepping ? FMath::GetMappedRangeValueClamped(FVector2D(35.0,430.0), FVector2D(0.0,1.0), Speed) : 0.0f;
    HeldTime += DeltaSeconds;
    GaitBlend = FMath::FInterpTo(GaitBlend, Weight, DeltaSeconds, 6.0f);
    if (bStepping) { StepPhase = FMath::Fmod(StepPhase + Speed * DeltaSeconds * static_cast<float>(2.0 * PI / 142.0), static_cast<float>(2.0 * PI)); }
    const float Breath = FMath::Sin(HeldTime * 1.65f);
    const float Side = FMath::Sin(StepPhase) * GaitBlend;
    const float Rise = FMath::Sin(2.0f * StepPhase - 0.43f) * GaitBlend;
    const FVector Drift(-0.43f * GaitBlend, 0.52f * Side, -0.22f + 0.69f * Rise + 0.12f * Breath);
    const FRotator Angle(0.38f * Rise + 0.14f * Breath, 0.33f * Side, -0.62f * Side);
    SetActorRelativeTransform(FTransform(GripRest.Rotator() + Angle, GripRest.GetLocation() + Drift, GripRest.GetScale3D()));
}

void AFlashlight::OnUnequipped()
{
    RestoreNearBeamSoft();
    SetActorTickEnabled(false);
	SetOn(false);

	Super::OnUnequipped();
    LogNearBeamState(TEXT("unequip"));
}

void AFlashlight::DropIntoWorld(const FVector& ThrowVelocity)
{
    RestoreNearBeamSoft();
    SetActorTickEnabled(false);
	SetOn(false);

	if (UProceduralMeshComponent* Hands = FindComponentByClass<UProceduralMeshComponent>())
        Hands->SetVisibility(false);
    Super::DropIntoWorld(ThrowVelocity);
    LogNearBeamState(TEXT("drop"));
}

void AFlashlight::ApplyNearBeamSoft(ABearOrManCharacter* Holder)
{
    // CE accepted for ordinary local held play; historical opt-in remains compatible.
    // Explicit legacy or baseline always wins, including over the historical flag.
    if(FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyNearBeam")) ||
        FParse::Param(FCommandLine::Get(),TEXT("RavenBaseline")) ||
        !Holder || !Holder->IsLocallyControlled() || Holder->GetNetMode()==NM_DedicatedServer ||
        !IsHeld() || GetOwningCharacter()!=Holder || !IsValid(BeamLight) || !BeamLight->IsRegistered() ||
        BeamLight->LightFunctionMaterial || NearBeamAppliedMaterial ||
        BeamLight->GetMobility()!=EComponentMobility::Movable || !BeamLight->bAffectsWorld ||
        !FMath::IsNearlyEqual(BeamLight->Intensity,350.f) || BeamLight->GetLightUnits()!=ELightUnits::Candelas ||
        !FMath::IsNearlyEqual(BeamLight->AttenuationRadius,3200.f) ||
        !FMath::IsNearlyEqual(BeamLight->InnerConeAngle,5.f) || !FMath::IsNearlyEqual(BeamLight->OuterConeAngle,31.5f) ||
        !BeamLight->CastShadows || !FMath::IsNearlyEqual(BeamLight->VolumetricScatteringIntensity,1.8f) ||
        !FMath::IsNearlyEqual(BeamLight->LightFunctionFadeDistance,100000.f) ||
        !FMath::IsNearlyEqual(BeamLight->DisabledBrightness,.5f)) { return; }
    UMaterialInterface* Material=LoadObject<UMaterialInterface>(nullptr,
        TEXT("/Game/Ravenwood/ReferenceArt/NearBeam_CE/M_CE_NearBeamSoft.M_CE_NearBeamSoft"));
    if(!Material||!Material->GetMaterial()||Material->GetMaterial()->MaterialDomain!=MD_LightFunction){return;}
#if WITH_EDITOR
    if(!Material->IsComplete()){Material->EnsureIsComplete();}
#endif
    if(!Material->IsComplete()) { return; }
    OriginalNearBeamFade=BeamLight->LightFunctionFadeDistance;
    OriginalNearBeamDisabled=BeamLight->DisabledBrightness;
    // The UE renderer's radial VIEW distance fade is .65 until 280cm,
    // ramps to disabled brightness 1 at 350cm. Do not change photometric intensity.
    BeamLight->SetLightFunctionFadeDistance(350.f);
    BeamLight->SetLightFunctionDisabledBrightness(1.f);
    BeamLight->SetLightFunctionMaterial(Material);
    if(BeamLight->LightFunctionMaterial==Material){NearBeamAppliedMaterial=Material;}
    else
    {
        BeamLight->SetLightFunctionFadeDistance(OriginalNearBeamFade);
        BeamLight->SetLightFunctionDisabledBrightness(OriginalNearBeamDisabled);
    }
}

void AFlashlight::RestoreNearBeamSoft()
{
    if(!NearBeamAppliedMaterial){return;}
    // Only undo values we own; do not overwrite a subsequently assigned light function.
    if(IsValid(BeamLight)&&BeamLight->LightFunctionMaterial==NearBeamAppliedMaterial)
    {
        BeamLight->SetLightFunctionMaterial(nullptr);
        BeamLight->SetLightFunctionFadeDistance(OriginalNearBeamFade);
        BeamLight->SetLightFunctionDisabledBrightness(OriginalNearBeamDisabled);
    }
    NearBeamAppliedMaterial=nullptr;
}

void AFlashlight::LogNearBeamState(const TCHAR* Phase) const
{
#if !UE_BUILD_SHIPPING
    if(!FParse::Param(FCommandLine::Get(),TEXT("RavenNearBeamCheck"))||!IsValid(BeamLight)){return;}
    const ABearOrManCharacter* Holder=GetOwningCharacter();
    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_CE_BEAM phase=%s requested=%d optIn=%d legacy=%d applied=%d held=%d local=%d registered=%d on=%d visible=%d working=%d material=%s fade=%.1f disabled=%.3f intensity=%.1f units=%d radius=%.1f inner=%.2f outer=%.2f volumetric=%.3f shadows=%d spillIntensity=%.2f spillRadius=%.1f"),
        Phase,(!FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyNearBeam"))&&!FParse::Param(FCommandLine::Get(),TEXT("RavenBaseline")))?1:0,
        FParse::Param(FCommandLine::Get(),TEXT("RavenNearBeamSoft"))?1:0,
        (FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyNearBeam"))||FParse::Param(FCommandLine::Get(),TEXT("RavenBaseline")))?1:0,NearBeamAppliedMaterial?1:0,IsHeld()?1:0,Holder&&Holder->IsLocallyControlled()?1:0,
        BeamLight->IsRegistered()?1:0,bIsOn?1:0,BeamLight->IsVisible()?1:0,HasWorkingHeldBeam()?1:0,*GetNameSafe(BeamLight->LightFunctionMaterial.Get()),
        BeamLight->LightFunctionFadeDistance,BeamLight->DisabledBrightness,BeamLight->Intensity,static_cast<int32>(BeamLight->GetLightUnits()),BeamLight->AttenuationRadius,
        BeamLight->InnerConeAngle,BeamLight->OuterConeAngle,BeamLight->VolumetricScatteringIntensity,BeamLight->CastShadows?1:0,
        SpillLight?SpillLight->Intensity:0.f,SpillLight?SpillLight->AttenuationRadius:0.f);
#endif
}

bool AFlashlight::HasWorkingHeldBeam() const
{
    // Do not infer comfort from an on flag alone or a stowed/dropped item.
    // No beam/battery/mobility/visibility mutation here.
    return bIsOn && IsHeld() && GetOwningCharacter()!=nullptr && !IsHidden() &&
        IsValid(BeamLight) && BeamLight->IsRegistered() && BeamLight->IsVisible() &&
        BeamLight->bAffectsWorld && BeamLight->Intensity>KINDA_SMALL_NUMBER;
}

void AFlashlight::Toggle()
{
	SetOn(!bIsOn);
}

void AFlashlight::SetOn(bool bNewOn)
{
	bIsOn = bNewOn;
	UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_FLASHLIGHT on=%d"), bIsOn ? 1 : 0);

	if (BeamLight)
	{
		BeamLight->SetVisibility(bIsOn);
	}

	if (SpillLight)
	{
		SpillLight->SetVisibility(bIsOn);
	}

	if (LensMaterial)
	{
		LensMaterial->SetVectorParameterValue(TEXT("Color"),
			bIsOn ? FLinearColor(1.0f, 0.92f, 0.70f) : FLinearColor(0.10f, 0.09f, 0.06f));
	}
    LogNearBeamState(bIsOn?TEXT("on"):TEXT("off"));
}
