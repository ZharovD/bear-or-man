"""Prepare full streamed visual variant in Saved only; run after successful V3 manual comparison."""
from pathlib import Path
import hashlib
D=Path(__file__).parent;R=next(p for p in D.parents if(p/'Bear_or_man.uproject').is_file());S=R/'Source/Bear_or_man';stage=D/'Stage_Near_ForestGenerator.cpp';header=S/'ForestGenerator.h';c=stage.read_bytes();h=header.read_bytes();assert hashlib.sha256(c).hexdigest()=='e289db146f8d46d3e5ef70a57c65df52f4179e4fc2e376177f44ae081d287c93' and hashlib.sha256(h).hexdigest()=='a95fcadec7c4768da76489a083c728fab45f70350d0c115b82167fc7c4ca4eb9'
def change(raw,replacements):
 s=raw.decode('utf-8-sig');newline='\r\n'if'\r\n'in s else'\n';s=s.replace('\r\n','\n')
 for old,new in replacements:assert s.count(old)==1,(old[:90],s.count(old));s=s.replace(old,new)
 return s.replace('\n',newline).encode('utf-8-sig'if raw.startswith(b'\xef\xbb\xbf')else'utf-8')
cpp=change(c,[('''return !UseReferenceBaseline() && FParse::Param(FCommandLine::Get(),TEXT("RavenDAJuvenileSpruce"));''','''return !UseReferenceBaseline() && !FParse::Param(FCommandLine::Get(),TEXT("RavenNoDAJuvenileSpruce"));'''),('''    StreamColdCampTrace = LoadColdCampTrace();''','''    StreamColdCampTrace = LoadColdCampTrace();
    StreamDAJuvenile = LoadRavenDAJuvenile();'''),('''    for (int32 Kind = 0; Kind < UE_ARRAY_COUNT(Shrubs); ++Kind)
    {
        if (StreamShrubs.IsValidIndex(Kind)) { Install(StreamShrubs[Kind], Shrubs[Kind], false, true); }
    }''','''    // DA streamed juvenile visual: replace at most one existing dry tall shrub per tile,
    // after original landmark filtering. Keep original Shrubs arrays for subsequent
    // clearance decisions, ground decor, and every layout RNG.
    const bool bDAStreamCheck=RavenDACheck();
    TArray<FTransform> DAStreamPlants;
    int32 DAStreamPlans=0,DAStreamSwaps=0,DAStreamTotal=0,DAStreamKept=0;
    uint32 DAStreamSourceCRC=0;
    for (int32 Kind = 0; Kind < UE_ARRAY_COUNT(Shrubs); ++Kind)
    {
        if (!StreamShrubs.IsValidIndex(Kind)||!StreamShrubs[Kind]) { continue; }
        UStaticMesh* Brush=StreamShrubs[Kind].Get();const auto& Original=Shrubs[Kind];
        DAStreamTotal+=Original.Num();
        if(bDAStreamCheck){DAStreamSourceCRC=HashCombineFast(DAStreamSourceCRC,RavenHookTransformCRC(Original));}
        if((!StreamDAJuvenile&&!bDAStreamCheck)||bLandmark||Bank.bPresent||DAStreamPlans>0||Original.IsEmpty())
        { Install(Brush,Original,false,true);DAStreamKept+=Original.Num();continue; }
        TArray<FTransform> Keep;Keep.Reserve(Original.Num());
        const double OldH=2.0*Brush->GetBounds().BoxExtent.Z;
        for(const FTransform& T:Original)
        {
            const FVector L=T.GetLocation();const FVector2D P=Low+FVector2D(L.X,L.Y);
            const float Height=static_cast<float>(T.GetScale3D().Z*OldH);
            const bool bPlan=DAStreamPlans==0&&!IsReliefTile(P)&&MeadowOpenness(P,MapSeed)<.19f&&RavenDASelect(P,MapSeed,DistantHabitatAt(P,MapSeed),Height,false);
            if(bPlan)
            {
                ++DAStreamPlans;
                if(StreamDAJuvenile)
                {
                    const float Shape=static_cast<float>(T.GetScale3D().X/FMath::Max(.001,T.GetScale3D().Y));
                    DAStreamPlants.Add(ForestBrushTransform(StreamDAJuvenile.Get(),FVector(L.X,L.Y,GroundHeightAt(P)),Height,T.Rotator().Yaw,Shape));
                    ++DAStreamSwaps;continue;
                }
            }
            Keep.Add(T);
        }
        Install(Brush,Keep,false,true);DAStreamKept+=Keep.Num();
    }
    const int32 DAStreamBefore=Tile.Parts.Num();
    if(!DAStreamPlants.IsEmpty()){Install(StreamDAJuvenile.Get(),DAStreamPlants,false,true);}
    if(bDAStreamCheck)
    {
        UInstancedStaticMeshComponent* Actual=Tile.Parts.Num()==DAStreamBefore+1?Cast<UInstancedStaticMeshComponent>(Tile.Parts.Last().Get()):nullptr;
        const bool bNoCollision=!Actual||Actual->GetCollisionEnabled()==ECollisionEnabled::NoCollision;
        const bool bAsset=!Actual||Actual->GetStaticMesh()==StreamDAJuvenile.Get();
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_DA_STREAM tile=%d,%d plans=%d swaps=%d sourceTotal=%d kept=%d actualNew=%d sourceCRC=%08x noCollision=%d assetOK=%d partsDelta=%d"),Key.X,Key.Y,DAStreamPlans,DAStreamSwaps,DAStreamTotal,DAStreamKept,Actual?Actual->GetInstanceCount():0,DAStreamSourceCRC,bNoCollision?1:0,bAsset?1:0,Tile.Parts.Num()-DAStreamBefore);
    }''')]);hh=change(h,[('''    TArray<TObjectPtr<UStaticMesh>> StreamShrubs;
    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> StreamDeadfall;''','''    TArray<TObjectPtr<UStaticMesh>> StreamShrubs;
    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> StreamDAJuvenile;
    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> StreamDeadfall;''')]);assert not(D/'Stage_Full_ForestGenerator.cpp').exists()and not(D/'Stage_Full_ForestGenerator.h').exists()and not(D/'Base_ForestGenerator.h').exists();(D/'Base_ForestGenerator.h').write_bytes(h);(D/'Stage_Full_ForestGenerator.cpp').write_bytes(cpp);(D/'Stage_Full_ForestGenerator.h').write_bytes(hh);print('DA_FULL_STAGE_ONLY',hashlib.sha256(cpp).hexdigest(),hashlib.sha256(hh).hexdigest())
