"""Prepare BA compile candidate, no live writes. Only replaces existing fern placements."""
from pathlib import Path
import hashlib,difflib,json,subprocess
root=Path(r'G:\Bear_or_man_UE59'); P=Path(__file__).parent
p=root/'Source/Bear_or_man/ForestGenerator.cpp'; h=root/'Source/Bear_or_man/ForestGenerator.h'
raw=p.read_bytes();s=raw.decode('utf-8-sig').replace('\r\n','\n');orig=s

def one(a,b):
 global s
 assert s.count(a)==1,(a[:120],s.count(a));s=s.replace(a,b)
one('    // Four renewable patches instead of the starting map\'s four radial wedges.', '''    // Visual only: rare naturally senescent fern patches, no layout RNG draws.
    bool RavenSenescentFernNear(const FVector2D& P,int32 Seed)
    {
        if (HabitatAt(P,Seed)==ERavenwoodHabitat::WetHollow) { return false; }
        const FIntPoint Cell(FMath::FloorToInt(P.X/400.0),FMath::FloorToInt(P.Y/400.0));
        const uint32 H=HashCombineFast(static_cast<uint32>(Seed)^0x318dcb91u,GetTypeHash(Cell));
        return H%100u<37u;
    }

    UStaticMesh* LoadSenescentFern()
    {
        if (FParse::Param(FCommandLine::Get(),TEXT("RavenNoSenescentFern"))||FParse::Param(FCommandLine::Get(),TEXT("RavenBaseline"))) { return nullptr; }
        const FString Package=TEXT("/Game/Ravenwood/ReferenceArt/SenescentFern/SM_Raven_SenescentFern_01");
        if (!FPackageName::DoesPackageExist(Package)) { return nullptr; }
        return LoadObject<UStaticMesh>(nullptr,*(Package+TEXT(".SM_Raven_SenescentFern_01")));
    }

    // Four renewable patches instead of the starting map's four radial wedges.''')
one('    StreamFern = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Ravenwood/ScanProps/Meshes/SM_Scan_Fern_02.SM_Scan_Fern_02"));', '''    StreamFern = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Ravenwood/ScanProps/Meshes/SM_Scan_Fern_02.SM_Scan_Fern_02"));
    StreamSenescentFern = LoadSenescentFern();''')
one('    Install(StreamFern, Ferns, false, true);','''    // Whole rare dry tile uses a single existing batch; no added stream component.
    const bool bDryFern=StreamSenescentFern && BrushZone!=ERavenwoodHabitat::WetHollow && !Bank.bPresent &&
        HashCombineFast(static_cast<uint32>(MapSeed)^0x77fed0cdu,GetTypeHash(Key))%100u<19u;
    Install(bDryFern?StreamSenescentFern.Get():StreamFern.Get(), Ferns, false, true);
#if !UE_BUILD_SHIPPING
    if (!Ferns.IsEmpty()&&FParse::Param(FCommandLine::Get(),TEXT("RavenSenescentFernCheck")))
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SENESCENT_TILE tile=%d,%d original=%d dry=%d total=%d"),Key.X,Key.Y,bDryFern?0:Ferns.Num(),bDryFern?Ferns.Num():0,Ferns.Num());
#endif''')
# actual wet-pocket type name and presence guard checked before staging (bPresent is exact existing member)
assert 'Bank.bPresent' in orig
one('''    for (int32 I = 0; I < UE_ARRAY_COUNT(MossStone); ++I)
    {''','''    UInstancedStaticMeshComponent* DryFernBatch=CreateBatch(TEXT("RavenSenescentFern"),LoadSenescentFern(),nullptr,false,false,!UseReferenceBaseline());
    if (DryFernBatch) { DryFernBatch->SetCullDistances(2800,4400); }
    int32 SenescentCount=0;
    const auto AddFern=[&](int32 Index,const FTransform& T)
    {
        const FVector L=T.GetLocation();
        if (Index==1 && DryFernBatch && RavenSenescentFernNear(FVector2D(L.X,L.Y),Rng.GetInitialSeed()))
        { DryFernBatch->AddInstance(T); ++SenescentCount; }
        else if (FernBatch[Index]) { FernBatch[Index]->AddInstance(T); }
    };
    for (int32 I = 0; I < UE_ARRAY_COUNT(MossStone); ++I)
    {''')
one('                FernBatch[Fern]->AddInstance(T);','                AddFern(Fern,T);')
one('                    FernBatch[Fern]->AddInstance(Low);','                    AddFern(Fern,Low);')
one('''            FernBatch[Fern]->AddInstance(FTransform(FRotator(0.0f, TallBrush.FRandRange(0, 360), 0.0f),
                FVector(Q.X, Q.Y, GroundHeightAt(Q) - 1.5), FVector(TallBrush.FRandRange(0.54f, 1.12f))));''','''            AddFern(Fern,FTransform(FRotator(0.0f, TallBrush.FRandRange(0, 360), 0.0f),
                FVector(Q.X, Q.Y, GroundHeightAt(Q) - 1.5), FVector(TallBrush.FRandRange(0.54f, 1.12f))));''')
# The moist loop can cross a habitat boundary; apply the same predicate so
# control/candidate capture selection remains exactly identical. Wet sites fail it.
one('''        FernBatch[Pick]->AddInstance(FTransform(FRotator(0, Rng.FRandRange(0, 360), 0),
            FVector(Pos.X, Pos.Y, GroundHeightAt(Pos) - 1.0f), FVector(Rng.FRandRange(0.64f, 1.19f))));''','''        AddFern(Pick,FTransform(FRotator(0, Rng.FRandRange(0, 360), 0),
            FVector(Pos.X, Pos.Y, GroundHeightAt(Pos) - 1.0f), FVector(Rng.FRandRange(0.64f, 1.19f))));''')
one('    int32 DeadfallCount = 0;','''#if !UE_BUILD_SHIPPING
    if (FParse::Param(FCommandLine::Get(),TEXT("RavenSenescentFernCheck")))
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SENESCENT_NEAR dry=%d healthy02=%d total02=%d loaded=%d seed=%d"),SenescentCount,FernBatch[1]?FernBatch[1]->GetInstanceCount():0,SenescentCount+(FernBatch[1]?FernBatch[1]->GetInstanceCount():0),DryFernBatch?1:0,Rng.GetInitialSeed());
#endif
    int32 DeadfallCount = 0;''')
one('CaptureKind >= 0 && CaptureKind < 11','CaptureKind >= 0 && CaptureKind < 12')
one('''            APawn* Player = PC ? PC->GetPawn() : nullptr;
            if (!Player) { return; }
            UInventoryComponent* Inventory = Player->FindComponentByClass<UInventoryComponent>();
            if (!Inventory) { return; }''','''            APawn* Player = PC ? PC->GetPawn() : nullptr;
            if (!Player) { if(CaptureKind==11){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE missing pawn"));if(PC){PC->ConsoleCommand(TEXT("quit"));}} return; }
            UInventoryComponent* Inventory = Player->FindComponentByClass<UInventoryComponent>();
            if (!Inventory) { if(CaptureKind==11){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE missing inventory"));PC->ConsoleCommand(TEXT("quit"));} return; }''')
one('''            if (!Flashlight) { return; }
            FVector2D Goal;''','''            if (!Flashlight) { if(CaptureKind==11){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE missing flashlight"));PC->ConsoleCommand(TEXT("quit"));} return; }
            FVector2D Goal;''')
one('''            else if (CaptureKind==10)
            {''','''            else if (CaptureKind==11)
            {
                const bool bControl=FParse::Param(FCommandLine::Get(),TEXT("RavenNoSenescentFern"));
                if (UseReferenceBaseline()||Rng.GetInitialSeed()!=UsedSeed||!FPackageName::DoesPackageExist(TEXT("/Game/Ravenwood/ReferenceArt/SenescentFern/SM_Raven_SenescentFern_01")))
                { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE preflight failed seed=%d actual=%d assetMissingOrBaseline=1"),UsedSeed,Rng.GetInitialSeed());PC->ConsoleCommand(TEXT("quit"));return; }
                // Pose selected from actual near fern02 or alternate instances only;
                // original and alternate share exact root transforms and collision.
                TInlineComponentArray<UInstancedStaticMeshComponent*> Batches(this);
                TArray<FTransform> Plants;
                for (UInstancedStaticMeshComponent* Batch:Batches)
                {
                    if (!Batch || !Batch->GetStaticMesh() ||
                        (Batch->GetFName()!=FName(TEXT("SM_Scan_Fern_02"))&&Batch->GetFName()!=FName(TEXT("RavenSenescentFern")))) { continue; }
                    for (int32 I=0;I<Batch->GetInstanceCount();++I)
                    {
                        FTransform T;
                        if (!Batch->GetInstanceTransform(I,T,false)) { continue; }
                        const FVector L=T.GetLocation();const FVector2D P(L.X,L.Y);
                        if (P.SizeSquared()>FMath::Square(500.0)&&P.SizeSquared()<FMath::Square(3500.0)&&RavenSenescentFernNear(P,UsedSeed)) { Plants.Add(T); }
                    }
                }
                Plants.Sort([](const FTransform& A,const FTransform& B){const FVector X=A.GetLocation(),Y=B.GetLocation();return X.X!=Y.X?X.X<Y.X:X.Y<Y.Y;});
                double ScoreBest=-1.e20;
                for (const FTransform& T:Plants)
                {
                    const FVector L=T.GetLocation();const FVector2D P(L.X,L.Y);
                    for (int32 I=0;I<16;++I)
                    {
                        const double A=I*PI/8.0;const FVector2D Dir(FMath::Cos(A),FMath::Sin(A));
                        const FVector2D Eye=P+Dir*240.0;
                        if (IsReliefTile(Eye)||TreeSpots.ContainsByPredicate([&](const FVector2D& V){return (V-Eye).SizeSquared()<FMath::Square(100.0);})) { continue; }
                        FCollisionQueryParams Sight;Sight.AddIgnoredActor(Player);FHitResult Hit;
                        const FVector From=GetActorLocation()+FVector(Eye.X,Eye.Y,GroundHeightAt(Eye)+155.0);
                        const FVector To=GetActorLocation()+FVector(P.X,P.Y,GroundHeightAt(P)+34.0);
                        if (GetWorld()->LineTraceSingleByChannel(Hit,From,To,ECC_Pawn,Sight)) { continue; }
                        double Clearance=300.0;
                        for (const FVector2D& Tree:TreeSpots)
                        {
                            const FVector2D D=Tree-Eye;const double Ahead=FMath::Clamp(FVector2D::DotProduct(D,-Dir),0.0,240.0);
                            if (D.SizeSquared()<FMath::Square(600.0)) { Clearance=FMath::Min(Clearance,(D+Dir*Ahead).Size()); }
                        }
                        const double Score=Clearance-0.045*P.Size()-0.20*FMath::Abs(GroundHeightAt(Eye)-GroundHeightAt(P))+50.0*T.GetScale3D().Z;
                        if (Score>ScoreBest) { ScoreBest=Score;Goal=P;Best=Eye; }
                    }
                }
                if (ScoreBest<=-1.e19) { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE no safe target candidates=%d"),Plants.Num());PC->ConsoleCommand(TEXT("quit"));return; }
                FString SelectedAsset;int32 Matches=0;
                for (UInstancedStaticMeshComponent* Batch:Batches)
                {
                    if (!Batch||!Batch->GetStaticMesh()||(Batch->GetFName()!=FName(TEXT("SM_Scan_Fern_02"))&&Batch->GetFName()!=FName(TEXT("RavenSenescentFern")))) { continue; }
                    for (int32 I=0;I<Batch->GetInstanceCount();++I)
                    {
                        FTransform T;if (!Batch->GetInstanceTransform(I,T,false)) { continue; }
                        const FVector L=T.GetLocation();if (FVector2D(L.X,L.Y).Equals(Goal,0.01)) { SelectedAsset=Batch->GetStaticMesh()->GetName();++Matches; }
                    }
                }
                if (Matches!=1 || SelectedAsset!=(bControl?TEXT("SM_Scan_Fern_02"):TEXT("SM_Raven_SenescentFern_01"))) { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE wrong asset matched=%d mode=%d asset=%s"),Matches,bControl?0:1,*SelectedAsset);PC->ConsoleCommand(TEXT("quit"));return; }
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SENESCENT_CAPTURE candidates=%d goal=%s eye=%s score=%.2f asset=%s"),Plants.Num(),*Goal.ToString(),*Best.ToString(),ScoreBest,*SelectedAsset);
            }
            else if (CaptureKind==10)
            {''')
one('''            if (CaptureKind==6)
            {
                const double DeltaZ=GetActorLocation().Z+GroundHeightAt(Goal)+20.0-(Place.Z+60.0);''','''            if (CaptureKind==11)
            {
                const double DeltaZ=GetActorLocation().Z+GroundHeightAt(Goal)+34.0-(Place.Z+60.0);
                Rotation.Pitch=FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(DeltaZ,Facing.Size())),-48.0,-12.0);
            }
            if (CaptureKind==6)
            {
                const double DeltaZ=GetActorLocation().Z+GroundHeightAt(Goal)+20.0-(Place.Z+60.0);''')
# Mixed-ending header: byte-exact insertion only.
hr=h.read_bytes(); anchor=b'TObjectPtr<UStaticMesh> StreamFern;'; assert hr.count(anchor)==1
pos=hr.index(anchor)+len(anchor); sep=b'\r\n' if hr[pos:pos+2]==b'\r\n' else b'\n'
newh=hr[:pos]+sep+b'    UPROPERTY(Transient)'+sep+b'    TObjectPtr<UStaticMesh> StreamSenescentFern;'+hr[pos:]
nl='\r\n' if b'\r\n' in raw else '\n'; result=s.replace('\n',nl).encode('utf-8');result=(b'\xef\xbb\xbf'+result) if raw.startswith(b'\xef\xbb\xbf') else result
stage=P/'Stage';stage.mkdir(exist_ok=True);(stage/p.name).write_bytes(result);(stage/h.name).write_bytes(newh)
(P/'ForestGenerator.diff').write_text(''.join(difflib.unified_diff(orig.splitlines(True),s.splitlines(True),fromfile='AZ/ForestGenerator.cpp',tofile='BA/ForestGenerator.cpp')),encoding='utf-8')
manifest={'base_commit':subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip(),'base_tree':subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD^{tree}'],text=True).strip(),'source':{p.name:{'base_sha256':hashlib.sha256(raw).hexdigest(),'candidate_sha256':hashlib.sha256(result).hexdigest()},h.name:{'base_sha256':hashlib.sha256(hr).hexdigest(),'candidate_sha256':hashlib.sha256(newh).hexdigest()}},'opt_out':'-RavenNoSenescentFern','capture':'-RavenCapture=11','check':'-RavenSenescentFernCheck'}
(P/'RuntimeManifest.json').write_text(json.dumps(manifest,indent=2));print(json.dumps(manifest,indent=2))
