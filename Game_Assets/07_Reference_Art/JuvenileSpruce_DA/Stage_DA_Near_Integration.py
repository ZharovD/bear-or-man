"""Prepare near-only opt-in visual pilot; writes only Saved/DA_... stage files."""
from pathlib import Path
import hashlib
ROOT=next(p for p in Path(__file__).resolve().parents if (p/'Bear_or_man.uproject').is_file());D=Path(__file__).parent;p=ROOT/'Source/Bear_or_man/ForestGenerator.cpp';raw=p.read_bytes();assert hashlib.sha256(raw).hexdigest()=='210ab775b23d349d772170ff04d79ef1dce53c225d44c7e830dacb6ecc5683c3';s=raw.decode('utf-8-sig');newline='\r\n' if '\r\n' in s else '\n';s=s.replace('\r\n','\n')
def replace(old,new):
 global s
 assert s.count(old)==1,('anchor',old[:90],s.count(old));s=s.replace(old,new)
anchor='''    bool UseReferenceBaseline()
    {
        static const bool bBaseline = FParse::Param(FCommandLine::Get(), TEXT("RavenBaseline"));
        return bBaseline;
    }'''
replace(anchor,anchor+'''

    // DA cosmetic juvenile spruce pilot. Independent visual choice; no layout RNG draws.
    bool RavenDAEnabled()
    {
        return !UseReferenceBaseline() && FParse::Param(FCommandLine::Get(),TEXT("RavenDAJuvenileSpruce"));
    }
    bool RavenDACheck()
    {
#if !UE_BUILD_SHIPPING
        return FParse::Param(FCommandLine::Get(),TEXT("RavenDAJuvenileSpruceCheck"));
#else
        return false;
#endif
    }
    UStaticMesh* LoadRavenDAJuvenile()
    {
        if(!RavenDAEnabled()){return nullptr;}
        const FString Package=TEXT("/Game/Ravenwood/ReferenceArt/JuvenileSpruce_DA/SM_Raven_JuvenileSpruce_DA");
        if(!FPackageName::DoesPackageExist(Package)){return nullptr;}
        return LoadObject<UStaticMesh>(nullptr,*(Package+TEXT(".SM_Raven_JuvenileSpruce_DA")));
    }
    bool RavenDASelect(const FVector2D& P,int32 Seed,ERavenwoodHabitat Habitat,float Height,bool bBank)
    {
        if(bBank||Height<145.f||(Habitat!=ERavenwoodHabitat::SpruceThicket&&Habitat!=ERavenwoodHabitat::PineRidge)){return false;}
        const FIntPoint Cell(FMath::FloorToInt(P.X/50.0),FMath::FloorToInt(P.Y/50.0));
        return HashCombineFast(static_cast<uint32>(Seed)^0xb7e14329u,GetTypeHash(Cell))%100u<37u;
    }
    struct FRavenDARecord
    {
        FVector2D Center;
        FTransform Original;
        FTransform Rendered;
        TWeakObjectPtr<UInstancedStaticMeshComponent> Component;
        int32 Index=INDEX_NONE;
        float Height=0.f;
    };
    TArray<FRavenDARecord>& RavenDARecords(const AForestGenerator* Owner)
    {
        static TMap<const AForestGenerator*,TArray<FRavenDARecord>> Rows;
        return Rows.FindOrAdd(Owner);
    }
''')
replace('''            if (CaptureKind == 4)
            {
                // Capture an actually generated hazel, not a separately staged asset.''','''            if(CaptureKind==4&&RavenDACheck())
            {
                // Match the exact same planned dry tall-brush site regardless of which visual is used.
                const auto& Rows=RavenDARecords(this);double BestScore=-1.e20;int32 Pick=INDEX_NONE;
                for(int32 J=0;J<Rows.Num();++J)
                {
                    const auto& R=Rows[J];const FVector2D Center=R.Center;
                    if(Center.SizeSquared()>FMath::Square(4400.0)||!R.Component.IsValid()){continue;}
                    FTransform Actual;
                    if(!R.Component->GetInstanceTransform(R.Index,Actual,false)||!Actual.Equals(R.Rendered,0.01)||R.Component->GetCollisionEnabled()!=ECollisionEnabled::NoCollision){continue;}
                    const bool Variant=R.Component->GetStaticMesh()&&R.Component->GetStaticMesh()->GetName()==TEXT("SM_Raven_JuvenileSpruce_DA");
                    if(Variant!=RavenDAEnabled()){continue;}
                    for(int32 K=0;K<24;++K)
                    {
                        const double A=K*2.0*PI/24.0;const FVector2D Dir(FMath::Cos(A),FMath::Sin(A));
                        const FVector2D Eye=Center+Dir*420.0;
                        if(IsReliefTile(Eye)||TreeSpots.ContainsByPredicate([&](const FVector2D& T){return (T-Eye).SizeSquared()<FMath::Square(125.0);})){continue;}
                        if(FMath::Abs(GroundHeightAt(Eye)-GroundHeightAt(Center))>75.0){continue;}
                        double Clear=220.0;for(const auto& P:TreeSpots){const FVector2D D=P-Eye;const double Along=FMath::Clamp(FVector2D::DotProduct(D,-Dir),0.0,420.0);if(D.SizeSquared()<FMath::Square(650.0)){Clear=FMath::Min(Clear,(D+Dir*Along).Size());}}
                        if(Clear<90.0){continue;}
                        FCollisionQueryParams Sight;Sight.AddIgnoredActor(Player);FHitResult Obstacle;
                        const FVector From=GetActorLocation()+FVector(Eye.X,Eye.Y,GroundHeightAt(Eye)+155.0);
                        const FVector To=GetActorLocation()+FVector(Center.X,Center.Y,GroundHeightAt(Center)+R.Height*.50);
                        if(GetWorld()->LineTraceSingleByChannel(Obstacle,From,To,ECC_Pawn,Sight)){continue;}
                        const double Score=Clear-0.045*Center.Size()-0.35*FMath::Abs(GroundHeightAt(Eye)-GroundHeightAt(Center));
                        if(Score>BestScore){BestScore=Score;Pick=J;Goal=Center;Best=Eye;}
                    }
                }
                if(Pick==INDEX_NONE){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_DA_CAPTURE no generated site rows=%d"),Rows.Num());PC->ConsoleCommand(TEXT("quit"));return;}
                const auto& R=Rows[Pick];
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_DA_CAPTURE rows=%d target=%s eye=%s height=%.3f original=%s rendered=%s asset=%s noCollision=1"),Rows.Num(),*Goal.ToString(),*Best.ToString(),R.Height,*R.Original.ToString(),*R.Rendered.ToString(),*GetNameSafe(R.Component->GetStaticMesh()));
            }
            else if (CaptureKind == 4)
            {
                // Capture an actually generated hazel, not a separately staged asset.''')
replace('''            Rotation.Pitch = CaptureKind == 4 ? -20.0f : (CaptureKind == 3 ? -9.0f : -5.0f);''','''            Rotation.Pitch = CaptureKind == 4 ? (RavenDACheck()?-7.0f:-20.0f) : (CaptureKind == 3 ? -9.0f : -5.0f);''')
replace('''    int32 TallShrubs = 0, BrushFronds = 0, BankGroups = 0;''','''    int32 TallShrubs = 0, BrushFronds = 0, BankGroups = 0;
    UStaticMesh* DAMesh=LoadRavenDAJuvenile();UInstancedStaticMeshComponent* DABatch=nullptr;
    int32 DASwaps=0,DAPlans=0;const bool bDACheck=RavenDACheck();if(bDACheck){RavenDARecords(this).Reset();}''')
replace('''        Batch->AddInstance(ForestBrushTransform(Batch->GetStaticMesh(), FVector(P.X, P.Y, GroundHeightAt(P)),
            Height, TallBrush.FRandRange(0, 360), TallBrush.FRandRange(0.78f, 1.26f)));''','''        // Preserve original RNG calls and their original expression evaluation order.
        const FTransform DAOriginal=ForestBrushTransform(Batch->GetStaticMesh(), FVector(P.X, P.Y, GroundHeightAt(P)),
            Height, TallBrush.FRandRange(0, 360), TallBrush.FRandRange(0.78f, 1.26f));
        const bool bDAPlan=RavenDASelect(P,BrushLayoutSeed,Habitat,Height,bBank);if(bDAPlan){++DAPlans;}
        FTransform DAActual=DAOriginal;UInstancedStaticMeshComponent* DAChosen=Batch;
        if(bDAPlan&&DAMesh)
        {
            if(!DABatch){DABatch=CreateBatch(TEXT("RavenwoodDAJuvenileSpruce"),DAMesh,nullptr,false,false,true);if(DABatch){DABatch->SetCullDistances(3200,5000);DABatch->SetCanEverAffectNavigation(false);DABatch->SetGenerateOverlapEvents(false);}}
            if(DABatch)
            {
                DAActual=ForestBrushTransform(DAMesh,FVector(P.X,P.Y,GroundHeightAt(P)),Height,DAOriginal.Rotator().Yaw,DAOriginal.GetScale3D().X/FMath::Max(0.001,DAOriginal.GetScale3D().Y));
                DAChosen=DABatch;++DASwaps;
            }
        }
        const int32 DAIndex=DAChosen->AddInstance(DAActual);
        if(bDACheck&&bDAPlan){FRavenDARecord R;R.Center=P;R.Original=DAOriginal;R.Rendered=DAActual;R.Component=DAChosen;R.Index=DAIndex;R.Height=Height;RavenDARecords(this).Add(R);}
''')
replace('''    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_TALL_UNDERGROWTH crowns=%d fronds=%d bankGroups=%d"), TallShrubs, BrushFronds, BankGroups);''','''    UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_TALL_UNDERGROWTH crowns=%d fronds=%d bankGroups=%d"), TallShrubs, BrushFronds, BankGroups);
    if(bDACheck){UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_DA_NEAR plans=%d swaps=%d existing=%d total=%d actualNew=%d"),DAPlans,DASwaps,TallShrubs-DASwaps,TallShrubs,DABatch?DABatch->GetInstanceCount():0);}''')
# Preserve encoding/line endings. Original and staged bytes are separate.
base=D/'Base_ForestGenerator.cpp';stage=D/'Stage_Near_ForestGenerator.cpp';assert not base.exists() and not stage.exists();base.write_bytes(raw);enc='utf-8-sig' if raw.startswith(b'\xef\xbb\xbf')else 'utf-8';stage.write_bytes(s.replace('\n',newline).encode(enc));print('DA_STAGE_ONLY',hashlib.sha256(stage.read_bytes()).hexdigest())
