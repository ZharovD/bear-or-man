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
struct FHumanSmoke
{
    TWeakObjectPtr<ABearOrManCharacter> Player;
    TWeakObjectPtr<AHostileMan> Human;
    FTimerHandle Timer;
    FVector Origin;
    float Start=0, HP=0;
    bool bWalking=false,bRunning=false,bAttack=false,bHit=false,bMovedPlayer=false;
    int32 Spawned=0;
    bool Begin(ABearOrManCharacter* P)
    {
        UWorld* W=P->GetWorld();Player=P;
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
        if(Sec>4&&!bMovedPlayer)
        {
            const FVector HFloor=H->GetActorLocation()-FVector(0,0,H->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
            Place(P,HFloor+FVector(700,0,0));H->SetActorRotation(FRotator::ZeroRotator);bMovedPlayer=true;
        }
        if((bWalking&&bRunning&&bAttack&&bHit)||Sec>12.0f)
        {
            const float Before=H->GetHealthPercent();
            UGameplayStatics::ApplyDamage(H,10.0f,P->GetController(),P,UDamageType::StaticClass());
            const bool bHP=H->GetHealthPercent()<Before;
            UE_LOG(LogTemp,Display,TEXT("RAVEN_HUMAN_TEST spawn=%d walk=%d run=%d attack=%d hit=%d hp=%d"),Spawned,bWalking,bRunning,bAttack,bHit,bHP);
            Done(Spawned==3&&bWalking&&bRunning&&bAttack&&bHit&&bHP);return false;
        }
        return true;
    }
};
}
void ScheduleRavenHumanSmoke(ABearOrManCharacter* Player)
{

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

