// Copyright Epic Games, Inc. All Rights Reserved.

#include "EnemyCharacter.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Animation/BlendSpace.h"
#include "Animation/AnimSingleNodeInstance.h"

#include "BearOrManCharacter.h"

#include "Components/CapsuleComponent.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/DamageType.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

namespace
{
	// Локальный реестр врагов: заменяет полный обход мира (TActorIterator) в горячих местах —
	// HUD каждый кадр, обслуживание спавна, проверка скученности, поиск пассивного медведя.
	TArray<TWeakObjectPtr<AEnemyCharacter>> GEnemyRegistry;
}

const TArray<TWeakObjectPtr<AEnemyCharacter>>& AEnemyCharacter::GetAllEnemies()
{
	for (int32 Index = GEnemyRegistry.Num() - 1; Index >= 0; --Index)
	{
		if (!GEnemyRegistry[Index].IsValid())
		{
			GEnemyRegistry.RemoveAtSwap(Index);
		}
	}
	return GEnemyRegistry;
}

AEnemyCharacter::AEnemyCharacter()
{
	PrimaryActorTick.bCanEverTick = true;

	MaxHealth = 60.0f;
	Health = MaxHealth;

	WanderRadius = 800.0f;
	WanderSpeed = 170.0f;
	ChaseSpeed = 420.0f;
	AggroRadius = 1200.0f;
	DeaggroRadius = 2000.0f;
	AttackRange = 180.0f;
	AttackInterval = 1.2f;
	AttackDamage = 8.0f;

	State = EEnemyState::Wander;
	NextAttackTime = 0.0f;
	WanderPauseRemaining = 0.0f;
	bHasWanderTarget = false;
	DamageFlashRemaining = 0.0f;
	HealthBarHeightOffset = 70.0f;

	// Капсула: медведь крупнее прежней заглушки
	GetCapsuleComponent()->InitCapsuleSize(55.0f, 70.0f);
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);

	// Хитбокс: ловит выстрелы, но не мешает движению (только запросы, без физики)
	// Медведь длинный и низкий — коробка вытянута вперёд и опущена к земле.
	Hitbox = CreateDefaultSubobject<UBoxComponent>(TEXT("Hitbox"));
	Hitbox->SetupAttachment(GetCapsuleComponent());
	Hitbox->SetRelativeLocation(FVector(0.0f, 0.0f, -6.0f));
	Hitbox->SetBoxExtent(FVector(120.0f, 40.0f, 66.0f));
	Hitbox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Hitbox->SetCollisionObjectType(ECC_WorldDynamic);
	Hitbox->SetCollisionResponseToAllChannels(ECR_Ignore);
	Hitbox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	Hitbox->SetGenerateOverlapEvents(false);

	// Движение без AIController
	bUseControllerRotationYaw = false;

	UCharacterMovementComponent* MoveComp = GetCharacterMovement();
	MoveComp->bOrientRotationToMovement = true;
	MoveComp->RotationRate = FRotator(0.0f, 480.0f, 0.0f);
	MoveComp->bRunPhysicsWithNoController = true;
	MoveComp->MaxWalkSpeed = WanderSpeed;
	MoveComp->MaxAcceleration = 1200.0f;
	MoveComp->BrakingDecelerationWalking = 1200.0f;

	// Стандартный скелетный меш не нужен — враг целиком из модели медведя
	GetMesh()->SetVisibility(false);
	GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	// Модель медведя. Импортирована из Blender в масштабе 1 юнит = 1 м,
	// поэтому компонент растянут в 100 раз (1 м -> 100 см UE).
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BearFinder(TEXT("/Game/Models/Bear/SM_BrownBear.SM_BrownBear"));
    static ConstructorHelpers::FObjectFinder<UStaticMesh> BearVisualDBFinder(TEXT("/Game/Ravenwood/ReferenceArt/BearVisual_DB/SM_BrownBear_DB.SM_BrownBear_DB"));
    static ConstructorHelpers::FObjectFinder<USkeletalMesh> BearRigDDFinder(TEXT("/Game/Ravenwood/ReferenceArt/BearRig_DD/SK_Bear_DD.SK_Bear_DD"));
    static ConstructorHelpers::FObjectFinder<UBlendSpace> BearBlendDDFinder(TEXT("/Game/Ravenwood/ReferenceArt/BearRig_DD/BS_Bear_DD_Passive.BS_Bear_DD_Passive"));
    PassiveVisualMeshDD = BearRigDDFinder.Object;
    PassiveVisualBlendDD = BearBlendDDFinder.Object;

	BearMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BearMesh"));
	BearMesh->SetupAttachment(GetCapsuleComponent());
	if (BearVisualDBFinder.Succeeded() && !FParse::Param(FCommandLine::Get(), TEXT("RavenLegacyBearVisual")))
	{
		BearMesh->SetStaticMesh(BearVisualDBFinder.Object);
	}
	else if (BearFinder.Succeeded())
	{
		BearMesh->SetStaticMesh(BearFinder.Object);
	}
	// Модель смотрит в +Y, а актор — в +X: поворачиваем на -90°.
	BearMesh->SetRelativeLocation(FVector(0.0f, 0.0f, -70.0f));
	BearMesh->SetRelativeRotation(FRotator(0.0f, -90.0f, 0.0f));
	BearMesh->SetRelativeScale3D(FVector(100.0f));
	BearMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	BearMesh->SetGenerateOverlapEvents(false);
}

void AEnemyCharacter::SetPassiveBear(bool bPassive)
{
    bPassiveBear=bPassive;
    if(!bPassive)return;
    State=EEnemyState::Wander;
    AttackDamage=0.f;
    AggroRadius=0.f;
    DeaggroRadius=0.f;
    WanderRadius=1800.f;
    WanderSpeed=115.f;
    bHasWanderTarget=false;
    if(GetMesh())GetMesh()->SetVisibility(false);
    if(BearMesh)BearMesh->SetVisibility(true);
}

void AEnemyCharacter::BeginPlay()
{
	Super::BeginPlay();

	GEnemyRegistry.AddUnique(TWeakObjectPtr<AEnemyCharacter>(this));

	Health = MaxHealth;
	HomeLocation = GetActorLocation();

	ApplyEnemyMaterials();
    ActivatePassiveVisualDD();
	PickWanderTarget();
	WanderPauseRemaining = FMath::FRandRange(0.0f, 2.0f);
}

void AEnemyCharacter::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	for (int32 Index = GEnemyRegistry.Num() - 1; Index >= 0; --Index)
	{
		if (GEnemyRegistry[Index].Get() == this)
		{
			GEnemyRegistry.RemoveAtSwap(Index);
		}
	}
	Super::EndPlay(EndPlayReason);
}

ABearOrManCharacter* AEnemyCharacter::GetCachedPlayer()
{
	if (ABearOrManCharacter* Player = CachedPlayer.Get())
	{
		return Player;
	}
	const UWorld* World = GetWorld();
	const double Now = World ? World->GetTimeSeconds() : 0.0;
	if (Now < NextPlayerLookupTime)
	{
		return nullptr;
	}
	NextPlayerLookupTime = Now + 0.5;
	ABearOrManCharacter* Player = Cast<ABearOrManCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
	CachedPlayer = Player;
	return Player;
}

void AEnemyCharacter::UpdateMoveTickInterval(float DistanceToPlayer)
{
	UCharacterMovementComponent* MoveComp = GetCharacterMovement();
	if (!MoveComp)
	{
		return;
	}
	// Дальние спокойные NPC (вне радиуса обнаружения и вне кадра) обновляют перемещение 20 Гц;
	// ближние, а также любые преследователи/атакующие — каждый кадр.
	const float Desired = DistanceToPlayer > 6000.0f ? 0.05f : 0.0f;
	if (!FMath::IsNearlyEqual(Desired, AppliedMoveTickInterval))
	{
		AppliedMoveTickInterval = Desired;
		MoveComp->SetComponentTickInterval(Desired);
	}
}

void AEnemyCharacter::ApplyEnemyMaterials()
{
	UMaterialInterface* BaseMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	UStaticMesh* MeshAsset = BearMesh ? BearMesh->GetStaticMesh() : nullptr;
	if (!BaseMaterial || !MeshAsset)
	{
		return;
	}

	// Цвета взяты из материалов Blender (линейные значения Base Color)
	const TMap<FName, FLinearColor> Palette =
	{
		{ TEXT("M_Bear_Cinnamon"),	FLinearColor(0.255f, 0.105f, 0.044f) },
		{ TEXT("M_Bear_Dark_Fur"),	FLinearColor(0.105f, 0.038f, 0.019f) },
		{ TEXT("M_Bear_Warm_Fur"),	FLinearColor(0.340f, 0.150f, 0.062f) },
		{ TEXT("M_Bear_Eye"),		FLinearColor(0.012f, 0.006f, 0.003f) },
		{ TEXT("M_Bear_Iris"),		FLinearColor(0.300f, 0.120f, 0.028f) },
		{ TEXT("M_Bear_Muzzle"),	FLinearColor(0.460f, 0.248f, 0.112f) },
		{ TEXT("M_Bear_Nose"),		FLinearColor(0.041f, 0.019f, 0.016f) },
		{ TEXT("M_Bear_Claw"),		FLinearColor(0.135f, 0.090f, 0.061f) }
	};

    // DB visual-only variant: preserve the old mesh and palette as a fallback.
    const bool bDBVisual = MeshAsset->GetPathName() == TEXT("/Game/Ravenwood/ReferenceArt/BearVisual_DB/SM_BrownBear_DB.SM_BrownBear_DB");
    const TMap<FName, FLinearColor> DBPalette =
    {
        { TEXT("M_Bear_Cinnamon"), FLinearColor(.118f, .074f, .044f) },
        { TEXT("M_Bear_Dark_Fur"), FLinearColor(.118f, .074f, .044f) },
        { TEXT("M_Bear_Warm_Fur"), FLinearColor(.118f, .074f, .044f) },
        { TEXT("M_Bear_Eye"), FLinearColor(.009f, .006f, .004f) },
        { TEXT("M_Bear_Iris"), FLinearColor(.052f, .030f, .014f) },
        { TEXT("M_Bear_Muzzle"), FLinearColor(.145f, .097f, .063f) },
        { TEXT("M_Bear_Nose"), FLinearColor(.025f, .018f, .016f) },
        { TEXT("M_Bear_Claw"), FLinearColor(.078f, .060f, .045f) }
    };

	PartMaterials.Reset();
	PartBaseColors.Reset();

	const TArray<FStaticMaterial>& Materials = MeshAsset->GetStaticMaterials();
	for (int32 SlotIndex = 0; SlotIndex < Materials.Num(); ++SlotIndex)
	{
		const FLinearColor* FoundColor = (bDBVisual ? DBPalette : Palette).Find(Materials[SlotIndex].MaterialSlotName);
		const FLinearColor BaseColor = FoundColor ? *FoundColor : FLinearColor(0.15f, 0.09f, 0.05f);

		UMaterialInterface* MaterialTemplate = bDBVisual ? MeshAsset->GetMaterial(SlotIndex) : BaseMaterial;
        if (!MaterialTemplate)
        {
            MaterialTemplate = BaseMaterial;
        }
        UMaterialInstanceDynamic* Material = UMaterialInstanceDynamic::Create(MaterialTemplate, this);
		if (!Material)
		{
			continue;
		}

		Material->SetVectorParameterValue(TEXT("Color"), BaseColor);
		BearMesh->SetMaterial(SlotIndex, Material);

		PartMaterials.Add(Material);
		PartBaseColors.Add(BaseColor);
	}
    if (FParse::Param(FCommandLine::Get(), TEXT("RavenDBBearVisualCheck")))
    {
        UE_LOG(LogTemp, Display, TEXT("RAVEN_DB_BEAR_VISUAL candidate=%d asset=%s slots=%d dynamicMaterials=%d scale=%s"),
            bDBVisual ? 1 : 0, *MeshAsset->GetPathName(), Materials.Num(), PartMaterials.Num(), *BearMesh->GetRelativeScale3D().ToString());
    }
}

void AEnemyCharacter::ActivatePassiveVisualDD()
{
    // Do not change AI, movement, collision, physics or the hostile bear visual.
    const bool bQA = FParse::Param(FCommandLine::Get(), TEXT("RavenDDPassiveArtCheck"));
    if (bQA)
    {
        UE_LOG(LogTemp, Display, TEXT("RAVEN_DD_PASSIVE_ENTER passive=%d mesh=%s blend=%s"),
            bPassiveBear?1:0, *GetNameSafe(PassiveVisualMeshDD.Get()), *GetNameSafe(PassiveVisualBlendDD.Get()));
    }
    if (bPassiveBear && !PassiveVisualMeshDD)
    {
        PassiveVisualMeshDD = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Ravenwood/ReferenceArt/BearRig_DD/SK_Bear_DD.SK_Bear_DD"));
    }
    if (bPassiveBear && !PassiveVisualBlendDD)
    {
        PassiveVisualBlendDD = LoadObject<UBlendSpace>(nullptr, TEXT("/Game/Ravenwood/ReferenceArt/BearRig_DD/BS_Bear_DD_Passive.BS_Bear_DD_Passive"));
    }
    if (!bPassiveBear || !PassiveVisualMeshDD || !PassiveVisualBlendDD ||
        FParse::Param(FCommandLine::Get(), TEXT("RavenLegacyBearRig")) ||
        FParse::Param(FCommandLine::Get(), TEXT("RavenLegacyBearVisual")) ||
        !BearMesh || !BearMesh->GetStaticMesh() || !GetMesh())
    {
        if (bQA && bPassiveBear) { UE_LOG(LogTemp, Display, TEXT("RAVEN_DD_PASSIVE_FALLBACK reason=asset_or_flag")); }
        return;
    }
    const TArray<FStaticMaterial>& OldSlots = BearMesh->GetStaticMesh()->GetStaticMaterials();
    const TArray<FSkeletalMaterial>& NewSlots = PassiveVisualMeshDD->GetMaterials();
    if (OldSlots.Num() != 8 || NewSlots.Num() != 8 || PartBaseColors.Num() != OldSlots.Num() ||
        PassiveVisualMeshDD->GetPhysicsAsset() != nullptr)
    {
        if (bQA)
        {
            UE_LOG(LogTemp, Display, TEXT("RAVEN_DD_PASSIVE_FALLBACK reason=slot_or_physics old=%d new=%d colors=%d physics=%d"),
                OldSlots.Num(), NewSlots.Num(), PartBaseColors.Num(), PassiveVisualMeshDD->GetPhysicsAsset()?1:0);
        }
        return;
    }
    TMap<FName, FLinearColor> Palette;
    TArray<UMaterialInstanceDynamic*> NewParts;
    TArray<FLinearColor> NewColors;
    for (int32 I=0; I<OldSlots.Num(); ++I)
    {
        Palette.Add(OldSlots[I].MaterialSlotName, PartBaseColors[I]);
    }
    for (const FSkeletalMaterial& Slot : NewSlots)
    {
        const FLinearColor* Color = Palette.Find(Slot.MaterialSlotName);
        if (!Color || !Slot.MaterialInterface) { if (bQA) { UE_LOG(LogTemp, Display, TEXT("RAVEN_DD_PASSIVE_FALLBACK reason=material_slot slot=%s color=%d material=%s"), *Slot.MaterialSlotName.ToString(), Color?1:0, *GetNameSafe(Slot.MaterialInterface)); } return; }
        UMaterialInstanceDynamic* Mat = UMaterialInstanceDynamic::Create(Slot.MaterialInterface, this);
        if (!Mat) { if (bQA) { UE_LOG(LogTemp, Display, TEXT("RAVEN_DD_PASSIVE_FALLBACK reason=material_instance")); } return; }
        Mat->SetVectorParameterValue(TEXT("Color"), *Color);
        NewParts.Add(Mat);
        NewColors.Add(*Color);
    }
    USkeletalMeshComponent* Visual = GetMesh();
    Visual->SetSkeletalMesh(PassiveVisualMeshDD.Get(), true);
    Visual->SetRelativeLocation(BearMesh->GetRelativeLocation());
    Visual->SetRelativeRotation(BearMesh->GetRelativeRotation());
    Visual->SetRelativeScale3D(FVector(1.f));
    Visual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Visual->SetGenerateOverlapEvents(false);
    Visual->SetVisibility(true);
    Visual->SetComponentTickEnabled(true);
    Visual->SetAnimationMode(EAnimationMode::AnimationSingleNode, true);
    Visual->InitAnim(true);
    Visual->PlayAnimation(PassiveVisualBlendDD.Get(), true);
    UAnimSingleNodeInstance* Single = Visual->GetSingleNodeInstance();
    if (!Single || Single->GetCurrentAsset() != PassiveVisualBlendDD)
    {
        if (bQA)
        {
            UE_LOG(LogTemp, Display, TEXT("RAVEN_DD_PASSIVE_FALLBACK reason=single_node instance=%d asset=%s activeMesh=%s slots=%d"),
                Single?1:0, *GetNameSafe(Single?Single->GetCurrentAsset():nullptr),
                *GetNameSafe(Visual->GetSkeletalMeshAsset()), Visual->GetNumMaterials());
        }
        Visual->SetSkeletalMesh(nullptr, true);
        Visual->SetVisibility(false);
        BearMesh->SetVisibility(true);
        return;
    }
    for (int32 I=0; I<NewParts.Num(); ++I) { Visual->SetMaterial(I, NewParts[I]); }
    PartMaterials = MoveTemp(NewParts);
    PartBaseColors = MoveTemp(NewColors);
    Visual->VisibilityBasedAnimTickOption = bQA ? EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones
        : EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    Visual->bEnableUpdateRateOptimizations = !bQA;
    Visual->SetComponentTickEnabled(true);
    Single->SetBlendSpacePosition(FVector::ZeroVector);
    Single->SetPlayRate(1.f);
    BearMesh->SetVisibility(false);
    Visual->SetVisibility(true);
    bPassiveVisualDD = true;
    if (bQA)
    {
        UE_LOG(LogTemp, Display, TEXT("RAVEN_DD_PASSIVE_RIG asset=%s blend=%s bones=%d materials=%d scale=%s collision=%d staticVisible=%d"),
            *PassiveVisualMeshDD->GetPathName(), *PassiveVisualBlendDD->GetPathName(), Visual->GetNumBones(),
            PartMaterials.Num(), *Visual->GetRelativeScale3D().ToString(), int32(Visual->GetCollisionEnabled()), BearMesh->IsVisible()?1:0);
    }
}

void AEnemyCharacter::UpdatePassiveVisualDD(float DeltaSeconds)
{
    if (!bPassiveVisualDD || !GetMesh()) { return; }
    UAnimSingleNodeInstance* Single = GetMesh()->GetSingleNodeInstance();
    if (!Single) { return; }
    // Animation is in-place; actual movement remains entirely governed by the existing character.
    constexpr float NominalWalkCmS = 80.64516f;
    PassiveVisualSpeedDD = FMath::FInterpTo(PassiveVisualSpeedDD, GetVelocity().Size2D(), DeltaSeconds, 7.f);
    const float Ratio = PassiveVisualSpeedDD / NominalWalkCmS;
    const float BlendInput = FMath::Clamp(Ratio, 0.f, 1.f)*100.f;
    Single->SetBlendSpacePosition(FVector(BlendInput,0.f,0.f));
    Single->SetPlayRate(FMath::Clamp(Ratio,1.f,2.4f));
    if (FParse::Param(FCommandLine::Get(), TEXT("RavenDDPassiveArtCheck")) && GetWorld() &&
        GetWorld()->GetTimeSeconds() >= NextPassiveVisualQA)
    {
        NextPassiveVisualQA = GetWorld()->GetTimeSeconds() + .6f;
        FVector Position, FilteredPosition;
        Single->GetBlendSpaceState(Position, FilteredPosition);
        const FVector FL=GetMesh()->GetBoneLocation(TEXT("fore_paw_L"), EBoneSpaces::ComponentSpace);
        const FVector FR=GetMesh()->GetBoneLocation(TEXT("fore_paw_R"), EBoneSpaces::ComponentSpace);
        const FVector HL=GetMesh()->GetBoneLocation(TEXT("hind_paw_L"), EBoneSpaces::ComponentSpace);
        const FVector HR=GetMesh()->GetBoneLocation(TEXT("hind_paw_R"), EBoneSpaces::ComponentSpace);
        UE_LOG(LogTemp, Display, TEXT("RAVEN_DD_PASSIVE_POSE speed=%.2f blend=%.2f filtered=%.2f rate=%.3f time=%.4f FL=%s FR=%s HL=%s HR=%s"),
            PassiveVisualSpeedDD, BlendInput, FilteredPosition.X, Single->GetPlayRate(), Single->GetCurrentTime(),
            *FL.ToString(), *FR.ToString(), *HL.ToString(), *HR.ToString());
    }
}

void AEnemyCharacter::UpdateDamageFlash(float DeltaSeconds)
{
	const float Flash = FMath::Clamp(DamageFlashRemaining / 0.15f, 0.0f, 1.0f);
	const FLinearColor FlashColor(0.95f, 0.15f, 0.10f);

	for (int32 Index = 0; Index < PartMaterials.Num() && Index < PartBaseColors.Num(); ++Index)
	{
		if (PartMaterials[Index])
		{
			PartMaterials[Index]->SetVectorParameterValue(TEXT("Color"),
				FLinearColor::LerpUsingHSV(PartBaseColors[Index], FlashColor, Flash));
		}
	}
}

bool AEnemyCharacter::ShouldStartChase(ABearOrManCharacter* Player, float Distance) const
{
	// Базовое поведение (зверь/старый враг): замечает игрока по зрению в пределах AggroRadius.
	return Distance <= AggroRadius && CanDetectPlayer(Player);
}

void AEnemyCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	// Подсветка попадания должна гаснуть даже без игрока в мире
	if (DamageFlashRemaining > 0.0f)
	{
		DamageFlashRemaining = FMath::Max(0.0f, DamageFlashRemaining - DeltaSeconds);
		UpdateDamageFlash(DeltaSeconds);
	}

    // Локальный игрок кэшируется (weak ptr), чтобы не искать pawn каждый кадр.
    ABearOrManCharacter* Player = GetCachedPlayer();
	const float DistanceToPlayer = Player ? FVector::Dist2D(GetActorLocation(), Player->GetActorLocation()) : UE_BIG_NUMBER;

	if (bPassiveBear)
    {
        UpdatePassiveVisualDD(DeltaSeconds);
        State=EEnemyState::Wander;
        if(bHasWanderTarget && WanderPauseRemaining<=0.f)
        {
            PassiveWanderBlockedTime=GetVelocity().Size2D()<9.f ? PassiveWanderBlockedTime+DeltaSeconds : 0.f;
            if(PassiveWanderBlockedTime>1.8f){bHasWanderTarget=false;PassiveWanderBlockedTime=0.f;}
        }
        else PassiveWanderBlockedTime=0.f;
        UpdateMoveTickInterval(DistanceToPlayer);
        UpdateWander(DeltaSeconds);
        return;
    }
	if (!Player)
	{
		UpdateMoveTickInterval(UE_BIG_NUMBER);
		return;
	}

    if (State == EEnemyState::Wander && HoldBeforeChase(Player,DistanceToPlayer,DeltaSeconds)) { return; }

	// Агр: по умолчанию враг замечает игрока по зрению в пределах AggroRadius и теряет на DeaggroRadius.
	// Люди (AHostileMan) переопределяют условия: нападают только если игрок подошёл вплотную или они услышали выстрел.
	const bool bEngaged = State == EEnemyState::Wander
		? ShouldStartChase(Player, DistanceToPlayer)
		: (DistanceToPlayer <= DeaggroRadius || ShouldKeepChase(Player, DistanceToPlayer));
	if (bEngaged)
	{
		bool bReachableAttack = false;
        if (DistanceToPlayer <= AttackRange)
        {
            // Дорогой line trace «нет ли препятствия между нами» — не каждый кадр, а с шагом ~0.12 с.
            // Ближний бой остаётся отзывчивым: атака/погоня переключаются по свежему кэшу.
            const double Now = GetWorld()->GetTimeSeconds();
            if (Now >= NextReachCheckTime)
            {
                FCollisionQueryParams Strike(SCENE_QUERY_STAT(BearStrikeObstacle), false, this);
                Strike.AddIgnoredActor(Player);
                FHitResult Barrier;
                bReachableCached = !GetWorld()->LineTraceSingleByChannel(Barrier, GetActorLocation(),
                    Player->GetActorLocation(), ECC_Pawn, Strike);
                NextReachCheckTime = Now + 0.12;
            }
            bReachableAttack = bReachableCached;
        }
        else
        {
            bReachableCached = false;
            NextReachCheckTime = 0.0;
        }
        State = bReachableAttack ? EEnemyState::Attack : EEnemyState::Chase;
	}
	else if (State != EEnemyState::Wander)
	{
		State = EEnemyState::Wander;
		bHasWanderTarget = false;
		OnChaseEnded();
	}

	if (State != EEnemyState::Chase)
	{
		bChaseProbed = false;
		ChaseProbeRemaining = ChaseSideHold = ChaseStall = ChaseRecoverRemaining = 0.0f;
		ChaseHeading = FVector::ZeroVector;
	}
	UpdateMoveTickInterval(State == EEnemyState::Wander ? DistanceToPlayer : 0.0f);

switch (State)
	{
	case EEnemyState::Chase:
		MoveChase(Player, DeltaSeconds);
		break;

	case EEnemyState::Attack:
	{
		// Вплотную: останавливаемся и бьём игрока
		if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
		{
			MoveComp->StopMovementImmediately();
		}

		TryAttack(Player);
		break;
	}

	case EEnemyState::Wander:
	default:
		UpdateWander(DeltaSeconds);
		break;
	}
}

void AEnemyCharacter::MoveTowards(const FVector& TargetLocation, float Speed)
{
	UCharacterMovementComponent* MoveComp = GetCharacterMovement();
	if (!MoveComp)
	{
		return;
	}

	MoveComp->MaxWalkSpeed = Speed;

	FVector Direction = TargetLocation - GetActorLocation();
	Direction.Z = 0.0f;

	if (Direction.SizeSquared() > 1.0f)
	{
		Direction.Normalize();
		AddMovementInput(Direction, 1.0f);
	}
}

void AEnemyCharacter::MoveChase(const ABearOrManCharacter* Player, float DeltaSeconds)
{
	UWorld* World = GetWorld();
	UCharacterMovementComponent* Move = GetCharacterMovement();
	const UCapsuleComponent* Capsule = GetCapsuleComponent();
	if (!World || !Player || !Move || !Capsule) { return; }
	Move->MaxWalkSpeed = ChaseSpeed;

	const FVector Here = GetActorLocation();
	const FVector ToPlayer = Player->GetActorLocation() - Here;
	const FVector Direct = ToPlayer.GetSafeNormal2D();
	if (Direct.IsNearlyZero()) { return; }
	if (!Move->IsMovingOnGround())
	{
		// In air keep the last grounded steering, never try to trace for new footholds.
		AddMovementInput(ChaseHeading.IsNearlyZero() ? Direct : ChaseHeading, 1.0f);
		return;
	}
	ChaseProbeRemaining -= DeltaSeconds;
	ChaseSideHold = FMath::Max(0.0f, ChaseSideHold - DeltaSeconds);
	if (ChaseProbeRemaining <= 0.0f)
	{
		const float Interval = FVector::DistSquared2D(Here, Player->GetActorLocation()) > FMath::Square(2800.0f) ? 0.30f : 0.18f;
		const float Travel = FVector::Dist2D(Here, LastChaseProbe);
		if (bChaseProbed)
		{
			ChaseStall = Travel < 13.0f ? ChaseStall + Interval : 0.0f;
		}
		LastChaseProbe = Here;
		bChaseProbed = true;
		ChaseProbeRemaining = Interval;
		if (ChaseStall >= 0.54f)
		{
			ChaseSide = ChaseSide == 0 ? -1 : -ChaseSide;
			ChaseSideHold = 0.85f;
			ChaseRecoverRemaining = 0.67f;
			ChaseStall = 0.0f;
		}
		ChaseRecoverRemaining = FMath::Max(0.0f, ChaseRecoverRemaining - Interval);

		const float Radius = Capsule->GetScaledCapsuleRadius();
		const float Half = Capsule->GetScaledCapsuleHalfHeight();
		const FVector Feet = Here - FVector(0,0,Half);
		const float Reach = FMath::Clamp(95.0f + ChaseSpeed * 0.34f, 130.0f, 280.0f);
		const FCollisionShape Probe = FCollisionShape::MakeCapsule(FMath::Max(9.0f, Radius-2.0f),
			FMath::Max(Radius, Half-14.0f));
		const FVector Elevated = Here + FVector(0,0,11.0f);
		FCollisionQueryParams Query(SCENE_QUERY_STAT(BearChaseProbe), false, this);
		Query.AddIgnoredActor(Player);
		auto Clearance = [&](const FVector& Heading, float Distance)
		{
			FHitResult Hit;
			const bool bHit = World->SweepSingleByChannel(Hit, Elevated, Elevated + Heading * Distance,
				FQuat::Identity, ECC_Pawn, Probe, Query);
			const float Clear = bHit ? FMath::Max(0.0f, Hit.Distance - 4.0f) : Distance;
			if (Clear < Radius + 9.0f) { return 0.0f; }

			// Footing ahead: tolerate steps down a ditch ramp, but not a deep lip or missing chunk.
			const FVector FootAhead = Feet + Heading * FMath::Min(Clear * 0.80f, 155.0f);
			FHitResult Ground;
			if (!World->LineTraceSingleByChannel(Ground, FootAhead + FVector(0,0,57.0f),
				FootAhead - FVector(0,0,83.0f), ECC_Pawn, Query) || Ground.ImpactNormal.Z < 0.57f)
			{
				return 0.0f;
			}
			return Clear;
		};

		const float DirectReach = FMath::Min(Reach, static_cast<float>(ToPlayer.Size2D()));
		const float DirectClear = Clearance(Direct, DirectReach);
		if (ChaseRecoverRemaining <= 0.0f && DirectClear >= DirectReach - 1.0f)
		{
			ChaseHeading = Direct;
			ChaseSideHold = 0.0f;
		}
		else
		{
			static constexpr float Angles[] = {29.0f,-29.0f,53.0f,-53.0f,79.0f,-79.0f,
				108.0f,-108.0f,142.0f,-142.0f,180.0f};
			float BestScore = -1000.0f;
			FVector Best = FVector::ZeroVector;
			int32 BestSide = 0;
			for (float Angle : Angles)
			{
				const FVector Candidate = Direct.RotateAngleAxis(Angle, FVector::UpVector);
				const float Free = Clearance(Candidate, Reach);
				if (Free <= 0.0f) { continue; }
				const int32 Side = Angle > 0.0f ? 1 : -1;
				float Score = 2.45f * Free / Reach + 0.86f * FMath::Cos(FMath::DegreesToRadians(Angle))
					+ 0.24f * FVector::DotProduct(Candidate, ChaseHeading);
				if (ChaseSideHold > 0.0f) { Score += Side == ChaseSide ? 0.46f : -0.22f; }
				if (ChaseRecoverRemaining > 0.0f && FMath::Abs(Angle) < 70.0f) { Score -= 1.25f; }
				if (Score > BestScore) { BestScore = Score; Best = Candidate; BestSide = Side; }
			}
			ChaseHeading = Best;
			if (BestSide != 0 && ChaseSideHold <= 0.0f)
			{
				ChaseSide = BestSide;
				ChaseSideHold = 0.74f;
			}
		}
	}
	if (!ChaseHeading.IsNearlyZero()) { AddMovementInput(ChaseHeading, 1.0f); }
}


void AEnemyCharacter::UpdateWander(float DeltaSeconds)
{
	UCharacterMovementComponent* MoveComp = GetCharacterMovement();
	if (!MoveComp)
	{
		return;
	}

	MoveComp->MaxWalkSpeed = WanderSpeed;

	// Пауза перед выбором следующей точки
	if (WanderPauseRemaining > 0.0f)
	{
		WanderPauseRemaining -= DeltaSeconds;
		return;
	}

	if (!bHasWanderTarget || FVector::Dist2D(GetActorLocation(), WanderTarget) < 70.0f)
	{
		PickWanderTarget();
	}

	MoveTowards(WanderTarget, WanderSpeed);
}

void AEnemyCharacter::PickWanderTarget()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	const float Angle = FMath::FRandRange(0.0f, 2.0f * PI);
	const float Radius = FMath::FRandRange(WanderRadius * 0.25f, WanderRadius);

	FVector Candidate = HomeLocation + FVector(FMath::Cos(Angle) * Radius, FMath::Sin(Angle) * Radius, 0.0f);

	// Ставим точку на пол
	FHitResult GroundHit;
	FCollisionQueryParams QueryParams(FName(TEXT("EnemyWanderTrace")), false, this);
	QueryParams.AddIgnoredActor(this);

	if (World->LineTraceSingleByChannel(GroundHit,
		Candidate + FVector(0.0f, 0.0f, 600.0f),
		Candidate - FVector(0.0f, 0.0f, 600.0f),
		ECC_Visibility, QueryParams))
	{
		Candidate.Z = GroundHit.ImpactPoint.Z + 75.0f;
	}
	else
	{
		Candidate.Z = GetActorLocation().Z;
	}

	WanderTarget = Candidate;
	bHasWanderTarget = true;
	WanderPauseRemaining = FMath::FRandRange(1.0f, 3.0f);
}

void AEnemyCharacter::TryAttack(ABearOrManCharacter* Player)
{
	UWorld* World = GetWorld();
	if (!World || !Player)
	{
		return;
	}

	// Медленно доворачиваемся на игрока, чтобы удар было видно
	FVector ToPlayer = Player->GetActorLocation() - GetActorLocation();
	ToPlayer.Z = 0.0f;

	if (!ToPlayer.IsNearlyZero())
	{
		const FRotator TargetRotation(0.0f, ToPlayer.Rotation().Yaw, 0.0f);
		SetActorRotation(FMath::RInterpTo(GetActorRotation(), TargetRotation, World->GetDeltaSeconds(), 10.0f));
	}

	const float Now = World->GetTimeSeconds();
	if (Now < NextAttackTime)
	{
		return;
	}

	NextAttackTime = Now + AttackInterval;

	UGameplayStatics::ApplyDamage(Player, AttackDamage, GetController(), this, UDamageType::StaticClass());
}

float AEnemyCharacter::GetHealthPercent() const
{
	return MaxHealth > 0.0f ? FMath::Clamp(Health / MaxHealth, 0.0f, 1.0f) : 0.0f;
}

FVector AEnemyCharacter::GetHealthBarWorldLocation() const
{
	return GetActorLocation() + FVector(0.0f, 0.0f, HealthBarHeightOffset);
}

float AEnemyCharacter::TakeDamage(float DamageAmount, FDamageEvent const& DamageEvent,
	AController* EventInstigator, AActor* DamageCauser)
{
	Super::TakeDamage(DamageAmount, DamageEvent, EventInstigator, DamageCauser);

	if (DamageAmount <= 0.0f || Health <= 0.0f)
	{
		return 0.0f;
	}

	Health = FMath::Max(0.f, Health - DamageAmount);

	// Красная вспышка — видно, что попадание засчитано
	DamageFlashRemaining = 0.15f;
	UpdateDamageFlash(0.0f);

	// От боли сразу бросается на обидчика
	bHasWanderTarget = false;
	State = bPassiveBear ? EEnemyState::Wander : EEnemyState::Chase;

	if (Health <= 0.0f)
	{
		HandleDeath();
	}

	return DamageAmount;
}

void AEnemyCharacter::HandleDeath() { Destroy(); }
