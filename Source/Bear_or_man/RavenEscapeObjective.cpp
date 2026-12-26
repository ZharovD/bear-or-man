#include "RavenEscapeObjective.h"
#include "Components/StaticMeshComponent.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

namespace RavenEscape
{
    bool IsEnabled()
    {
        static const bool bEnabled=FParse::Param(FCommandLine::Get(),TEXT("RavenEscapeLoop")) &&
            !FParse::Param(FCommandLine::Get(),TEXT("RavenFreeExplore")) &&
            !FParse::Param(FCommandLine::Get(),TEXT("RavenBaseline")) &&
            !FParse::Param(FCommandLine::Get(),TEXT("RavenReferenceBaseline"));
        return bEnabled;
    }
    bool IsCheck()
    {
#if !UE_BUILD_SHIPPING
        static const bool bCheck=FParse::Param(FCommandLine::Get(),TEXT("RavenEscapeCheck")) ||
            FParse::Param(FCommandLine::Get(),TEXT("RavenEscapeRouteCheck")) ||
            FParse::Param(FCommandLine::Get(),TEXT("RavenEscapeStateCheck"));
        return IsEnabled() && bCheck;
#else
        return false;
#endif
    }
    FString Bearing(const FVector& Origin,const FVector& Target)
    {
        // Static written bearing, +X north, +Y east. No live target marker.
        const FVector Delta=Target-Origin;
        const double Angle=FMath::RadiansToDegrees(FMath::Atan2(Delta.Y,Delta.X));
        const int32 Heading=(FMath::RoundToInt(Angle/10.0)*10+360)%360;
        const int32 Lower=FMath::FloorToInt(Delta.Size2D()/2500.0)*25;
        return FString::Printf(TEXT("\u041a\u0443\u0440\u0441 %03d \u0433\u0440\u0430\u0434., \u043f\u0440\u0438\u043c\u0435\u0440\u043d\u043e %d-%d \u043c."),Heading,Lower,Lower+25);
    }
    void FSession::Initialize(int32 InSeed,const FVector& Origin,const FSite& InNote,const FSite& InRadio)
    {
        bReady=true;Seed=InSeed;Start=Reference=Origin;
        InitialNote=Note=InNote;InitialRadio=Radio=InRadio;
        Phase=Note.bValid&&Radio.bValid?EPhase::FindNote:EPhase::Free;
    }
    void FSession::ResetOnDeath()
    {
        if (Phase==EPhase::Free || Phase==EPhase::Won) { return; }
        Note=InitialNote;Radio=InitialRadio;Reference=Start;
        Calling=FTarget{};CallStart=0.0;Phase=EPhase::FindNote;Status.Reset();
    }
    void FSession::CancelCall()
    {
        if (Phase!=EPhase::Calling) { return; }
        Calling=FTarget{};CallStart=0.0;Phase=EPhase::FindRadio;
    }
    FSite FSession::CurrentSite() const
    {
        if (Phase==EPhase::FindNote) { return Note; }
        if (Phase==EPhase::FindRadio) { return Radio; }
        return FSite{};
    }
}
