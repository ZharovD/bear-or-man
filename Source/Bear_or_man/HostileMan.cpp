#include "HostileMan.h"
#include "BearOrManCharacter.h"
#include "Camera/CameraComponent.h"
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
    // A weak, per-world pacing gate, not a population controller. One onset
    // maximum per 30-45 seconds, including actors later recycled by streaming.
    double& NextHumanWatch(UWorld* World)
    {
        static TMap<TWeakObjectPtr<UWorld>,double> NextByWorld;
        const TWeakObjectPtr<UWorld> Key(World);
        if (double* Existing=NextByWorld.Find(Key)) { return *Existing; }
        for (auto It=NextByWorld.CreateIterator();It;++It)
        {
            if (!It.Key().IsValid()) { It.RemoveCurrent(); }
        }
        return NextByWorld.FindOrAdd(Key);
    }
}

AHostileMan::AHostileMan()
{
    ConfigureVariant(0);
    GetMesh()->SetVisibility(true);
    GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    GetMesh()->SetAnimationMode(EAnimationMode::AnimationSingleNode);
    GetMesh()->SetRelativeRotation(FRotator(0,-90,0));
    GetMesh()->bEnableUpdateRateOptimizations = true;
    // Анимация костей невидимых/закадровых NPC не тикает; смерть возвращает AlwaysTickPoseAndRefreshBones.
    GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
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
    // Разносим фазы кэшированного sight-trace между NPC, чтобы проверки не совпадали в одном кадре.
    static int32 SightPhaseCounter = 0;
    DetectProbePhase = static_cast<float>((SightPhaseCounter++) % 6) * 0.015f;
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
    // Дешёвые проверки (дистанция/направление) — каждый кадр; дорогой line-of-sight trace — с шагом ~0.1 с.
    const UWorld* World=GetWorld();
    const double Now=World?World->GetTimeSeconds():0.0;
    if(Now>=NextDetectSightAt)
    {
        bCachedDetectSight=HasClearSight(Player);
        NextDetectSightAt=Now+0.09+DetectProbePhase;
    }
    return bCachedDetectSight;
}

bool AHostileMan::ShouldStartChase(ABearOrManCharacter* Player, float Distance) const
{
    if (!IsValid(Player) || Player->GetHealth() <= 0.f) { return false; }
#if !UE_BUILD_SHIPPING
    // Старый QA-прогон «взгляд -> погоня» и явный отладочный флаг сохраняют прежнее поведение по зрению.
    static const bool bLegacySightAggro = FParse::Param(FCommandLine::Get(), TEXT("RavenHumanWatchCheck")) ||
        FParse::Param(FCommandLine::Get(), TEXT("RavenLegacyEnemySightAggro"));
    if (bLegacySightAggro) { return Distance <= AggroRadius && CanDetectPlayer(Player); }
#endif
    // Нападают только если игрок подошёл вплотную или человек услышал выстрел.
    // Зрение само по себе (в пределах AggroRadius) поводом для атаки не является — можно лишь наблюдать (HoldBeforeChase).
    if (Distance <= ProvokeRadius) { return true; }
    if (bAlertedByNoise && Distance <= GunshotHearRadius) { return true; }
    return false;
}

bool AHostileMan::ShouldKeepChase(ABearOrManCharacter* Player, float Distance) const
{
    // Услышавший выстрел человек продолжает идти на звук, даже если игрок дальше обычного DeaggroRadius,
    // но в пределах радиуса слышимости (с небольшим запасом).
    return IsValid(Player) && bAlertedByNoise && Distance <= GunshotHearRadius + 500.0f;
}

void AHostileMan::HearGunshot(float Distance)
{
    if (bDead || Distance > GunshotHearRadius) { return; }
    if (GetWorld() && bWatchingPlayer) { EndHumanWatch(GetWorld()->GetTimeSeconds(), TEXT("gunshot")); }
    bAlertedByNoise = true;
    bHasWanderTarget = false;
    State = EEnemyState::Chase;
    UE_LOG(LogTemp, Display, TEXT("RAVEN_HUMAN_HEAR variant=%d distanceM=%.1f hearRadiusM=%.1f sightM=%.1f alerted=1"),
        Variant, Distance / 100.f, GunshotHearRadius / 100.f, AggroRadius / 100.f);
}

bool AHostileMan::HasPlayerViewLine(const ABearOrManCharacter* Player) const
{
    const UCameraComponent* Camera=IsValid(Player)?Player->GetFirstPersonCamera():nullptr;
    if (!Camera || !GetWorld()) { return false; }
    const FVector Target=GetActorLocation()+FVector(0,0,VariantHalfHeight(Variant)*.45f);
    FCollisionQueryParams Params(SCENE_QUERY_STAT(HumanWatchPlayerSight),false,this);
    Params.AddIgnoredActor(Player);
    FHitResult Hit;
    return !GetWorld()->LineTraceSingleByChannel(Hit,Camera->GetComponentLocation(),Target,ECC_Visibility,Params);
}

// An optional, genuinely visible pause before acquisition. The base bear AI
// never uses this hook, and no new combat state/health/UI behavior is introduced.
bool AHostileMan::HoldBeforeChase(ABearOrManCharacter* Player, float Distance, float DeltaSeconds)
{
    static const bool bLegacyWatch=FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyHumanWatch"));
    if (bLegacyWatch || !IsValid(Player) || !GetWorld()) { return false; }
    bool bStageCheck=false;
#if !UE_BUILD_SHIPPING
    static const bool bWatchCheck=FParse::Param(FCommandLine::Get(),TEXT("RavenHumanWatchCheck"));
    static const bool bHumanSmoke=FParse::Param(FCommandLine::Get(),TEXT("RavenHumanSmoke"));
    static const bool bOtherSmoke=FParse::Param(FCommandLine::Get(),TEXT("RavenHumanLifecycleSmoke")) ||
        FParse::Param(FCommandLine::Get(),TEXT("RavenGameplaySmoke")) ||
        FParse::Param(FCommandLine::Get(),TEXT("RavenMaleShowcase"));
    bStageCheck=bHumanSmoke && bWatchCheck && GetActorLocation().Z>10000.0;
    // The existing ordinary smoke fixtures retain their exact timing; the paired
    // WatchCheck selects ONLY the staged human, not the forest NPCs before setup.
    if (bOtherSmoke || (bHumanSmoke && !bStageCheck)) { return false; }
    // Development-only, at most one report per reason per actor. No additional
    // traces or retries in ordinary play; the original acquisition gates remain.
    const auto Reject=[this,Player,Distance,bStageCheck](uint32 Bit,const TCHAR* Reason,double Aux=0.0)
    {
        if (bWatchCheck && (!bHumanSmoke || bStageCheck) && (WatchRejectMask&Bit)==0)
        {
            WatchRejectMask|=Bit;
            const UCameraComponent* Cam=Player->GetFirstPersonCamera();
            const FVector Eye=Cam?Cam->GetComponentLocation():FVector::ZeroVector;
            const FVector View=Cam?Cam->GetForwardVector():FVector::ZeroVector;
            const FVector Target=GetActorLocation()+FVector(0,0,VariantHalfHeight(Variant)*.45f);
            const FVector ToPlayer=Player->GetActorLocation()-GetActorLocation();
            const auto* Movement=GetCharacterMovement();
            // Repeat only the failed sight trace once, diagnostic-only, to report
            // the actual blocking actor/component; do not change gate decisions.
            if (Bit==(1u<<11) || Bit==(1u<<12))
            {
                FCollisionQueryParams Sight(SCENE_QUERY_STAT(HumanWatchRejectSight),false,this);
                Sight.AddIgnoredActor(Player);
                FHitResult Block;
                const FVector From=Bit==(1u<<11)?GetActorLocation()+FVector(0,0,VariantHalfHeight(Variant)*.7f):Eye;
                const FVector To=Bit==(1u<<11)?Player->GetActorLocation()+FVector(0,0,35):Target;
                const bool bBlocked=GetWorld()->LineTraceSingleByChannel(Block,From,To,ECC_Visibility,Sight);
                UE_LOG(LogTemp,Display,TEXT("RAVEN_HUMAN_WATCH_BLOCK reason=%s blocked=%d actor=%s component=%s impact=%s"),
                    Reason,bBlocked,*GetNameSafe(Block.GetActor()),*GetNameSafe(Block.GetComponent()),*Block.ImpactPoint.ToString());
            }
            UE_LOG(LogTemp,Display,TEXT("RAVEN_HUMAN_WATCH_REJECT variant=%d stage=%d reason=%s distanceM=%.2f zDelta=%.1f grounded=%d cameraDot=%.3f npcDot=%.3f actorYaw=%.1f controllerYaw=%.1f npcYaw=%.1f eye=%s player=%s npc=%s view=%s aux=%.3f"),
                Variant,bStageCheck,Reason,Distance/100.0,ToPlayer.Z,Movement&&Movement->IsMovingOnGround(),
                FVector::DotProduct(View,(Target-Eye).GetSafeNormal()),
                FVector::DotProduct(GetActorForwardVector(),ToPlayer.GetSafeNormal2D()),
                Player->GetActorRotation().Yaw,Player->GetControlRotation().Yaw,GetActorRotation().Yaw,
                *Eye.ToString(),*Player->GetActorLocation().ToString(),*GetActorLocation().ToString(),*View.ToString(),Aux);
        }
        return false;
    };
#else
    const auto Reject=[](uint32,const TCHAR*,double=0.0) { return false; };
#endif
    const double Now=GetWorld()->GetTimeSeconds();
    UCharacterMovementComponent* Move=GetCharacterMovement();
    const FVector Toward=Player->GetActorLocation()-GetActorLocation();
    const FVector Direction=Toward.GetSafeNormal2D();
    const bool bGrounded=Move && Move->IsMovingOnGround();
    if (bWatchingPlayer)
    {
        if (!bGrounded || Player->GetHealth()<=0.f || FMath::Abs(Toward.Z)>180.0 ||
            Distance<550.f || Distance>AggroRadius)
        {
            EndHumanWatch(Now,TEXT("range_or_ground"));
            return false;
        }
        if (Now>=WatchEndsAt)
        {
            EndHumanWatch(Now,TEXT("elapsed"));
            return false; // original CanDetectPlayer -> Chase/Attack reevaluates immediately
        }
        if (Now>=NextWatchProbeAt)
        {
            NextWatchProbeAt=Now+.16;
            if (!HasClearSight(Player) || !HasPlayerViewLine(Player))
            {
                EndHumanWatch(Now,TEXT("occluded"));
                return false;
            }
        }
    }
    else
    {
        if (!bGrounded) { return Reject(1u<<0,TEXT("not_grounded")); }
        if (Player->GetHealth()<=0.f) { return Reject(1u<<1,TEXT("player_dead")); }
        if (FMath::Abs(Toward.Z)>180.0) { return Reject(1u<<2,TEXT("height")); }
        if (Distance<800.f) { return Reject(1u<<3,TEXT("too_near")); }
        if (Distance>FMath::Min(1800.f,AggroRadius)) { return Reject(1u<<4,TEXT("too_far")); }
        if (Now<NextWatchProbeAt) { return Reject(1u<<5,TEXT("probe_wait"),NextWatchProbeAt-Now); }
        // Only a figure inside the player's view may pause. Other NPCs keep the
        // old behavior; no pop-in, extra spawn, or slowing of an existing chase.
        const UCameraComponent* Camera=Player->GetFirstPersonCamera();
        if (!Camera) { return Reject(1u<<6,TEXT("camera_missing")); }
        if (Direction.IsNearlyZero()) { return Reject(1u<<7,TEXT("zero_direction")); }
        const double CameraDot=FVector::DotProduct(Camera->GetForwardVector(),
            (GetActorLocation()+FVector(0,0,VariantHalfHeight(Variant)*.45f)-Camera->GetComponentLocation()).GetSafeNormal());
        if (CameraDot<.72) { return Reject(1u<<8,TEXT("camera_cone"),CameraDot); }
        double& NextWorld=NextHumanWatch(GetWorld());
        if (Now<NextWorld) { return Reject(1u<<9,TEXT("global_cooldown"),NextWorld-Now); }
        NextWatchProbeAt=Now+.24; // bound any additional visibility test when gate is open
        if (!CanDetectPlayer(Player))
        {
            // At this range the existing close override is false; distinguish
            // the heading reject without re-running a physics trace.
            const double NpcDot=FVector::DotProduct(GetActorForwardVector(),Direction);
            return NpcDot<-.15 ? Reject(1u<<10,TEXT("npc_heading"),NpcDot) : Reject(1u<<11,TEXT("npc_los"),NpcDot);
        }
        if (!HasPlayerViewLine(Player)) { return Reject(1u<<12,TEXT("player_los")); }
        const FVector P=GetActorLocation();
        const uint32 Seed=GetTypeHash(FIntVector(FMath::RoundToInt(P.X),FMath::RoundToInt(P.Y),Variant)) ^ 0x7d26cba9u;
        FRandomStream Pace(static_cast<int32>(Seed));
        WatchStartsAt=Now;
        WatchEndsAt=Now+(bStageCheck ? 2.2 : Pace.FRandRange(1.8,2.7));
        NextWorld=Now+Pace.FRandRange(30.0,45.0);
        NextWatchProbeAt=Now+.16;
        WatchOrigin=P;
        bWatchingPlayer=true;
#if !UE_BUILD_SHIPPING
        if (bWatchCheck)
        {
            UE_LOG(LogTemp,Display,TEXT("RAVEN_HUMAN_WATCH start variant=%d distanceM=%.2f hold=%.2f globalCooldown=%.2f visible=1"),
                Variant,Distance/100.0,WatchEndsAt-Now,NextWorld-Now);
        }
#endif
    }
    // Stop only this still-wandering human, not the player or anyone else.
    // Its existing real-speed animation selection naturally uses the Idle clip.
    Move->StopMovementImmediately();
    ConsumeMovementInputVector();
    if (!Direction.IsNearlyZero())
    {
        SetActorRotation(FMath::RInterpConstantTo(GetActorRotation(),FRotator(0,Direction.Rotation().Yaw,0),
            FMath::Clamp(DeltaSeconds,0.f,.1f),72.f));
    }
    return true;
}

void AHostileMan::EndHumanWatch(double Now,const TCHAR* Reason)
{
    if (!bWatchingPlayer) { return; }
    bWatchingPlayer=false;
#if !UE_BUILD_SHIPPING
    static const bool bWatchCheck=FParse::Param(FCommandLine::Get(),TEXT("RavenHumanWatchCheck"));
    if (bWatchCheck)
    {
        UE_LOG(LogTemp,Display,TEXT("RAVEN_HUMAN_WATCH end variant=%d reason=%s hold=%.2f driftCm=%.2f"),
            Variant,Reason,Now-WatchStartsAt,FVector::Dist2D(GetActorLocation(),WatchOrigin));
    }
#endif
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
    LastPlayRate=-1.0f;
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
    // Damage keeps the inherited immediate Chase/Dead transition; do not hold it.
    if (bWatchingPlayer && State!=EEnemyState::Wander) { EndHumanWatch(Now,TEXT("interrupted")); }
    const float Speed=GetVelocity().Size2D();
    if(State!=EEnemyState::Attack&&bSwingPending)
    {
        bSwingPending=false; AttackVisualEnd=0;
    }
    if(!bWatchingPlayer && State==EEnemyState::Wander && bHasWanderTarget && WanderPauseRemaining<=0)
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
    if(bClipChanged||!FMath::IsNearlyEqual(Rate,LastPlayRate,0.0005f))
    {
        LastPlayRate=Rate;
        GetMesh()->SetPlayRate(Rate);
    }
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
