#include "HostileMan.h"
#include "BearOrManCharacter.h"
#include "Animation/AnimSequence.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/DamageType.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

namespace
{
    const TCHAR* HumanNames[] = { TEXT("CH_Tall_Ranger"), TEXT("CH_Broad_Craftsman"), TEXT("CH_Average_Traveler") };
    const float HalfHeights[] = { 104.0f, 93.0f, 95.0f };
}

AHostileMan::AHostileMan()
{
    ConfigureVariant(0);
    GetMesh()->SetVisibility(true);
    GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    GetMesh()->SetAnimationMode(EAnimationMode::AnimationSingleNode);
    GetMesh()->SetRelativeRotation(FRotator(0,-90,0));
    GetMesh()->bEnableUpdateRateOptimizations = true;
    GetMesh()->bComponentUseFixedSkelBounds = true;
    GetMesh()->SetBoundsScale(1.45f);
    BearMesh->SetVisibility(false);
    Hitbox->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    GetCharacterMovement()->MaxStepHeight=45.0f;
}

float AHostileMan::VariantHalfHeight(int32 InVariant)
{
    return HalfHeights[FMath::Clamp(InVariant,0,2)];
}

void AHostileMan::ConfigureVariant(int32 InVariant)
{
    Variant = FMath::Clamp(InVariant,0,2);
    const float Half = VariantHalfHeight(Variant);
    GetCapsuleComponent()->InitCapsuleSize(Variant==1 ? 41.0f : 34.0f, Half);
    GetMesh()->SetRelativeLocation(FVector(0,0,-Half));
    HealthBarHeightOffset = Half + 12.0f;
    WanderRadius = 1500.0f;
    WanderSpeed = Variant==1 ? 120.0f : 150.0f;
    ChaseSpeed = Variant==0 ? 500.0f : (Variant==1 ? 350.0f : 445.0f);
    MaxHealth = Variant==0 ? 85.0f : (Variant==1 ? 135.0f : 100.0f);
    Health = MaxHealth;
    AggroRadius = Variant==0 ? 2300.0f : (Variant==1 ? 1700.0f : 2000.0f);
    DeaggroRadius = AggroRadius + 1600.0f;
    AttackRange = Variant==0 ? 145.0f : 135.0f;
    AttackDamage = Variant==1 ? 18.0f : (Variant==0 ? 11.0f : 14.0f);
    AttackInterval = Variant==1 ? 1.65f : 1.25f;
    GetCharacterMovement()->MaxWalkSpeed = WanderSpeed;
}

void AHostileMan::BeginPlay()
{
    Super::BeginPlay();
    const FString Name=HumanNames[Variant];
    const FString Folder=TEXT("/Game/Ravenwood/Enemies/")+Name+TEXT("/");
    auto Path=[&](const FString& Asset){return Folder+Asset+TEXT(".")+Asset;};
    USkeletalMesh* Asset=LoadObject<USkeletalMesh>(nullptr,*Path(Name));
    IdleAnimation=LoadObject<UAnimSequence>(nullptr,*Path(Name+TEXT("_Idle")));
    WalkAnimation=LoadObject<UAnimSequence>(nullptr,*Path(Name+TEXT("_Walk")));
    RunAnimation=LoadObject<UAnimSequence>(nullptr,*Path(Name+TEXT("_Run")));
    AttackAnimation=LoadObject<UAnimSequence>(nullptr,*Path(Name+TEXT("_Attack")));
    DeathAnimation=LoadObject<UAnimSequence>(nullptr,*Path(Name+TEXT("_Death")));
    if(!Asset||!IdleAnimation||!WalkAnimation||!RunAnimation||!AttackAnimation)
    {
        UE_LOG(LogTemp,Error,TEXT("RAVEN_HUMAN missing model/animation variant %d"),Variant);
        Destroy(); return;
    }
    GetMesh()->SetSkeletalMesh(Asset);
    // FBX assets exported at different unit scales still need the same
    // real-world height and feet aligned with the capsule floor.
    const FBoxSphereBounds Imported=Asset->GetImportedBounds();
    const float TargetHeight=2.f*VariantHalfHeight(Variant)-5.f;
    const float RawHeight=static_cast<float>(Imported.BoxExtent.Z*2.f);
    const float VisualScale=(RawHeight>0.01f) ? TargetHeight/RawHeight : 1.f;
    GetMesh()->SetRelativeScale3D(FVector(VisualScale));
    const float Bottom=static_cast<float>((Imported.Origin.Z-Imported.BoxExtent.Z)*VisualScale);
    GetMesh()->SetRelativeLocation(FVector(0,0,-VariantHalfHeight(Variant)-Bottom));
    GetMesh()->SetHiddenInGame(false);
    UE_LOG(LogTemp,Display,TEXT("RAVEN_HUMAN_VISUAL variant=%d rawHeight=%.2f scale=%.3f feet=%.1f targetHeight=%.1f"),Variant,RawHeight,VisualScale,Bottom,TargetHeight);
    GetMesh()->SetVisibility(true);
    BearMesh->SetVisibility(false);
    PartMaterials.Reset(); PartBaseColors.Reset();
    SetClip(IdleAnimation,true);
    UE_LOG(LogTemp,Display,TEXT("RAVEN_HUMAN_SPAWN variant=%d HP=%.0f walk=%.0f run=%.0f detect=%.0f bones=%d"),Variant,MaxHealth,WanderSpeed,ChaseSpeed,AggroRadius,GetMesh()->GetNumBones());
}

bool AHostileMan::HasClearSight(const ABearOrManCharacter* Player) const
{
    if(!IsValid(Player)||!GetWorld()) return false;
    FCollisionQueryParams Params(SCENE_QUERY_STAT(HumanSight),false,this);
    Params.AddIgnoredActor(Player);
    const FVector Eye=GetActorLocation()+FVector(0,0,VariantHalfHeight(Variant)*.7);
    const FVector Target=Player->GetActorLocation()+FVector(0,0,35);
    FHitResult Hit;
    return !GetWorld()->LineTraceSingleByChannel(Hit,Eye,Target,ECC_Visibility,Params);
}

bool AHostileMan::CanDetectPlayer(const ABearOrManCharacter* Player) const
{
    if(!IsValid(Player)) return false;
    const FVector Delta=Player->GetActorLocation()-GetActorLocation();
    const bool bClose=Delta.SizeSquared2D()<FMath::Square(330.0f);
    if(!bClose&&FVector::DotProduct(GetActorForwardVector(),Delta.GetSafeNormal2D())<-.15f) return false;
    return HasClearSight(Player);
}

void AHostileMan::SetClip(UAnimSequence* Animation,bool bLoop)
{
    if(!Animation||ActiveAnimation==Animation) return;
    // Preserve the planted foot phase when accelerating between gait clips.
    const bool bOldGait=ActiveAnimation&&(ActiveAnimation==WalkAnimation||ActiveAnimation==RunAnimation);
    const bool bNewGait=Animation==WalkAnimation||Animation==RunAnimation;
    const float Phase=bOldGait&&bNewGait&&ActiveAnimation->GetPlayLength()>0.f
        ? FMath::Clamp(GetMesh()->GetPosition()/ActiveAnimation->GetPlayLength(),0.f,1.f) : 0.f;
    ActiveAnimation=Animation;
    GetMesh()->PlayAnimation(Animation,bLoop);
    if(bOldGait&&bNewGait) GetMesh()->SetPosition(Phase*Animation->GetPlayLength(),false);
}

void AHostileMan::TryAttack(ABearOrManCharacter* Player)
{
    if(!IsValid(Player)||!GetWorld()) return;
    const float Now=GetWorld()->GetTimeSeconds();
    const FVector Delta=Player->GetActorLocation()-GetActorLocation();
    const FVector Planar=Delta.GetSafeNormal2D();
    if(!Planar.IsNearlyZero())
    {
        SetActorRotation(FMath::RInterpTo(GetActorRotation(),FRotator(0,Planar.Rotation().Yaw,0),GetWorld()->GetDeltaSeconds(),12));
    }
    if(bSwingPending)
    {
        if(Now<SwingHitTime) return;
        bSwingPending=false;
        if(Delta.Size2D()<=AttackRange+5 && FMath::Abs(Delta.Z)<100 && HasClearSight(Player) &&
            FVector::DotProduct(GetActorForwardVector(),Planar)>.60f)
        {
            FCollisionQueryParams Params(SCENE_QUERY_STAT(HumanStrike),false,this);
            Params.AddIgnoredActor(Player);
            FHitResult Hit;
            if(!GetWorld()->LineTraceSingleByChannel(Hit,GetActorLocation(),Player->GetActorLocation(),ECC_Pawn,Params))
            {
                UGameplayStatics::ApplyDamage(Player,AttackDamage,GetController(),this,UDamageType::StaticClass());
                UE_LOG(LogTemp,Verbose,TEXT("RAVEN_HUMAN hit %.1f"),AttackDamage);
            }
        }
        return;
    }
    if(Now<NextAttackTime||!HasClearSight(Player)) return;
    bSwingPending=true; SwingHitTime=Now+.42f; NextAttackTime=Now+AttackInterval;
    AttackVisualEnd=Now+1.02f;
    ActiveAnimation=nullptr;
    SetClip(AttackAnimation,false);
    GetMesh()->SetPlayRate(1.0f);
}

void AHostileMan::Tick(float DeltaSeconds)
{
    if(bDead)
    {
        if(GetWorld()&&GetWorld()->GetTimeSeconds()>=DeathEndsAt)
        {
            if(DeathAnimation){GetMesh()->SetPosition(FMath::Max(0.f,DeathAnimation->GetPlayLength()-.001f),false);GetMesh()->RefreshBoneTransforms();}
            GetMesh()->SetPlayRate(0.f);GetMesh()->bPauseAnims=true;GetMesh()->SetComponentTickEnabled(false);SetActorTickEnabled(false);
        }
        return;
    }
    Super::Tick(DeltaSeconds);
    if(IsActorBeingDestroyed()||!GetWorld()||!IdleAnimation) return;
    const float Now=GetWorld()->GetTimeSeconds();
    const float Speed=GetVelocity().Size2D();
    if(State!=EEnemyState::Attack&&bSwingPending)
    {
        bSwingPending=false; AttackVisualEnd=0;
    }
    if(State==EEnemyState::Wander && bHasWanderTarget && WanderPauseRemaining<=0)
    {
        WanderStuck = Speed<12 ? WanderStuck+DeltaSeconds : 0;
        if(WanderStuck>1.1f){ bHasWanderTarget=false; WanderStuck=0; }
    }
    else WanderStuck=0;
    if(Now<AttackVisualEnd) return;
    // Use real motion, not AI state. Blocked NPCs idle and slow steps
    // are not forced to play at 65% speed. Hysteresis preserves gait phase.
    const bool bWasMoving=ActiveAnimation==WalkAnimation||ActiveAnimation==RunAnimation;
    const bool bWasRunning=ActiveAnimation==RunAnimation;
    const bool bMoving=Speed>(bWasMoving?12.f:18.f);
    const float RunThreshold=bWasRunning?FMath::Max(1.25f*WanderSpeed,.39f*ChaseSpeed)
        :FMath::Max(1.45f*WanderSpeed,.48f*ChaseSpeed);
    const bool bRunning=bMoving&&Speed>RunThreshold;
    UAnimSequence* Desired=!bMoving?IdleAnimation.Get():(bRunning?RunAnimation.Get():WalkAnimation.Get());
    const bool bClipChanged=ActiveAnimation!=Desired;
    SetClip(Desired,true);
    const float Nominal=bRunning?ChaseSpeed:WanderSpeed;
    const float TargetRate=bMoving?FMath::Clamp(Speed/FMath::Max(Nominal,1.f),.05f,1.75f):1.f;
    const float Rate=bClipChanged?TargetRate:FMath::FInterpTo(GetMesh()->GetPlayRate(),TargetRate,DeltaSeconds,16.f);
    GetMesh()->SetPlayRate(Rate);
#if !UE_BUILD_SHIPPING
    static const bool bGaitCheck=FParse::Param(FCommandLine::Get(),TEXT("RavenHumanGaitCheck"));
    if(bGaitCheck&&bMoving&&Now>=NextGaitLogTime)
    {
        NextGaitLogTime=Now+.25f;
        const auto KneeForward=[this](const TCHAR* Thigh,const TCHAR* Shin,const TCHAR* Foot)
        {
            const FVector Hip=GetMesh()->GetBoneLocation(Thigh);
            const FVector Knee=GetMesh()->GetBoneLocation(Shin);
            const FVector Ankle=GetMesh()->GetBoneLocation(Foot);
            const FVector Axis=(Ankle-Hip).GetSafeNormal();
            const FVector Pole=FVector::VectorPlaneProject(GetActorForwardVector(),Axis).GetSafeNormal();
            return FVector::DotProduct(FVector::VectorPlaneProject(Knee-Hip,Axis),Pole);
        };
        UE_LOG(LogTemp,Display,TEXT("RAVEN_HUMAN_GAIT variant=%d clip=%s speed=%.1f rate=%.3f target=%.3f kneeL=%.2f kneeR=%.2f"),
            Variant,bRunning?TEXT("Run"):TEXT("Walk"),Speed,Rate,TargetRate,
            KneeForward(TEXT("Thigh_L"),TEXT("Shin_L"),TEXT("Foot_L")),
            KneeForward(TEXT("Thigh_R"),TEXT("Shin_R"),TEXT("Foot_R")));
    }
#endif
}


void AHostileMan::HandleDeath()
{
    if(bDead)return;
    bDead=true;State=EEnemyState::Dead;bSwingPending=false;
    GetCharacterMovement()->StopMovementImmediately();GetCharacterMovement()->DisableMovement();
    GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);Hitbox->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    if(UWorld* W=GetWorld())
    {
        FCollisionQueryParams Params(SCENE_QUERY_STAT(HumanCorpseFloor),false,this);
        FHitResult Floor;
        if(W->LineTraceSingleByChannel(Floor,GetActorLocation()+FVector(0,0,25),GetActorLocation()-FVector(0,0,450),ECC_Pawn,Params)&&Floor.ImpactNormal.Z>.62f)
        {
            const FVector Normal=Floor.ImpactNormal.GetSafeNormal();
            const FVector Facing=FVector::VectorPlaneProject(GetActorForwardVector(),Normal).GetSafeNormal();
            if(!Facing.IsNearlyZero())SetActorRotation(FRotationMatrix::MakeFromXZ(Facing,Normal).Rotator());
            SetActorLocation(Floor.ImpactPoint+Normal*(VariantHalfHeight(Variant)+1.f),false,nullptr,ETeleportType::TeleportPhysics);
        }
        DeathEndsAt=W->GetTimeSeconds()+(DeathAnimation?DeathAnimation->GetPlayLength():1.1f)+.10f;
    }
    GetMesh()->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    GetMesh()->bEnableUpdateRateOptimizations=false;
    if(DeathAnimation){ActiveAnimation=nullptr;SetClip(DeathAnimation,false);GetMesh()->SetPlayRate(1.f);}
    else GetMesh()->SetRelativeRotation(FRotator(0,-90,90));
    UE_LOG(LogTemp,Display,TEXT("RAVEN_HUMAN_DEATH variant=%d"),Variant);
}
