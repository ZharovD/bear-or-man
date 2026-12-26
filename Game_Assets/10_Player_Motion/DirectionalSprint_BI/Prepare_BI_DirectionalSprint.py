"""BI guarded source-only directional sprint and actual movement QA fixture."""
import hashlib,json,subprocess,sys
from pathlib import Path
P=Path(sys.argv[1]).resolve();A=P/'Saved'/'BI_PlayerMotion_Audit';O=A/'Candidate'
assert not O.exists()
S=P/'Source'/'Bear_or_man'
expected={'BearOrManCharacter.cpp':'c2310322111de0a90d5b69db015616ce15bf0aec1ea21bd15d3bfc2f9ad53efe','BearOrManCharacter.h':'b8167e266802a27b7262a4f627da76c06eba61425809a95124c86733e9497660'}
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for n,h in expected.items():assert sha(S/n)==h,(n,'live baseline changed')
# Preserve existing non-ASCII bytes and mixed line endings exactly.
cpp=(S/'BearOrManCharacter.cpp').read_bytes();hdr=(S/'BearOrManCharacter.h').read_bytes()
def replace(data,old,new):
    a=old.encode('ascii');b=new.encode('ascii');assert data.count(a)==1,('anchor',old[:80],data.count(a))
    return data.replace(a,b,1)
cpp=replace(cpp,'#include "GameFramework/Controller.h"\n','#include "GameFramework/Controller.h"\n#include "GameFramework/PlayerController.h"\n')
# Standalone helper only; real actual control intent and existing tick ramp.
anchor='void ABearOrManCharacter::Tick(float DeltaSeconds)\n'
helper='''namespace
{
    bool UseLegacyDirectionalSprint()
    {
        static const bool bLegacy=FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyDirectionalSprint")) ||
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

'''
cpp=replace(cpp,anchor,helper+anchor)
old='''    if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
    {
        const float TargetSpeed = bIsSprinting ? SprintSpeed : WalkSpeed;
        const float RampRate = FMath::Max(SprintSpeed - WalkSpeed, 1.0f) / (bIsSprinting ? 0.28f : 0.20f);
        MoveComp->MaxWalkSpeed = FMath::FInterpConstantTo(MoveComp->MaxWalkSpeed, TargetSpeed, DeltaSeconds, RampRate);
    }
'''
new='''#if !UE_BUILD_SHIPPING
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
'''
cpp=replace(cpp,old,new)
# QA isolation only: ordinary player NPC/population unchanged, existing
# captures already suppress NPC in dedicated fixtures.
old='''#if !UE_BUILD_SHIPPING
    int32 ReferenceCapture=INDEX_NONE;'''
new='''#if !UE_BUILD_SHIPPING
    if (FParse::Param(FCommandLine::Get(),TEXT("RavenDirectionalSprintCheck")))
    {
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_PLAYER_MOTION_QA npcSuppressed=1 fixtureOnly=1"));
        return;
    }
    int32 ReferenceCapture=INDEX_NONE;'''
cpp=replace(cpp,old,new)
qa='''#if !UE_BUILD_SHIPPING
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

'''
cpp=replace(cpp,'void ABearOrManCharacter::CalcCamera(float DeltaTime, FMinimalViewInfo& OutResult)\n',qa+'void ABearOrManCharacter::CalcCamera(float DeltaTime, FMinimalViewInfo& OutResult)\n')
header='''#if !UE_BUILD_SHIPPING
    // Opt-in motion fixture only: no production actor/timer or persistent input.
    void UpdateDirectionalSprintQA();
    struct FDirectionalSprintQAState
    {
        int32 Stage=0, Phase=0, Samples=0, BadGround=0;
        double StageStart=0.0, StableSince=-1.0;
        float SpeedMin=0.f, SpeedMax=0.f, CapMin=0.f, CapMax=0.f;
        float DotSum=0.f, DriveTravel=0.f;
        FVector Start=FVector::ZeroVector, Lane=FVector::ZeroVector;
        FVector ReleasePosition=FVector::ZeroVector;
    } MotionQA;
#endif
'''
hdr=replace(hdr,'    RavenForestAudio::FState HorrorAudio;\n','    RavenForestAudio::FState HorrorAudio;\n'+header)
O.mkdir(parents=True)
(O/'BearOrManCharacter.cpp').write_bytes(cpp);(O/'BearOrManCharacter.h').write_bytes(hdr)
assert all(sha(S/n)==h for n,h in expected.items())
m={'version':'RAVEN_BI_DIRECTIONAL_SPRINT_V1','base_commit':subprocess.check_output(['git','-C',str(P),'rev-parse','HEAD'],text=True).strip(),'base_tree':subprocess.check_output(['git','-C',str(P),'rev-parse','HEAD^{tree}'],text=True).strip(),'baseline_sha256':expected,'candidate_sha256':{n:sha(O/n) for n in expected}}
(O/'BI_Manifest.json').write_text(json.dumps(m,indent=2),encoding='utf-8')
print(json.dumps(m,indent=2))

