"""QA-only repair of BA Capture11: exact AddFern decision ledger. No live writes."""
from pathlib import Path
import hashlib,difflib,json
P=Path(__file__).parent; p=Path(r'G:\Bear_or_man_UE59\Source\Bear_or_man\ForestGenerator.cpp')
raw=p.read_bytes();assert hashlib.sha256(raw).hexdigest()=='ab85b9ff241038b1d1f186ce80e215623323a981d4cd54d0c7795588c7f9b056'
s=raw.decode('utf-8-sig').replace('\r\n','\n');orig=s

def one(a,b):
 global s
 assert s.count(a)==1,(a[:150],s.count(a));s=s.replace(a,b)
one('''    UStaticMesh* LoadSenescentFern()
    {''','''#if !UE_BUILD_SHIPPING
    // Capture-only ledger of placements that actually enter AddFern's dry
    // decision. The later low-understory fallback also uses FernBatch[1] but
    // intentionally never changes mesh; a position hash cannot identify it.
    TArray<FTransform>& RavenSenescentCaptureRecords(AForestGenerator* Owner)
    {
        static TWeakObjectPtr<AForestGenerator> PreviousOwner;
        static TArray<FTransform> Records;
        if (PreviousOwner.Get()!=Owner) { Records.Reset();PreviousOwner=Owner; }
        return Records;
    }
#endif

    UStaticMesh* LoadSenescentFern()
    {''')
one('''    int32 SenescentCount=0;
    const auto AddFern=[&](int32 Index,const FTransform& T)
    {
        const FVector L=T.GetLocation();
        if (Index==1 && DryFernBatch && RavenSenescentFernNear(FVector2D(L.X,L.Y),Rng.GetInitialSeed()))''','''    int32 SenescentCount=0;
#if !UE_BUILD_SHIPPING
    int32 FernCaptureMode=INDEX_NONE;
    const bool bFernCapture=FParse::Value(FCommandLine::Get(),TEXT("RavenCapture="),FernCaptureMode)&&FernCaptureMode==11;
    if (bFernCapture) { RavenSenescentCaptureRecords(this).Reset(); }
#endif
    const auto AddFern=[&](int32 Index,const FTransform& T)
    {
        const FVector L=T.GetLocation();
#if !UE_BUILD_SHIPPING
        if (bFernCapture && Index==1 && FernBatch[Index] && RavenSenescentFernNear(FVector2D(L.X,L.Y),Rng.GetInitialSeed()))
        { RavenSenescentCaptureRecords(this).Add(T); }
#endif
        if (Index==1 && DryFernBatch && RavenSenescentFernNear(FVector2D(L.X,L.Y),Rng.GetInitialSeed()))''')
start=s.index('                // Pose selected from actual near fern02 or alternate instances only;');end=s.index('                Plants.Sort(',start)
s=s[:start]+'''                // Use the exact source transforms recorded at the eligible placement
                // decision, not a second hash over unrelated fern02 fallback instances.
                // Validate physical actual batch membership before selecting an eye.
                const TCHAR* ExpectedBatch=bControl?TEXT("SM_Scan_Fern_02"):TEXT("RavenSenescentFern");
                const TCHAR* ExpectedMesh=bControl?TEXT("SM_Scan_Fern_02"):TEXT("SM_Raven_SenescentFern_01");
                TInlineComponentArray<UInstancedStaticMeshComponent*> Batches(this);
                UInstancedStaticMeshComponent* ExpectedPart=nullptr;
                int32 BatchMatches=0;
                for (UInstancedStaticMeshComponent* Batch:Batches)
                {
                    if (Batch && Batch->GetStaticMesh() && Batch->GetFName()==FName(ExpectedBatch) && Batch->GetStaticMesh()->GetName()==ExpectedMesh)
                    { ExpectedPart=Batch;++BatchMatches; }
                }
                const TArray<FTransform>& Records=RavenSenescentCaptureRecords(this);
                if (BatchMatches!=1||!ExpectedPart||Records.IsEmpty())
                { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE ledger/batch missing mode=%d records=%d batches=%d"),bControl?0:1,Records.Num(),BatchMatches);PC->ConsoleCommand(TEXT("quit"));return; }
                TArray<FTransform> Actual;
                for (int32 I=0;I<ExpectedPart->GetInstanceCount();++I)
                { FTransform T;if (ExpectedPart->GetInstanceTransform(I,T,false)) { Actual.Add(T); } }
                TArray<FTransform> Plants;int32 Confirmed=0;
                for (const FTransform& Record:Records)
                {
                    const FVector L=Record.GetLocation();int32 Matches=0;
                    for (const FTransform& T:Actual)
                    {
                        if (T.GetLocation().Equals(L,0.10)&&T.GetScale3D().Equals(Record.GetScale3D(),0.001)&&T.GetRotation().Equals(Record.GetRotation(),0.001)) { ++Matches; }
                    }
                    if (Matches!=1)
                    { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE ledger mismatch mode=%d local=%s matches=%d"),bControl?0:1,*L.ToString(),Matches);PC->ConsoleCommand(TEXT("quit"));return; }
                    ++Confirmed;
                    const FVector2D P(L.X,L.Y);
                    if (P.SizeSquared()>FMath::Square(500.0)&&P.SizeSquared()<FMath::Square(3500.0)) { Plants.Add(Record); }
                }
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SENESCENT_CAPTURE_LEDGER mode=%d recorded=%d matched=%d near=%d actualBatch=%d seed=%d"),bControl?0:1,Records.Num(),Confirmed,Plants.Num(),Actual.Num(),UsedSeed);
'''+s[end:]
# Already verified exact expected membership and unchanged pose. Keep final check
# across both relevant batches to refuse duplicate target, tolerate float buffer precision.
one('FVector2D(L.X,L.Y).Equals(Goal,0.01)','FVector2D(L.X,L.Y).Equals(Goal,0.10)')
one('#include "Misc/Crc.h"','#include "Misc/Crc.h"\n#if !UE_BUILD_SHIPPING\n#include "EnemyCharacter.h"\n#endif')
one('''    TArray<FTransform>& RavenSenescentCaptureRecords(AForestGenerator* Owner)''','''    int32 RavenSenescentCaptureEnemyCount(UWorld* World)
    {
        int32 Count=0;
        for (TActorIterator<AEnemyCharacter> It(World);It;++It) { if(IsValid(*It)) { ++Count; } }
        return Count;
    }

    TArray<FTransform>& RavenSenescentCaptureRecords(AForestGenerator* Owner)''')
one('''                const TCHAR* ExpectedBatch=bControl?TEXT("SM_Scan_Fern_02"):TEXT("RavenSenescentFern");''','''                const int32 EnemyCount=RavenSenescentCaptureEnemyCount(GetWorld());
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SENESCENT_CAPTURE_NPC phase=setup count=%d"),EnemyCount);
                if (EnemyCount!=0) { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE enemy isolation failed"));PC->ConsoleCommand(TEXT("quit"));return; }
                const TCHAR* ExpectedBatch=bControl?TEXT("SM_Scan_Fern_02"):TEXT("RavenSenescentFern");''')
one('''            GetWorld()->GetTimerManager().SetTimer(On, FTimerDelegate::CreateWeakLambda(this, [BaseName]()
            {
                FScreenshotRequest::RequestScreenshot(BaseName + TEXT("_On.png"), false, false);''','''            GetWorld()->GetTimerManager().SetTimer(On, FTimerDelegate::CreateWeakLambda(this, [this,BaseName,CaptureKind,PC]()
            {
                if (CaptureKind==11)
                {
                    const int32 Count=RavenSenescentCaptureEnemyCount(GetWorld());
                    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SENESCENT_CAPTURE_NPC phase=on count=%d"),Count);
                    if(Count!=0) { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE enemy isolation failed on"));if(IsValid(PC)){PC->ConsoleCommand(TEXT("quit"));}return; }
                }
                FScreenshotRequest::RequestScreenshot(BaseName + TEXT("_On.png"), false, false);''')
one('''            GetWorld()->GetTimerManager().SetTimer(Off, FTimerDelegate::CreateWeakLambda(this, [BaseName]()
            {
                FScreenshotRequest::RequestScreenshot(BaseName + TEXT("_Off.png"), false, false);''','''            GetWorld()->GetTimerManager().SetTimer(Off, FTimerDelegate::CreateWeakLambda(this, [this,BaseName,CaptureKind,PC]()
            {
                if (CaptureKind==11)
                {
                    const int32 Count=RavenSenescentCaptureEnemyCount(GetWorld());
                    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SENESCENT_CAPTURE_NPC phase=off count=%d"),Count);
                    if(Count!=0) { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE enemy isolation failed off"));if(IsValid(PC)){PC->ConsoleCommand(TEXT("quit"));}return; }
                }
                FScreenshotRequest::RequestScreenshot(BaseName + TEXT("_Off.png"), false, false);''')
# Preserve file encoding/newlines (same live source LF).
result=s.replace('\n','\r\n' if b'\r\n' in raw else '\n').encode('utf-8');result=(b'\xef\xbb\xbf'+result) if raw.startswith(b'\xef\xbb\xbf') else result
out=P/'CaptureFix';out.mkdir(exist_ok=True);(out/p.name).write_bytes(result)
(out/'CaptureFix.diff').write_text(''.join(difflib.unified_diff(orig.splitlines(True),s.splitlines(True),fromfile='BA/ForestGenerator.cpp',tofile='BA_CaptureFix/ForestGenerator.cpp')),encoding='utf-8')
manifest={'source':'Source/Bear_or_man/ForestGenerator.cpp','base_sha256':hashlib.sha256(raw).hexdigest(),'candidate_sha256':hashlib.sha256(result).hexdigest(),'qa_only':True,'reason':'late low-understory loop intentionally outside AddFern; ledger validates actual expected component','capture':'-RavenCapture=11','required_marker':'RAVENWOOD_SENESCENT_CAPTURE_LEDGER'}
# QA-only suppression at the single ordinary NPC spawn entry point. This
# prevents initial and recurring spawns instead of periodically hiding them.
cp=p.with_name('BearOrManCharacter.cpp');cr=cp.read_bytes();c=cr.decode('utf-8-sig').replace('\r\n','\n');oldc=c
needle='''    if (!World || !HasAuthority()) return;
    SpawnPassiveBear(2000.f,3400.f);'''
assert c.count(needle)==1
c=c.replace(needle,'''    if (!World || !HasAuthority()) return;
#if !UE_BUILD_SHIPPING
    int32 ReferenceCapture=INDEX_NONE;
    if(FParse::Value(FCommandLine::Get(),TEXT("RavenCapture="),ReferenceCapture)&&ReferenceCapture==11)
    {
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SENESCENT_CAPTURE_NPC spawnSuppressed=1 refillTimer=0"));
        return;
    }
#endif
    SpawnPassiveBear(2000.f,3400.f);''')
cn=c.replace('\n','\r\n' if b'\r\n' in cr else '\n').encode('utf-8');cn=(b'\xef\xbb\xbf'+cn) if cr.startswith(b'\xef\xbb\xbf') else cn
(out/cp.name).write_bytes(cn)
(out/'CaptureFix_Character.diff').write_text(''.join(difflib.unified_diff(oldc.splitlines(True),c.splitlines(True),fromfile='BA/BearOrManCharacter.cpp',tofile='BA_CaptureFix/BearOrManCharacter.cpp')),encoding='utf-8')
manifest['npc_qa_source']={'source':'Source/Bear_or_man/BearOrManCharacter.cpp','base_sha256':hashlib.sha256(cr).hexdigest(),'candidate_sha256':hashlib.sha256(cn).hexdigest(),'required_markers':['RAVENWOOD_SENESCENT_CAPTURE_NPC spawnSuppressed=1 refillTimer=0','RAVENWOOD_SENESCENT_CAPTURE_NPC phase=setup count=0','RAVENWOOD_SENESCENT_CAPTURE_NPC phase=on count=0','RAVENWOOD_SENESCENT_CAPTURE_NPC phase=off count=0']}
(out/'manifest.json').write_text(json.dumps(manifest,indent=2));print(json.dumps(manifest,indent=2))
