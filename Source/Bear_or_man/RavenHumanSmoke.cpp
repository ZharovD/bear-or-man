// Optional isolated runtime validation for human NPCs.
#include "BearOrManCharacter.h"
#if !UE_BUILD_SHIPPING
#include "HostileMan.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Animation/AnimationAsset.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/BoxComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/DamageType.h"
#include "HAL/PlatformMisc.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "TimerManager.h"
#include "Templates/SharedPointer.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "CollisionQueryParams.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/Scene.h"
#include "Engine/StaticMesh.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMeshActor.h"
#include "GameFramework/HUD.h"
#include "HAL/FileManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/DateTime.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

namespace
{
void Done(bool bOK)
{
    UE_LOG(LogTemp,Display,TEXT("RAVEN_HUMAN_SMOKE %s"),bOK?TEXT("PASS"):TEXT("FAIL"));
    FPlatformMisc::RequestExitWithStatus(false,bOK?0:1);
}
void Place(ACharacter* A,const FVector& Floor)
{
    A->SetActorLocation(Floor+FVector(0,0,A->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()+2),false,nullptr,ETeleportType::TeleportPhysics);
    A->GetCharacterMovement()->StopMovementImmediately();
    A->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
}

// Dedicated developer-only screenshot mode; not part of game AI and not
// active in any normal play session. This uses the real runtime Human assets.
struct FHumanShowcase
{
    TWeakObjectPtr<ABearOrManCharacter> Player;
    TWeakObjectPtr<ACameraActor> Camera;
    TArray<TWeakObjectPtr<AHostileMan>> Models;
    TArray<float> ExpectedPositions;
    FTimerHandle Timer;
    FVector Origin;
    FString Tag, PendingFile;
    int32 ShotIndex=0;
    double Deadline=0.0, CaptureTimeout=0.0;
    bool bPending=false, bMotionPlaying=false;

    static const TCHAR* VariantName(int32 I)
    {
        static const TCHAR* Names[]={TEXT("CH_Tall_Ranger"),TEXT("CH_Broad_Craftsman"),TEXT("CH_Average_Traveler")};
        return Names[I];
    }
    static bool IsIdleShowcase() { return FParse::Param(FCommandLine::Get(),TEXT("RavenMaleIdleShowcase")); }
    static const TCHAR* ShotName(int32 I)
    {
        static const TCHAR* IdleNames[]={TEXT("IdlePhaseA"),TEXT("IdlePhaseB"),TEXT("IdlePhaseC")};
        if(IsIdleShowcase())return IdleNames[I];
        static const TCHAR* Names[]={TEXT("FrontThreeQuarter"),TEXT("WalkProfile"),TEXT("RunProfile")};
        return Names[I];
    }
    static float ShotPhase(int32 I)
    {
        static const float IdlePhases[]={.10f,.38f,.72f};
        if(IsIdleShowcase())return IdlePhases[I];
        static const float Phases[]={.14f,.79f,.55f};
        return Phases[I];
    }
    static float ShotYaw(int32 I) { return IsIdleShowcase() ? -28.f : (I==0 ? -28.f : 90.f); }
    static const TCHAR* ShotClip(int32 I) { return IsIdleShowcase()?TEXT("Idle"):(I==2?TEXT("Run"):TEXT("Walk")); }

    bool StageMesh(UWorld* W,UStaticMesh* Cube,UMaterialInterface* Material,
        const FVector& Center,const FVector& Scale,const FLinearColor& Color)
    {
        AStaticMeshActor* A=W->SpawnActor<AStaticMeshActor>(Center,FRotator::ZeroRotator);
        if(!A||!A->GetStaticMeshComponent())return false;
        UStaticMeshComponent* C=A->GetStaticMeshComponent();
        C->SetMobility(EComponentMobility::Movable);
        C->SetStaticMesh(Cube);A->SetActorScale3D(Scale);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetCanEverAffectNavigation(false);
        UMaterialInstanceDynamic* M=UMaterialInstanceDynamic::Create(Material,A);
        if(!M)return false;
        M->SetVectorParameterValue(TEXT("Color"),Color);C->SetMaterial(0,M);
        return true;
    }
    bool StageLight(UWorld* W,const FRotator& Rotation,float Intensity,
        const FLinearColor& Color,bool bShadow)
    {
        ADirectionalLight* A=W->SpawnActor<ADirectionalLight>(Origin,Rotation);
        auto* C=A?Cast<UDirectionalLightComponent>(A->GetLightComponent()):nullptr;
        if(!C)return false;
        C->SetMobility(EComponentMobility::Movable);
        C->SetIntensity(Intensity);C->SetLightColor(Color);C->SetCastShadows(bShadow);
        C->SetVolumetricScatteringIntensity(0.f);
        C->SetLightSourceAngle(7.f);
        return true;
    }
    bool SetPose(int32 Index)
    {
        if(Models.Num()!=3||!Camera.IsValid())return false;
        ExpectedPositions.Reset();
        for(int32 I=0;I<Models.Num();++I)
        {
            AHostileMan* H=Models[I].Get();
            if(!H||H->IsActorBeingDestroyed())return false;
            USkeletalMeshComponent* M=H->GetMesh();
            if(!M||!M->GetSkeletalMeshAsset()||M->GetNumBones()<16)return false;
            H->SetActorRotation(FRotator(0,ShotYaw(Index),0));
            const FString ID=VariantName(I);
            const FString Name=ID+TEXT("_")+ShotClip(Index);
            const FString Path=FString::Printf(TEXT("/Game/Ravenwood/Enemies/%s/%s.%s"),*ID,*Name,*Name);
            UAnimSequence* Anim=LoadObject<UAnimSequence>(nullptr,*Path);
            if(!Anim||Anim->GetPlayLength()<.4f)return false;
            const float Pos=ShotPhase(Index)*Anim->GetPlayLength();
            M->bPauseAnims=false;
            M->PlayAnimation(Anim,true);M->SetPlayRate(0.f);
            M->SetPosition(Pos,false);M->TickAnimation(0.f,false);M->RefreshBoneTransforms();
            M->bPauseAnims=true;
            ExpectedPositions.Add(Pos);
            UE_LOG(LogTemp,Display,TEXT("RAVEN_MALE_SHOWCASE_POSE shot=%s variant=%d clip=%s seconds=%.4f length=%.4f bones=%d mesh=%s"),
                ShotName(Index),I,*Name,Pos,Anim->GetPlayLength(),M->GetNumBones(),*M->GetSkeletalMeshAsset()->GetPathName());
        }
        return true;
    }
    bool ValidatePose()
    {
        const bool bRequireForward=FParse::Param(FCommandLine::Get(),TEXT("RavenMaleShowcaseRequireKnee"));
        for(int32 I=0;I<Models.Num();++I)
        {
            AHostileMan* H=Models[I].Get();
            if(!H)return false;
            USkeletalMeshComponent* M=H->GetMesh();
            if(!M||!ExpectedPositions.IsValidIndex(I))return false;
            UAnimSingleNodeInstance* Node=M->GetSingleNodeInstance();
            const FString Expected=FString(VariantName(I))+TEXT("_")+ShotClip(ShotIndex);
            if(!Node||!Node->GetCurrentAsset()||Node->GetCurrentAsset()->GetName()!=Expected||
                FMath::Abs(M->GetPosition()-ExpectedPositions[I])>.035f)return false;
            for(const TCHAR* Side:{TEXT("L"),TEXT("R")})
            {
                const FName Thigh(*FString::Printf(TEXT("Thigh_%s"),Side));
                const FName Shin(*FString::Printf(TEXT("Shin_%s"),Side));
                const FName Foot(*FString::Printf(TEXT("Foot_%s"),Side));
                if(M->GetBoneIndex(Thigh)==INDEX_NONE||M->GetBoneIndex(Shin)==INDEX_NONE||
                    M->GetBoneIndex(Foot)==INDEX_NONE)return false;
                const FVector Hip=M->GetBoneLocation(Thigh),Knee=M->GetBoneLocation(Shin),Ankle=M->GetBoneLocation(Foot);
                const FVector Line=(Ankle-Hip).GetSafeNormal();
                const FVector Pole=FVector::VectorPlaneProject(H->GetActorForwardVector(),Line).GetSafeNormal();
                const double Forward=FVector::DotProduct(FVector::VectorPlaneProject(Knee-Hip,Line),Pole);
                UE_LOG(LogTemp,Display,TEXT("RAVEN_MALE_SHOWCASE_KNEE shot=%s variant=%d side=%s forwardCm=%.3f ankleZ=%.3f"),
                    ShotName(ShotIndex),I,Side,Forward,Ankle.Z-Origin.Z);
                if(bRequireForward&&Forward<.15)return false;
            }
        }
        return true;
    }
    bool Begin(ABearOrManCharacter* P)
    {
        Player=P;UWorld* W=P?P->GetWorld():nullptr;
        APlayerController* PC=P?Cast<APlayerController>(P->GetController()):nullptr;
        if(!W||!PC)return false;
        Origin=FVector(P->GetActorLocation().X,P->GetActorLocation().Y,22000.f);
        FString UserTag;
        FParse::Value(FCommandLine::Get(),TEXT("RavenMaleShowcaseTag="),UserTag);
        for(TCHAR Ch:UserTag.Left(24))
            if(FChar::IsAlnum(Ch)||Ch==TEXT('_')||Ch==TEXT('-'))Tag.AppendChar(Ch);
        if(Tag.IsEmpty())Tag=TEXT("QA");
        Tag+=FString::Printf(TEXT("_%lld"),FDateTime::Now().GetTicks());

        // Entirely contained within this explicitly requested diagnostic.
        // Leave the normal forest generation, assets and reusable settings intact.
        for(TActorIterator<AEnemyCharacter> It(W);It;++It)
        {
            It->SetActorTickEnabled(false);
            It->SetActorHiddenInGame(true);It->SetActorEnableCollision(false);
            It->GetCharacterMovement()->StopMovementImmediately();
            It->GetCharacterMovement()->DisableMovement();
        }
        P->SetActorHiddenInGame(true);P->SetActorTickEnabled(false);
        P->GetCharacterMovement()->StopMovementImmediately();
        P->GetCharacterMovement()->DisableMovement();
        PC->SetIgnoreMoveInput(true);PC->SetIgnoreLookInput(true);
        if(AHUD* HUD=PC->GetHUD())HUD->bShowHUD=false;
        for(TActorIterator<ADirectionalLight> It(W);It;++It)
            It->GetLightComponent()->SetVisibility(false);
        for(TActorIterator<AExponentialHeightFog> It(W);It;++It)
            if(It->GetComponent())It->GetComponent()->SetVisibility(false);

        UStaticMesh* Cube=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube"));
        UMaterialInterface* Base=LoadObject<UMaterialInterface>(nullptr,TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
        if(!Cube||!Base)return false;
        if(!StageMesh(W,Cube,Base,Origin+FVector(0,0,-12),FVector(18,18,.24),FLinearColor(.085f,.093f,.105f))||
           !StageMesh(W,Cube,Base,Origin+FVector(-350,0,270),FVector(.25,18,5.4),FLinearColor(.055f,.064f,.078f)))return false;
        if(!StageLight(W,FRotator(-35,155,0),3.7f,FLinearColor(1.f,.96f,.9f),true)||
           !StageLight(W,FRotator(-22,-145,0),1.6f,FLinearColor(.83f,.91f,1.f),false)||
           !StageLight(W,FRotator(-40,10,0),2.1f,FLinearColor(.95f,.97f,1.f),false))return false;

        Models.Reserve(3);
        for(int32 I=0;I<3;++I)
        {
            const FVector Slot=Origin+FVector(0,(I-1)*205.f,AHostileMan::VariantHalfHeight(I)+1.f);
            const FTransform T(FRotator::ZeroRotator,Slot);
            AHostileMan* H=W->SpawnActorDeferred<AHostileMan>(AHostileMan::StaticClass(),T,nullptr,nullptr,
                ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
            if(!H)return false;
            H->ConfigureVariant(I);
            UGameplayStatics::FinishSpawningActor(H,T);
            if(!IsValid(H)||H->IsActorBeingDestroyed()||H->GetVariant()!=I||!H->GetMesh()->GetSkeletalMeshAsset())return false;
            H->SetActorTickEnabled(false);H->SetActorEnableCollision(false);
            H->GetCharacterMovement()->StopMovementImmediately();
            H->GetCharacterMovement()->DisableMovement();
            H->GetCharacterMovement()->SetComponentTickEnabled(false);
            auto* M=H->GetMesh();
            M->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
            M->bEnableUpdateRateOptimizations=false;
            M->SetComponentTickEnabled(true);
            Models.Add(H);
        }
        const FVector Eye=Origin+FVector(700,0,139),Focus=Origin+FVector(0,0,102);
        ACameraActor* C=W->SpawnActor<ACameraActor>(Eye,(Focus-Eye).Rotation());
        if(!C||!C->GetCameraComponent())return false;
        Camera=C;
        UCameraComponent* Cam=C->GetCameraComponent();
        Cam->SetFieldOfView(51.f);Cam->SetConstraintAspectRatio(false);
        Cam->SetPostProcessBlendWeight(1.f);
        auto& PP=Cam->PostProcessSettings;
        PP.bOverride_AutoExposureMethod=true;PP.AutoExposureMethod=AEM_Manual;
        PP.bOverride_AutoExposureApplyPhysicalCameraExposure=true;PP.AutoExposureApplyPhysicalCameraExposure=false;
        PP.bOverride_AutoExposureBias=true;PP.AutoExposureBias=.45f;
        PP.bOverride_MotionBlurAmount=true;PP.MotionBlurAmount=0.f;
        PP.bOverride_VignetteIntensity=true;PP.VignetteIntensity=0.f;
        PP.bOverride_BloomIntensity=true;PP.BloomIntensity=0.f;
        PC->SetViewTarget(C);
        if(!SetPose(0))return false;
        Deadline=W->GetTimeSeconds()+1.6;
        return true;
    }
    bool Poll()
    {
        auto* P=Player.Get();UWorld* W=P?P->GetWorld():nullptr;
        if(!W||!Camera.IsValid()){Done(false);return false;}
        const double Now=W->GetTimeSeconds();
        if(Now<Deadline)return true;
        if(!IsIdleShowcase()&&FParse::Param(FCommandLine::Get(),TEXT("RavenMaleMotionShowcase")))
        {
            if(!bMotionPlaying)
            {
                if(!ValidatePose()){Done(false);return false;}
                for(const auto& Model:Models)
                {
                    auto* M=Model.IsValid()?Model->GetMesh():nullptr;
                    if(!M){Done(false);return false;}
                    M->bPauseAnims=false;M->SetPlayRate(1.f);
                }
                bMotionPlaying=true;Deadline=Now+6.0;
                UE_LOG(LogTemp,Display,TEXT("RAVEN_MALE_MOTION phase=%s time=%.3f"),ShotName(ShotIndex),Now);
                return true;
            }
            ++ShotIndex;bMotionPlaying=false;
            if(ShotIndex==3){UE_LOG(LogTemp,Display,TEXT("RAVEN_MALE_MOTION_COMPLETE"));Done(true);return false;}
            if(!SetPose(ShotIndex)){Done(false);return false;}
            Deadline=Now+.3;return true;
        }
        if(!bPending)
        {
            if(!ValidatePose()){Done(false);return false;}
            const FString Dir=FPaths::ConvertRelativePathToFull(FPaths::ScreenShotDir());
            IFileManager::Get().MakeDirectory(*Dir,true);
            PendingFile=FPaths::Combine(Dir,FString::Printf(TEXT("Raven_Male_Showcase_%s_%s.png"),*Tag,ShotName(ShotIndex)));
            FScreenshotRequest::RequestScreenshot(PendingFile,false,false);
            bPending=true;CaptureTimeout=Now+8.0;Deadline=Now+.20;
            return true;
        }
        if(IFileManager::Get().FileSize(*PendingFile)>10000&&!FScreenshotRequest::IsScreenshotRequested())
        {
            UE_LOG(LogTemp,Display,TEXT("RAVEN_MALE_SHOWCASE_CAPTURE shot=%s file=%s bytes=%lld"),
                ShotName(ShotIndex),*PendingFile,IFileManager::Get().FileSize(*PendingFile));
            bPending=false;++ShotIndex;
            if(ShotIndex==3)
            {
                UE_LOG(LogTemp,Display,TEXT("RAVEN_MALE_SHOWCASE_PASS models=3 captures=3"));
                Done(true);return false;
            }
            if(!SetPose(ShotIndex)){Done(false);return false;}
            Deadline=Now+1.5;return true;
        }
        if(Now>CaptureTimeout)
        {
            UE_LOG(LogTemp,Error,TEXT("RAVEN_MALE_SHOWCASE screenshot timeout file=%s"),*PendingFile);
            Done(false);return false;
        }
        return true;
    }
};

struct FHumanSmoke
{
    TWeakObjectPtr<ABearOrManCharacter> Player;
    TWeakObjectPtr<AHostileMan> Human;
    FTimerHandle Timer;
    FVector Origin;
    float Start=0, HP=0;
    bool bWalking=false,bRunning=false,bAttack=false,bHit=false,bMovedPlayer=false;
    bool bWatchCheck=false,bWatchedIdle=false;
    bool bWatchCameraSetup=false;
    float WatchCameraSetupAt=0.0f;
    double WatchFirst=-1.0,WatchDuration=0.0,WatchDrift=0.0;
    FVector WatchAt=FVector::ZeroVector;
    int32 Spawned=0;
    bool Begin(ABearOrManCharacter* P)
    {
        UWorld* W=P->GetWorld();Player=P;
        bWatchCheck=FParse::Param(FCommandLine::Get(),TEXT("RavenHumanWatchCheck"));
        for(TActorIterator<AHostileMan> It(W);It;++It)
            if(IsValid(*It)&&It->GetMesh()->GetSkeletalMeshAsset()&&It->GetMesh()->GetNumBones()>12) ++Spawned;
        if(Spawned!=3){ UE_LOG(LogTemp,Error,TEXT("RAVEN_HUMAN expected 3 world NPCs got %d"),Spawned);return false; }
        Origin=FVector(P->GetActorLocation().X,P->GetActorLocation().Y,22000);
        AActor* Floor=W->SpawnActor<AActor>();if(!Floor)return false;
        UBoxComponent* Box=NewObject<UBoxComponent>(Floor); Floor->SetRootComponent(Box);Floor->AddInstanceComponent(Box);
        Box->SetMobility(EComponentMobility::Movable);Box->InitBoxExtent(FVector(6000,2000,45));Box->SetCollisionProfileName(TEXT("BlockAll"));
        Box->SetWorldLocation(Origin-FVector(0,0,45));Box->RegisterComponent();
        Place(P,Origin+FVector(3800,0,0));
        if(APlayerController* PC=Cast<APlayerController>(P->GetController())){PC->SetIgnoreMoveInput(true);PC->SetIgnoreLookInput(true);}
        FActorSpawnParameters S;S.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        Human=W->SpawnActor<AHostileMan>(Origin+FVector(0,0,106),FRotator::ZeroRotator,S);
        if(!Human.IsValid())return false;
        Place(Human.Get(),Origin);Start=W->GetTimeSeconds();HP=P->GetHealth();return true;
    }
    bool Poll()
    {
        auto* P=Player.Get();auto* H=Human.Get();
        if(!P||!H){ Done(false);return false; }
        const float Sec=P->GetWorld()->GetTimeSeconds()-Start;
        UAnimSingleNodeInstance* Node=H->GetMesh()->GetSingleNodeInstance();
        const FString Name=Node&&Node->GetCurrentAsset()?Node->GetCurrentAsset()->GetName():FString();
        bWalking|=H->GetState()==EEnemyState::Wander && H->GetVelocity().Size2D()>50 && Name.EndsWith(TEXT("_Walk"));
        bRunning|=H->GetState()==EEnemyState::Chase && H->GetVelocity().Size2D()>210 && Name.EndsWith(TEXT("_Run"));
        bAttack|=H->GetState()==EEnemyState::Attack && Name.EndsWith(TEXT("_Attack"));
        bHit|=P->GetHealth()<HP;
        if (bWatchCheck && H->IsWatchingPlayer())
        {
            if (WatchFirst<0.0) { WatchFirst=Sec; WatchAt=H->GetActorLocation(); }
            WatchDuration=Sec-WatchFirst;
            WatchDrift=FMath::Max(WatchDrift,FVector::Dist2D(WatchAt,H->GetActorLocation()));
            bWatchedIdle|=H->GetVelocity().Size2D()<12.f && Name.EndsWith(TEXT("_Idle"));
        }
        if(Sec>4&&!bMovedPlayer)
        {
            if (!bWatchCheck)
            {
                const FVector HFloor=H->GetActorLocation()-FVector(0,0,H->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
                Place(P,HFloor+FVector(700,0,0));H->SetActorRotation(FRotator::ZeroRotator);bMovedPlayer=true;
            }
            else
            {
                // In the existing isolated smoke stage, align the player actor
                // BEFORE setting camera world rotation. Parent pawn yaw otherwise
                // rotates the attached camera again on the first controller tick.
                // Hold only the fixture actor's acquisition tick while the real
                // camera and both collision-floor states settle. No AI gate/state
                // or LOS is forced; release to the unchanged real acquisition code.
                UCameraComponent* Camera=P->GetFirstPersonCamera();
                AController* Control=P->GetController();
                auto* HMove=H->GetCharacterMovement();
                if (!Camera || !Control || !HMove || !P->GetCharacterMovement())
                { UE_LOG(LogTemp,Error,TEXT("RAVEN_HUMAN_WATCH_FIXTURE fail=missing_camera_or_movement"));Done(false);return false; }
                if (!bWatchCameraSetup)
                {
                    if (!bWalking || H->GetState()!=EEnemyState::Wander || !HMove->IsMovingOnGround())
                    {
                        if (Sec>7.0f)
                        { UE_LOG(LogTemp,Error,TEXT("RAVEN_HUMAN_WATCH_FIXTURE fail=not_wandering_grounded"));Done(false);return false; }
                        return true;
                    }
                    H->SetActorTickEnabled(false);
                    HMove->StopMovementImmediately();H->ConsumeMovementInputVector();
                    const FVector HFloor=H->GetActorLocation()-FVector(0,0,H->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
                    const FRotator Facing(0,180,0);
                    Control->SetControlRotation(Facing);P->SetActorRotation(Facing);
                    Place(P,HFloor+FVector(1100,0,0));Camera->SetWorldRotation(Facing);
                    H->SetActorRotation(FRotator::ZeroRotator);
                    bWatchCameraSetup=true;WatchCameraSetupAt=Sec;
                    UE_LOG(LogTemp,Display,TEXT("RAVEN_HUMAN_WATCH_FIXTURE pose_ready t=%.2f player=%s npc=%s camera=%s view=%s"),
                        Sec,*P->GetActorLocation().ToString(),*H->GetActorLocation().ToString(),
                        *Camera->GetComponentLocation().ToString(),*Camera->GetForwardVector().ToString());
                    return true;
                }
                if (Sec-WatchCameraSetupAt<.5f) { return true; }
                const FVector Eye=Camera->GetComponentLocation();
                const FVector Chest=H->GetActorLocation()+FVector(0,0,AHostileMan::VariantHalfHeight(H->GetVariant())*.45f);
                const double CamDot=FVector::DotProduct(Camera->GetForwardVector(),(Chest-Eye).GetSafeNormal());
                const double NpcDot=FVector::DotProduct(H->GetActorForwardVector(),(P->GetActorLocation()-H->GetActorLocation()).GetSafeNormal2D());
                const double Distance=FVector::Dist2D(P->GetActorLocation(),H->GetActorLocation());
                const bool bGrounded=HMove->IsMovingOnGround() && P->GetCharacterMovement()->IsMovingOnGround();
                FCollisionQueryParams Sight(SCENE_QUERY_STAT(HumanWatchFixtureSight),false,H);Sight.AddIgnoredActor(P);
                FHitResult PlayerHit,NpcHit;
                const bool bPlayerClear=!P->GetWorld()->LineTraceSingleByChannel(PlayerHit,Eye,Chest,ECC_Visibility,Sight);
                const bool bNpcClear=!P->GetWorld()->LineTraceSingleByChannel(NpcHit,
                    H->GetActorLocation()+FVector(0,0,AHostileMan::VariantHalfHeight(H->GetVariant())*.7f),
                    P->GetActorLocation()+FVector(0,0,35),ECC_Visibility,Sight);
                const bool bReady=bGrounded && H->GetState()==EEnemyState::Wander && CamDot>=.72 && NpcDot>=-.15 &&
                    Distance>=800.0 && Distance<=1800.0 && bPlayerClear && bNpcClear;
                if (!bReady && Sec-WatchCameraSetupAt<2.5f) { return true; }
                UE_LOG(LogTemp,Display,TEXT("RAVEN_HUMAN_WATCH_FIXTURE release=%d grounded=%d cameraDot=%.3f npcDot=%.3f distanceM=%.2f playerLOS=%d npcLOS=%d playerBlock=%s playerComponent=%s npcBlock=%s npcComponent=%s t=%.2f"),
                    bReady,bGrounded,CamDot,NpcDot,Distance/100.0,bPlayerClear,bNpcClear,
                    *GetNameSafe(PlayerHit.GetActor()),*GetNameSafe(PlayerHit.GetComponent()),*GetNameSafe(NpcHit.GetActor()),*GetNameSafe(NpcHit.GetComponent()),Sec);
                if (!bReady) { Done(false);return false; }
                H->SetActorTickEnabled(true);bMovedPlayer=true;
            }
        }
        if((bWalking&&bRunning&&bAttack&&bHit)||Sec>(bWatchCheck?16.0f:12.0f))
        {
            const float Before=H->GetHealthPercent();
            UGameplayStatics::ApplyDamage(H,10.0f,P->GetController(),P,UDamageType::StaticClass());
            const bool bHP=H->GetHealthPercent()<Before;
            UE_LOG(LogTemp,Display,TEXT("RAVEN_HUMAN_TEST spawn=%d walk=%d run=%d attack=%d hit=%d hp=%d"),Spawned,bWalking,bRunning,bAttack,bHit,bHP);
            const bool bWatchOK=!bWatchCheck || (bWatchedIdle && WatchDuration>=1.6 && WatchDuration<=3.0 && WatchDrift<22.0);
            if (bWatchCheck)
            {
                UE_LOG(LogTemp,Display,TEXT("RAVEN_HUMAN_WATCH_SMOKE idle=%d hold=%.2f driftCm=%.2f thenRun=%d thenHit=%d pass=%d"),
                    bWatchedIdle,WatchDuration,WatchDrift,bRunning,bHit,bWatchOK&&bRunning&&bHit);
            }
            Done(Spawned==3&&bWalking&&bRunning&&bAttack&&bHit&&bHP&&bWatchOK);return false;
        }
        return true;
    }
};
// Dev-only check of the new human senses: no aggro by sight alone, attack when approached,
// gunshot heard in a radius bigger than sight (near one reacts, far one doesn't).
struct FEnemySensesCheck
{
    TWeakObjectPtr<ABearOrManCharacter> Player;
    TWeakObjectPtr<AHostileMan> HumanA, HumanB, HumanC;
    FTimerHandle Timer;
    FVector Origin = FVector::ZeroVector;
    FVector BStart = FVector::ZeroVector;
    float HP0 = 0.0f, PhaseAt = 0.0f;
    int32 Phase = 0;
    bool bEverAggroA = false;
    bool bRadiiOk = false;
    bool bSightNoAggro = false;
    bool bProvoke = false;
    bool bHearNear = false;
    bool bHearFar = false;
    bool bHearChase = false;

    static AHostileMan* SpawnHuman(UWorld* W, const FVector& FloorPos, int32 Variant)
    {
        const FVector At = FloorPos + FVector(0, 0, AHostileMan::VariantHalfHeight(Variant) + 3.f);
        AHostileMan* H = W->SpawnActor<AHostileMan>(AHostileMan::StaticClass(), At, FRotator(0, 180, 0));
        if (H) { H->ConfigureVariant(Variant); }
        return H;
    }

    bool Begin(ABearOrManCharacter* P)
    {
        UWorld* W = P->GetWorld(); Player = P;
        Origin = FVector(P->GetActorLocation().X, P->GetActorLocation().Y, 22000);
        AActor* Floor = W->SpawnActor<AActor>(); if (!Floor) return false;
        UBoxComponent* Box = NewObject<UBoxComponent>(Floor); Floor->SetRootComponent(Box); Floor->AddInstanceComponent(Box);
        Box->SetMobility(EComponentMobility::Movable); Box->InitBoxExtent(FVector(6000, 2000, 45)); Box->SetCollisionProfileName(TEXT("BlockAll"));
        Box->SetWorldLocation(Origin - FVector(0, 0, 45)); Box->RegisterComponent();
        if (APlayerController* PC = Cast<APlayerController>(P->GetController())) { PC->SetIgnoreMoveInput(true); PC->SetIgnoreLookInput(true); }
        // Игрок слева на площадке; A — в 12 м (видит игрока, но не нападает), B — в 30 м (дальше зрения, но в радиусе слуха),
        // C — в 57 м (дальше радиуса слышимости выстрела).
        Place(P, Origin + FVector(-3000, 0, 0));
        HumanA = SpawnHuman(W, Origin + FVector(-1800, 0, 0), 0);
        HumanB = SpawnHuman(W, Origin + FVector(0, 0, 0), 2);
        HumanC = SpawnHuman(W, Origin + FVector(2700, 0, 0), 2);
        if (!HumanA.IsValid() || !HumanB.IsValid() || !HumanC.IsValid()) return false;
        bRadiiOk = HumanA->GetGunshotHearRadius() > HumanA->GetSightRadius();
        HP0 = P->GetHealth();
        Phase = 0; PhaseAt = W->GetTimeSeconds(); bEverAggroA = false;
        UE_LOG(LogTemp, Display, TEXT("RAVEN_ENEMY_SENSES_SETUP hearRadiusM=%.1f sightM=%.1f provokeM=%.1f distA=%.1f distB=%.1f distC=%.1f"),
            HumanA->GetGunshotHearRadius() / 100.f, HumanA->GetSightRadius() / 100.f, HumanA->GetProvokeRadius() / 100.f,
            FVector::Dist2D(P->GetActorLocation(), HumanA->GetActorLocation()) / 100.f,
            FVector::Dist2D(P->GetActorLocation(), HumanB->GetActorLocation()) / 100.f,
            FVector::Dist2D(P->GetActorLocation(), HumanC->GetActorLocation()) / 100.f);
        return true;
    }

    bool Poll()
    {
        ABearOrManCharacter* P = Player.Get(); AHostileMan* A = HumanA.Get(); AHostileMan* B = HumanB.Get(); AHostileMan* C = HumanC.Get();
        if (!P || !A || !B || !C) { Done(false); return false; }
        const float Now = P->GetWorld()->GetTimeSeconds();
        const float InPhase = Now - PhaseAt;
        if (Phase == 0)
        {
            // 3.5 с: A видит игрока в 12 м (может наблюдать), но не должен бросаться в погоню/атаку; B и C спокойны.
            bEverAggroA |= A->GetState() == EEnemyState::Chase || A->GetState() == EEnemyState::Attack;
            if (InPhase >= 3.5f)
            {
                bSightNoAggro = !bEverAggroA && B->GetState() == EEnemyState::Wander && C->GetState() == EEnemyState::Wander;
                UE_LOG(LogTemp, Display, TEXT("RAVEN_ENEMY_SENSES sight_only stateA=%d alertedA=%d stateB=%d stateC=%d noAggro=%d"),
                    static_cast<int32>(A->GetState()), A->IsAlertedByNoise() ? 1 : 0, static_cast<int32>(B->GetState()), static_cast<int32>(C->GetState()), bSightNoAggro ? 1 : 0);
                // Подходим к A вплотную (6 м — внутри ProvokeRadius 8.5 м).
                Place(P, Origin + FVector(-1200, 0, 0));
                HP0 = P->GetHealth();
                Phase = 1; PhaseAt = Now;
            }
            return true;
        }
        if (Phase == 1)
        {
            // Ждём, пока A перейдёт в погоню и ударит подошедшего игрока (или таймаут 7 с).
            if ((A->GetState() == EEnemyState::Chase || A->GetState() == EEnemyState::Attack) && P->GetHealth() < HP0) { bProvoke = true; }
            if (bProvoke || InPhase >= 7.0f)
            {
                UE_LOG(LogTemp, Display, TEXT("RAVEN_ENEMY_SENSES approach stateA=%d hpBefore=%.0f hpNow=%.0f attack=%d"),
                    static_cast<int32>(A->GetState()), HP0, P->GetHealth(), bProvoke ? 1 : 0);
                // Отходим от A и «стреляем» (тот же вызов, что делает Firearm::FireShot): B в 30 м, C в 57 м.
                Place(P, Origin + FVector(-3000, 0, 0));
                HP0 = P->GetHealth();
                BStart = B->GetActorLocation();
                P->NotifyWeaponFired();
                Phase = 2; PhaseAt = Now;
            }
            return true;
        }
        if (Phase == 2)
        {
            if (InPhase >= 0.4f && !bHearNear)
            {
                bHearNear = B->IsAlertedByNoise() && (B->GetState() == EEnemyState::Chase || B->GetState() == EEnemyState::Attack);
                bHearFar = C->IsAlertedByNoise() || C->GetState() != EEnemyState::Wander;
                UE_LOG(LogTemp, Display, TEXT("RAVEN_ENEMY_SENSES gunshot hearNear=%d farAlerted=%d stateB=%d stateC=%d"),
                    bHearNear ? 1 : 0, bHearFar ? 1 : 0, static_cast<int32>(B->GetState()), static_cast<int32>(C->GetState()));
            }
            if (InPhase >= 1.8f)
            {
                const float Moved = FVector::Dist2D(BStart, B->GetActorLocation());
                bHearChase = bHearNear && Moved > 100.f;
                const bool bPass = bRadiiOk && bSightNoAggro && bProvoke && bHearNear && !bHearFar && bHearChase;
                UE_LOG(LogTemp, Display, TEXT("RAVEN_ENEMY_SENSES_CHECK pass=%d radiiOk=%d sightNoAggro=%d provoke=%d hearNear=%d hearFar=%d hearChase=%d movedCm=%.0f hearRadiusM=%.1f sightM=%.1f provokeM=%.1f"),
                    bPass ? 1 : 0, bRadiiOk ? 1 : 0, bSightNoAggro ? 1 : 0, bProvoke ? 1 : 0, bHearNear ? 1 : 0, bHearFar ? 1 : 0, bHearChase ? 1 : 0,
                    Moved, B->GetGunshotHearRadius() / 100.f, B->GetSightRadius() / 100.f, B->GetProvokeRadius() / 100.f);
                Done(bPass);
                return false;
            }
            return true;
        }
        return true;
    }
};
}
void ScheduleRavenHumanSmoke(ABearOrManCharacter* Player)
{
    if(FParse::Param(FCommandLine::Get(),TEXT("RavenEnemySensesCheck")))
    {
        FTimerHandle Startup;
        Player->GetWorldTimerManager().SetTimer(Startup,FTimerDelegate::CreateWeakLambda(Player,[Player]()
        {
            const TSharedRef<FEnemySensesCheck> State=MakeShared<FEnemySensesCheck>();
            if(!State->Begin(Player)){Done(false);return;}
            Player->GetWorldTimerManager().SetTimer(State->Timer,FTimerDelegate::CreateWeakLambda(Player,[State](){
                if(!State->Poll())if(auto* P=State->Player.Get())P->GetWorldTimerManager().ClearTimer(State->Timer);
            }),.10f,true);
        }),2.f,false);
        return;
    }


    if(FParse::Param(FCommandLine::Get(),TEXT("RavenMaleShowcase")))
    {
        FTimerHandle Startup;
        Player->GetWorldTimerManager().SetTimer(Startup,FTimerDelegate::CreateWeakLambda(Player,[Player]()
        {
            const TSharedRef<FHumanShowcase> State=MakeShared<FHumanShowcase>();
            if(!State->Begin(Player)){Done(false);return;}
            Player->GetWorldTimerManager().SetTimer(State->Timer,FTimerDelegate::CreateWeakLambda(Player,[State]()
            {
                if(!State->Poll())if(auto* P=State->Player.Get())P->GetWorldTimerManager().ClearTimer(State->Timer);
            }),.10f,true);
        }),2.f,false);
        return;
    }

    if(FParse::Param(FCommandLine::Get(),TEXT("RavenHumanLifecycleSmoke")))
    {
        FTimerHandle First;
        Player->GetWorldTimerManager().SetTimer(First,FTimerDelegate::CreateWeakLambda(Player,[Player]()
        {
            AHostileMan* Victim=nullptr;
            int32 Before=0;
            for(TActorIterator<AHostileMan> It(Player->GetWorld());It;++It)
                if(!It->IsDead()){++Before;if(!Victim)Victim=*It;}
            if(!Victim||Before!=3){UE_LOG(LogTemp,Error,TEXT("RAVEN_HUMAN_LIFECYCLE initial=%d"),Before);Done(false);return;}
            const TWeakObjectPtr<AHostileMan> Body(Victim);
            UGameplayStatics::ApplyDamage(Victim,10000.f,Player->GetController(),Player,UDamageType::StaticClass());
            FTimerHandle Check;
            Player->GetWorldTimerManager().SetTimer(Check,FTimerDelegate::CreateWeakLambda(Player,[Player,Body,Before]()
            {
                int32 Alive=0,Dead=0;
                for(TActorIterator<AHostileMan> It(Player->GetWorld());It;++It){if(It->IsDead())++Dead;else ++Alive;}
                AHostileMan* C=Body.Get();
                bool bStayed=false,bFallen=false;
                double BoneHeight=9999;
                if(IsValid(C))
                {
                    auto* M=C->GetMesh();
                    bStayed=C->IsDead()&&C->GetHealthPercent()==0&&M->IsVisible()&&!C->IsActorTickEnabled();
                    BoneHeight=FMath::Abs(M->GetBoneLocation(TEXT("Head")).Z-M->GetBoneLocation(TEXT("Foot_L")).Z);
                    bFallen=BoneHeight<85.0;
                }
                UE_LOG(LogTemp,Display,TEXT("RAVEN_HUMAN_LIFECYCLE before=%d alive=%d dead=%d stayed=%d fallen=%d headFootZ=%.1f"),Before,Alive,Dead,bStayed,bFallen,BoneHeight);
                Done(bStayed&&bFallen&&Dead>=1&&Alive>=Before);
            }),13.f,false);
        }),2.f,false);
        return;
    }

    if(!FParse::Param(FCommandLine::Get(),TEXT("RavenHumanSmoke")))return;
    FTimerHandle Startup;
    Player->GetWorldTimerManager().SetTimer(Startup,FTimerDelegate::CreateWeakLambda(Player,[Player]()
    {
        const TSharedRef<FHumanSmoke> State=MakeShared<FHumanSmoke>();
        if(!State->Begin(Player)){Done(false);return;}
        Player->GetWorldTimerManager().SetTimer(State->Timer,FTimerDelegate::CreateWeakLambda(Player,[State](){
            if(!State->Poll())if(auto* P=State->Player.Get())P->GetWorldTimerManager().ClearTimer(State->Timer);
        }),.10f,true);
    }),2.f,false);
}
#endif

