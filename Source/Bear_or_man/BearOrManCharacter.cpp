// Copyright Epic Games, Inc. All Rights Reserved.

#include "BearOrManCharacter.h"

#include "EnemyCharacter.h"
#include "HostileMan.h"
#include "Cigarette.h"
#include "Flashlight.h"
#include "RavenPhone.h"
#include "ForestGenerator.h"
#include "HoldableActor.h"
#include "InventoryComponent.h"
#include "RavenLootPickup.h"
#include "RavenStages.h"
#include "TargetDummy.h"
#include "WeaponTypes.h"

#include "Camera/CameraComponent.h"
#include "Camera/CameraTypes.h"
#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "Components/CapsuleComponent.h"
#include "Components/InputComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Controller.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerStart.h"
#include "InputCoreTypes.h"
#include "Components/AudioComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundWaveProcedural.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "TimerManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "HAL/IConsoleManager.h"
#include "UObject/ConstructorHelpers.h"
#if !UE_BUILD_SHIPPING
#include "HAL/FileManager.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"
#include "RavenViewArtQA.h"
#endif

namespace
{
    // Quiet one-shot forest steps: a short boot impact under several smaller dry-leaf
    // snaps. No looping surface noise or drifting clock when the player is still.
    void PlayForestFootfall(UObject* Context, float Gait)
    {
        constexpr int32 Rate = 24000;
        constexpr int32 Count = 4560;
        TArray<int16> PCM;
        PCM.SetNumUninitialized(Count);
        FRandomStream Grains(FMath::Rand());
        const float BootHz = Grains.FRandRange(82.0f, 115.0f);
        const float Settle = Grains.FRandRange(0.047f, 0.075f);
        const float Drag = Grains.FRandRange(0.088f, 0.113f);
        float Filter = 0.0f;
        float Low = 0.0f;
        for (int32 I = 0; I < Count; ++I)
        {
            const float T = static_cast<float>(I) / Rate;
            const float Noise = Grains.FRandRange(-1.0f, 1.0f);
            Low += (Noise - Low) * 0.073f;
            Filter += (Noise - Filter) * 0.46f;
            const auto Grain = [T](float Offset, float Decay)
            {
                const float Q = FMath::Max(0.0f, T - Offset);
                return T < Offset ? 0.0f : FMath::Min(1.0f, Q * 1100.0f) * FMath::Exp(-Q * Decay);
            };
            const float Thud = (0.25f * FMath::Sin(2.0f * PI * BootHz * T) + 0.27f * Low) * Grain(0.0f, 39.0f);
            const float Crunch = (Filter - Low) * (0.67f * Grain(0.007f, 83.0f) +
                0.38f * Grain(Settle, 91.0f) + 0.19f * Grain(Drag, 54.0f));
            const float Tail = FMath::Min(1.0f, static_cast<float>(Count - 1 - I) / 260.0f);
            const float Sample = FMath::Clamp((Thud + Crunch) * Tail, -1.0f, 1.0f);
            PCM[I] = static_cast<int16>(Sample * 23000.0f);
        }
        USoundWaveProcedural* TexturedStep = NewObject<USoundWaveProcedural>();
        TexturedStep->SetSampleRate(Rate);
        TexturedStep->NumChannels = 1;
        TexturedStep->Duration = 0.19f;
        TexturedStep->bLooping = false;
        TexturedStep->QueueAudio(reinterpret_cast<const uint8*>(PCM.GetData()), PCM.Num() * sizeof(int16));
        if (UAudioComponent* Voice = UGameplayStatics::SpawnSound2D(Context, TexturedStep, 0.39f + 0.24f * Gait,
            Grains.FRandRange(0.93f, 1.08f)))
        {
            Voice->StopDelayed(0.22f);
        }
    }
}



#if !UE_BUILD_SHIPPING
namespace
{
    // Любой QA-переключатель -Raven* (кроме служебного -RavenStage=N) включает прежний
    // стартовый набор и прежний режим спавна: так старые проверки (RavenHumanSmoke,
    // RavenHumanLifecycleSmoke, RavenGameplaySmoke, RavenViewArtCheck, -RavenPerfCapture и др.)
    // работают без изменений. Обычная игра запускается без этих флагов.
    bool HasRavenQAFlags()
    {
        // Единый список QA-флагов — в RavenStages::HasQACommandLineFlags() (там же, где этапы).
        return RavenStages::HasQACommandLineFlags();
    }
}
#endif

#if !UE_BUILD_SHIPPING
void ScheduleRavenGameplaySmoke(ABearOrManCharacter* Player);
void ScheduleRavenHumanSmoke(ABearOrManCharacter* Player);
void ScheduleRavenThreadProbe(ABearOrManCharacter* Player);
#endif

ABearOrManCharacter::ABearOrManCharacter()
{
	PrimaryActorTick.bCanEverTick = true;

	// --- Значения по умолчанию ---
	WalkSpeed = 500.0f;
	SprintSpeed = 900.0f;
	JumpZVelocity = 505.0f;
	AirControl = 0.24f;

	BaseFOV = 90.0f;
	SprintFOV = 100.0f;
	FOVInterpSpeed = 8.0f;

	GrabRange = 300.0f;
	bSpawnTestPickups = false;
	bSpawnTestTargets = false;
	bSpawnTestEnemies = true;

	bIsSprinting = false;
	LastSlotCycleTime = -1.0f;

	// Отдача: критически задемпфированная пружина (без раскачки)
	RecoilSpringStiffness = 110.0f;
	RecoilSpringDamping = 2.0f * FMath::Sqrt(RecoilSpringStiffness);
	RecoilKickScale = 26.0f;
	RecoilMaxOffset = 10.0f;
	RecoilPitchOffset = 0.0f;
	RecoilYawOffset = 0.0f;
	RecoilPitchVelocity = 0.0f;
	RecoilYawVelocity = 0.0f;

	// Здоровье и страх
	MaxHealth = 100.0f;
	Health = MaxHealth;
	MaxFear = 100.0f;
	Fear = 0.0f;
	// Пассивный рост страха сильно замедлен (было 0.5/с): 0.10/с, с фонарём ~0.09/с, без ~0.11/с.
	FearPerSecond = 0.10f;
	StartingCigarettes = 3;
	// Стартовая выкладка: сейчас в руках только телефон. Оружие/сигареты/фонарик остаются в игре,
	// но на старте не выдаются (включаются флагами bStartWith* ниже; QA-флаги -Raven* дают прежний набор).
	bStartWithWeapons = false;
	bStartWithCigarettes = false;
	bStartWithFlashlight = false;
	bStartWithPhone = true;
	FearPerDamage = 1.5f;
	FearPerShot = 3.0f;
	PanicFearThreshold = 0.8f;
	PanicDamagePerSecond = 3.0f;

	// --- Капсула ---
	GetCapsuleComponent()->InitCapsuleSize(34.0f, 88.0f);

	// --- Вращение: персонаж поворачивается за камерой (вид от первого лица) ---
	bUseControllerRotationPitch = false;
	bUseControllerRotationYaw = true;
	bUseControllerRotationRoll = false;

	// --- Полнотельная модель не должна мешать обзору от первого лица ---
	GetMesh()->SetOwnerNoSee(true);

	// --- Камера от первого лица ---
	FirstPersonCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FirstPersonCamera"));
	FirstPersonCamera->SetupAttachment(GetCapsuleComponent());
	FirstPersonCamera->SetRelativeLocation(FVector(0.0f, 0.0f, 64.0f)); // уровень глаз
	FirstPersonCamera->bUsePawnControlRotation = false;                  // поворот камеры считаем сами: обзор + отдача
	FirstPersonCamera->FieldOfView = BaseFOV;
    FirstPersonCamera->PostProcessBlendWeight = 1.0f;
    FPostProcessSettings& ForestExposure = FirstPersonCamera->PostProcessSettings;
    // Fixed manual exposure: a dark scene stays dark instead of adapting toward daylight.
    ForestExposure.bOverride_AutoExposureMethod = true;
    ForestExposure.AutoExposureMethod = AEM_Manual;
    ForestExposure.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
    ForestExposure.AutoExposureApplyPhysicalCameraExposure = false;
    ForestExposure.bOverride_AutoExposureBias = true;
    ForestExposure.AutoExposureBias = 0.0f;
    ForestExposure.bOverride_BloomIntensity = true;
    ForestExposure.BloomIntensity = 0.11f;

	// --- Процедурные руки (заглушка: цилиндры + сферы) ---
	// Позже их можно заменить на настоящую модель рук с анимациями.
	ArmsRoot = CreateDefaultSubobject<USceneComponent>(TEXT("ArmsRoot"));
	ArmsRoot->SetupAttachment(FirstPersonCamera);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylinderFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereFinder(TEXT("/Engine/BasicShapes/Sphere.Sphere"));

	UStaticMesh* CylinderMesh = CylinderFinder.Succeeded() ? CylinderFinder.Object : nullptr;
	UStaticMesh* SphereMesh = SphereFinder.Succeeded() ? SphereFinder.Object : nullptr;

	auto CreateArmPart = [this](const TCHAR* Name, UStaticMesh* Asset, const FVector& Location, const FRotator& Rotation, const FVector& Scale)
	{
		UStaticMeshComponent* Part = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		Part->SetupAttachment(ArmsRoot);
		if (Asset)
		{
			Part->SetStaticMesh(Asset);
		}
		Part->SetRelativeLocation(Location);
		Part->SetRelativeRotation(Rotation);
		Part->SetRelativeScale3D(Scale);
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetGenerateOverlapEvents(false);
		Part->SetCastShadow(false);
		Part->bCastDynamicShadow = false;
		Part->SetOnlyOwnerSee(true);
		return Part;
	};

	// Предплечья: цилиндры, направленные вперёд-вверх
	LeftArm = CreateArmPart(TEXT("LeftArm"), CylinderMesh,
		FVector(20.0f, -18.0f, -27.0f), FRotator(-65.0f, 6.0f, 0.0f), FVector(0.07f, 0.07f, 0.42f));
	RightArm = CreateArmPart(TEXT("RightArm"), CylinderMesh,
		FVector(20.0f, 18.0f, -27.0f), FRotator(-65.0f, -6.0f, 0.0f), FVector(0.07f, 0.07f, 0.42f));

	// Кисти
	LeftHand = CreateArmPart(TEXT("LeftHand"), SphereMesh,
		FVector(42.0f, -16.0f, -14.0f), FRotator::ZeroRotator, FVector(0.12f));
	RightHand = CreateArmPart(TEXT("RightHand"), SphereMesh,
		FVector(42.0f, 16.0f, -14.0f), FRotator::ZeroRotator, FVector(0.12f));

	// --- Точка удержания предмета (перед лицом, между кистями) ---
	HoldPoint = CreateDefaultSubobject<USceneComponent>(TEXT("HoldPoint"));
	HoldPoint->SetupAttachment(FirstPersonCamera);
	HoldPoint->SetRelativeLocation(FVector(52.0f, 0.0f, -13.0f));

	// --- Точка крепления оружия (справа-снизу от центра) ---
	WeaponPoint = CreateDefaultSubobject<USceneComponent>(TEXT("WeaponPoint"));
	WeaponPoint->SetupAttachment(FirstPersonCamera);
	WeaponPoint->SetRelativeLocation(FVector(46.0f, 11.0f, -12.0f));

	// --- Инвентарь на 10 ячеек: сейчас на старте только телефон (выдаётся таймером в BeginPlay) ---
	Inventory = CreateDefaultSubobject<UInventoryComponent>(TEXT("Inventory"));

	// --- Этапы игры (список этапов, авто-переключение, параметры спавна врагов) ---
	StageComponent = CreateDefaultSubobject<URavenStageComponent>(TEXT("StageComponent"));

	ApplyMovementSettings();
}

void ABearOrManCharacter::BeginPlay()
{
	Super::BeginPlay();
    // Tested highlight roll-off: preserve fixed manual dark exposure and distant visibility.
    // No additional passes, light attenuation, eye adaptation or shadow lift.
    int32 RollOffMode=2;
#if !UE_BUILD_SHIPPING
    int32 RequestedRollOff=INDEX_NONE;
    if (FParse::Value(FCommandLine::Get(),TEXT("RavenHighlightRollOff="),RequestedRollOff))
    {
        RollOffMode=RequestedRollOff;
    }
#endif
    if (FirstPersonCamera)
    {
        auto& P=FirstPersonCamera->PostProcessSettings;
        const auto* DefaultTone=IConsoleManager::Get().FindConsoleVariable(TEXT("r.DefaultFeature.TonemappingMethod"));
        const auto* ToneOverride=IConsoleManager::Get().FindConsoleVariable(TEXT("r.LUT.TonemappingMethod"));
        const int32 ProjectTone=DefaultTone?DefaultTone->GetInt():INDEX_NONE;
        const int32 LUTTone=ToneOverride?ToneOverride->GetInt():INDEX_NONE;
        // Match renderer GetTonemappingMethod: an explicit camera mode supersedes
        // project default, and the renderer CVar can then supersede either.
        const int32 CameraTone=static_cast<int32>(P.TonemappingMethod);
        const int32 Tone=(LUTTone>=0)?LUTTone:
            ((P.bOverride_TonemappingMethod && (CameraTone==0 || CameraTone==1))?CameraTone:ProjectTone);
        const bool bFilmic=Tone!=1 && DefaultTone && ToneOverride;
        const bool bFixedDark=P.bOverride_AutoExposureMethod && P.AutoExposureMethod==AEM_Manual &&
            P.bOverride_AutoExposureApplyPhysicalCameraExposure && !P.AutoExposureApplyPhysicalCameraExposure &&
            P.bOverride_AutoExposureBias && FMath::IsNearlyZero(P.AutoExposureBias) &&
            FirstPersonCamera->PostProcessBlendWeight>=0.99f;
        const bool bWhite=(RollOffMode==1 || RollOffMode==3);
        const bool bGain=(RollOffMode==2 || RollOffMode==3);
        const bool bUnmodified=(!bWhite || !P.bOverride_FilmWhiteClip) &&
            (!bGain || (!P.bOverride_ColorGainHighlights && !P.bOverride_ColorCorrectionHighlightsMin &&
                       !P.bOverride_ColorCorrectionHighlightsMax));
        const bool bApplied=RollOffMode>=0 && RollOffMode<=3 && bFixedDark && bUnmodified &&
            (!bWhite || bFilmic);
        if (bApplied)
        {
            if (bWhite)
            {
                // Filmic white asymptote 1.0, rather than engine's default 1.04.
                // Keep default toe, shoulder and slope; no contrast change to shadows.
                P.bOverride_FilmWhiteClip=true;
                P.FilmWhiteClip=0.0f;
            }
            if (bGain)
            {
                // Scene-linear luminance weights before tonemapping. Values <=.85
                // see identity gain; smoothly compress only bright regions up to
                // the 5.0 threshold. Using W-only gain avoids hue rotation.
                P.bOverride_ColorGainHighlights=true;
                P.ColorGainHighlights=FVector4(1.0f,1.0f,1.0f,0.60f);
                P.bOverride_ColorCorrectionHighlightsMin=true;
                P.ColorCorrectionHighlightsMin=0.85f;
                P.bOverride_ColorCorrectionHighlightsMax=true;
                P.ColorCorrectionHighlightsMax=5.0f;
            }
        }
#if !UE_BUILD_SHIPPING
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_HIGHLIGHT_QA mode=%d applied=%d fixedManual=%d projectTone=%d lutOverride=%d cameraTone=%d filmic=%d originalOverridesSafe=%d whiteOverride=%d whiteClip=%.3f gainOverride=%d gainW=%.3f highMin=%.3f highMax=%.3f exposureBias=%.3f localShadow=%.3f localHighlight=%.3f slope=%.3f toe=%.3f shoulder=%.3f bloom=%.3f blend=%.3f"),
            RollOffMode,bApplied?1:0,bFixedDark?1:0,ProjectTone,LUTTone,CameraTone,bFilmic?1:0,bUnmodified?1:0,
            P.bOverride_FilmWhiteClip?1:0,P.FilmWhiteClip,P.bOverride_ColorGainHighlights?1:0,P.ColorGainHighlights.W,
            P.ColorCorrectionHighlightsMin,P.ColorCorrectionHighlightsMax,P.AutoExposureBias,P.LocalExposureShadowContrastScale,
            P.LocalExposureHighlightContrastScale,P.FilmSlope,P.FilmToe,P.FilmShoulder,P.BloomIntensity,FirstPersonCamera->PostProcessBlendWeight);
#endif
    }
#if !UE_BUILD_SHIPPING
    ScheduleRavenGameplaySmoke(this);
    ScheduleRavenHumanSmoke(this);
    ScheduleRavenThreadProbe(this);
#endif

	// Этапы игры: по умолчанию старт с первого этапа. Для QA-прогонов (-Raven*) сохраняется
	// прежний режим спавна, для ручной проверки этапов есть -RavenStage=N (1-based).
	if (StageComponent)
	{
		bool bQAStage = false;
#if !UE_BUILD_SHIPPING
		bQAStage = HasRavenQAFlags();
#endif
		if (bQAStage)
		{
			StageComponent->EnableLegacyQAStage();
		}
		else
		{
			int32 StartStageIndex = 0;
#if !UE_BUILD_SHIPPING
			int32 RequestedStage = 0;
			if (FParse::Value(FCommandLine::Get(), TEXT("RavenStage="), RequestedStage) && RequestedStage > 0)
			{
				StartStageIndex = RequestedStage - 1;
			}
#endif
			StageComponent->SetStageIndex(StartStageIndex);
		}
	}

	// Применяем настройки ещё раз на случай, если их поменяли в Blueprint-наследнике
	ApplyMovementSettings();
	ApplyArmsMaterials();

	// Процедурный лес строится до расстановки мишеней и врагов,
	// чтобы они падали уже на новую землю и не спавнились внутри деревьев
	AForestGenerator::SpawnIfNeeded(GetWorld(), GetActorLocation());

	if (bSpawnTestPickups)
	{
		SpawnTestPickups();
	}

	if (bSpawnTestTargets)
	{
		SpawnTestTargets();
	}

	if (bSpawnTestEnemies)
	{
		SpawnTestEnemies();
	}

	// Стартовые предметы выдаём чуть позже старта мира: иначе их BeginPlay
	// пересекается с BeginPlay мира и срабатывает ensure движка.
	// Набор зависит от флагов bStartWith* (сейчас — только телефон), а в QA-режимах
	// с любым флагом -Raven* (кроме -RavenStage) сохраняется прежний полный набор.
	{
		FTimerHandle FlashlightGiveTimer;
		GetWorldTimerManager().SetTimer(FlashlightGiveTimer, FTimerDelegate::CreateLambda([this]()
		{
			if (!Inventory)
			{
				return;
			}

			bool bQAStarterGear = false;
#if !UE_BUILD_SHIPPING
			bQAStarterGear = HasRavenQAFlags();
#endif
			const bool bGiveWeapons = bStartWithWeapons || bQAStarterGear;
			const bool bGiveCigarettes = bStartWithCigarettes || bQAStarterGear;
			const bool bGiveFlashlight = bStartWithFlashlight || bQAStarterGear;
			const bool bGivePhone = bStartWithPhone || bQAStarterGear;

			// Порядок как раньше: оружие (слоты 1–4), сигареты (5), телефон (6), фонарик (7).
			if (bGiveWeapons)
			{
				Inventory->AddItem(APistol::StaticClass());
				Inventory->AddItem(ARifle::StaticClass());
				Inventory->AddItem(AShotgun::StaticClass());
				Inventory->AddItem(ASniperRifle::StaticClass());
			}

			if (bGiveCigarettes)
			{
				for (int32 Index = 0; Index < StartingCigarettes; ++Index)
				{
					Inventory->AddItem(ACigarette::StaticClass());
				}
				if (StartingCigarettes > 0)
				{
					UE_LOG(LogTemp, Display, TEXT("CIGARETTE_GIVE count=%d"), StartingCigarettes);
				}
			}

			// Телефон — отдельный не стакаемый слот (ПКМ в руках открывает экран)
			if (bGivePhone && !Inventory->HasItemOfClass(ARavenPhone::StaticClass()))
			{
				const bool bPhoneAdded = Inventory->AddItem(ARavenPhone::StaticClass());
				UE_LOG(LogTemp, Display, TEXT("RAVEN_PHONE_GIVE added=%d"), bPhoneAdded ? 1 : 0);
			}

			if (bGiveFlashlight)
			{
				if (!Inventory->HasItemOfClass(AFlashlight::StaticClass()))
				{
					const bool bAdded = Inventory->AddItem(AFlashlight::StaticClass());
					UE_LOG(LogTemp, Warning, TEXT("FLASHLIGHT_GIVE added=%d current=%s"),
						bAdded ? 1 : 0, *GetNameSafe(Inventory->GetCurrentItem()));
				}
				else
				{
					UE_LOG(LogTemp, Warning, TEXT("FLASHLIGHT_GIVE skipped: already has flashlight"));
				}
			}

			UE_LOG(LogTemp, Display, TEXT("STARTER_LOADOUT weapons=%d cigarettes=%d phone=%d flashlight=%d qa=%d"),
				bGiveWeapons ? 1 : 0, bGiveCigarettes ? 1 : 0, bGivePhone ? 1 : 0, bGiveFlashlight ? 1 : 0, bQAStarterGear ? 1 : 0);
		}), 0.25f, false);
	}


}

void ABearOrManCharacter::ApplyMovementSettings()
{
	UCharacterMovementComponent* MoveComp = GetCharacterMovement();
	if (!MoveComp)
	{
		return;
	}

	MoveComp->bOrientRotationToMovement = false; // не разворачиваем персонажа по направлению движения
	MoveComp->MaxWalkSpeed = bIsSprinting ? SprintSpeed : WalkSpeed;
	MoveComp->JumpZVelocity = JumpZVelocity;
	MoveComp->AirControl = AirControl;

	MoveComp->MaxAcceleration = 1900.0f;
	MoveComp->BrakingDecelerationWalking = 2150.0f;
	MoveComp->GroundFriction = 6.5f;
    MoveComp->GravityScale = 1.12f;
    MoveComp->AirControlBoostMultiplier = 1.0f;
    MoveComp->bUseSeparateBrakingFriction = true;
    MoveComp->BrakingFriction = 4.5f;
    MoveComp->BrakingFrictionFactor = 1.0f;
}

void ABearOrManCharacter::ApplyArmsMaterials()
{
	UMaterialInterface* BaseMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	if (!BaseMaterial)
	{
		return;
	}

	auto ColorPart = [this, BaseMaterial](UStaticMeshComponent* Part, const FLinearColor& Color)
	{
		if (!Part)
		{
			return;
		}

		UMaterialInstanceDynamic* Material = UMaterialInstanceDynamic::Create(BaseMaterial, this);
		if (Material)
		{
			Material->SetVectorParameterValue(TEXT("Color"), Color);
			Part->SetMaterial(0, Material);
		}
	};

	// Тёмные рукава
	const FLinearColor SleeveColor(0.06f, 0.09f, 0.16f);
	ColorPart(LeftArm, SleeveColor);
	ColorPart(RightArm, SleeveColor);

	// Кожаные кисти
	const FLinearColor SkinColor(0.80f, 0.58f, 0.45f);
	ColorPart(LeftHand, SkinColor);
	ColorPart(RightHand, SkinColor);
}

void ABearOrManCharacter::SpawnTestPickups()
{
	UWorld* World = GetWorld();
	if (!World || !HasAuthority())
	{
		return;
	}

	const FVector Forward = GetActorForwardVector();
	const FVector Right = GetActorRightVector();

	// Небольшая грядка кубов прямо перед спавном игрока
	const FVector Base = GetActorLocation() + Forward * 180.0f + FVector(0.0f, 0.0f, 40.0f);

	for (int32 Index = 0; Index < 3; ++Index)
	{
		const FVector Location = Base + Right * (static_cast<float>(Index - 1) * 60.0f);

		FActorSpawnParameters SpawnParams;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

		World->SpawnActor<AHoldableActor>(AHoldableActor::StaticClass(), Location, FRotator::ZeroRotator, SpawnParams);
	}
}

void ABearOrManCharacter::SpawnTestTargets()
{
	UWorld* World = GetWorld();
	if (!World || !HasAuthority())
	{
		return;
	}

	const FVector Forward = GetActorForwardVector();
	const FVector Right = GetActorRightVector();

	for (int32 Index = 0; Index < 3; ++Index)
	{
		FVector Location = GetActorLocation()
			+ Forward * (520.0f + static_cast<float>(Index) * 320.0f)
			+ Right * (static_cast<float>(Index - 1) * 220.0f);

		// Ставим мишень на пол, найденный трассировкой вниз
		FHitResult GroundHit;
		FCollisionQueryParams QueryParams(FName(TEXT("TargetGroundTrace")), false, this);
		QueryParams.AddIgnoredActor(this);
		if (AForestGenerator* Forest = AForestGenerator::Get(this))
		{
			// Кроны не должны попадать под трассировку земли
			QueryParams.AddIgnoredActor(Forest);
		}

		const FVector TraceStart = Location + FVector(0.0f, 0.0f, 1000.0f);
		const FVector TraceEnd = Location - FVector(0.0f, 0.0f, 1000.0f);

		if (World->LineTraceSingleByChannel(GroundHit, TraceStart, TraceEnd, ECC_Visibility, QueryParams))
		{
			Location.Z = GroundHit.ImpactPoint.Z + 70.0f; // половина высоты мишени
		}
		else
		{
			Location.Z = 70.0f;
		}

		FActorSpawnParameters SpawnParams;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

		World->SpawnActor<ATargetDummy>(ATargetDummy::StaticClass(), Location, FRotator::ZeroRotator, SpawnParams);
	}
}

void ABearOrManCharacter::SpawnTestEnemies()
{
    UWorld* World = GetWorld();
    if (!World || !HasAuthority()) return;
#if !UE_BUILD_SHIPPING
    if (RavenViewArtQA::IsEnabled())
    {
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_VIEW_ART npcSuppressed=1 fixtureOnly=1"));
        return;
    }
    if (FParse::Param(FCommandLine::Get(),TEXT("RavenDirectionalSprintCheck")))
    {
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_PLAYER_MOTION_QA npcSuppressed=1 fixtureOnly=1"));
        return;
    }
    if (FParse::Param(FCommandLine::Get(),TEXT("RavenFearBreathCheck")))
    {
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_FEAR_BREATH_QA npcSuppressed=1 fixtureOnly=1"));
        return;
    }
    if (FParse::Param(FCommandLine::Get(),TEXT("RavenFearLightCheck")))
    {
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_FEAR_LIGHT_QA npcSuppressed=1 fixtureOnly=1"));
        return;
    }
    if (FParse::Param(FCommandLine::Get(),TEXT("RavenEnemySensesCheck")))
    {
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ENEMY_SENSES_QA npcSuppressed=1 fixtureOnly=1"));
        return;
    }
    if (RavenEscape::IsEnabled() && (FParse::Param(FCommandLine::Get(),TEXT("RavenEscapeRouteCheck")) ||
        FParse::Param(FCommandLine::Get(),TEXT("RavenEscapeStateCheck"))))
    {
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_QA npcSuppressed=1 fixtureOnly=1"));
        return;
    }
    int32 ReferenceCapture=INDEX_NONE;
    if(FParse::Value(FCommandLine::Get(),TEXT("RavenCapture="),ReferenceCapture)&&(ReferenceCapture==11||ReferenceCapture==12||ReferenceCapture==13))
    {
        if(ReferenceCapture==11){UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SENESCENT_CAPTURE_NPC spawnSuppressed=1 refillTimer=0"));}
        else if(ReferenceCapture==12){UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_COLD_CAMP_CAPTURE_NPC spawnSuppressed=1 refillTimer=0"));}
        else{UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SPLIT_LIMB_CAPTURE_NPC spawnSuppressed=1 refillTimer=0"));}
        return;
    }
#endif
    // Количество стартовых врагов и наличие медведя задаются текущим этапом игры (RavenStages.cpp):
    // на первом этапе враги появляются редко (1 человек), в QA-режимах — прежние 3.
    const FRavenStageDef* Stage = StageComponent ? StageComponent->GetStage() : nullptr;
    const int32 InitialHumans = Stage ? FMath::Max(0, Stage->InitialHumans) : 3;
    const bool bWantPassiveBear = Stage ? Stage->bPassiveBear : true;
    if (bWantPassiveBear)
    {
        SpawnPassiveBear(2000.f,3400.f);
    }
    // Initial scenes have not been presented yet: allow a reachable encounter
    // in front and place the other types to opposite sides of the player.
    for(int32 Index=0;Index<InitialHumans;++Index)
    {
        const int32 Variant=Index%3;
        if(!SpawnHumanEnemy(Variant,1250.f,2200.f,true))
            SpawnHumanEnemy(Variant,2200.f,3400.f,true);
    }
    const bool bSmoke=FParse::Param(FCommandLine::Get(),TEXT("RavenHumanSmoke")) ||
        FParse::Param(FCommandLine::Get(),TEXT("RavenGameplaySmoke"));
    if(!bSmoke)
        // Проверка подспавна раз в секунду; реальная частота попыток — из параметров этапа.
        GetWorldTimerManager().SetTimer(HumanSpawnTimer,this,&ABearOrManCharacter::MaintainHumanEnemies,1.f,true,1.f);
}

bool ABearOrManCharacter::SpawnPassiveBear(float Near,float Far)
{
    UWorld* World=GetWorld();if(!World||!HasAuthority())return false;
    const FVector Origin=GetActorLocation();
    for(int32 Attempt=0;Attempt<36;++Attempt)
    {
        const float Angle=FMath::FRandRange(0.f,2.f*PI),Dist=FMath::FRandRange(Near,Far);
        FVector Location=Origin+FVector(FMath::Cos(Angle)*Dist,FMath::Sin(Angle)*Dist,0);
        FCollisionQueryParams Params(SCENE_QUERY_STAT(PassiveBearSpawn),false,this);
        FHitResult Floor;
        if(!World->LineTraceSingleByChannel(Floor,Location+FVector(0,0,1100),Location-FVector(0,0,1800),ECC_Pawn,Params)||Floor.ImpactNormal.Z<.70f)continue;
        if(FMath::Abs(Floor.ImpactPoint.Z-Origin.Z)>650.f)continue;
        Location.Z=Floor.ImpactPoint.Z+75.f;
        if(World->OverlapBlockingTestByChannel(Location,FQuat::Identity,ECC_Pawn,FCollisionShape::MakeCapsule(55.f,70.f),Params))continue;
        const FTransform Placement(FRotator(0,FMath::FRandRange(0.f,360.f),0),Location);
        AEnemyCharacter* Bear=World->SpawnActorDeferred<AEnemyCharacter>(AEnemyCharacter::StaticClass(),Placement,nullptr,this,ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
        if(!Bear)continue;
        Bear->SetPassiveBear(true);UGameplayStatics::FinishSpawningActor(Bear,Placement);
        if(IsValid(Bear)){UE_LOG(LogTemp,Display,TEXT("RAVEN_BEAR_PASSIVE spawn distance=%.1fm"),Dist*.01f);return true;}
    }
    UE_LOG(LogTemp,Warning,TEXT("RAVEN_BEAR_PASSIVE no safe spawn; will retry"));
    return false;
}

bool ABearOrManCharacter::SpawnHumanEnemy(int32 Variant,float Near,float Far,bool bInitial)
{
    UWorld* World=GetWorld();if(!World||!HasAuthority())return false;
    const FVector Origin=GetActorLocation();
    const float Half=AHostileMan::VariantHalfHeight(Variant);
    const float Radius=Variant==1?42.f:35.f;
    FVector Forward=GetActorForwardVector();
    FVector ViewOrigin=Origin+FVector(0,0,65);
    if(FirstPersonCamera){Forward=FirstPersonCamera->GetForwardVector().GetSafeNormal2D();ViewOrigin=FirstPersonCamera->GetComponentLocation();}
    if(Forward.IsNearlyZero()) Forward=GetActorForwardVector().GetSafeNormal2D();
    // Снимок реестра врагов один раз на попытку спавна (вместо обхода всего мира в каждой из 64 попыток).
    const TArray<TWeakObjectPtr<AEnemyCharacter>> KnownEnemies = AEnemyCharacter::GetAllEnemies();
    for(int32 Attempt=0;Attempt<64;++Attempt)
    {
        const float Dist=FMath::FRandRange(Near,Far);
        float Angle=FMath::FRandRange(-180.f,180.f);
        bool bFrontSector=false;
        if(bInitial&&Attempt<32)
        {
            const float Center=Variant==0?0.f:(Variant==1?115.f:-115.f);
            Angle=Center+FMath::FRandRange(-36.f,36.f);
        }
        else if(Attempt<44)
        {
            // Подспавн — в секторе перед игроком (радиус Near..Far), чтобы он успел заметить фигуру.
            Angle=FMath::FRandRange(-60.f,60.f);
            bFrontSector=true;
        }
        const FVector Direction=Forward.RotateAngleAxis(Angle,FVector::UpVector).GetSafeNormal2D();
        FVector Location=Origin+Direction*Dist;
        FCollisionQueryParams Params(SCENE_QUERY_STAT(HumanSpawnGround),false,this);
        FHitResult Floor;
        if(!World->LineTraceSingleByChannel(Floor,Location+FVector(0,0,1000),Location-FVector(0,0,1800),ECC_Pawn,Params)||Floor.ImpactNormal.Z<.69f)continue;
        if(FMath::Abs(Floor.ImpactPoint.Z-Origin.Z)>650.f)continue;
        Location.Z=Floor.ImpactPoint.Z+Half+4.f;
        if(World->OverlapBlockingTestByChannel(Location,FQuat::Identity,ECC_Pawn,FCollisionShape::MakeCapsule(Radius,Half),Params))continue;
        bool bCrowded=false;
        for (const TWeakObjectPtr<AEnemyCharacter>& WeakEnemy : KnownEnemies)
        {
            AEnemyCharacter* Enemy=WeakEnemy.Get();
            if(IsValid(Enemy)&&Enemy->GetHealthPercent()>0 && FVector::DistSquared2D(Enemy->GetActorLocation(),Location)<FMath::Square(650.f)){bCrowded=true;break;}
        }
        if(bCrowded)continue;
        // Подспавн — на открытом месте в поле зрения игрока (чтобы он успел заметить фигуру в радиусе появления),
        // а не за спиной/за деревьями; после 44 попыток допускается любое место.
        FHitResult Sight;
        const bool bBlocked=World->LineTraceSingleByChannel(Sight,ViewOrigin,Location+FVector(0,0,Half*.5f),ECC_Visibility,Params);
        const float Facing=FVector::DotProduct(Forward,Direction);
        if(bFrontSector&&(bBlocked||Facing<0.30f))continue;
        if(bInitial&&Variant==0&&Attempt<32&&bBlocked)continue;
        // At start, face roughly toward player so the first encounter reads as
        // a person in the forest rather than a silent NPC behind a trunk.
        const float Yaw=bInitial?(Origin-Location).Rotation().Yaw+FMath::FRandRange(-45.f,45.f):FMath::FRandRange(0.f,360.f);
        const FTransform Placement(FRotator(0,Yaw,0),Location);
        AHostileMan* Human=World->SpawnActorDeferred<AHostileMan>(AHostileMan::StaticClass(),Placement,nullptr,this,ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
        if(!Human)continue;
        Human->ConfigureVariant(Variant);UGameplayStatics::FinishSpawningActor(Human,Placement);
        if(IsValid(Human)){UE_LOG(LogTemp,Display,TEXT("RAVEN_HUMAN_POP spawn=%d distance=%.1fm initial=%d occluded=%d"),Variant,Dist*.01f,bInitial,bBlocked);return true;}
    }
    UE_LOG(LogTemp,Warning,TEXT("RAVEN_HUMAN_POP no safe spawn variant=%d; retry"),Variant);
    return false;
}

void ABearOrManCharacter::MaintainHumanEnemies()
{
    if(!HasAuthority()||!GetWorld()||GetHealth()<=0)return;
    const FRavenStageDef* Stage = StageComponent ? StageComponent->GetStage() : nullptr;
    if(!Stage) return;
    const FVector Here=GetActorLocation();
    int32 Alive=0,NearAlive=0,PerVariant[3]={0,0,0};
    bool bHasPassiveBear=false;
    // Копия реестра: ниже часть NPC может быть уничтожена, а список — пополниться новыми.
    const TArray<TWeakObjectPtr<AEnemyCharacter>> KnownEnemies = AEnemyCharacter::GetAllEnemies();
    for (const TWeakObjectPtr<AEnemyCharacter>& WeakEnemy : KnownEnemies)
    {
        AEnemyCharacter* Enemy=WeakEnemy.Get();
        if(!IsValid(Enemy)||Enemy->GetHealthPercent()<=0.f)continue;
        const double Distance2=FVector::DistSquared2D(Enemy->GetActorLocation(),Here);
        if(Enemy->IsPassiveBear())
        {
            if(Distance2>FMath::Square(9000.f)){Enemy->Destroy();continue;}
            bHasPassiveBear=true;
            continue;
        }
        AHostileMan* Human=Cast<AHostileMan>(Enemy);
        if(!Human||Human->IsDead())continue;
        // Distant living NPCs are recycled outside the player's visibility.
        // Dead bodies remain in the world.
        if(Distance2>FMath::Square(9000.f)){Human->Destroy();continue;}
        ++Alive;
        if(Distance2<FMath::Square(4800.f)){++NearAlive;++PerVariant[FMath::Clamp(Human->GetVariant(),0,2)];}
    }
    const bool bLifecycleSmoke=FParse::Param(FCommandLine::Get(),TEXT("RavenHumanLifecycleSmoke"));
    if(Stage->bPassiveBear&&!bHasPassiveBear&&!bLifecycleSmoke)SpawnPassiveBear(2300.f,3900.f);

    // Подспавн людей — по параметрам текущего этапа (интервал + шанс): на ранних этапах враги редки.
    if(!StageComponent || !StageComponent->ShouldAttemptSpawn(GetWorld()->GetTimeSeconds()))
    {
        return;
    }
    const int32 TargetNear=FMath::Max(0,Stage->TargetNearHumans);
    const int32 MaxAlive=FMath::Max(0,Stage->MaxAliveHumans);
    for(int32 Refill=0;Refill<2&&Alive<MaxAlive&&NearAlive<TargetNear;++Refill)
    {
        int32 Variant=FMath::RandRange(0,2);
        for(int32 I=0;I<3;++I)if(PerVariant[I]<PerVariant[Variant])Variant=I;
        if(!SpawnHumanEnemy(Variant,1800.f,3200.f)) break;
        ++Alive;++NearAlive;++PerVariant[Variant];
        UE_LOG(LogTemp,Display,TEXT("RAVEN_HUMAN_POP refill alive=%d near=%d target=%d"),Alive,NearAlive,TargetNear);
    }
}


void ABearOrManCharacter::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	GetWorldTimerManager().ClearTimer(HumanSpawnTimer);
    HorrorAudio.Stop();
    Super::EndPlay(EndPlayReason);
}

namespace
{
    bool UseLegacyDirectionalSprint()
    {
        static const bool bLegacy=FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyDirectionalSprint")) ||
            FParse::Param(FCommandLine::Get(),TEXT("RavenBaseline")) ||
            FParse::Param(FCommandLine::Get(),TEXT("RavenReferenceBaseline"));
        return bLegacy;
    }

    bool UseLegacyFearLight()
    {
        static const bool bLegacy=FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyFearLight")) ||
            FParse::Param(FCommandLine::Get(),TEXT("RavenBaseline")) ||
            FParse::Param(FCommandLine::Get(),TEXT("RavenReferenceBaseline"));
        return bLegacy;
    }

    // 0% extra speed directly backward, 38% sideways and 100% forward.
    // Smooth at both ends and at the side transition, based on actual
    // normalized movement intent vs view yaw, not persistent pressed keys.
    float DirectionalSprintBoost(float ForwardDot)
    {
        const float D=FMath::Clamp(ForwardDot,-1.f,1.f);
        const float T=D<0.f?D+1.f:D;
        const float Ease=T*T*(3.f-2.f*T);
        return D<0.f?.38f*Ease:.38f+.62f*Ease;
    }
}

void ABearOrManCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
#if !UE_BUILD_SHIPPING
    static const bool bDirectionalSprintCheck=FParse::Param(FCommandLine::Get(),TEXT("RavenDirectionalSprintCheck"));
    if (bDirectionalSprintCheck) { UpdateDirectionalSprintQA(); }
#endif
    if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
    {
        float TargetSpeed = bIsSprinting ? SprintSpeed : WalkSpeed;
        if (bIsSprinting && SprintSpeed>WalkSpeed && Controller && MoveComp->IsMovingOnGround() &&
            !UseLegacyDirectionalSprint())
        {
            // Use the movement component's actually processed acceleration. A
            // zero-input frame does not invent a direction. Air control, normal
            // walking and forward sprint are unchanged.
            const FVector Intent=MoveComp->GetCurrentAcceleration().GetSafeNormal2D();
            if (!Intent.IsNearlyZero())
            {
                const FRotator Yaw(0.f,Controller->GetControlRotation().Yaw,0.f);
                const FVector Forward=FRotationMatrix(Yaw).GetUnitAxis(EAxis::X);
                const float Boost=DirectionalSprintBoost(static_cast<float>(FVector::DotProduct(Intent,Forward)));
                TargetSpeed=FMath::Lerp(WalkSpeed,SprintSpeed,Boost);
            }
        }
        const float RampRate = FMath::Max(SprintSpeed - WalkSpeed, 1.0f) / (bIsSprinting ? 0.28f : 0.20f);
        MoveComp->MaxWalkSpeed = FMath::FInterpConstantTo(MoveComp->MaxWalkSpeed, TargetSpeed, DeltaSeconds, RampRate);
    }
    LandingFeedbackTime = FMath::Max(0.0f, LandingFeedbackTime - DeltaSeconds);

	// Плавно меняем FOV при спринте, чтобы движение ощущалось быстрее
	if (FirstPersonCamera)
	{
		const float Speed = GetVelocity().Size2D();
        const float SprintAlpha = FMath::Clamp((Speed - WalkSpeed) / FMath::Max(SprintSpeed - WalkSpeed, 1.0f), 0.0f, 1.0f);
		const float TargetFOV = BaseFOV + FMath::Clamp(SprintFOV - BaseFOV, 0.0f, 4.0f) * SprintAlpha;
		FirstPersonCamera->FieldOfView = FMath::FInterpTo(FirstPersonCamera->FieldOfView, TargetFOV, DeltaSeconds, FOVInterpSpeed);
	}

	UpdateRecoil(DeltaSeconds);
	UpdateFear(DeltaSeconds);
    UpdateStepFeedback(DeltaSeconds);
    if (RavenForestAudio::FState::IsEnabled()) { HorrorAudio.UpdateAmbient(this); }
	UpdateArms(DeltaSeconds);
    if (RavenEscape::IsEnabled()) { UpdateEscapeLoop(DeltaSeconds); }
#if !UE_BUILD_SHIPPING
    if (RavenViewArtQA::IsEnabled()) { RavenViewArtQA::Update(this); }
#endif
}

#if !UE_BUILD_SHIPPING
void ABearOrManCharacter::UpdateDirectionalSprintQA()
{
    UWorld* World=GetWorld();
    APlayerController* PC=Cast<APlayerController>(Controller);
    UCharacterMovementComponent* Move=GetCharacterMovement();
    if (!World || !PC || !Move || !IsLocallyControlled()) { return; }
    const double Now=World->GetTimeSeconds();
    auto& Q=MotionQA;
    if (Q.Stage==4) { return; }
    const auto Finish=[&](bool bPass,const TCHAR* Reason)
    {
        Q.Stage=4;
        StopSprint();
        ConsumeMovementInputVector();
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_PLAYER_MOTION_QA complete pass=%d phases=%d legacy=%d reason=%s"),
            bPass,Q.Phase,UseLegacyDirectionalSprint(),Reason);
        PC->ConsoleCommand(TEXT("quit"));
    };
    const auto Grounded=[&]()
    {
        return Move->IsMovingOnGround() && Move->CurrentFloor.IsWalkableFloor() &&
            Move->CurrentFloor.HitResult.GetActor()==AForestGenerator::Get(this);
    };
    const auto ResetPhase=[&]()
    {
        // Only fixture resets position, to the same proven real terrain start.
        // Every measured movement thereafter uses ordinary input functions.
        Move->StopMovementImmediately();
        ConsumeMovementInputVector();
        StopSprint();
        SetActorLocation(Q.Start,false,nullptr,ETeleportType::TeleportPhysics);
        const float Yaw=Q.Lane.Rotation().Yaw+(Q.Phase==2?-90.f:(Q.Phase==0||Q.Phase==3?180.f:0.f));
        PC->SetControlRotation(FRotator(0.f,Yaw,0.f));
        Q.Stage=1; Q.StageStart=Now; Q.StableSince=-1.0;
        Q.SpeedMin=BIG_NUMBER; Q.SpeedMax=0.f; Q.CapMin=BIG_NUMBER; Q.CapMax=0.f;
        Q.DotSum=0.f; Q.Samples=0; Q.BadGround=0;
    };
    if (Q.Stage==0)
    {
        if (Now<1.0 || !Grounded() || GetVelocity().Size2D()>20.f)
        {
            if (Now>8.0) { Finish(false,TEXT("no_stable_initial_floor")); }
            return;
        }
        AForestGenerator* Forest=AForestGenerator::Get(this);
        if (!Forest) { Finish(false,TEXT("no_forest")); return; }
        // Select one 15m+ clear lane on actual forest ground. Same world path
        // for walk-back, sprint-forward, sprint-side and sprint-back; only
        // facing differs. Bounded offline fixture, never a production trace.
        const FVector Origin=GetActorLocation();
        const float Half=GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
        const float Radius=GetCapsuleComponent()->GetScaledCapsuleRadius();
        const float Length=FMath::Max(1500.f,SprintSpeed*1.35f+220.f);
        const int32 Segments=FMath::CeilToInt(Length/100.f);
        FCollisionQueryParams Trace(SCENE_QUERY_STAT(RavenPlayerMotionLane),false,this);
        const FCollisionShape Shape=FCollisionShape::MakeCapsule(Radius+2.f,Half-2.f);
        bool bFound=false;
        for (const FVector Offset : {FVector::ZeroVector,FVector(350,0,0),FVector(-350,0,0),FVector(0,350,0),FVector(0,-350,0)})
        {
            for (int32 Heading=0;Heading<12 && !bFound;++Heading)
            {
                const FVector Direction=FRotator(0.f,Heading*30.f,0.f).Vector().GetSafeNormal2D();
                FVector First=FVector::ZeroVector,Previous=FVector::ZeroVector;
                bool bClear=true;
                for (int32 I=0;I<=Segments;++I)
                {
                    const FVector P=Origin+Offset+Direction*(Length*I/Segments);
                    FHitResult Floor;
                    if (!World->LineTraceSingleByChannel(Floor,P+FVector(0,0,500),P-FVector(0,0,850),ECC_Pawn,Trace) ||
                        Floor.GetActor()!=Forest || Floor.ImpactNormal.Z<.82f)
                    { bClear=false; break; }
                    const FVector Center=Floor.ImpactPoint+FVector(0,0,Half+12.f);
                    if (I==0)
                    {
                        First=Center;
                        if (World->OverlapBlockingTestByChannel(Center,FQuat::Identity,ECC_Pawn,Shape,Trace))
                        { bClear=false; break; }
                    }
                    else
                    {
                        FHitResult Obstacle;
                        if (FMath::Abs(Center.Z-Previous.Z)>35.f ||
                            World->SweepSingleByChannel(Obstacle,Previous,Center,FQuat::Identity,ECC_Pawn,Shape,Trace))
                        { bClear=false; break; }
                    }
                    Previous=Center;
                }
                if (bClear) { Q.Start=First; Q.Lane=Direction; bFound=true; }
            }
            if (bFound) { break; }
        }
        if (!bFound) { Finish(false,TEXT("no_clear_real_lane")); return; }
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_PLAYER_MOTION_QA lane lengthM=%.2f start=%s direction=%s walk=%.2f sprint=%.2f"),
            Length/100.f,*Q.Start.ToString(),*Q.Lane.ToString(),WalkSpeed,SprintSpeed);
        ResetPhase();
        return;
    }
    if (Q.Stage==1)
    {
        if (Grounded() && GetVelocity().Size2D()<20.f)
        { if (Q.StableSince<0.0) { Q.StableSince=Now; } }
        else { Q.StableSince=-1.0; }
        if (Q.StableSince>=0.0 && Now-Q.StableSince>=.30)
        {
            if (Q.Phase!=0) { StartSprint(); }
            Q.Stage=2; Q.StageStart=Now;
        }
        else if (Now-Q.StageStart>2.5) { Finish(false,TEXT("phase_floor_not_stable")); }
        return;
    }
    if (Q.Stage==2)
    {
        const double Elapsed=Now-Q.StageStart;
        if (Elapsed<1.35)
        {
            // Invoke original controller-relative axis handlers, not a velocity
            // override. Sprint and release use original action callbacks.
            if (Q.Phase==2) { MoveRight(1.f); }
            else { MoveForward(Q.Phase==1?1.f:-1.f); }
            if (Elapsed>=.95)
            {
                const float Speed=GetVelocity().Size2D();
                const float Cap=Move->MaxWalkSpeed;
                const FVector Intent=Move->GetCurrentAcceleration().GetSafeNormal2D();
                const FVector View=FRotationMatrix(FRotator(0.f,PC->GetControlRotation().Yaw,0.f)).GetUnitAxis(EAxis::X);
                Q.SpeedMin=FMath::Min(Q.SpeedMin,Speed);Q.SpeedMax=FMath::Max(Q.SpeedMax,Speed);
                Q.CapMin=FMath::Min(Q.CapMin,Cap);Q.CapMax=FMath::Max(Q.CapMax,Cap);
                Q.DotSum+=static_cast<float>(FVector::DotProduct(Intent,View));++Q.Samples;
                if (!Grounded() || Intent.IsNearlyZero()) { ++Q.BadGround; }
            }
            return;
        }
        Q.ReleasePosition=GetActorLocation();
        Q.DriveTravel=FVector::DotProduct(Q.ReleasePosition-Q.Start,Q.Lane);
        StopSprint();
        ConsumeMovementInputVector();
        Q.Stage=3;Q.StageStart=Now;
        return;
    }
    if (Q.Stage==3 && Now-Q.StageStart>=.60)
    {
        const bool bLegacy=UseLegacyDirectionalSprint();
        const float Expected=Q.Phase==0?WalkSpeed:
            bLegacy||Q.Phase==1?SprintSpeed:
            Q.Phase==2?FMath::Lerp(WalkSpeed,SprintSpeed,.38f):WalkSpeed;
        const float ExpectedDot=Q.Phase==1?1.f:Q.Phase==2?0.f:-1.f;
        const float Dot=Q.Samples>0?Q.DotSum/Q.Samples:999.f;
        const float StopSpeed=GetVelocity().Size2D();
        const float StopTravel=FVector::Dist2D(Q.ReleasePosition,GetActorLocation());
        const float SpeedTolerance=FMath::Max(40.f,Expected*.09f);
        const bool bPass=Q.Samples>=6 && Q.BadGround==0 && FMath::Abs(Dot-ExpectedDot)<.07f &&
            FMath::Abs(Q.CapMin-Expected)<4.f && FMath::Abs(Q.CapMax-Expected)<4.f &&
            FMath::Abs(Q.SpeedMin-Expected)<SpeedTolerance && FMath::Abs(Q.SpeedMax-Expected)<SpeedTolerance &&
            Q.DriveTravel>Expected*.65f && StopSpeed<25.f && StopTravel<180.f &&
            FMath::Abs(Move->MaxWalkSpeed-WalkSpeed)<5.f && Grounded() && !IsSprinting();
        const TCHAR* Label=Q.Phase==0?TEXT("walk_back"):Q.Phase==1?TEXT("sprint_forward"):
            Q.Phase==2?TEXT("sprint_side"):TEXT("sprint_back");
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_PLAYER_MOTION_QA phase=%s pass=%d expected=%.2f speedMin=%.2f speedMax=%.2f capMin=%.2f capMax=%.2f intentDot=%.3f samples=%d badGround=%d travelCm=%.2f stopSpeed=%.2f stopTravelCm=%.2f releaseCap=%.2f sprintFlag=%d"),
            Label,bPass,Expected,Q.SpeedMin,Q.SpeedMax,Q.CapMin,Q.CapMax,Dot,Q.Samples,Q.BadGround,
            Q.DriveTravel,StopSpeed,StopTravel,Move->MaxWalkSpeed,IsSprinting());
        if (!bPass) { Finish(false,TEXT("phase_failed")); return; }
        ++Q.Phase;
        if (Q.Phase==4) { Finish(true,TEXT("all_real_input_phases")); return; }
        ResetPhase();
    }
}
#endif

bool ABearOrManCharacter::IsEscapeLoopActive() const
{
    return RavenEscape::IsEnabled();
}

FString ABearOrManCharacter::GetEscapePrompt() const
{
    return RavenEscape::IsEnabled()?EscapePrompt:FString{};
}

bool ABearOrManCharacter::HasEscapeWinMessage() const
{
    return RavenEscape::IsEnabled() && EscapeSession.Phase==RavenEscape::EPhase::Won &&
        GetWorld() && GetWorld()->GetTimeSeconds()-EscapeSession.WinAt<8.0;
}

void ABearOrManCharacter::GetEscapeJournalLines(TArray<FString>& Out) const
{
    Out.Reset();
    if (!RavenEscape::IsEnabled() || !EscapeSession.bJournalOpen) { return; }
    Out.Add(TEXT("\u0410\u0432\u0430\u0440\u0438\u0439\u043d\u0430\u044f \u0441\u0432\u044f\u0437\u044c"));
    if (!EscapeSession.bReady)
    {
        Out.Add(TEXT("\u041f\u0440\u043e\u0432\u0435\u0440\u044f\u0435\u043c \u0440\u0430\u0439\u043e\u043d..."));return;
    }
    const auto Phase=EscapeSession.Phase;
    if (Phase==RavenEscape::EPhase::Free)
    {
        Out.Add(TEXT("\u0421\u0432\u044f\u0437\u044c \u0432 \u044d\u0442\u043e\u043c \u0440\u0430\u0439\u043e\u043d\u0435 \u043d\u0435\u0434\u043e\u0441\u0442\u0443\u043f\u043d\u0430. \u0421\u0432\u043e\u0431\u043e\u0434\u043d\u043e\u0435 \u0438\u0441\u0441\u043b\u0435\u0434\u043e\u0432\u0430\u043d\u0438\u0435."));
        return;
    }
    if (Phase==RavenEscape::EPhase::Won)
    {
        Out.Add(TEXT("\u0421\u0432\u044f\u0437\u044c \u0443\u0441\u0442\u0430\u043d\u043e\u0432\u043b\u0435\u043d\u0430. \u0421\u043f\u0430\u0441\u0430\u0442\u0435\u043b\u0438 \u043f\u0440\u0438\u043d\u044f\u043b\u0438 \u0441\u0438\u0433\u043d\u0430\u043b."));
        Out.Add(TEXT("\u0412\u044b \u043d\u0430\u0448\u043b\u0438 \u0441\u043f\u043e\u0441\u043e\u0431 \u0432\u044b\u0431\u0440\u0430\u0442\u044c\u0441\u044f. \u041c\u043e\u0436\u043d\u043e \u043f\u0440\u043e\u0434\u043e\u043b\u0436\u0430\u0442\u044c \u0438\u0441\u0441\u043b\u0435\u0434\u043e\u0432\u0430\u043d\u0438\u0435."));return;
    }
    if (Phase==RavenEscape::EPhase::FindNote) { Out.Add(TEXT("\u041d\u0430\u0439\u0434\u0438\u0442\u0435 \u0437\u0430\u043f\u0438\u0441\u043a\u0443 \u0441\u043d\u0430\u0440\u0443\u0436\u0438 \u043e\u0445\u043e\u0442\u043d\u0438\u0447\u044c\u0435\u0439 \u0438\u0437\u0431\u044b.")); }
    else { Out.Add(TEXT("\u0410\u0432\u0430\u0440\u0438\u0439\u043d\u0430\u044f \u0440\u0430\u0446\u0438\u044f \u043d\u0430\u0445\u043e\u0434\u0438\u0442\u0441\u044f \u0443 \u043e\u0441\u043d\u043e\u0432\u0430\u043d\u0438\u044f \u0432\u044b\u0448\u043a\u0438.")); }
    const RavenEscape::FSite Site=EscapeSession.CurrentSite();
    if (Site.bValid) { Out.Add(RavenEscape::Bearing(EscapeSession.Reference,Site.World)); }
    else if (Phase==RavenEscape::EPhase::FindRadio) { Out.Add(TEXT("\u0422\u043e\u0447\u043d\u044b\u0439 \u043a\u0443\u0440\u0441 \u043d\u0435\u0438\u0437\u0432\u0435\u0441\u0442\u0435\u043d. \u0418\u0449\u0438\u0442\u0435 \u0434\u0440\u0443\u0433\u0443\u044e \u0432\u044b\u0448\u043a\u0443.")); }
    if (Controller)
    {
        const int32 Heading=(FMath::RoundToInt(Controller->GetControlRotation().Yaw/10.0)*10+360)%360;
        Out.Add(FString::Printf(TEXT("\u041a\u043e\u043c\u043f\u0430\u0441: %03d \u0433\u0440\u0430\u0434. (\u0441\u0435\u0432\u0435\u0440 = 000)."),Heading));
    }
    if (Phase==RavenEscape::EPhase::Calling) { Out.Add(TEXT("\u041e\u0441\u0442\u0430\u0432\u0430\u0439\u0442\u0435\u0441\u044c \u0440\u044f\u0434\u043e\u043c \u0441 \u0440\u0430\u0446\u0438\u0435\u0439 \u0434\u043e \u0443\u0441\u0442\u0430\u043d\u043e\u0432\u043b\u0435\u043d\u0438\u044f \u0441\u0432\u044f\u0437\u0438.")); }
    if (!EscapeSession.Status.IsEmpty()) { Out.Add(EscapeSession.Status); }
}

void ABearOrManCharacter::RefreshEscapeHint()
{
    if (!EscapeSession.bReady || !EscapeForest.IsValid()) { return; }
    auto& S=EscapeSession;
    if (S.Phase!=RavenEscape::EPhase::FindNote && S.Phase!=RavenEscape::EPhase::FindRadio) { return; }
    RavenEscape::FSite& Current=S.Phase==RavenEscape::EPhase::FindNote?S.Note:S.Radio;
    if (Current.bValid && !EscapeForest->IsEscapeSiteUnavailable(Current)) { return; }
    const double Now=GetWorld()?GetWorld()->GetTimeSeconds():0.0;
    if (Now<NextEscapeHintRefresh) { return; }
    NextEscapeHintRefresh=Now+3.0;
    RavenEscape::FSite Replacement;
    if (EscapeForest->FindEscapeSite(Current.Role,S.Reference,Current.Tile,Replacement))
    {
        Current=Replacement;
        S.Status=TEXT("\u041f\u0440\u0435\u0434\u044b\u0434\u0443\u0449\u0435\u0435 \u043c\u0435\u0441\u0442\u043e \u043d\u0435\u0434\u043e\u0441\u0442\u0443\u043f\u043d\u043e. \u0417\u0430\u043f\u0438\u0441\u0430\u043d \u043d\u043e\u0432\u044b\u0439 \u043a\u0443\u0440\u0441.");
        if (RavenEscape::IsCheck())
        { UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_HINT_FALLBACK tile=%d,%d role=%d"),Current.Tile.X,Current.Tile.Y,static_cast<int32>(Current.Role)); }
    }
    else
    {
        // No misleading mandatory location. Any real accessible object of the
        // right type still works; user may ignore this optional search.
        Current.bValid=false;
        S.Status=TEXT("\u041d\u0435\u0442 \u043f\u0440\u043e\u0432\u0435\u0440\u0435\u043d\u043d\u043e\u0433\u043e \u043a\u0443\u0440\u0441\u0430. \u0418\u0449\u0438\u0442\u0435 \u0434\u0440\u0443\u0433\u0443\u044e \u0442\u043e\u0447\u043a\u0443.");
        if (S.Phase==RavenEscape::EPhase::FindNote) { S.Status=TEXT("\u041d\u0435\u0442 \u043f\u0440\u043e\u0432\u0435\u0440\u0435\u043d\u043d\u043e\u0433\u043e \u043a\u0443\u0440\u0441\u0430 \u043a \u0438\u0437\u0431\u0435. \u0421\u0432\u043e\u0431\u043e\u0434\u043d\u043e\u0435 \u0438\u0441\u0441\u043b\u0435\u0434\u043e\u0432\u0430\u043d\u0438\u0435."); }
    }
}

void ABearOrManCharacter::ToggleEscapeJournal()
{
    if (!RavenEscape::IsEnabled()) { return; }
    EscapeSession.bJournalOpen=!EscapeSession.bJournalOpen;
    if (EscapeSession.bJournalOpen) { RefreshEscapeHint(); }
}

bool ABearOrManCharacter::TryEscapeInteract()
{
    if (!RavenEscape::IsEnabled() || !EscapeSession.bReady || !EscapeForest.IsValid() || Health<=0.f) { return false; }
    RavenEscape::FTarget Target;
    if (!EscapeForest->FindEscapeTargetInReach(this,GrabRange,Target)) { return false; }
    auto& S=EscapeSession;
    if (S.Phase==RavenEscape::EPhase::FindNote && Target.Site.Role==RavenEscape::ERole::Note)
    {
        S.Phase=RavenEscape::EPhase::FindRadio;
        S.Reference=Target.Site.World;S.Note=Target.Site;S.Status=TEXT("\u0412 \u0437\u0430\u043f\u0438\u0441\u043a\u0435 \u0443\u043a\u0430\u0437\u0430\u043d\u0430 \u0430\u0432\u0430\u0440\u0438\u0439\u043d\u0430\u044f \u0440\u0430\u0446\u0438\u044f.");
        RavenEscape::FSite Nearest;
        if (EscapeForest->FindEscapeSite(RavenEscape::ERole::Radio,S.Reference,FIntPoint(MAX_int32,MAX_int32),Nearest))
        { S.Radio=Nearest; }
        else { S.Radio.bValid=false;S.Radio.Role=RavenEscape::ERole::Radio; }
        // Journal is user-controlled; briefly provide a local textual notice.
        EscapePrompt=TEXT("\u0417\u0430\u043f\u0438\u0441\u043a\u0430 \u043f\u0440\u043e\u0447\u0438\u0442\u0430\u043d\u0430. Tab \u2014 \u0436\u0443\u0440\u043d\u0430\u043b.");
        NextEscapePromptCheck=GetWorld()->GetTimeSeconds()+2.0;
        if (RavenEscape::IsCheck())
        { UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_INTERACT note=1 tile=%d,%d phase=radio"),Target.Site.Tile.X,Target.Site.Tile.Y); }
        return true;
    }
    if (S.Phase==RavenEscape::EPhase::FindRadio && Target.Site.Role==RavenEscape::ERole::Radio)
    {
        if (FVector::Dist2D(GetActorLocation(),Target.Point)>200.f)
        {
            EscapePrompt=TEXT("\u041f\u043e\u0434\u043e\u0439\u0434\u0438\u0442\u0435 \u0431\u043b\u0438\u0436\u0435 \u043a \u0440\u0430\u0446\u0438\u0438.");
            NextEscapePromptCheck=GetWorld()->GetTimeSeconds()+.8;
            return true;
        }
        // A genuine E interaction starts waiting; no hidden proximity win.
        S.Phase=RavenEscape::EPhase::Calling;S.Calling=Target;S.CallStart=GetWorld()->GetTimeSeconds();
        HorrorAudio.PlayRadioCue(this,S.Calling.Point,false);
        S.Status.Reset();EscapePrompt=TEXT("\u0423\u0441\u0442\u0430\u043d\u0430\u0432\u043b\u0438\u0432\u0430\u0435\u0442\u0441\u044f \u0441\u0432\u044f\u0437\u044c...");
        if (RavenEscape::IsCheck())
        { UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_INTERACT radio=1 tile=%d,%d wait=4"),Target.Site.Tile.X,Target.Site.Tile.Y); }
        return true;
    }
    if (RavenEscape::IsCheck())
    { UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_INTERACT rejected=wrong_order phase=%d role=%d"),static_cast<int32>(S.Phase),static_cast<int32>(Target.Site.Role)); }
    return true; // targeted actual objective, but no transition
}

void ABearOrManCharacter::UpdateEscapeLoop(float DeltaSeconds)
{
    if (!RavenEscape::IsEnabled() || !GetWorld() || !IsLocallyControlled()) { return; }
    auto& S=EscapeSession;
    const double Now=GetWorld()->GetTimeSeconds();
    if (S.bReady && !EscapeForest.IsValid()) { HorrorAudio.StopRadio(TEXT("forest_invalid"));S=RavenEscape::FSession{};EscapePrompt.Reset(); }
    if (!S.bReady)
    {
        AForestGenerator* Forest=AForestGenerator::Get(this);
        if (!Forest) { return; }
        EscapeForest=Forest;
        RavenEscape::FSite Note,Radio;
        const bool bPlan=Forest->GetEscapePlan(GetActorLocation(),Note,Radio);
        if (!bPlan) { Note=RavenEscape::FSite{};Radio=RavenEscape::FSite{}; }
        S.Initialize(Forest->GetForestAudioSeed(),GetActorLocation(),Note,Radio);
        if (RavenEscape::IsCheck())
        {
            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_PLAN ready=%d seed=%d note=%s radio=%s"),
                bPlan,S.Seed,*Note.World.ToString(),*Radio.World.ToString());
        }
    }
    if (!EscapeForest.IsValid()) { return; }
    if (S.Phase==RavenEscape::EPhase::Calling)
    {
        const bool bAlive=Health>0.f;
        const bool bNear=FVector::Dist2D(GetActorLocation(),S.Calling.Point)<=200.f &&
            FMath::Abs(GetActorLocation().Z-S.Calling.Point.Z)<=180.f;
        const bool bRegistered=EscapeForest->IsEscapeTargetCurrent(S.Calling);
        if (!bAlive || !bNear || !bRegistered)
        {
            HorrorAudio.StopRadio(!bAlive?TEXT("death"):!bNear?TEXT("distance"):TEXT("unregistered"));
            S.CancelCall();S.Status=TEXT("\u0421\u0432\u044f\u0437\u044c \u043f\u0440\u0435\u0440\u0432\u0430\u043d\u0430. \u041f\u043e\u043f\u0440\u043e\u0431\u0443\u0439\u0442\u0435 \u0441\u043d\u043e\u0432\u0430.");
            EscapePrompt.Reset();
            if (RavenEscape::IsCheck())
            { UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_CALL canceled=1 alive=%d near=%d registered=%d"),bAlive,bNear,bRegistered); }
        }
        else if (Now-S.CallStart>=4.0)
        {
            S.Phase=RavenEscape::EPhase::Won;S.WinAt=Now;
            HorrorAudio.PlayRadioCue(this,S.Calling.Point,true);
            S.Calling=RavenEscape::FTarget{};
            EscapePrompt.Reset();
            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_WIN seed=%d contact=1"),S.Seed);
        }
    }
    if (Now>=NextEscapePromptCheck)
    {
        NextEscapePromptCheck=Now+.25;EscapePrompt.Reset();
        if (S.Phase==RavenEscape::EPhase::Calling) { EscapePrompt=TEXT("\u0423\u0441\u0442\u0430\u043d\u0430\u0432\u043b\u0438\u0432\u0430\u0435\u0442\u0441\u044f \u0441\u0432\u044f\u0437\u044c..."); }
        else if (S.Phase==RavenEscape::EPhase::FindNote || S.Phase==RavenEscape::EPhase::FindRadio)
        {
            RavenEscape::FTarget Target;
            // HUD hint uses bounded candidate search; E revalidates fresh.
            if (EscapeForest->FindEscapeTargetInReach(this,GrabRange,Target))
            {
                if (Target.Site.Role==RavenEscape::ERole::Note)
                { EscapePrompt=S.Phase==RavenEscape::EPhase::FindNote?TEXT("E \u2014 \u043f\u0440\u043e\u0447\u0438\u0442\u0430\u0442\u044c \u0437\u0430\u043f\u0438\u0441\u043a\u0443"):TEXT("\u0417\u0430\u043f\u0438\u0441\u043a\u0430 \u0443\u0436\u0435 \u043f\u0440\u043e\u0447\u0438\u0442\u0430\u043d\u0430"); }
                else
                { EscapePrompt=S.Phase==RavenEscape::EPhase::FindRadio?
                    (FVector::Dist2D(GetActorLocation(),Target.Point)<=200.f?TEXT("E \u2014 \u0432\u044b\u0437\u0432\u0430\u0442\u044c \u043f\u043e\u043c\u043e\u0449\u044c"):TEXT("\u041f\u043e\u0434\u043e\u0439\u0434\u0438\u0442\u0435 \u0431\u043b\u0438\u0436\u0435 \u043a \u0440\u0430\u0446\u0438\u0438.")):
                    TEXT("\u0421\u043d\u0430\u0447\u0430\u043b\u0430 \u043d\u0430\u0439\u0434\u0438\u0442\u0435 \u0437\u0430\u043f\u0438\u0441\u043a\u0443 \u0432 \u0438\u0437\u0431\u0435"); }
            }
        }
    }
#if !UE_BUILD_SHIPPING
    static const bool bRoute=FParse::Param(FCommandLine::Get(),TEXT("RavenEscapeRouteCheck"));
    static const bool bState=FParse::Param(FCommandLine::Get(),TEXT("RavenEscapeStateCheck"));
    if (bState) { UpdateEscapeStateQA(); }
    else if (bRoute) { UpdateEscapeRouteQA(DeltaSeconds); }
#endif
}

#if !UE_BUILD_SHIPPING
void ABearOrManCharacter::UpdateEscapeRouteQA(float DeltaSeconds)
{
    auto& Q=EscapeRouteQA;
    auto& S=EscapeSession;
    APlayerController* PC=Cast<APlayerController>(Controller);
    UCharacterMovementComponent* Move=GetCharacterMovement();
    AForestGenerator* Forest=EscapeForest.Get();
    if (Q.bDone || !PC || !Move || !Forest || !GetWorld() || !FirstPersonCamera) { return; }
    const double Now=GetWorld()->GetTimeSeconds();
    const auto Finish=[&](bool bPass,const TCHAR* Reason)
    {
        Q.bDone=true;
        ConsumeMovementInputVector();
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_ROUTE complete pass=%d phase=%d elapsed=%.2f travelM=%.2f tiles=%d reason=%s"),
            bPass,static_cast<int32>(S.Phase),Now-Q.Start,Q.Travel/100.0,Q.Tiles.Num(),Reason);
        PC->ConsoleCommand(TEXT("quit"));
    };
    if (!Q.bStarted)
    {
        if (!Move->IsMovingOnGround() || !Move->CurrentFloor.IsWalkableFloor()) { if (Now>8.0) { Finish(false,TEXT("no_initial_floor")); } return; }
        Q.bStarted=true;Q.Start=Now;Q.Last=GetActorLocation();Q.BestSince=Now;
        Q.LastPhase=S.Phase;
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_ROUTE start realMovement=1 teleport=0 seed=%d"),S.Seed);
    }
    const FVector Pos=GetActorLocation();
    const double Step=FVector::Dist2D(Pos,Q.Last);Q.Last=Pos;
    if (Step>200.0) { Finish(false,TEXT("discontinuity_or_respawn"));return; }
    Q.Travel+=Step;
    const FVector Local=Pos-Forest->GetActorLocation();
    Q.Tiles.Add(FIntPoint(FMath::FloorToInt(Local.X/2400.0),FMath::FloorToInt(Local.Y/2400.0)));
    if (S.Phase==RavenEscape::EPhase::Won) { Finish(true,TEXT("actual_interactions_and_call"));return; }
    if (S.Phase==RavenEscape::EPhase::Free || Health<=0.f || Now-Q.Start>145.0 || Q.Travel>60000.0)
    { Finish(false,TEXT("unavailable_or_budget_or_health"));return; }
    if (S.Phase==RavenEscape::EPhase::Calling) { return; } // ordinary release, no forced stop
    if (Q.LastPhase!=S.Phase)
    {
        Q.LastPhase=S.Phase;Q.BestDistance=BIG_NUMBER;Q.BestSince=Now;Q.AimSince=-1.0;Q.Direction=FVector::ZeroVector;Q.NextSteer=Now;
    }
    RavenEscape::FSite Site=S.CurrentSite();
    if (!Site.bValid || Forest->IsEscapeSiteUnavailable(Site))
    {
        RefreshEscapeHint();Site=S.CurrentSite();
        Q.BestDistance=BIG_NUMBER;Q.BestSince=Now;
        if (!Site.bValid) { Finish(false,TEXT("no_verified_alternative"));return; }
    }
    RavenEscape::FTarget Target;
    const bool bReal=Forest->GetEscapeTargetForSite(Site,Target);
    const FVector Goal=bReal?Target.Approach:Site.World;
    const double Distance=FVector::Dist2D(Pos,Goal);
    if (bReal && Distance<70.0)
    {
        // Aim the real camera, let normal braking settle; then invoke
        // ordinary E callback (no fake interaction/state advance).
        PC->SetControlRotation((Target.Point-FirstPersonCamera->GetComponentLocation()).Rotation());
        if (Q.AimSince<0.0) { Q.AimSince=Now; }
        if (Now-Q.AimSince>=.30 && GetVelocity().Size2D()<30.f)
        {
            RavenEscape::FTarget InReach;
            if (Forest->FindEscapeTargetInReach(this,GrabRange,InReach) && InReach.Prop.Get()==Target.Prop.Get())
            {
                const auto OldPhase=S.Phase;
                ToggleGrab();
                if (S.Phase==OldPhase) { Finish(false,TEXT("real_E_no_transition")); }
                Q.AimSince=-1.0;Q.Direction=FVector::ZeroVector;
            }
            else if (Now-Q.AimSince>2.0) { Finish(false,TEXT("actual_aim_or_LOS_failed")); }
        }
        else if (Now-Q.AimSince>4.0) { Finish(false,TEXT("approach_not_settled")); }
        return;
    }
    Q.AimSince=-1.0;
    if (Distance<Q.BestDistance-60.0) { Q.BestDistance=Distance;Q.BestSince=Now; }
    if (Now-Q.BestSince>18.0) { Finish(false,TEXT("no_route_progress"));return; }
    if (Now>=Q.NextSteer)
    {
        Q.NextSteer=Now+.25;
        const FVector Course=(Goal-Pos).GetSafeNormal2D();
        const float Half=GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
        const float Radius=GetCapsuleComponent()->GetScaledCapsuleRadius();
        const FCollisionShape Shape=FCollisionShape::MakeCapsule(FMath::Max(15.f,Radius-2.f),Half-3.f);
        FCollisionQueryParams Query(SCENE_QUERY_STAT(RavenEscapeRoute),false,this);
        double Best=-1.e9;Q.Direction=FVector::ZeroVector;
        // Real terrain/capsule lookahead; no navmesh or path built for player.
        // When progress stalls, favor a detour instead of pushing same trunk.
        const bool bDetour=Now-Q.BestSince>3.0;
        for (const float Yaw : {0.f,35.f,-35.f,70.f,-70.f,105.f,-105.f,145.f,-145.f,180.f})
        {
            const FVector Try=Course.RotateAngleAxis(Yaw,FVector::UpVector);
            const FVector P=Pos+Try*145.f;
            FHitResult Floor;
            if (!GetWorld()->LineTraceSingleByChannel(Floor,P+FVector(0,0,180),P-FVector(0,0,300),ECC_Pawn,Query) ||
                Floor.GetActor()!=Forest || Floor.ImpactNormal.Z<.70f) { continue; }
            const FVector Center=Floor.ImpactPoint+FVector(0,0,Half+8);
            if (FMath::Abs(Center.Z-Pos.Z)>85.0) { continue; }
            FHitResult Obstacle;
            if (GetWorld()->SweepSingleByChannel(Obstacle,Pos+FVector(0,0,8),Center,FQuat::Identity,ECC_Pawn,Shape,Query)) { continue; }
            double Score=FVector::DotProduct(Course,Try);
            if (bDetour)
            {
                const float Desired=FMath::Fmod(static_cast<float>(Now-Q.BestSince),8.f)<4.f?70.f:-70.f;
                Score-=FMath::Abs(Yaw-Desired)/100.0;
            }
            if (Score>Best) { Best=Score;Q.Direction=Try; }
        }
        if (!Q.Direction.IsNearlyZero()) { PC->SetControlRotation(Q.Direction.Rotation()); }
    }
    if (!Q.Direction.IsNearlyZero()) { AddMovementInput(Q.Direction,1.f,true); }
}
#endif

#if !UE_BUILD_SHIPPING
void ABearOrManCharacter::UpdateEscapeStateQA()
{
    auto& Q=EscapeStateQA;auto& S=EscapeSession;
    AForestGenerator* Forest=EscapeForest.Get();
    APlayerController* PC=Cast<APlayerController>(Controller);
    UCharacterMovementComponent* Move=GetCharacterMovement();
    if (Q.bDone || !Forest || !PC || !Move || !FirstPersonCamera || !GetWorld()) { return; }
    const double Now=GetWorld()->GetTimeSeconds();
    const auto Finish=[&](bool bPass,const TCHAR* Reason)
    {
        Q.bDone=true;
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_STATE complete pass=%d phase=%d setupTeleport=1 traversalProof=0 reason=%s"),
            bPass,static_cast<int32>(S.Phase),Reason);
        PC->ConsoleCommand(TEXT("quit"));
    };
    // Optional stills of the real state fixture, not route proof or a movie.
    static const bool bVisual=FParse::Param(FCommandLine::Get(),TEXT("RavenEscapeVisualCheck"));
    struct FVisualProof
    {
        TWeakObjectPtr<ABearOrManCharacter> Owner;
        FString PendingFile;
        int32 PendingKey=INDEX_NONE,CompletedMask=0;
        double Start=0.0,Deadline=0.0;
    };
    static FVisualProof Visual;
    if(bVisual)
    {
        if(Visual.Owner.Get()!=this) { Visual=FVisualProof{};Visual.Owner=this;Visual.Start=Now; }
        // Existing delayed inventory grant, select actual flashlight and invoke normal F.
        AFlashlight* Light=Inventory?Cast<AFlashlight>(Inventory->GetCurrentItem()):nullptr;
        if(!IsValid(Light) && Inventory)
        {
            for(int32 I=0;I<Inventory->GetSlots().Num();++I)
            {
                if(IsValid(Cast<AFlashlight>(Inventory->GetSlots()[I].Item)))
                { if(Inventory->SelectSlot(I)){Light=Cast<AFlashlight>(Inventory->GetCurrentItem());} break; }
            }
        }
        if(IsValid(Light) && !Light->IsOn()){ToggleFlashlight();}
        if(!IsValid(Light) || !Light->HasWorkingHeldBeam())
        { if(Now-Visual.Start>8.0){Finish(false,TEXT("visual_no_actual_working_flashlight"));} return; }
    }
    const auto GateVisualShot=[&](int32 Key,const TCHAR* Label)->bool
    {
        if(!bVisual) { return true; }
        const int32 Bit=1<<Key;
        if((Visual.CompletedMask&Bit)!=0){return true;}
        if(!S.bJournalOpen){ToggleEscapeJournal();}
        TArray<FString> JournalLines;GetEscapeJournalLines(JournalLines);
        int32 EnemyCount=0;for (const TWeakObjectPtr<AEnemyCharacter>& WeakEnemy : AEnemyCharacter::GetAllEnemies()){if(IsValid(WeakEnemy.Get())){++EnemyCount;}}
        AFlashlight* Light=Inventory?Cast<AFlashlight>(Inventory->GetCurrentItem()):nullptr;
        if(!S.bJournalOpen || JournalLines.Num()<2 || EnemyCount!=0 || !IsValid(Light) || !Light->HasWorkingHeldBeam() ||
            !Forest->IsEscapeTargetCurrent(Q.Target) || !Move->IsMovingOnGround() || !Move->CurrentFloor.IsWalkableFloor() || GetVelocity().Size2D()>25.f ||
            (Key==2 && !HasEscapeWinMessage()))
        { Finish(false,TEXT("visual_actual_target_journal_floor_light_or_win_failed"));return false; }
        if(Visual.PendingKey==INDEX_NONE)
        {
            // Fixed new filename, refuse stale captures; actual API includes Slate/HUD and restricts game viewport.
            if(FScreenshotRequest::IsScreenshotRequested()){Finish(false,TEXT("visual_screenshot_busy"));return false;}
            const FString Dir=FPaths::ConvertRelativePathToFull(FPaths::ScreenShotDir());
            IFileManager::Get().MakeDirectory(*Dir,true);
            if(!IFileManager::Get().DirectoryExists(*Dir)){Finish(false,TEXT("visual_screenshot_dir_missing"));return false;}
            Visual.PendingFile=FPaths::Combine(Dir,FString::Printf(TEXT("Raven_BP_Visual_%d_%s.png"),S.Seed,Label));
            if(IFileManager::Get().FileExists(*Visual.PendingFile)){Finish(false,TEXT("visual_stale_file_exists"));return false;}
            Visual.PendingKey=Key;Visual.Deadline=Now+5.0;
            FScreenshotRequest::RequestScreenshot(Visual.PendingFile,true,false,false,FIntRect(),true);
            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_VISUAL_REQUEST shot=%s phase=%d tile=%d,%d asset=%s point=%s camera=%s journalLines=%d beam=1 npc=0 hud=1 setupTeleport=1 traversalProof=0"),
                Label,static_cast<int32>(S.Phase),Q.Target.Site.Tile.X,Q.Target.Site.Tile.Y,*GetNameSafe(Q.Target.Prop->GetStaticMesh()),*Q.Target.Point.ToString(),
                *FirstPersonCamera->GetComponentLocation().ToString(),JournalLines.Num());
            return false;
        }
        if(Visual.PendingKey!=Key){Finish(false,TEXT("visual_stage_changed_before_capture"));return false;}
        const int64 Bytes=IFileManager::Get().FileSize(*Visual.PendingFile);
        if(Bytes>10000 && !FScreenshotRequest::IsScreenshotRequested())
        {
            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_VISUAL_SAVED shot=%s file=%s bytes=%lld setupTeleport=1 traversalProof=0"),Label,*Visual.PendingFile,Bytes);
            Visual.CompletedMask|=Bit;Visual.PendingKey=INDEX_NONE;Visual.PendingFile.Reset();return true;
        }
        if(Now>Visual.Deadline){Finish(false,TEXT("visual_screenshot_timeout"));}
        return false;
    };
    const auto Setup=[&](const RavenEscape::FSite& Site,int32 Stage)->bool
    {
        RavenEscape::FTarget Target;
        if (!Forest->PrepareEscapeSiteForQA(Site,Target,false)) { Finish(false,TEXT("no_actual_anchor"));return false; }
        // Geometry/state fixture only, never a route test: actual validated
        // standing location and normal camera/E, no manufactured trigger.
        Move->StopMovementImmediately();ConsumeMovementInputVector();
        SetActorLocation(Target.Approach,false,nullptr,ETeleportType::TeleportPhysics);
        PC->SetControlRotation((Target.Point-FirstPersonCamera->GetComponentLocation()).Rotation());
        Q.Target=Target;Q.Stage=Stage;Q.Since=Now;
        return true;
    };
    if (Q.Stage==0)
    {
        if (S.Phase!=RavenEscape::EPhase::FindNote) { Finish(false,TEXT("no_plan"));return; }
        RavenEscape::FTarget Target;FVector Backside;
        if (!Forest->PrepareEscapeSiteForQA(S.Radio,Target,false) ||
            !Forest->FindEscapeBacksideForQA(this,Target,Backside))
        { Finish(false,TEXT("no_safe_actual_backside"));return; }
        // State fixture only; real visible target, actual floor/capsule, clear
        // backside LOS. It is intentionally not a traversal claim.
        Move->StopMovementImmediately();ConsumeMovementInputVector();
        SetActorLocation(Backside,false,nullptr,ETeleportType::TeleportPhysics);
        PC->SetControlRotation((Target.Point-FirstPersonCamera->GetComponentLocation()).Rotation());
        Q.Target=Target;Q.Stage=7;Q.Since=Now;
        return;
    }
    if (Q.Stage==4)
    {
        // Old exact weak prop is gone; real new one with the same placement.
        // Production call must cancel, not silently retarget across unload.
        if (S.Phase==RavenEscape::EPhase::FindRadio)
        {
            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_STATE reloadCanceled=1"));
            Setup(S.Radio,5);
        }
        else if (Now-Q.Since>2.0) { Finish(false,TEXT("reload_did_not_cancel")); }
        return;
    }
    if (Q.Stage==6)
    {
        if (S.Phase==RavenEscape::EPhase::Won)
        {
            if(bVisual)
            {
                if(Now-S.WinAt<.30){return;}
                if(!GateVisualShot(2,TEXT("Win"))){return;}
                if(Visual.CompletedMask!=7){Finish(false,TEXT("visual_missing_capture"));return;}
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_VISUAL_COMPLETE stills=3 journal=1 realWin=1 setupTeleport=1 traversalProof=0"));
            }
            Finish(true,TEXT("actual_order_reload_cancel_call"));
        }
        else if (Now-Q.Since>6.0) { Finish(false,TEXT("actual_call_failed")); }
        return;
    }
    PC->SetControlRotation((Q.Target.Point-FirstPersonCamera->GetComponentLocation()).Rotation());
    if (Now-Q.Since<.35 || !Move->IsMovingOnGround() || GetVelocity().Size2D()>25.f)
    {
        if (Now-Q.Since>3.0) { Finish(false,TEXT("actual_floor_not_settled")); }
        return;
    }
    RavenEscape::FTarget Hit;
    if (Q.Stage==7)
    {
        if (!Forest->IsEscapeTargetCurrent(Q.Target)) { Finish(false,TEXT("backside_target_lost"));return; }
        const FVector Eye=FirstPersonCamera->GetComponentLocation();
        const FVector Delta=Q.Target.Point-Eye;
        const double Along=FVector::DotProduct(Delta,FirstPersonCamera->GetForwardVector());
        const FTransform PropWorld=Q.Target.Prop->GetComponentTransform();
        const double FrontDelta=PropWorld.InverseTransformPositionNoScale(Eye).X-
            PropWorld.InverseTransformPositionNoScale(Q.Target.Point).X;
        FCollisionQueryParams Query(SCENE_QUERY_STAT(RavenEscapeBacksideActual),false,this);
        FHitResult Block;
        const bool bClear=!GetWorld()->LineTraceSingleByChannel(Block,Eye,Q.Target.Point,ECC_Visibility,Query);
        const double Distance=Delta.Size();
        const double ConeError=(Delta-FirstPersonCamera->GetForwardVector()*Along).Size();
        const bool bCurrent=Forest->IsEscapeTargetCurrent(Q.Target);
        const bool bBack=FrontDelta<= -10.0;
        const bool bRange=Distance<=static_cast<double>(GrabRange);
        const bool bAim=Along>0.0 && ConeError<=22.0;
        const bool bFound=Forest->FindEscapeTargetInReach(this,GrabRange,Hit);
        if (!bCurrent || !bBack || !bRange || !bAim || !bClear || bFound)
        {
            // State-fixture only: control rotation is requested above, but real camera
            // rotation is applied earlier in Tick. During floor settling, wait for the
            // next actual camera update; never manufacture visibility or a rejection.
            const bool bRetry=bCurrent && bBack && bRange && !bFound && (!bAim || !bClear) && Now-Q.Since<3.0;
            static double NextBacksideDiagnostic=0.0;
            if (!bRetry || Now>=NextBacksideDiagnostic)
            {
                NextBacksideDiagnostic=Now+.5;
                const FString EyeText=Eye.ToString(),TargetText=Q.Target.Point.ToString();
                const FString ForwardText=FirstPersonCamera->GetForwardVector().ToString();
                const FString ControlText=PC->GetControlRotation().ToString();
                const FString PawnText=GetActorLocation().ToString();
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_BACKSIDE_DIAG elapsed=%.3f retry=%d current=%d back=%d range=%d aim=%d clear=%d found=%d frontDelta=%.2f distance=%.2f maxRange=%.2f along=%.2f coneCm=%.2f eye=%s target=%s pawn=%s forward=%s control=%s blockActor=%s blockComponent=%s blockDist=%.2f initialOverlap=%d foundProp=%s grounded=%d speedZ=%.2f"),
                    Now-Q.Since,bRetry,bCurrent,bBack,bRange,bAim,bClear,bFound,FrontDelta,Distance,GrabRange,Along,ConeError,
                    *EyeText,*TargetText,*PawnText,*ForwardText,*ControlText,*GetNameSafe(Block.GetActor()),*GetNameSafe(Block.GetComponent()),Block.Distance,
                    Block.bStartPenetrating,*GetNameSafe(Hit.Prop.Get()),Move->IsMovingOnGround(),GetVelocity().Z);
            }
            if (bRetry) { return; }
            Finish(false,TEXT("actual_backside_not_rejected_or_not_clear"));return;
        }
        const auto Before=S.Phase;
        ToggleGrab();
        if (S.Phase!=Before) { Finish(false,TEXT("backside_E_transition"));return; }
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_STATE backsideRejected=1 clearLOS=1 frontDelta=%.2f"),FrontDelta);
        Setup(S.Radio,1);
        return;
    }
    if (!Forest->FindEscapeTargetInReach(this,GrabRange,Hit) || Hit.Prop.Get()!=Q.Target.Prop.Get())
    { Finish(false,TEXT("actual_E_target_missing"));return; }
    // Only the two genuine front targets, before their ordinary E callback.
    // Wait long enough for camera/footing and the actual prompt cache to settle.
    if(bVisual && (Q.Stage==2 || Q.Stage==3))
    {
        if(Now-Q.Since<2.5){return;}
        if((Q.Stage==2 && S.Phase!=RavenEscape::EPhase::FindNote) || (Q.Stage==3 && S.Phase!=RavenEscape::EPhase::FindRadio) || EscapePrompt.IsEmpty())
        { Finish(false,TEXT("visual_wrong_actual_phase_or_prompt"));return; }
        if(!GateVisualShot(Q.Stage==2?0:1,Q.Stage==2?TEXT("Note"):TEXT("Radio"))){return;}
    }
    const auto Before=S.Phase;
    ToggleGrab();
    if (Q.Stage==1)
    {
        if (Before!=RavenEscape::EPhase::FindNote || S.Phase!=Before) { Finish(false,TEXT("radio_before_note_accepted"));return; }
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_STATE wrongOrderRejected=1"));
        Setup(S.Note,2);
    }
    else if (Q.Stage==2)
    {
        if (S.Phase!=RavenEscape::EPhase::FindRadio) { Finish(false,TEXT("real_note_failed"));return; }
        Setup(S.Radio,3);
    }
    else if (Q.Stage==3)
    {
        if (S.Phase!=RavenEscape::EPhase::Calling) { Finish(false,TEXT("real_radio_failed"));return; }
        const RavenEscape::FTarget Old=Q.Target;RavenEscape::FTarget Reloaded;
        if (!Forest->PrepareEscapeSiteForQA(Old.Site,Reloaded,true) ||
            Forest->IsEscapeTargetCurrent(Old) || !Reloaded.Point.Equals(Old.Point,.5) || !Reloaded.Approach.Equals(Old.Approach,.5))
        { Finish(false,TEXT("actual_reload_identity"));return; }
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_STATE reloadStable=1 oldInvalid=1"));
        Q.Stage=4;Q.Since=Now;
    }
    else if (Q.Stage==5)
    {
        if (S.Phase!=RavenEscape::EPhase::Calling) { Finish(false,TEXT("real_radio_retry_failed"));return; }
        Q.Stage=6;Q.Since=Now;
    }
}
#endif

void ABearOrManCharacter::CalcCamera(float DeltaTime, FMinimalViewInfo& OutResult)
{
    Super::CalcCamera(DeltaTime, OutResult);
    if (IsLocallyControlled() && FirstPersonCamera && FirstPersonCamera->IsActive())
    {
        const FVector ViewSide = FRotationMatrix(FRotator(0.0f, OutResult.Rotation.Yaw, 0.0f)).GetUnitAxis(EAxis::Y);
        OutResult.Location += (ViewSide * (StepSide * 0.45f)) + FVector::UpVector * StepDip;
    }
}

void ABearOrManCharacter::UpdateStepFeedback(float DeltaSeconds)
{
    const FVector Position = GetActorLocation();
    const float Distance = FVector::Dist2D(Position, LastStepPosition);
    const bool bHadSample = bStepSampleReady;
    bStepSampleReady = true;
    LastStepPosition = Position;
    const UCharacterMovementComponent* Move = GetCharacterMovement();
    const float Speed = GetVelocity().Size2D();
    // Require real motion on the floor, reject teleports/external hitches and never step in the air.
    const bool bTakingSteps = IsLocallyControlled() && bHadSample && Move && Move->IsMovingOnGround()
        && Speed > 22.0f && Distance > 0.08f
        && Distance < FMath::Max(18.0f, Speed * DeltaSeconds * 1.8f + 8.0f);
    const float Strength = bTakingSteps ? FMath::Clamp(Speed / FMath::Max(WalkSpeed, 1.0f), 0.10f, 1.0f) : 0.0f;
    const float Ramp = 1.0f - FMath::Exp(-FMath::Clamp(DeltaSeconds, 0.0f, 0.1f) * (bTakingSteps ? 15.0f : 20.0f));
    StepWeight = FMath::Lerp(StepWeight, Strength, Ramp);
    const float RunBlend = FMath::Clamp((Speed - WalkSpeed) / FMath::Max(SprintSpeed - WalkSpeed, 1.0f), 0.0f, 1.0f);
    if (bTakingSteps)
    {
        // Phase unit = one alternating foot plant. Full cycle spans left + right.
        const float StepLength = FMath::Lerp(180.0f, 255.0f, RunBlend);
        const float Advanced = StepPhase + Distance / StepLength;
        if (FMath::FloorToInt(Advanced) != FMath::FloorToInt(StepPhase))
        {
            if (RavenForestAudio::FState::IsEnabled()) { HorrorAudio.PlayStep(this, RunBlend); }
            else { PlayForestFootfall(this, RunBlend); }
        }
        StepPhase = FMath::Fmod(Advanced, 2.0f);
    }
    else if (StepWeight < 0.015f)
    {
        StepWeight = 0.0f;
        StepPhase = 0.16f; // neutral enough to begin with a small first plant
    }
    const float Press = FMath::Max(0.0f, FMath::Cos(StepPhase * 2.0f * PI));
    const float Lift = FMath::Sin(StepPhase * 2.0f * PI - 0.35f);
    StepDip = StepWeight * ((0.37f + RunBlend * 0.13f) * Lift - (0.90f + RunBlend * 0.23f) * Press * Press);
    StepSide = StepWeight * FMath::Cos(StepPhase * PI) * (0.62f + RunBlend * 0.23f);
}


void ABearOrManCharacter::Landed(const FHitResult& Hit)
{
    const float ImpactSpeed = FMath::Max(0.0f, -GetVelocity().Z);
    Super::Landed(Hit);
    if (IsLocallyControlled())
    {
        LandingFeedbackStrength = FMath::Clamp((ImpactSpeed - 230.0f) / 650.0f, 0.0f, 1.0f);
        LandingFeedbackTime = 0.20f;
    }
}

void ABearOrManCharacter::UpdateArms(float DeltaSeconds)
{
	if (!ArmsRoot)
	{
		return;
	}

    // The test primitives are not a hand rig. Keep them out of the R18's view,
    // а также когда в руках компактные предметы (сигарета/телефон): без белых шаров-заглушек.
    const AInventoryItem* CurrentItem = Inventory ? Inventory->GetCurrentItem() : nullptr;
    const bool bShowPlaceholderArms = !IsValid(Cast<AFlashlight>(CurrentItem)) && !IsValid(Cast<AFirearm>(CurrentItem))
        && !IsValid(Cast<ACigarette>(CurrentItem)) && !IsValid(Cast<ARavenPhone>(CurrentItem));
    if (ArmsRoot->IsVisible() != bShowPlaceholderArms)
    {
        ArmsRoot->SetVisibility(bShowPlaceholderArms, true);
    }

    const float ArmWeight = IsHoldingObject() ? 0.44f : 1.0f;
    const float VerticalBob = StepDip * 1.70f * ArmWeight;
    const float LateralBob = StepSide * 1.40f * ArmWeight;
	const FVector HoldOffset = IsHoldingObject() ? FVector(4.0f, 0.0f, 4.0f) : FVector::ZeroVector;
	const float LandingProgress = 1.0f - LandingFeedbackTime / 0.20f;
    const float LandingDip = FMath::Max(0.0f, FMath::Sin(PI * LandingProgress)) * 1.6f * LandingFeedbackStrength;
    const FVector TargetLocation = HoldOffset + FVector(0.0f, LateralBob, VerticalBob - LandingDip);

	ArmsRoot->SetRelativeLocation(FMath::VInterpTo(ArmsRoot->GetRelativeLocation(), TargetLocation, DeltaSeconds, 12.0f));
}

void ABearOrManCharacter::AddWeaponRecoil(float PitchDegrees, float YawDegrees)
{
	// Импульс не в поворот, а в скорость пружины: камера уходит плавно
	RecoilPitchVelocity += PitchDegrees * RecoilKickScale;
	RecoilYawVelocity += YawDegrees * RecoilKickScale;
}

void ABearOrManCharacter::UpdateRecoil(float DeltaSeconds)
{
	if (!FirstPersonCamera)
	{
		return;
	}

	// Ограничиваем шаг, чтобы после лага или alt-tab камеру не дёрнуло
	const float Step = FMath::Min(FMath::Max(DeltaSeconds, 0.0f), 0.05f);

	// Пружина: ускорение = -k * смещение - c * скорость.
	// При c = 2 * sqrt(k) она критически задемпфирована: подброс без раскачки и без замирания.
	RecoilPitchVelocity += (-RecoilSpringStiffness * RecoilPitchOffset - RecoilSpringDamping * RecoilPitchVelocity) * Step;
	RecoilPitchOffset += RecoilPitchVelocity * Step;

	RecoilYawVelocity += (-RecoilSpringStiffness * RecoilYawOffset - RecoilSpringDamping * RecoilYawVelocity) * Step;
	RecoilYawOffset += RecoilYawVelocity * Step;

	// Совсем небольшие значения гасим, чтобы камера «дожёвывала» микро-колебания
	if (FMath::Abs(RecoilPitchOffset) < 0.001f && FMath::Abs(RecoilPitchVelocity) < 0.05f)
	{
		RecoilPitchOffset = 0.0f;
		RecoilPitchVelocity = 0.0f;
	}
	if (FMath::Abs(RecoilYawOffset) < 0.001f && FMath::Abs(RecoilYawVelocity) < 0.05f)
	{
		RecoilYawOffset = 0.0f;
		RecoilYawVelocity = 0.0f;
	}

	RecoilPitchOffset = FMath::Clamp(RecoilPitchOffset, -RecoilMaxOffset, RecoilMaxOffset);
	RecoilYawOffset = FMath::Clamp(RecoilYawOffset, -RecoilMaxOffset, RecoilMaxOffset);

	// Камера = обзор игрока + отдача
	const AController* OwningController = GetController();
	const FRotator ViewRotation = OwningController ? OwningController->GetControlRotation() : FirstPersonCamera->GetComponentRotation();

	FRotator CameraRotation = ViewRotation;
	CameraRotation.Pitch = FRotator::NormalizeAxis(CameraRotation.Pitch + RecoilPitchOffset);
	CameraRotation.Yaw = FRotator::NormalizeAxis(CameraRotation.Yaw + RecoilYawOffset);
	CameraRotation.Roll = 0.0f;

	FirstPersonCamera->SetWorldRotation(CameraRotation);
}

float ABearOrManCharacter::GetHealthPercent() const
{
	return MaxHealth > 0.0f ? FMath::Clamp(Health / MaxHealth, 0.0f, 1.0f) : 0.0f;
}

float ABearOrManCharacter::GetFearPercent() const
{
	return MaxFear > 0.0f ? FMath::Clamp(Fear / MaxFear, 0.0f, 1.0f) : 0.0f;
}

void ABearOrManCharacter::AddFear(float Amount)
{
	Fear = FMath::Clamp(Fear + Amount, 0.0f, MaxFear);
}

void ABearOrManCharacter::AddHealth(float Amount)
{
	Health = FMath::Clamp(Health + Amount, 0.0f, MaxHealth);

	if (Health <= 0.0f)
	{
		Respawn();
	}
}

void ABearOrManCharacter::NotifyWeaponFired()
{
	AddFear(FearPerShot);

	// Выстрел слышат люди в радиусе слышимости (он заметно больше радиуса зрения): идут на звук и атакуют.
	int32 Heard = 0;
	const TArray<TWeakObjectPtr<AEnemyCharacter>> Enemies = AEnemyCharacter::GetAllEnemies();
	for (const TWeakObjectPtr<AEnemyCharacter>& Weak : Enemies)
	{
		AHostileMan* Human = Cast<AHostileMan>(Weak.Get());
		if (!IsValid(Human) || Human->IsDead()) { continue; }
		const float Distance = FVector::Dist2D(Human->GetActorLocation(), GetActorLocation());
		if (Distance <= Human->GetGunshotHearRadius())
		{
			Human->HearGunshot(Distance);
			++Heard;
		}
	}
	UE_LOG(LogTemp, Display, TEXT("RAVEN_GUNSHOT heard=%d"), Heard);
}

float ABearOrManCharacter::TakeDamage(float DamageAmount, FDamageEvent const& DamageEvent,
	AController* EventInstigator, AActor* DamageCauser)
{
	Super::TakeDamage(DamageAmount, DamageEvent, EventInstigator, DamageCauser);

	if (DamageAmount <= 0.0f || Health <= 0.0f)
	{
		return 0.0f;
	}

	Health = FMath::Max(0.0f, Health - DamageAmount);
	AddFear(DamageAmount * FearPerDamage);

	if (Health <= 0.0f)
	{
		Respawn();
	}

	return DamageAmount;
}

bool ABearOrManCharacter::HasWorkingFlashlightForFear() const
{
    // The light must be the actual selected item in our hands, not just
    // owned somewhere in inventory or a lamp on the ground.
    const AFlashlight* Light=Inventory?Cast<AFlashlight>(Inventory->GetCurrentItem()):nullptr;
    return IsValid(Light) && Light->GetOwningCharacter()==this && Light->HasWorkingHeldBeam();
}

void ABearOrManCharacter::UpdateFear(float DeltaSeconds)
{
	if (!GetWorld())
	{
		return;
	}

	// Страх понемногу растёт сам по себе каждую секунду
#if !UE_BUILD_SHIPPING
    const float FearBefore=Fear;
#endif
    // Small symmetric passive-rate modifier. Not an illumination measurement:
    // a functioning held light offers a sense of control, no immunity.
    const bool bWorking=HasWorkingFlashlightForFear();
    const float Multiplier=UseLegacyFearLight()?1.f:(bWorking?.90f:1.10f);
    const float EffectiveRate=FearPerSecond*Multiplier;
    Fear = FMath::Clamp(Fear + EffectiveRate * DeltaSeconds, 0.0f, MaxFear);

	// Паника: на высоком страхе здоровье начинает уходить
	if (GetFearPercent() >= PanicFearThreshold)
	{
		Health = FMath::Max(0.0f, Health - PanicDamagePerSecond * DeltaSeconds);

		if (Health <= 0.0f)
		{
			Respawn();
		}
	}
#if !UE_BUILD_SHIPPING
    static const bool bFearLightCheck=FParse::Param(FCommandLine::Get(),TEXT("RavenFearLightCheck"));
    if (bFearLightCheck) { UpdateFearLightQA(DeltaSeconds,FearBefore,bWorking); }
#endif
}

#if !UE_BUILD_SHIPPING
void ABearOrManCharacter::UpdateFearLightQA(float DeltaSeconds,float FearBefore,bool bWorking)
{
    APlayerController* PC=Cast<APlayerController>(Controller);
    if (!PC || !Inventory || !GetWorld() || !IsLocallyControlled()) { return; }
    auto& Q=FearLightQA;
    if (Q.Phase>=4) { return; }
    const bool bLegacy=UseLegacyFearLight();
    const auto ItemCount=[&]()
    {
        int32 N=0;
        for (const FInventorySlot& Slot : Inventory->GetSlots()) { N+=Slot.Count; }
        return N;
    };
    const auto Finish=[&](bool bPass,const TCHAR* Reason)
    {
        const int32 Phases=Q.Phase;
        Q.Phase=4;
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_FEAR_LIGHT_QA complete pass=%d phases=%d legacy=%d hpBefore=%.2f hpAfter=%.2f itemsBefore=%d itemsAfter=%d reason=%s"),
            bPass,Phases,bLegacy,Q.InitialHealth,Health,Q.InitialItemCount,ItemCount(),Reason);
        PC->ConsoleCommand(TEXT("quit"));
    };
    if (Q.Phase<0)
    {
        // Wait for the actual existing delayed inventory grant. Never spawn
        // a test light or inject a fake brightness/fear value.
        for (int32 I=0;I<Inventory->GetSlots().Num();++I)
        {
            if (IsValid(Cast<AFlashlight>(Inventory->GetSlots()[I].Item)))
            { Q.LightSlot=I; break; }
        }
        if (Q.LightSlot==INDEX_NONE)
        {
            if (GetWorld()->GetTimeSeconds()>5.0) { Finish(false,TEXT("no_actual_flashlight")); }
            return;
        }
        Q.EmptySlot=Inventory->FindFreeSlot();
        Q.InitialHealth=Health; Q.InitialItemCount=ItemCount();
        if (Q.EmptySlot==INDEX_NONE || FearPerSecond<=0.f || GetFearPercent()>=.20f ||
            !Inventory->SelectSlot(Q.LightSlot))
        { Finish(false,TEXT("fixture_precondition")); return; }
        AFlashlight* Light=Cast<AFlashlight>(Inventory->GetCurrentItem());
        if (!IsValid(Light)) { Finish(false,TEXT("select_failed")); return; }
        if (Light->IsOn()) { ToggleFlashlight(); }
        Q.Phase=0;Q.Elapsed=0.0;Q.FearDelta=0.0;Q.Samples=0;
        return;
    }
    const auto& Slots=Inventory->GetSlots();
    AFlashlight* Light=Slots.IsValidIndex(Q.LightSlot)?Cast<AFlashlight>(Slots[Q.LightSlot].Item):nullptr;
    if (!IsValid(Light)) { Finish(false,TEXT("light_lost")); return; }
    USpotLightComponent* Beam=Light->FindComponentByClass<USpotLightComponent>();
    if (!IsValid(Beam) || Beam->GetFName()!=FName(TEXT("BeamLight")))
    { Finish(false,TEXT("beam_missing_or_wrong")); return; }
    const bool bSelected=Inventory->GetCurrentItem()==Light;
    const bool bHeld=Light->IsHeld();
    const bool bOn=Light->IsOn();
    const bool bVisible=Beam->IsVisible();
    const bool bExpectedWorking=Q.Phase==1;
    const bool bExpectedSelected=Q.Phase!=3;
    const bool bExpectedOn=Q.Phase==1 || Q.Phase==2;
    const bool bStateOk=bWorking==bExpectedWorking && bSelected==bExpectedSelected &&
        bHeld==bExpectedSelected && bOn==bExpectedOn && bVisible==bExpectedWorking &&
        (!bSelected || Light->GetOwningCharacter()==this);
    if (!bStateOk || FMath::Abs(Health-Q.InitialHealth)>.05f || ItemCount()!=Q.InitialItemCount ||
        GetFearPercent()>=.20f)
    {
        UE_LOG(LogTemp,Warning,TEXT("RAVENWOOD_FEAR_LIGHT_QA invalidState phase=%d selected=%d held=%d on=%d visible=%d working=%d fear=%.3f"),
            Q.Phase,bSelected,bHeld,bOn,bVisible,bWorking,GetFearPercent());
        Finish(false,TEXT("actual_state_or_health_changed")); return;
    }
    // Real UpdateFear has just run for this frame. Measure the actual
    // integrated delta against its actual time, no artificial fear injection.
    Q.Elapsed+=DeltaSeconds;
    Q.FearDelta+=static_cast<double>(Fear-FearBefore);
    ++Q.Samples;
    if (Q.Elapsed<1.20) { return; }
    const float Expected=FearPerSecond*(bLegacy?1.f:(bExpectedWorking?.90f:1.10f));
    const double Measured=Q.FearDelta/Q.Elapsed;
    const bool bPass=Q.Samples>=6 && FMath::Abs(Measured-Expected)<.015 && Measured>0.0;
    const TCHAR* Label=Q.Phase==0?TEXT("selected_off"):Q.Phase==1?TEXT("selected_working"):
        Q.Phase==2?TEXT("selected_on_beam_invisible"):TEXT("unequipped");
    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_FEAR_LIGHT_QA phase=%s pass=%d selected=%d held=%d on=%d visible=%d working=%d elapsed=%.3f samples=%d fearDelta=%.4f rate=%.5f expected=%.5f"),
        Label,bPass,bSelected,bHeld,bOn,bVisible,bWorking,Q.Elapsed,Q.Samples,Q.FearDelta,Measured,Expected);
    if (!bPass) { Finish(false,TEXT("rate_mismatch")); return; }
    if (Q.Phase==0)
    {
        // Use the ordinary F action on the actual equipped actor.
        ToggleFlashlight();
    }
    else if (Q.Phase==1)
    {
        // QA-only fault injection: real on flag stays true, actual beam
        // component becomes invisible. Production must not reward this.
        Beam->SetVisibility(false);
    }
    else if (Q.Phase==2)
    {
        // Restore actual beam through existing API then select an actual empty
        // slot. Original OnUnequipped switches off/clears held state.
        Light->SetOn(true);
        if (!Inventory->SelectSlot(Q.EmptySlot)) { Finish(false,TEXT("unequip_failed")); return; }
    }
    ++Q.Phase;Q.Elapsed=0.0;Q.FearDelta=0.0;Q.Samples=0;
    if (Q.Phase==4) { Finish(true,TEXT("all_real_light_states")); }
}
#endif

void ABearOrManCharacter::Respawn()
{
    if (RavenEscape::IsEnabled())
    {
        HorrorAudio.StopRadio(TEXT("respawn"));EscapeSession.ResetOnDeath();EscapePrompt.Reset();
        if (RavenEscape::IsCheck()) { UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_ESCAPE_DEATH phase=%d"),static_cast<int32>(EscapeSession.Phase)); }
    }
	if (UWorld* World = GetWorld())
	{
		for (TActorIterator<APlayerStart> It(World); It; ++It)
		{
			const FVector SpawnLocation = It->GetActorLocation() + FVector(0.0f, 0.0f, 50.0f);
			const FRotator SpawnRotation(0.0f, It->GetActorRotation().Yaw, 0.0f);

			SetActorLocationAndRotation(SpawnLocation, SpawnRotation, false, nullptr, ETeleportType::TeleportPhysics);

			if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
			{
				MoveComp->StopMovementImmediately();
			}

			break;
		}
	}

	Health = MaxHealth;
	Fear = 0.0f;

	if (Inventory)
	{
		if (AFirearm* Weapon = Inventory->GetCurrentFirearm())
		{
			Weapon->StopFire();
		}
	}
}

void ABearOrManCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);
	check(PlayerInputComponent);

	// Движение
	PlayerInputComponent->BindAxis(TEXT("MoveForward"), this, &ABearOrManCharacter::MoveForward);
	PlayerInputComponent->BindAxis(TEXT("MoveRight"), this, &ABearOrManCharacter::MoveRight);

	// Обзор мышью
	PlayerInputComponent->BindAxis(TEXT("Turn"), this, &APawn::AddControllerYawInput);
	PlayerInputComponent->BindAxis(TEXT("LookUp"), this, &APawn::AddControllerPitchInput);

	// Прыжок (чем дольше держишь Space, тем выше прыжок)
	PlayerInputComponent->BindAction(TEXT("Jump"), IE_Pressed, this, &ACharacter::Jump);
	PlayerInputComponent->BindAction(TEXT("Jump"), IE_Released, this, &ACharacter::StopJumping);

	// Спринт (удерживать Left Shift)
	PlayerInputComponent->BindAction(TEXT("Sprint"), IE_Pressed, this, &ABearOrManCharacter::StartSprint);
	PlayerInputComponent->BindAction(TEXT("Sprint"), IE_Released, this, &ABearOrManCharacter::StopSprint);

	// Взаимодействие с предметами: E — подобрать, Q — выбросить
	PlayerInputComponent->BindAction(TEXT("Interact"), IE_Pressed, this, &ABearOrManCharacter::ToggleGrab);
    if (RavenEscape::IsEnabled()) { PlayerInputComponent->BindKey(EKeys::Tab,IE_Pressed,this,&ABearOrManCharacter::ToggleEscapeJournal); }
	PlayerInputComponent->BindAction(TEXT("Drop"), IE_Pressed, this, &ABearOrManCharacter::DropItem);

	// Оружие
	PlayerInputComponent->BindAction(TEXT("Fire"), IE_Pressed, this, &ABearOrManCharacter::StartFire);
	PlayerInputComponent->BindAction(TEXT("Fire"), IE_Released, this, &ABearOrManCharacter::StopFire);
	PlayerInputComponent->BindAction(TEXT("Reload"), IE_Pressed, this, &ABearOrManCharacter::ReloadWeapon);
	PlayerInputComponent->BindAction(TEXT("Flashlight"), IE_Pressed, this, &ABearOrManCharacter::ToggleFlashlight);
	// ПКМ — открыть/закрыть телефон, когда он выбран в руке
	PlayerInputComponent->BindKey(EKeys::RightMouseButton, IE_Pressed, this, &ABearOrManCharacter::TogglePhone);
	PlayerInputComponent->BindAxis(TEXT("CycleSlot"), this, &ABearOrManCharacter::CycleSlot);

	// Ячейки инвентаря: 1-9 и 0
	PlayerInputComponent->BindAction(TEXT("Slot1"), IE_Pressed, this, &ABearOrManCharacter::SelectSlot1);
	PlayerInputComponent->BindAction(TEXT("Slot2"), IE_Pressed, this, &ABearOrManCharacter::SelectSlot2);
	PlayerInputComponent->BindAction(TEXT("Slot3"), IE_Pressed, this, &ABearOrManCharacter::SelectSlot3);
	PlayerInputComponent->BindAction(TEXT("Slot4"), IE_Pressed, this, &ABearOrManCharacter::SelectSlot4);
	PlayerInputComponent->BindAction(TEXT("Slot5"), IE_Pressed, this, &ABearOrManCharacter::SelectSlot5);
	PlayerInputComponent->BindAction(TEXT("Slot6"), IE_Pressed, this, &ABearOrManCharacter::SelectSlot6);
	PlayerInputComponent->BindAction(TEXT("Slot7"), IE_Pressed, this, &ABearOrManCharacter::SelectSlot7);
	PlayerInputComponent->BindAction(TEXT("Slot8"), IE_Pressed, this, &ABearOrManCharacter::SelectSlot8);
	PlayerInputComponent->BindAction(TEXT("Slot9"), IE_Pressed, this, &ABearOrManCharacter::SelectSlot9);
	PlayerInputComponent->BindAction(TEXT("Slot0"), IE_Pressed, this, &ABearOrManCharacter::SelectSlot0);
}

void ABearOrManCharacter::MoveForward(float Value)
{
	if (Controller && !FMath::IsNearlyZero(Value))
	{
		// Двигаемся строго по горизонтали, независимо от наклона камеры вверх/вниз
		const FRotator YawRotation(0.0f, Controller->GetControlRotation().Yaw, 0.0f);
		const FVector Direction = FRotationMatrix(YawRotation).GetUnitAxis(EAxis::X);

		AddMovementInput(Direction, Value);
	}
}

void ABearOrManCharacter::MoveRight(float Value)
{
	if (Controller && !FMath::IsNearlyZero(Value))
	{
		const FRotator YawRotation(0.0f, Controller->GetControlRotation().Yaw, 0.0f);
		const FVector Direction = FRotationMatrix(YawRotation).GetUnitAxis(EAxis::Y);

		AddMovementInput(Direction, Value);
	}
}

void ABearOrManCharacter::StartSprint()
{
	bIsSprinting = true;

}

void ABearOrManCharacter::StopSprint()
{
	bIsSprinting = false;

}

AHoldableActor* ABearOrManCharacter::FindHoldableInReach() const
{
	// Уже что-то держим — новую цель не ищем
	if (!FirstPersonCamera)
	{
		return nullptr;
	}

	UWorld* World = GetWorld();
	if (!World)
	{
		return nullptr;
	}

	const FVector Start = FirstPersonCamera->GetComponentLocation();
	const FVector End = Start + FirstPersonCamera->GetForwardVector() * GrabRange;

	FCollisionQueryParams Params(FName(TEXT("GrabTrace")), false, this);
	Params.AddIgnoredActor(this);

	FHitResult Hit;
	const bool bHit = World->SweepSingleByChannel(
		Hit, Start, End, FQuat::Identity, ECC_Visibility, FCollisionShape::MakeSphere(16.0f), Params);

	if (bHit)
	{
		return Cast<AHoldableActor>(Hit.GetActor());
	}

	return nullptr;
}

bool ABearOrManCharacter::IsHoldingObject() const
{
	return GetHeldHoldable() != nullptr;
}

AHoldableActor* ABearOrManCharacter::GetHeldHoldable() const
{
	if (!Inventory)
	{
		return nullptr;
	}

	return Cast<AHoldableActor>(Inventory->GetCurrentItem());
}

void ABearOrManCharacter::InteractGrab()
{
	ToggleGrab();
}

void ABearOrManCharacter::ToggleGrab()
{
	if (!Inventory)
	{
		return;
	}

	AHoldableActor* Holdable = FindHoldableInReach();
	if (!Holdable)
	{
        if (RavenEscape::IsEnabled()) { TryEscapeInteract(); }
		return;
	}

	// Лут (пачка сигарет, дробовик из домика охотника): сразу в инвентарь, объект исчезает
	if (ARavenLootPickup* Loot = Cast<ARavenLootPickup>(Holdable))
	{
		StopFire();
		Loot->Collect(this);
		return;
	}

	StopFire();
	Inventory->AddItemInstance(Holdable);
}

void ABearOrManCharacter::DropItem()
{
	DropCurrentItem();
}

void ABearOrManCharacter::DropCurrentItem()
{
	if (!Inventory)
	{
		return;
	}

	AHoldableActor* HoldableInHands = GetHeldHoldable();
	if (!HoldableInHands)
	{
		return;
	}

	// Достаём один предмет из ячейки: если это была стопка, она остаётся в руках
	AInventoryItem* Dropped = Inventory->TakeOneFromSelectedSlot();
	AHoldableActor* DroppedHoldable = Cast<AHoldableActor>(Dropped);
	if (!DroppedHoldable)
	{
		return;
	}

	// Из стопки пришёл новый экземпляр — ставим его туда, где предмет был в руках
	if (DroppedHoldable != HoldableInHands && HoldPoint)
	{
		DroppedHoldable->SetActorLocationAndRotation(
			HoldPoint->GetComponentLocation(), HoldPoint->GetComponentRotation(),
			false, nullptr, ETeleportType::TeleportPhysics);
	}

	// Просто отпускаем: предмет падает рядом
	DroppedHoldable->DropIntoWorld(FVector::ZeroVector);
}

void ABearOrManCharacter::StartFire()
{
	if (!Inventory)
	{
		return;
	}

	// Фонарик в руках: ЛКМ работает как переключатель
	if (AFlashlight* Flashlight = Cast<AFlashlight>(Inventory->GetCurrentItem()))
	{
		Flashlight->Toggle();
		return;
	}

	// Сигареты в руках: ЛКМ — затянуться (снижает страх)
	if (ACigarette* Cigarette = Cast<ACigarette>(Inventory->GetCurrentItem()))
	{
		Cigarette->Use();
		return;
	}

	if (IsHoldingObject())
	{
		return;
	}

	if (AFirearm* Weapon = Inventory->GetCurrentFirearm())
	{
		Weapon->StartFire();
	}
}

void ABearOrManCharacter::ToggleFlashlight()
{
	if (!Inventory)
	{
		return;
	}

	if (AFlashlight* Flashlight = Cast<AFlashlight>(Inventory->GetCurrentItem()))
	{
		Flashlight->Toggle();
	}
}

void ABearOrManCharacter::TogglePhone()
{
	if (!Inventory)
	{
		return;
	}

	if (ARavenPhone* Phone = Cast<ARavenPhone>(Inventory->GetCurrentItem()))
	{
		Phone->Toggle();
		return;
	}

	UE_LOG(LogTemp, Verbose, TEXT("RAVEN_PHONE ignored: phone not in hands, current=%s"),
		*GetNameSafe(Inventory->GetCurrentItem()));
}

void ABearOrManCharacter::StopFire()
{
	if (!Inventory)
	{
		return;
	}

	if (AFirearm* Weapon = Inventory->GetCurrentFirearm())
	{
		Weapon->StopFire();
	}
}

void ABearOrManCharacter::ReloadWeapon()
{
	if (IsHoldingObject() || !Inventory)
	{
		return;
	}

	if (AFirearm* Weapon = Inventory->GetCurrentFirearm())
	{
		Weapon->StartReload();
	}
}

void ABearOrManCharacter::CycleSlot(float Value)
{
#if !UE_BUILD_SHIPPING
	// Автозамер производительности (-RavenPerfCapture) должен идти с одинаковым состоянием рук:
	// Windows шлёт колесо мыши окну под курсором даже без фокуса, и случайное переключение
	// слота выключало фонарь посреди замера. На обычную игру флаг не влияет.
	if (FParse::Param(FCommandLine::Get(), TEXT("RavenPerfCapture")))
	{
		return;
	}
#endif
	if (!Inventory || FMath::IsNearlyZero(Value))
	{
		return;
	}

	const float Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0f;
	if (Now - LastSlotCycleTime < 0.15f)
	{
		return;
	}
	LastSlotCycleTime = Now;

	if (Value > 0.0f)
	{
		Inventory->PreviousSlot();
	}
	else
	{
		Inventory->NextSlot();
	}
}

void ABearOrManCharacter::SelectInventorySlot(int32 Index)
{
	if (Inventory)
	{
		Inventory->SelectSlot(Index);
	}
}

void ABearOrManCharacter::SelectSlot1() { SelectInventorySlot(0); }
void ABearOrManCharacter::SelectSlot2() { SelectInventorySlot(1); }
void ABearOrManCharacter::SelectSlot3() { SelectInventorySlot(2); }
void ABearOrManCharacter::SelectSlot4() { SelectInventorySlot(3); }
void ABearOrManCharacter::SelectSlot5() { SelectInventorySlot(4); }
void ABearOrManCharacter::SelectSlot6() { SelectInventorySlot(5); }
void ABearOrManCharacter::SelectSlot7() { SelectInventorySlot(6); }
void ABearOrManCharacter::SelectSlot8() { SelectInventorySlot(7); }
void ABearOrManCharacter::SelectSlot9() { SelectInventorySlot(8); }
void ABearOrManCharacter::SelectSlot0() { SelectInventorySlot(9); }
