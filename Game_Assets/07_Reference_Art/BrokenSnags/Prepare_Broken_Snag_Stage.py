"""Prepare, NEVER apply, the narrow broken-snag C++ stage from the current source.
Run after mushroom candidate is accepted (RavenCapture 7 used by mushrooms).
Writes two new source copies in a chosen output folder; production Source unchanged.
"""
import argparse,difflib,hashlib,json
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('--project',type=Path,required=True)
p.add_argument('--out',type=Path,required=True)
a=p.parse_args()
source=a.project/'Source'/'Bear_or_man'
assert source.is_dir() and a.project.resolve() in a.out.resolve().parents
assert (a.project/'Saved').resolve() in a.out.resolve().parents
def patch(text,old,new):
    count=text.count(old)
    assert count==1,('expected exactly one anchor',count,old[:150])
    return text.replace(old,new,1)
names=('ForestGenerator.cpp','ForestGenerator.h')
raw={n:(source/n).read_bytes() for n in names}
# Preserve UTF-8 BOM if source uses one, and normalize newline for verified anchor edits.
crlf={n:b'\r\n' in raw[n] for n in names}
bom={n:raw[n].startswith(b'\xef\xbb\xbf') for n in names}
txt={n:raw[n].decode('utf-8-sig').replace('\r\n','\n') for n in names}
cpp=txt[names[0]]; h=txt[names[1]]
h=patch(h,'''    TObjectPtr<UStaticMesh> StreamCollision;''','''    TObjectPtr<UStaticMesh> StreamCollision;
    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> StreamBrokenSnag;''')
cpp=patch(cpp,'''    UStaticMesh* LoadForestLandmark(bool bLookout)''','''    // A mortality patch changes only the visual mesh of already chosen dead snags.
    // Tile-local deterministic hash, not the forest, root, brush or encounter RNG.
    bool RavenBrokenSnagPatch(const FVector2D& P, int32 Seed)
    {
        const FIntPoint Cell(FMath::FloorToInt(P.X/StreamTileSize), FMath::FloorToInt(P.Y/StreamTileSize));
        const FVector2D Center((Cell.X+0.5)*StreamTileSize,(Cell.Y+0.5)*StreamTileSize);
        const double Phase=static_cast<double>(Seed%997)*0.0083;
        const double Chance=FMath::Clamp(0.43+0.22*FMath::PerlinNoise2D(Center/4800.0+FVector2D(Phase,23.1)),0.30,0.58);
        FRandomStream Choice(static_cast<int32>(HashCombineFast(static_cast<uint32>(Seed)^0xb79f2a13u,GetTypeHash(Cell))));
        return Choice.FRand()<Chance;
    }

    UStaticMesh* LoadForestLandmark(bool bLookout)''')
cpp=patch(cpp,'''    const bool bReferenceLook = !UseReferenceBaseline();
    FRandomStream RootRng''','''    const bool bReferenceLook = !UseReferenceBaseline();
    StreamBrokenSnag=nullptr;
    if (bReferenceLook && !FParse::Param(FCommandLine::Get(),TEXT("RavenNoBrokenSnag")))
    {
        const FString Package=TEXT("/Game/Ravenwood/ReferenceArt/DeadSnags/SM_Dead_Snag_Broken_01");
        if (FPackageName::DoesPackageExist(Package))
        {
            StreamBrokenSnag=LoadObject<UStaticMesh>(nullptr,*(Package+TEXT(".SM_Dead_Snag_Broken_01")));
        }
    }
    FRandomStream RootRng''')
cpp=patch(cpp,'''\tPlantArea(0.0f, ForestRadius, 345.0f);
    for (int32 Index = 0; Index < UE_ARRAY_COUNT(Specs); ++Index)''','''\tPlantArea(0.0f, ForestRadius, 345.0f);
    // Keep tree records, transforms, proxy geometry and all RNG consumption unchanged.
    // At most one extra near HISM, with existing snag transforms only.
    int32 BrokenCount=0;
    constexpr int32 DeadSpec=UE_ARRAY_COUNT(Specs)-1;
    const int32 SnagTotal=InitialSpecies[DeadSpec].Num();
    if (StreamBrokenSnag && Ravenwood[DeadSpec] && SnagTotal>0)
    {
        TArray<FTransform> OldSnags, BrokenSnags;
        for (const FTransform& T:InitialSpecies[DeadSpec])
        {
            const FVector P=T.GetLocation();
            (RavenBrokenSnagPatch(FVector2D(P.X,P.Y),Rng.GetInitialSeed())?BrokenSnags:OldSnags).Add(T);
        }
        if (!BrokenSnags.IsEmpty())
        {
            if (UInstancedStaticMeshComponent* Broken=CreateBatch(TEXT("SM_Dead_Snag_Broken_01"),StreamBrokenSnag,nullptr,false,false,true))
            {
                Broken->SetCullDistances(5500,7700);
                Broken->SetCanEverAffectNavigation(false);
                Broken->AddInstances(BrokenSnags,false,false,false);
                if (auto* Hierarchy=Cast<UHierarchicalInstancedStaticMeshComponent>(Broken))
                {
                    Hierarchy->bAutoRebuildTreeOnInstanceChanges=true;
                    Hierarchy->BuildTreeIfOutdated(true,true);
                }
                BrokenCount=BrokenSnags.Num();
                InitialSpecies[DeadSpec]=MoveTemp(OldSnags);
            }
        }
    }
#if !UE_BUILD_SHIPPING
    if(FParse::Param(FCommandLine::Get(),TEXT("RavenBrokenSnagCheck")))
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_BROKEN_SNAG_NEAR old=%d broken=%d total=%d variant=%d"),SnagTotal-BrokenCount,BrokenCount,SnagTotal,StreamBrokenSnag?1:0);
#endif
    for (int32 Index = 0; Index < UE_ARRAY_COUNT(Specs); ++Index)''')
cpp=patch(cpp,'''        if (StreamTrees.IsValidIndex(I)) { Install(StreamTrees[I], Species[I], false, false); }''','''        if (StreamTrees.IsValidIndex(I))
        {
            // Use one existing draw batch per tree species per stream tile; select
            // alternative only AFTER landmark filters, so no additional trees.
            const bool bBroken=I==5 && StreamBrokenSnag && RavenBrokenSnagPatch((Low+High)*0.5,MapSeed);
            Install(bBroken?StreamBrokenSnag.Get():StreamTrees[I].Get(),Species[I],false,false);
#if !UE_BUILD_SHIPPING
            if (I==5 && !Species[I].IsEmpty() && FParse::Param(FCommandLine::Get(),TEXT("RavenBrokenSnagCheck")))
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_BROKEN_SNAG_TILE tile=%d,%d old=%d broken=%d total=%d"),Key.X,Key.Y,bBroken?0:Species[I].Num(),bBroken?Species[I].Num():0,Species[I].Num());
#endif
        }''')
# Opt-in actual generated tree camera. The same candidate locations are scored
# regardless of whether the variant mesh is loaded, so A/B poses match.
cpp=patch(cpp,'''CaptureKind >= 0 && CaptureKind < 8)''','''CaptureKind >= 0 && CaptureKind < 9)''')
cpp=patch(cpp,'''            else if (CaptureKind == 5)
            {
                // Diagnostic only: a real spruce-02 instance''','''            else if (CaptureKind == 8)
            {
                TInlineComponentArray<UInstancedStaticMeshComponent*> Batches(this);
                TArray<FTransform> Snags;
                for (UInstancedStaticMeshComponent* Batch:Batches)
                {
                    if(!Batch||!Batch->GetStaticMesh()){continue;}
                    const FString Name=Batch->GetStaticMesh()->GetName();
                    if(Name!=TEXT("SM_Dead_Snag_01")&&Name!=TEXT("SM_Dead_Snag_Broken_01")){continue;}
                    for(int32 I=0;I<Batch->GetInstanceCount();++I)
                    {
                        FTransform T;
                        if(Batch->GetInstanceTransform(I,T,true))
                        {
                            const FVector Local=T.GetLocation()-GetActorLocation();
                            const FVector2D P(Local.X,Local.Y);
                            if(RavenBrokenSnagPatch(P,UsedSeed)&&P.SizeSquared()<FMath::Square(3300.0)&&P.SizeSquared()>FMath::Square(600.0)){Snags.Add(T);}
                        }
                    }
                }
                // Independent of geometry and instance insertion order, for exact poses.
                Snags.Sort([](const FTransform& A,const FTransform& B)
                {
                    const FVector X=A.GetLocation(),Y=B.GetLocation();
                    return X.X!=Y.X?X.X<Y.X:X.Y<Y.Y;
                });
                double ScoreBest=-1.e20;
                constexpr double EyeDistance=1380.0;
                for(const FTransform& T:Snags)
                {
                    const FVector P=T.GetLocation()-GetActorLocation();
                    const FVector2D Center(P.X,P.Y);
                    for(int32 I=0;I<24;++I)
                    {
                        const double Angle=I*2.0*PI/24.0;
                        const FVector2D Dir(FMath::Cos(Angle),FMath::Sin(Angle));
                        const FVector2D Eye=Center+Dir*EyeDistance;
                        if(IsReliefTile(Eye)||TreeSpots.ContainsByPredicate([&](const FVector2D& V){return (V-Eye).SizeSquared()<FMath::Square(105.0);})){continue;}
                        double Clearance=500.0;
                        for(const FVector2D& Tree:TreeSpots)
                        {
                            if((Tree-Center).SizeSquared()<FMath::Square(80.0)){continue;}
                            const FVector2D D=Tree-Eye;
                            if(D.SizeSquared()>FMath::Square(EyeDistance+600.0)){continue;}
                            const double Along=FMath::Clamp(FVector2D::DotProduct(D,-Dir),0.0,EyeDistance);
                            Clearance=FMath::Min(Clearance,(D+Dir*Along).Size());
                        }
                        const double Score=Clearance-0.045*Center.Size()-0.15*FMath::Abs(GroundHeightAt(Eye)-GroundHeightAt(Center));
                        if(Score>ScoreBest){ScoreBest=Score;Goal=Center;Best=Eye;CrownAimLocalZ=P.Z+840.0*T.GetScale3D().Z;}
                    }
                }
                if(ScoreBest<=-1.e19){UE_LOG(LogTemp,Warning,TEXT("RAVENWOOD_SNAG_CAPTURE missing candidates=%d"),Snags.Num());PC->ConsoleCommand(TEXT("quit"));return;}
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SNAG_CAPTURE candidates=%d target=%s eye=%s aimZ=%.2f score=%.2f"),Snags.Num(),*Goal.ToString(),*Best.ToString(),CrownAimLocalZ,ScoreBest);
            }
            else if (CaptureKind == 5)
            {
                // Diagnostic only: a real spruce-02 instance''')
cpp=patch(cpp,'''            if (CaptureKind==5)
            {
                const double DeltaZ=GetActorLocation().Z+CrownAimLocalZ-(Place.Z+60.0);
                Rotation.Pitch=FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(DeltaZ,Facing.Size())),25.0,60.0);
            }''','''            if (CaptureKind==5 || CaptureKind==8)
            {
                const double DeltaZ=GetActorLocation().Z+CrownAimLocalZ-(Place.Z+60.0);
                Rotation.Pitch=FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(DeltaZ,Facing.Size())),CaptureKind==8?15.0:25.0,60.0);
            }''')
# Mechanical checks: no duplicated anchors, no changes to legacy population or RNG.
assert cpp.count('RavenBrokenSnagPatch(')==4
assert cpp.count('RAVENWOOD_BROKEN_SNAG_NEAR')==1
assert cpp.count('RAVENWOOD_BROKEN_SNAG_TILE')==1
assert cpp.count('RAVENWOOD_SNAG_CAPTURE')==2
assert cpp.count('PlantArea(0.0f, ForestRadius, 345.0f);')==1
assert cpp.count('InitialTrunks.Emplace(')==txt[names[0]].count('InitialTrunks.Emplace(')
assert cpp.count('Local.FRand()')==txt[names[0]].count('Local.FRand()')
assert cpp.count('Rng.FRand()')==txt[names[0]].count('Rng.FRand()')
a.out.mkdir(parents=True,exist_ok=False)
record={}
for n,t in zip(names,(cpp,h)):
    # Preserve pre-existing mixed line endings exactly on unchanged lines.
    original_lines=raw[n].decode('utf-8-sig').splitlines(keepends=True)
    old_lines=txt[n].splitlines(keepends=True)
    new_lines=t.splitlines(keepends=True)
    assert len(original_lines)==len(old_lines)
    output=[]
    seq=difflib.SequenceMatcher(None,old_lines,new_lines,autojunk=False)
    for tag,i,j,k,l in seq.get_opcodes():
        if tag=='equal':
            output.extend(original_lines[i:j])
        elif tag in ('insert','replace'):
            neighbor=original_lines[i] if i<len(original_lines) else original_lines[-1]
            ending='\r\n' if neighbor.endswith('\r\n') else '\n'
            for line in new_lines[k:l]:
                output.append(line[:-1]+ending if line.endswith('\n') else line)
    enc=''.join(output).encode('utf-8-sig' if bom[n] else 'utf-8')
    (a.out/n).write_bytes(enc)
    record[n]={'original_sha256':hashlib.sha256(raw[n]).hexdigest(),'candidate_sha256':hashlib.sha256(enc).hexdigest()}
    diff=''.join(difflib.unified_diff(txt[n].splitlines(True),t.splitlines(True),fromfile='a/Source/Bear_or_man/'+n,tofile='b/Source/Bear_or_man/'+n))
    (a.out/(n+'.diff')).write_text(diff,encoding='utf-8')
(a.out/'source_hashes.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
print(json.dumps(record,indent=2))
