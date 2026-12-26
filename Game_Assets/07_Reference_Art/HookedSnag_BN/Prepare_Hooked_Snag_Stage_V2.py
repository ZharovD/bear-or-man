"""Produce source copies only, hash-guard exact BN base; never apply to production."""
from pathlib import Path
import hashlib,difflib,json
P=Path(__file__).resolve().parent; project=P.parents[1]; S=project/'Source'/'Bear_or_man'; out=P/'StageV2'
assert P==project/'Saved'/'BN_ForestSilhouette_Audit' and not out.exists()
PIN={'ForestGenerator.cpp':'f102bb4756e9b3d96076c60286ace5921db784499b3c6124802bbcec4ad4609e','ForestGenerator.h':'78597690344b07c495250cabebbbd417bfbb53e7cdd0853930d010a6e140f631'}
sha=lambda x:hashlib.sha256(x).hexdigest()
raw={n:(S/n).read_bytes() for n in PIN}; assert all(sha(raw[n])==h for n,h in PIN.items())
base=raw.copy(); cpp=raw['ForestGenerator.cpp']; h=raw['ForestGenerator.h']
def patch(t,old,new):
 a=old.encode(); b=new.encode()
 if t.count(a)==0:
  a=a.replace(b'\n',b'\r\n'); b=b.replace(b'\n',b'\r\n')
 assert t.count(a)==1,(t.count(a),old[:150])
 return t.replace(a,b,1)
h=patch(h,'    TObjectPtr<UStaticMesh> StreamBrokenSnag;','''    TObjectPtr<UStaticMesh> StreamBrokenSnag;
    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> StreamHookSnag;''')
cpp=patch(cpp,'    UStaticMesh* LoadForestLandmark(bool bLookout)','''    // BN only changes which mesh an existing AU broken-snag batch uses. No third batch.
    uint32 RavenHookHash(uint32 X)
    {
        X ^= X >> 16; X *= 0x7feb352du; X ^= X >> 15; X *= 0x846ca68bu; X ^= X >> 16;
        return X;
    }
    bool RavenHookNear(int32 Seed)
    {
        return RavenHookHash(static_cast<uint32>(Seed)^0x9d37be30u)%100u<25u;
    }
    bool RavenHookTile(int32 Seed, const FIntPoint& Key)
    {
        return RavenHookHash(static_cast<uint32>(Seed)^0xa67c31e5u^(static_cast<uint32>(Key.X)*0x9e3779b9u)^(static_cast<uint32>(Key.Y)*0x85ebca6bu))%100u<25u;
    }
#if !UE_BUILD_SHIPPING
    uint32 RavenHookTransformCRC(const TArray<FTransform>& Instances)
    {
        uint32 CRC=0;
        for (const FTransform& T:Instances)
        {
            const FVector L=T.GetLocation(), S=T.GetScale3D(); const FQuat Q=T.GetRotation();
            const double Data[]={L.X,L.Y,L.Z,Q.X,Q.Y,Q.Z,Q.W,S.X,S.Y,S.Z};
            CRC=FCrc::MemCrc32(Data,sizeof(Data),CRC);
        }
        return CRC;
    }
#endif

    UStaticMesh* LoadForestLandmark(bool bLookout)''')
cpp=patch(cpp,'    FRandomStream RootRng(Rng.GetInitialSeed() ^ 0x34728a13);','''    StreamHookSnag=nullptr;
    if (StreamBrokenSnag && !FParse::Param(FCommandLine::Get(),TEXT("RavenNoHookSnag")))
    {
        const FString Package=TEXT("/Game/Ravenwood/ReferenceArt/DeadSnags/SM_Dead_Snag_Hook_01");
        if (FPackageName::DoesPackageExist(Package))
        { StreamHookSnag=LoadObject<UStaticMesh>(nullptr,*(Package+TEXT(".SM_Dead_Snag_Hook_01"))); }
    }
    FRandomStream RootRng(Rng.GetInitialSeed() ^ 0x34728a13);''')
cpp=patch(cpp,'    const int32 SnagTotal=InitialSpecies[DeadSpec].Num();','''    const int32 SnagTotal=InitialSpecies[DeadSpec].Num();
    const bool bHookNear=StreamHookSnag && RavenHookNear(Rng.GetInitialSeed());
#if !UE_BUILD_SHIPPING
    const bool bHookQA=FParse::Param(FCommandLine::Get(),TEXT("RavenHookSnagCheck"));
    const uint32 HookBeforeCRC=bHookQA?RavenHookTransformCRC(InitialSpecies[DeadSpec]):0;
    const uint32 HookProxyCRC=bHookQA?RavenHookTransformCRC(InitialTrunks):0;
    int32 HookActualCount=0; FString HookActualMesh; uint32 HookBatchCRC=0; bool bHookActualNoCollision=false;
#endif''')
cpp=patch(cpp,'            if (UInstancedStaticMeshComponent* Broken=CreateBatch(TEXT("SM_Dead_Snag_Broken_01"),StreamBrokenSnag,nullptr,false,false,true))','''            UStaticMesh* BrokenVisual=bHookNear?StreamHookSnag.Get():StreamBrokenSnag.Get();
            if (UInstancedStaticMeshComponent* Broken=CreateBatch(bHookNear?TEXT("SM_Dead_Snag_Hook_01"):TEXT("SM_Dead_Snag_Broken_01"),BrokenVisual,nullptr,false,false,true))''')
cpp=patch(cpp,'                BrokenCount=BrokenSnags.Num();','''#if !UE_BUILD_SHIPPING
                if (bHookQA)
                {
                    HookActualCount=Broken->GetInstanceCount(); HookActualMesh=GetNameSafe(Broken->GetStaticMesh());
                    TArray<FTransform> Actual; for(int32 I=0;I<HookActualCount;++I){FTransform T;if(Broken->GetInstanceTransform(I,T,false)){Actual.Add(T);}}
                    HookBatchCRC=RavenHookTransformCRC(Actual);
                    bHookActualNoCollision=Broken->GetCollisionEnabled()==ECollisionEnabled::NoCollision;
                }
#endif
                BrokenCount=BrokenSnags.Num();''')
cpp=patch(cpp,'    if(FParse::Param(FCommandLine::Get(),TEXT("RavenBrokenSnagCheck")))\n        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_BROKEN_SNAG_NEAR old=%d broken=%d total=%d variant=%d"),SnagTotal-BrokenCount,BrokenCount,SnagTotal,StreamBrokenSnag?1:0);','''    if(FParse::Param(FCommandLine::Get(),TEXT("RavenBrokenSnagCheck")))
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_BROKEN_SNAG_NEAR old=%d broken=%d total=%d variant=%d"),SnagTotal-BrokenCount,BrokenCount,SnagTotal,StreamBrokenSnag?1:0);
    if(bHookQA) UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_HOOK_SNAG_NEAR seed=%d eligible=%d old=%d broken=%d hook=%d total=%d actual=%d asset=%s noCollision=%d sourceCRC=%08x proxyCRC=%08x actualBatchCRC=%08x"),Rng.GetInitialSeed(),RavenHookNear(Rng.GetInitialSeed())?1:0,SnagTotal-BrokenCount,bHookNear?0:BrokenCount,bHookNear?BrokenCount:0,SnagTotal,HookActualCount,*HookActualMesh,bHookActualNoCollision?1:0,HookBeforeCRC,HookProxyCRC,HookBatchCRC);''')
cpp=patch(cpp,'''            Install(bBroken?StreamBrokenSnag.Get():StreamTrees[I].Get(),Species[I],false,false);
#if !UE_BUILD_SHIPPING
            if (I==5 && !Species[I].IsEmpty() && FParse::Param(FCommandLine::Get(),TEXT("RavenBrokenSnagCheck")))''','''            const bool bHook=bBroken && StreamHookSnag && RavenHookTile(MapSeed,Key);
#if !UE_BUILD_SHIPPING
            const int32 HookPartsBefore=Tile.Parts.Num();
#endif
            UStaticMesh* Visual=bHook?StreamHookSnag.Get():bBroken?StreamBrokenSnag.Get():StreamTrees[I].Get();
            Install(Visual,Species[I],false,false);
#if !UE_BUILD_SHIPPING
            if(I==5 && !Species[I].IsEmpty() && FParse::Param(FCommandLine::Get(),TEXT("RavenHookSnagCheck")))
            {
                UInstancedStaticMeshComponent* Actual=Tile.Parts.Num()==HookPartsBefore+1?Cast<UInstancedStaticMeshComponent>(Tile.Parts.Last().Get()):nullptr;
                TArray<FTransform> ActualTransforms;
                if(Actual){for(int32 Instance=0;Instance<Actual->GetInstanceCount();++Instance){FTransform T;if(Actual->GetInstanceTransform(Instance,T,false)){ActualTransforms.Add(T);}}}
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_HOOK_SNAG_TILE tile=%d,%d eligible=%d old=%d broken=%d hook=%d total=%d actual=%d asset=%s noCollision=%d partsDelta=%d sourceCRC=%08x proxyCRC=%08x actualRead=%d actualBatchCRC=%08x pointerMatch=%d"),Key.X,Key.Y,bBroken&&RavenHookTile(MapSeed,Key)?1:0,bBroken?0:Species[I].Num(),bBroken&&!bHook?Species[I].Num():0,bHook?Species[I].Num():0,Species[I].Num(),Actual?Actual->GetInstanceCount():0,Actual?*GetNameSafe(Actual->GetStaticMesh()):TEXT("none"),Actual&&Actual->GetCollisionEnabled()==ECollisionEnabled::NoCollision?1:0,Tile.Parts.Num()-HookPartsBefore,RavenHookTransformCRC(Species[I]),RavenHookTransformCRC(Trunks),ActualTransforms.Num(),RavenHookTransformCRC(ActualTransforms),Actual&&Actual->GetStaticMesh()==Visual?1:0);
            }
            if (I==5 && !Species[I].IsEmpty() && FParse::Param(FCommandLine::Get(),TEXT("RavenBrokenSnagCheck")))''')
# Capture 8 context is unique; retain original AU camera and diagnostic whenever BN check isn't requested.
cpp=patch(cpp,'''            else if (CaptureKind == 8)
            {
                TInlineComponentArray<UInstancedStaticMeshComponent*> Batches(this);''','''            else if (CaptureKind == 8)
            {
                const bool bHookCapture=FParse::Param(FCommandLine::Get(),TEXT("RavenHookSnagCheck"));
                const bool bHookControl=FParse::Param(FCommandLine::Get(),TEXT("RavenNoHookSnag"));
                if(bHookCapture && (!RavenHookNear(UsedSeed)||Rng.GetInitialSeed()!=UsedSeed||!StreamBrokenSnag||UseReferenceBaseline()||(!bHookControl&&!StreamHookSnag)||!FPackageName::DoesPackageExist(TEXT("/Game/Ravenwood/ReferenceArt/DeadSnags/SM_Dead_Snag_Hook_01"))))
                { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_HOOK_SNAG_CAPTURE preflight failed"));PC->ConsoleCommand(TEXT("quit"));return; }
                const FString HookExpected=bHookControl?TEXT("SM_Dead_Snag_Broken_01"):TEXT("SM_Dead_Snag_Hook_01");
                UStaticMesh* HookExpectedMesh=bHookControl?StreamBrokenSnag.Get():StreamHookSnag.Get();
                TInlineComponentArray<UInstancedStaticMeshComponent*> Batches(this);''')
cpp=patch(cpp,'''                    if(Name!=TEXT("SM_Dead_Snag_01")&&Name!=TEXT("SM_Dead_Snag_Broken_01")){continue;}''','''                    if(Name!=TEXT("SM_Dead_Snag_01")&&Name!=TEXT("SM_Dead_Snag_Broken_01")&&Name!=TEXT("SM_Dead_Snag_Hook_01")){continue;}
                    if(bHookCapture && (Name!=HookExpected||Batch->GetStaticMesh()!=HookExpectedMesh)){continue;}''')
cpp=patch(cpp,'''                constexpr double EyeDistance=1380.0;''','''                constexpr double EyeDistance=1380.0;
                double HookChosenAspect=0.0;''')
cpp=patch(cpp,'''                        const FVector2D Eye=Center+Dir*EyeDistance;
                        if(IsReliefTile(Eye)||TreeSpots.ContainsByPredicate([&](const FVector2D& V){return (V-Eye).SizeSquared()<FMath::Square(105.0);})){continue;}''','''                        const FVector HookAxis=T.GetUnitAxis(EAxis::X);
                        const double HookAspect=FMath::Abs(FVector2D::DotProduct(Dir,FVector2D(HookAxis.X,HookAxis.Y).GetSafeNormal()));
                        if(bHookCapture && HookAspect>0.50){continue;}
                        const FVector2D Eye=Center+Dir*EyeDistance;
                        if(IsReliefTile(Eye)||TreeSpots.ContainsByPredicate([&](const FVector2D& V){return (V-Eye).SizeSquared()<FMath::Square(105.0);})){continue;}''')
cpp=patch(cpp,'''                        if(Score>ScoreBest){ScoreBest=Score;Goal=Center;Best=Eye;CrownAimLocalZ=P.Z+840.0*T.GetScale3D().Z;}''','''                        if(Score>ScoreBest){ScoreBest=Score;Goal=Center;Best=Eye;CrownAimLocalZ=P.Z+840.0*T.GetScale3D().Z;HookChosenAspect=HookAspect;}''')
cpp=patch(cpp,'''                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SNAG_CAPTURE candidates=%d target=%s eye=%s aimZ=%.2f score=%.2f"),Snags.Num(),*Goal.ToString(),*Best.ToString(),CrownAimLocalZ,ScoreBest);''','''                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SNAG_CAPTURE candidates=%d target=%s eye=%s aimZ=%.2f score=%.2f"),Snags.Num(),*Goal.ToString(),*Best.ToString(),CrownAimLocalZ,ScoreBest);
                if(bHookCapture)
                {
                    int32 Matches=0; FString ActualAsset; bool bExpectedPointer=false;
                    for(UInstancedStaticMeshComponent* Batch:Batches)
                    {
                        if(!Batch||!Batch->IsRegistered()||!Batch->GetStaticMesh()||Batch->GetCollisionEnabled()!=ECollisionEnabled::NoCollision){continue;}
                        const FString Name=Batch->GetStaticMesh()->GetName();
                        if(Name!=TEXT("SM_Dead_Snag_01")&&Name!=TEXT("SM_Dead_Snag_Broken_01")&&Name!=TEXT("SM_Dead_Snag_Hook_01")){continue;}
                        for(int32 I=0;I<Batch->GetInstanceCount();++I){FTransform T;if(!Batch->GetInstanceTransform(I,T,true)){continue;}const FVector P=T.GetLocation()-GetActorLocation();if(FVector2D(P.X,P.Y).Equals(Goal,0.5)){++Matches;ActualAsset=Name;bExpectedPointer=Batch->GetStaticMesh()==HookExpectedMesh;}}
                    }
                    if(Matches!=1||ActualAsset!=HookExpected||!bExpectedPointer){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_HOOK_SNAG_CAPTURE mismatch matches=%d asset=%s expected=%s"),Matches,*ActualAsset,*HookExpected);PC->ConsoleCommand(TEXT("quit"));return;}
                    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_HOOK_SNAG_CAPTURE control=%d seed=%d asset=%s matches=%d pointerMatch=1 broadsideDot=%.4f target=%s eye=%s"),bHookControl?1:0,UsedSeed,*ActualAsset,Matches,HookChosenAspect,*Goal.ToString(),*Best.ToString());
                }''')
new={'ForestGenerator.cpp':cpp,'ForestGenerator.h':h}
# Rng behavior and base initial/stream transform callsites untouched.
for n in PIN:
 assert new[n].count(b'\r\n')>=base[n].count(b'\r\n')
assert cpp.count(b'Rng.FRand')==base['ForestGenerator.cpp'].count(b'Rng.FRand')
assert cpp.count(b'Local.FRand')==base['ForestGenerator.cpp'].count(b'Local.FRand')
assert cpp.count(b'NewObject<')==base['ForestGenerator.cpp'].count(b'NewObject<')
assert cpp.count(b'CreateBatch(')==base['ForestGenerator.cpp'].count(b'CreateBatch(')
assert cpp.count(b'Install(')==base['ForestGenerator.cpp'].count(b'Install(')
out.mkdir()
manifest={'baseCommit':'b7d839d6130cd2c1e3d7e15b9bf504a785a527a3','baseTree':'3065bf02a5d5d9caede7211e020b27b00a23add9','source':{},'selectedNearSeedHashModulo100':{'314159':8,'271828':16},'noAddedCreateBatchOrInstallCalls':True}
for n in PIN:
 (out/n).write_bytes(new[n]); manifest['source'][n]={'baseSHA256':sha(base[n]),'candidateSHA256':sha(new[n])}
 (P/(n+'.V2.diff')).write_text(''.join(difflib.unified_diff(base[n].decode('utf-8-sig').splitlines(True),new[n].decode('utf-8-sig').splitlines(True),fromfile='base/'+n,tofile='BN/'+n)),encoding='utf-8')
(P/'RuntimeManifestV2.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
print(json.dumps(manifest,indent=2))
