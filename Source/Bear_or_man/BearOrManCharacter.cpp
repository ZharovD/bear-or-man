// Copyright Epic Games, Inc. All Rights Reserved.

#include "BearOrManCharacter.h"

#include "EnemyCharacter.h"
#include "HostileMan.h"
#include "Cigarette.h"
#include "Flashlight.h"
#include "ForestGenerator.h"
#include "HoldableActor.h"
#include "InventoryComponent.h"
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
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Controller.h"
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
void ScheduleRavenGameplaySmoke(ABearOrManCharacter* Player);
void ScheduleRavenHumanSmoke(ABearOrManCharacter* Player);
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
	FearPerSecond = 0.5f;
	StartingCigarettes = 3;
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

	// --- Инвентарь на 10 ячеек: оружие и фонарик в начале, остальное подбираем ---
	Inventory = CreateDefaultSubobject<UInventoryComponent>(TEXT("Inventory"));
	Inventory->StartingItems.Add(APistol::StaticClass());
	Inventory->StartingItems.Add(ARifle::StaticClass());
	Inventory->StartingItems.Add(AShotgun::StaticClass());
	Inventory->StartingItems.Add(ASniperRifle::StaticClass());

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
#endif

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

	// Сигареты и фонарик выдаём чуть позже старта мира: иначе их BeginPlay
	// пересекается с BeginPlay мира и срабатывает ensure движка.
	{
		FTimerHandle FlashlightGiveTimer;
		GetWorldTimerManager().SetTimer(FlashlightGiveTimer, FTimerDelegate::CreateLambda([this]()
		{
			if (!Inventory)
			{
				return;
			}

			for (int32 Index = 0; Index < StartingCigarettes; ++Index)
			{
				Inventory->AddItem(ACigarette::StaticClass());
			}
			if (StartingCigarettes > 0)
			{
				UE_LOG(LogTemp, Display, TEXT("CIGARETTE_GIVE count=%d"), StartingCigarettes);
			}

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
    SpawnPassiveBear(2000.f,3400.f);
    // Initial scenes have not been presented yet: allow a reachable encounter
    // in front and place the other two types to opposite sides of the player.
    for(int32 Variant=0;Variant<3;++Variant)
    {
        if(!SpawnHumanEnemy(Variant,1250.f,2200.f,true))
            SpawnHumanEnemy(Variant,2200.f,3400.f,true);
    }
    const bool bSmoke=FParse::Param(FCommandLine::Get(),TEXT("RavenHumanSmoke")) ||
        FParse::Param(FCommandLine::Get(),TEXT("RavenGameplaySmoke"));
    if(!bSmoke)
        GetWorldTimerManager().SetTimer(HumanSpawnTimer,this,&ABearOrManCharacter::MaintainHumanEnemies,4.f,true,4.f);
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
    for(int32 Attempt=0;Attempt<64;++Attempt)
    {
        const float Dist=FMath::FRandRange(Near,Far);
        float Angle=FMath::FRandRange(-180.f,180.f);
        if(bInitial&&Attempt<32)
        {
            const float Center=Variant==0?0.f:(Variant==1?115.f:-115.f);
            Angle=Center+FMath::FRandRange(-36.f,36.f);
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
        for(TActorIterator<AEnemyCharacter> It(World);It;++It)
            if(IsValid(*It)&&It->GetHealthPercent()>0 && FVector::DistSquared2D(It->GetActorLocation(),Location)<FMath::Square(650.f)){bCrowded=true;break;}
        if(bCrowded)continue;
        // Don't materialise a new pursuer in the active player's open view.
        FHitResult Sight;
        const bool bBlocked=World->LineTraceSingleByChannel(Sight,ViewOrigin,Location+FVector(0,0,Half*.5f),ECC_Visibility,Params);
        const float Facing=FVector::DotProduct(Forward,Direction);
        if(!bInitial&&Facing>.30f&&!bBlocked)continue;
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
    const FVector Here=GetActorLocation();
    int32 Alive=0,NearAlive=0,PerVariant[3]={0,0,0};
    bool bHasPassiveBear=false;
    for(TActorIterator<AEnemyCharacter> It(GetWorld());It;++It)
    {
        AEnemyCharacter* Enemy=*It;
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
    if(!bHasPassiveBear&&!bLifecycleSmoke)SpawnPassiveBear(2300.f,3900.f);
    constexpr int32 TargetNear=7,MaxAlive=10;
    for(int32 Refill=0;Refill<2&&Alive<MaxAlive&&NearAlive<TargetNear;++Refill)
    {
        int32 Variant=FMath::RandRange(0,2);
        for(int32 I=0;I<3;++I)if(PerVariant[I]<PerVariant[Variant])Variant=I;
        if(!SpawnHumanEnemy(Variant,1450.f,3100.f)) break;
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

void ABearOrManCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
    if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
    {
        const float TargetSpeed = bIsSprinting ? SprintSpeed : WalkSpeed;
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
}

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

    // The test primitives are not a hand rig. Keep them out of the R18's view.
    const bool bShowPlaceholderArms = !IsValid(Cast<AFlashlight>(Inventory ? Inventory->GetCurrentItem() : nullptr)) && !IsValid(Cast<AFirearm>(Inventory ? Inventory->GetCurrentItem() : nullptr));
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

void ABearOrManCharacter::UpdateFear(float DeltaSeconds)
{
	if (!GetWorld())
	{
		return;
	}

	// Страх понемногу растёт сам по себе каждую секунду
	Fear = FMath::Clamp(Fear + FearPerSecond * DeltaSeconds, 0.0f, MaxFear);

	// Паника: на высоком страхе здоровье начинает уходить
	if (GetFearPercent() >= PanicFearThreshold)
	{
		Health = FMath::Max(0.0f, Health - PanicDamagePerSecond * DeltaSeconds);

		if (Health <= 0.0f)
		{
			Respawn();
		}
	}
}

void ABearOrManCharacter::Respawn()
{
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
	PlayerInputComponent->BindAction(TEXT("Drop"), IE_Pressed, this, &ABearOrManCharacter::DropItem);

	// Оружие
	PlayerInputComponent->BindAction(TEXT("Fire"), IE_Pressed, this, &ABearOrManCharacter::StartFire);
	PlayerInputComponent->BindAction(TEXT("Fire"), IE_Released, this, &ABearOrManCharacter::StopFire);
	PlayerInputComponent->BindAction(TEXT("Reload"), IE_Pressed, this, &ABearOrManCharacter::ReloadWeapon);
	PlayerInputComponent->BindAction(TEXT("Flashlight"), IE_Pressed, this, &ABearOrManCharacter::ToggleFlashlight);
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

void ABearOrManCharacter::ToggleGrab()
{
	if (!Inventory)
	{
		return;
	}

	AHoldableActor* Holdable = FindHoldableInReach();
	if (!Holdable)
	{
		return;
	}

	// Подобранный предмет уходит в стопку или в свободную ячейку и берётся в руки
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
