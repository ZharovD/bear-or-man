"""BI static preservation and flat-motion numerical reference, no UE."""
import hashlib,json,math,sys
from pathlib import Path
P=Path(sys.argv[1]).resolve();A=P/'Saved'/'BI_PlayerMotion_Audit';C=A/'Candidate'
m=json.loads((C/'BI_Manifest.json').read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for n,h in m['baseline_sha256'].items():assert sha(P/'Source'/'Bear_or_man'/n)==h
for n,h in m['candidate_sha256'].items():assert sha(C/n)==h
old=(P/'Source'/'Bear_or_man'/'BearOrManCharacter.cpp').read_bytes().decode('latin1')
new=(C/'BearOrManCharacter.cpp').read_bytes().decode('latin1')
def body(s,anchor):
    k=s.index(anchor);start=s.index('{',k);level=0
    for i in range(start,len(s)):
        if s[i]=='{':level+=1
        elif s[i]=='}':
            level-=1
            if level==0:return s[k:i+1]
    raise AssertionError(anchor)
unchanged=['void ABearOrManCharacter::ApplyMovementSettings()','void ABearOrManCharacter::CalcCamera(','void ABearOrManCharacter::UpdateStepFeedback(','void ABearOrManCharacter::Landed(','void ABearOrManCharacter::UpdateArms(','void ABearOrManCharacter::UpdateFear(','void ABearOrManCharacter::MoveForward(','void ABearOrManCharacter::MoveRight(','void ABearOrManCharacter::StartSprint()','void ABearOrManCharacter::StopSprint()','void ABearOrManCharacter::Respawn()','void ABearOrManCharacter::SetupPlayerInputComponent(']
assert all(body(old,k)==body(new,k) for k in unchanged)
anchor='LandingFeedbackTime = FMath::Max(0.0f, LandingFeedbackTime - DeltaSeconds);'
assert body(old,'void ABearOrManCharacter::Tick(').split(anchor)[1]==body(new,'void ABearOrManCharacter::Tick(').split(anchor)[1]
assert 'const float RampRate = FMath::Max(SprintSpeed - WalkSpeed, 1.0f) / (bIsSprinting ? 0.28f : 0.20f);' in new
assert 'MoveComp->GetCurrentAcceleration().GetSafeNormal2D()' in new and 'Controller->GetControlRotation().Yaw' in new and 'MoveComp->IsMovingOnGround()' in new
assert 'RavenLegacyDirectionalSprint' in new
# Actual prior normal perf route uses ordinary input, no sprint action.
f=(P/'Source'/'Bear_or_man'/'ForestGenerator.cpp').read_text(encoding='utf-8',errors='replace')
start=f.index('const bool bRoute = FParse::Param(FCommandLine::Get(), TEXT("RavenPerfRoute"))');end=f.index('RAVENWOOD_FRAME_CAPTURE',start)
route=f[start:end]
assert 'Pawn->AddMovementInput(Direction, 1.0f, true)' in route and 'PC->SetControlRotation(Direction.Rotation())' in route and 'StartSprint' not in route
def boost(d):
    d=min(1.,max(-1.,d));t=d+1 if d<0 else d;ease=t*t*(3-2*t)
    return .38*ease if d<0 else .38+.62*ease
vals=[boost(-1+i/10000) for i in range(20001)]
assert all(a<=b+1e-12 for a,b in zip(vals,vals[1:]))
assert boost(-1)==0 and boost(0)==.38 and boost(1)==1
for d in (-1,0,1):
    for eps in (1e-4,1e-5):
        assert abs((boost(d+eps)-boost(d-eps))/(2*eps))<.001
angles={str(x):500+400*boost(math.cos(math.radians(x))) for x in (0,15,30,45,60,90,120,135,150,180)}
# Approximate 1-D flat full intent movement using existing UE CalcVelocity and
# ApplyVelocityBraking coefficients, not claimed actual integration.
def flat(target,fps,legacy=False):
    dt=1/fps;cap=500.;speed=0.;pos=0.;tail=[]
    for i in range(round(1.35*fps)):
        rate=400/.28;cap=min(target,cap+rate*dt) if cap<target else max(target,cap-rate*dt)
        # aligned input from rest: steering friction doesn't alter same direction.
        speed=min(cap,speed+1900*dt);pos+=speed*dt
        if i*dt>=.95:tail.append(speed)
    release=pos
    for i in range(round(.6*fps)):
        cap=max(500.,cap-400/.20*dt)
        # Approximate UE substep clamped brake, actual UE measured separately.
        remaining=dt;substep=1/33.
        while remaining>1e-9:
            t=min(substep,remaining*.5) if remaining>substep else remaining
            speed=max(0.,speed-(4.5*speed+2150)*t)
            if speed<10:speed=0.
            remaining-=t
        pos+=speed*dt
    return {'cap_target':target,'steady_min':min(tail),'steady_max':max(tail),'release_speed':speed,'stop_cm':pos-release}
rows={}
for fps in (30,60,120):
    rows[str(fps)]={n:flat(v,fps) for n,v in [('walk_back',500),('sprint_forward',900),('sprint_side',652),('sprint_back',500)]}
    assert all(abs(q['steady_min']-q['cap_target'])<.01 and q['release_speed']==0 and q['stop_cm']<180 for q in rows[str(fps)].values())
report={'static_unchanged_functions':unchanged,'old_normal_route_preserved':True,'curve_monotonic_and_smooth':True,'speed_by_view_angle_cm_s':angles,'flat_numeric_reference_not_runtime':rows}
(A/'BI_StaticQA.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('RAVEN_BI_STATIC_PASS',json.dumps(report))

