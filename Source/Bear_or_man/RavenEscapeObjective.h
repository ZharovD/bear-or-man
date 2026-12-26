#pragma once
#include "CoreMinimal.h"

class UStaticMeshComponent;

namespace RavenEscape
{
    enum class ERole : uint8 { Note, Radio };
    enum class EPhase : uint8 { Free, FindNote, FindRadio, Calling, Won };

    struct FSite
    {
        bool bValid=false;
        FIntPoint Tile=FIntPoint::ZeroValue;
        ERole Role=ERole::Note;
        FVector World=FVector::ZeroVector;
    };

    // Weak identity of a currently installed real prop; no ownership of tiles.
    struct FTarget
    {
        TWeakObjectPtr<UStaticMeshComponent> Prop;
        FSite Site;
        int32 Seed=0;
        FVector Point=FVector::ZeroVector;
        FVector Approach=FVector::ZeroVector;
    };

    bool IsEnabled();
    bool IsCheck();
    FString Bearing(const FVector& Origin,const FVector& Target);

    struct FSession
    {
        bool bReady=false,bJournalOpen=false;
        EPhase Phase=EPhase::Free;
        int32 Seed=0;
        FVector Start=FVector::ZeroVector,Reference=FVector::ZeroVector;
        FSite InitialNote,InitialRadio,Note,Radio;
        FTarget Calling;
        double CallStart=0.0,WinAt=0.0;
        FString Status;
        void Initialize(int32 InSeed,const FVector& Origin,const FSite& InNote,const FSite& InRadio);
        void ResetOnDeath();
        void CancelCall();
        FSite CurrentSite() const;
    };
}
