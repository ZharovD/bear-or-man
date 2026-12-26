#include "RavenViewArtQA.h"
#if !UE_BUILD_SHIPPING
#include "BearOrManCharacter.h"
#include "InventoryComponent.h"
#include "Firearm.h"
#include "Flashlight.h"
#include "Camera/CameraComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/StaticMeshComponent.h"
#include "ProceduralMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"
namespace RavenViewArtQA
{
    bool IsEnabled() { static const bool b=FParse::Param(FCommandLine::Get(),TEXT("RavenViewArtCheck"));return b; }
    void Update(ABearOrManCharacter* Player)
    {
        if(!IsEnabled()||!IsValid(Player)||!Player->GetWorld()||!Player->IsLocallyControlled())return;
        UInventoryComponent* Inv=Player->GetInventory(); UCameraComponent* Cam=Player->GetFirstPersonCamera();
        APlayerController* PC=Cast<APlayerController>(Player->GetController());
        if(!Inv||!Cam||!PC)return;
        struct FReview
        {
            TWeakObjectPtr<ABearOrManCharacter> Owner;
            TArray<int32> Slots;
            int32 Cursor=0,Phase=0;
            double Begin=0,Since=0;
            FString Pending,Label;
            bool bDone=false,bNatural=false;
        };
        static FReview Q; const double Now=Player->GetWorld()->GetTimeSeconds();
        if(Q.Owner.Get()!=Player){Q=FReview{};Q.Owner=Player;Q.Begin=Now;}
        if(Q.bDone)return;
        const auto Finish=[&](bool bPass,const TCHAR* Why)
        {
            Q.bDone=true;UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_VIEW_ART complete pass=%d shots=%d label=%s reason=%s fixtureOnly=1 noFire=1"),bPass,Q.Cursor,*Q.Label,Why);
            PC->ConsoleCommand(TEXT("quit"));
        };
        if(Player->GetHealth()<=0.f){Finish(false,TEXT("unexpected_death"));return;}
        if(Q.Phase==0)
        {
            if(Now-Q.Begin<2.0)return;
            Q.bNatural=FParse::Param(FCommandLine::Get(),TEXT("RavenViewArtNatural"));
            for(int32 I=0;I<Inv->GetSlots().Num();++I)
            {
                AInventoryItem* Item=Inv->GetSlots()[I].Item;
                if(IsValid(Item)&&(Item->IsA<AFlashlight>()||(!Q.bNatural&&Item->IsA<AFirearm>())))Q.Slots.Add(I);
            }
            if(Q.Slots.Num()<(Q.bNatural?1:4)){if(Now-Q.Begin>10.0)Finish(false,TEXT("missing_starting_visual_items"));else Q.Slots.Reset();return;}
            FParse::Value(FCommandLine::Get(),TEXT("RavenViewArtLabel="),Q.Label);
            if(Q.Label!=TEXT("Baseline")&&Q.Label!=TEXT("AfterHands")&&Q.Label!=TEXT("AfterCompact")&&Q.Label!=TEXT("Final"))Q.Label=TEXT("Baseline");
            // Fixed neutral review lighting, only during this fresh standalone QA process.
            // No gameplay light/weapon changes. Camera remains the ordinary first-person camera.
            if(Q.bNatural)Q.Label=TEXT("Natural");
            for(int32 N=0;!Q.bNatural&&N<2;++N)
            {
                UPointLightComponent* Light=NewObject<UPointLightComponent>(Player);
                if(!Light){Finish(false,TEXT("review_light_failed"));return;}
                Light->SetupAttachment(Cam);Light->SetRelativeLocation(N==0?FVector(-100,-45,60):FVector(-70,55,-15));
                Light->SetIntensityUnits(ELightUnits::Candelas);Light->SetIntensity(N==0?70.f:30.f);
                Light->SetAttenuationRadius(400.f);Light->SetSourceRadius(15.f);Light->SetCastShadows(false);
                Light->SetLightColor(N==0?FLinearColor(1.f,.95f,.89f):FLinearColor(.85f,.92f,1.f));
                Light->RegisterComponent();if(!Light->IsRegistered()){Finish(false,TEXT("review_light_not_registered"));return;}
            }
            PC->SetControlRotation(FRotator(-6.f,0.f,0.f));
            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_VIEW_ART start label=%s items=%d neutralReviewLight=%d actualCamera=1 noFire=1"),*Q.Label,Q.Slots.Num(),Q.bNatural?0:1);
            Q.Phase=1; Q.Since=Now;return;
        }
        if(Q.Cursor>=Q.Slots.Num()){Finish(true,TEXT("all_actual_visual_items"));return;}
        const int32 Slot=Q.Slots[Q.Cursor];
        if(Q.Phase==1)
        {
            if(!Inv->SelectSlot(Slot)){Finish(false,TEXT("slot_select_failed"));return;}
            if(Q.bNatural)
            {
                AFlashlight* Light=Cast<AFlashlight>(Inv->GetCurrentItem());
                if(!IsValid(Light)){Finish(false,TEXT("natural_light_missing"));return;}
                if(!Light->IsOn())Light->Toggle();
            }
            Q.Phase=2;Q.Since=Now;return;
        }
        AInventoryItem* Item=Inv->GetCurrentItem();
        if(!IsValid(Item)||Item!=Inv->GetSlots()[Slot].Item){Finish(false,TEXT("actual_item_not_held"));return;}
        if(Q.Phase==2)
        {
            if(Now-Q.Since<1.6)return;
            if(Q.bNatural)
            {
                const AFlashlight* Light=Cast<AFlashlight>(Item);
                if(!IsValid(Light)||!Light->HasWorkingHeldBeam()){Finish(false,TEXT("natural_working_light_missing"));return;}
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_VIEW_ART naturalFlashlight=1 actualHeldBeam=1 neutralReviewLight=0"));
            }
            TArray<UPrimitiveComponent*> Parts;Item->GetComponents<UPrimitiveComponent>(Parts);
            int32 StaticVisible=0,ProcVisible=0,Sections=0;
            for(UPrimitiveComponent* C:Parts)
            {
                if(!IsValid(C)||!C->IsRegistered()||!C->IsVisible())continue;
                if(Cast<UStaticMeshComponent>(C))++StaticVisible;
                if(UProceduralMeshComponent* M=Cast<UProceduralMeshComponent>(C)){++ProcVisible;Sections+=M->GetNumSections();}
            }
            if(StaticVisible+ProcVisible==0){Finish(false,TEXT("no_actual_visible_item_parts"));return;}
            const FString Dir=FPaths::ConvertRelativePathToFull(FPaths::ScreenShotDir());
            IFileManager::Get().MakeDirectory(*Dir,true);
            Q.Pending=FPaths::Combine(Dir,FString::Printf(TEXT("Raven_ViewArt_%s_Slot%d.png"),*Q.Label,Slot));
            if(IFileManager::Get().FileExists(*Q.Pending)||FScreenshotRequest::IsScreenshotRequested()){Finish(false,TEXT("stale_or_busy_capture"));return;}
            FScreenshotRequest::RequestScreenshot(Q.Pending,true,false,false,FIntRect(),true);
            UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_VIEW_ART still slot=%d class=%s staticVisible=%d procVisible=%d procSections=%d actualHeld=1 fixtureOnly=1 noFire=1"),Slot,*Item->GetClass()->GetName(),StaticVisible,ProcVisible,Sections);
            Q.Phase=3;Q.Since=Now;return;
        }
        if(Q.Phase==3)
        {
            const int64 Bytes=IFileManager::Get().FileSize(*Q.Pending);
            if(Bytes>10000&&!FScreenshotRequest::IsScreenshotRequested())
            {
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_VIEW_ART saved slot=%d bytes=%lld file=%s"),Slot,Bytes,*Q.Pending);
                ++Q.Cursor;Q.Phase=1;return;
            }
            if(Now-Q.Since>6.0)Finish(false,TEXT("still_timeout"));
        }
    }
}
#else
namespace RavenViewArtQA { bool IsEnabled(){return false;} void Update(ABearOrManCharacter*){} }
#endif
