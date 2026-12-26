"""Stage BD deterministic rare cold camp trace. No live writes."""
from pathlib import Path
import hashlib,difflib,json,subprocess
root=Path(r'G:\Bear_or_man_UE59');P=Path(__file__).parent
p=root/'Source/Bear_or_man/ForestGenerator.cpp';h=root/'Source/Bear_or_man/ForestGenerator.h';c=root/'Source/Bear_or_man/BearOrManCharacter.cpp'
raw=p.read_bytes();s=raw.decode('utf-8-sig').replace('\r\n','\n');orig=s

def one(a,b):
 global s
 assert s.count(a)==1,(a[:120],s.count(a));s=s.replace(a,b)
one('''    // A mortality patch changes only the visual mesh of already chosen dead snags.''','''    // One possible old human trace per 144m cell, independent of all layout RNG.
    constexpr int32 ColdCampCellTiles=6;
    FIntPoint ColdCampCellForTile(FIntPoint T)
    {
        const auto Divide=[](int32 I){return I/ColdCampCellTiles-(I%ColdCampCellTiles<0?1:0);};
        return FIntPoint(Divide(T.X),Divide(T.Y));
    }
    bool ColdCampOwnerForCell(FIntPoint Cell,int32 Seed,FIntPoint& Owner)
    {
        FRandomStream Choice(static_cast<int32>(HashCombineFast(static_cast<uint32>(Seed)^0x4ab35fc1u,GetTypeHash(Cell))));
        if (Choice.FRand()>=.42f) { return false; }
        Owner=Cell*ColdCampCellTiles+FIntPoint(Choice.RandRange(1,4),Choice.RandRange(1,4));
        return true;
    }
    UStaticMesh* LoadColdCampTrace()
    {
        if (FParse::Param(FCommandLine::Get(),TEXT("RavenNoColdCampTrace"))||FParse::Param(FCommandLine::Get(),TEXT("RavenBaseline"))) { return nullptr; }
        const FString Package=TEXT("/Game/Ravenwood/ReferenceArt/ColdCampTrace/SM_Raven_ColdCampTrace");
        return FPackageName::DoesPackageExist(Package)?LoadObject<UStaticMesh>(nullptr,*(Package+TEXT(".SM_Raven_ColdCampTrace"))):nullptr;
    }

    // A mortality patch changes only the visual mesh of already chosen dead snags.''')
one('    StreamSenescentFern = LoadSenescentFern();','    StreamSenescentFern = LoadSenescentFern();\n    StreamColdCampTrace = LoadColdCampTrace();')
one('''    // Sparse independent fungi after all terrain/vegetation placement; no legacy RNG mutation.''','''    // A single rare cold camp trace after all physical props are already registered.
    // Never changes their placement, vegetation count, pathing or RNG. Only the
    // actual streamed terrain collider is accepted as the seating surface.
    bool bColdCampPlan=StreamColdCampTrace!=nullptr;
#if !UE_BUILD_SHIPPING
    int32 ColdCampCapture=INDEX_NONE;
    const bool bColdCampQA=FParse::Param(FCommandLine::Get(),TEXT("RavenColdCampCheck"))||
        (FParse::Value(FCommandLine::Get(),TEXT("RavenCapture="),ColdCampCapture)&&ColdCampCapture==12);
    bColdCampPlan|=bColdCampQA;
#endif
    FIntPoint ColdOwner;
    if (bColdCampPlan && bOutsideTerrain && !UseReferenceBaseline() && !bLandmark && !Bank.bPresent && BrushZone!=ERavenwoodHabitat::WetHollow &&
        ColdCampOwnerForCell(ColdCampCellForTile(Key),MapSeed,ColdOwner)&&ColdOwner==Key)
    {
        UProceduralMeshComponent* Ground=nullptr;int32 Grounds=0;
        for (const TWeakObjectPtr<UActorComponent>& Weak:Tile.Parts)
        {
            UProceduralMeshComponent* Candidate=Cast<UProceduralMeshComponent>(Weak.Get());
            if (Candidate&&Candidate->GetMaterial(0)==StreamGround&&Candidate->GetCollisionEnabled()!=ECollisionEnabled::NoCollision&&
                Candidate->GetRelativeLocation().Equals(FVector(Low.X,Low.Y,0),0.1)) { Ground=Candidate;++Grounds; }
        }
        if (Grounds==1)
        {
            TArray<TPair<FTransform,FVector2D>> NearbyLandmarks;
            for (int32 DY=-1;DY<=1;++DY) for(int32 DX=-1;DX<=1;++DX)
            {
                FTransform At;FVector2D FP;bool bLookout=false;
                if (FindLandmark(Key+FIntPoint(DX,DY),At,FP,bLookout)) { NearbyLandmarks.Emplace(At,FP); }
            }
            const FVector Origin=GetActorLocation();
            auto GroundAt=[&](const FVector2D& P,double& Z)
            {
                FHitResult Hit;const FVector W=Origin+FVector(P.X,P.Y,GroundHeightAt(P));
                FCollisionQueryParams Q(SCENE_QUERY_STAT(RavenColdCampSeat),true);
                if (!GetWorld()->LineTraceSingleByObjectType(Hit,W+FVector(0,0,85),W-FVector(0,0,85),FCollisionObjectQueryParams(ECC_WorldStatic),Q)||
                    Hit.GetComponent()!=Ground||Hit.ImpactNormal.Z<.97||FMath::Abs(Hit.ImpactPoint.Z-W.Z)>12.0) { return false; }
                Z=Hit.ImpactPoint.Z-Origin.Z;return true;
            };
            FRandomStream Camp(static_cast<int32>(HashCombineFast(static_cast<uint32>(MapSeed)^0x9815ef47u,GetTypeHash(Key))));
            for (int32 Trial=0;Trial<16;++Trial)
            {
                const FVector2D P=Low+FVector2D(Camp.FRandRange(350.0f,2050.0f),Camp.FRandRange(350.0f,2050.0f));
                const double Yaw=Camp.FRandRange(0.0f,360.0f);
                if (P.SizeSquared()<FMath::Square(static_cast<double>(ForestRadius)+1500.0)||IsReliefTile(P)||DistantHabitatAt(P,MapSeed)==ERavenwoodHabitat::WetHollow||MeadowOpenness(P,MapSeed)>.18f) { continue; }
                bool bLandmarkNear=false;
                for (const auto& Nearby:NearbyLandmarks)
                {
                    const FVector L=Nearby.Key.GetLocation();const FVector C=Nearby.Key.InverseTransformPositionNoScale(FVector(P.X,P.Y,L.Z));
                    if (FVector2D::DistSquared(P,FVector2D(L.X,L.Y))<FMath::Square(1500.0)||
                        (FMath::Abs(C.X)<Nearby.Value.X+180.0&&FMath::Abs(C.Y)<Nearby.Value.Y+180.0)) { bLandmarkNear=true;break; }
                }
                if (bLandmarkNear) { continue; }
                const FVector2D Loc=P-Low;
                const auto Clear=[&](const TArray<FTransform>& Instances,double Radius)
                {
                    return !Instances.ContainsByPredicate([&](const FTransform& T){const FVector L=T.GetLocation();return FVector2D::DistSquared(Loc,FVector2D(L.X,L.Y))<FMath::Square(Radius);});
                };
                if (!Clear(Trunks,175.0)||!Clear(Rocks,190.0)||!Clear(Deadfall,430.0)||!Clear(Ferns,145.0)) { continue; }
                bool bShrubNear=false;for (const auto& Group:Shrubs) { if (!Clear(Group,200.0)) { bShrubNear=true;break; } }
                if (bShrubNear) { continue; }
                double Z=0,E=0,W=0,N=0,S=0;
                if(!GroundAt(P,Z)||!GroundAt(P+FVector2D(80,0),E)||!GroundAt(P-FVector2D(80,0),W)||
                    !GroundAt(P+FVector2D(0,80),N)||!GroundAt(P-FVector2D(0,80),S)) { continue; }
                const double SX=(E-W)/160.0,SY=(N-S)/160.0;
                const FVector Normal=FVector(-SX,-SY,1).GetSafeNormal();if (Normal.Z<.992) { continue; }
                double MaxResidual=FMath::Max(FMath::Max(FMath::Abs(E-Z-80*SX),FMath::Abs(W-Z+80*SX)),FMath::Max(FMath::Abs(N-Z-80*SY),FMath::Abs(S-Z+80*SY)));
                bool bFit=true;
                for(int32 K=0;K<8;++K)
                {
                    const double A=K*PI/4.0;const FVector2D D(FMath::Cos(A)*85.0,FMath::Sin(A)*85.0);
                    double H=0;if (IsReliefTile(P+D)||!GroundAt(P+D,H)) { bFit=false;break; }
                    MaxResidual=FMath::Max(MaxResidual,FMath::Abs(H-(Z+SX*D.X+SY*D.Y)));
                }
                if(!bFit||MaxResidual>2.5) { continue; }
                const FVector Heading(FMath::Cos(FMath::DegreesToRadians(Yaw)),FMath::Sin(FMath::DegreesToRadians(Yaw)),0);
                const FTransform Placement(FRotationMatrix::MakeFromZX(Normal,Heading).Rotator(),FVector(P.X,P.Y,Z-.5));
#if !UE_BUILD_SHIPPING
                bool bInstalled=false;
#endif
                if (StreamColdCampTrace)
                {
                    UStaticMeshComponent* Trace=NewObject<UStaticMeshComponent>(this);
                    Trace->SetupAttachment(RootComponent);Trace->SetRelativeTransform(Placement);Trace->SetStaticMesh(StreamColdCampTrace);
                    Trace->SetCollisionEnabled(ECollisionEnabled::NoCollision);Trace->SetGenerateOverlapEvents(false);Trace->SetCanEverAffectNavigation(false);
                    Trace->SetCullDistance(3900.0f);Trace->RegisterComponent();Tile.Parts.Add(Trace);
#if !UE_BUILD_SHIPPING
                    bInstalled=Trace->IsRegistered();
#endif
                }
#if !UE_BUILD_SHIPPING
                if(bColdCampQA)
                {
                    Tile.ColdCampTracePlan=Placement;Tile.ColdCampTraceResidual=MaxResidual;
                    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_COLD_CAMP_SITE tile=%d,%d trial=%d rel=%s rot=%s residual=%.3f installed=%d terrainSamples=13 collision=0"),Key.X,Key.Y,Trial,*Placement.GetLocation().ToString(),*Placement.Rotator().ToString(),MaxResidual,bInstalled);
                }
#endif
                break;
            }
        }
    }

    // Sparse independent fungi after all terrain/vegetation placement; no legacy RNG mutation.''')
one('CaptureKind >= 0 && CaptureKind < 12','CaptureKind >= 0 && CaptureKind < 13')
one('''            double WindthrowTargetZ=0.0, WindthrowGroundZ=0.0, WindthrowEyeOffset=64.0;''','''            double WindthrowTargetZ=0.0, WindthrowGroundZ=0.0, WindthrowEyeOffset=64.0;
            double ColdCampFloorZ=0.0,ColdCampAimZ=0.0;''')
one('''            else if (CaptureKind==11)
            {''','''            else if (CaptureKind==12)
            {
                const bool bControl=FParse::Param(FCommandLine::Get(),TEXT("RavenNoColdCampTrace"));
                if (UseReferenceBaseline()||Rng.GetInitialSeed()!=UsedSeed||RavenSenescentCaptureEnemyCount(GetWorld())!=0||
                    !FPackageName::DoesPackageExist(TEXT("/Game/Ravenwood/ReferenceArt/ColdCampTrace/SM_Raven_ColdCampTrace")))
                { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_COLD_CAMP_CAPTURE preflight failed"));PC->ConsoleCommand(TEXT("quit"));return; }
                TArray<FIntPoint> Sites;
                for(int32 Y=-4;Y<=4;++Y) for(int32 X=-4;X<=4;++X)
                { FIntPoint K;if(ColdCampOwnerForCell(FIntPoint(X,Y),UsedSeed,K)) { Sites.Add(K); } }
                Sites.Sort([](const FIntPoint& A,const FIntPoint& B){const int64 DA=int64(A.X)*A.X+int64(A.Y)*A.Y,DB=int64(B.X)*B.X+int64(B.Y)*B.Y;return DA!=DB?DA<DB:A.X!=B.X?A.X<B.X:A.Y<B.Y;});
                bool bFound=false;int32 Tried=0;
                for(const FIntPoint& K:Sites)
                {
                    if (Tried>=20) { break; }
                    const FVector2D Low(static_cast<double>(K.X)*StreamTileSize,static_cast<double>(K.Y)*StreamTileSize);
                    const FVector2D High=Low+FVector2D(StreamTileSize,StreamTileSize);
                    if (Low.X>=-LegacyTerrainHalfWidth&&High.X<=LegacyTerrainHalfWidth&&Low.Y>=-LegacyTerrainHalfWidth&&High.Y<=LegacyTerrainHalfWidth) { continue; }
                    ++Tried;BuildStreamTile(K);
                    const FStreamTile* T=StreamTiles.Find(K);if(!T||!T->ColdCampTracePlan.IsSet()) { continue; }
                    const FTransform At=T->ColdCampTracePlan.GetValue();const FVector L=At.GetLocation();const FVector2D P(L.X,L.Y);
                    const auto Confirm=[&](const FStreamTile* TileCheck)
                    {
                        if(!TileCheck||!TileCheck->ColdCampTracePlan.IsSet()||!TileCheck->ColdCampTracePlan.GetValue().Equals(At,0.01)){return false;}
                        int32 Count=0;for(const TWeakObjectPtr<UActorComponent>& Weak:TileCheck->Parts)
                        {
                            const UStaticMeshComponent* C=Cast<UStaticMeshComponent>(Weak.Get());
                            if(C&&C->GetStaticMesh()&&C->GetStaticMesh()->GetName()==TEXT("SM_Raven_ColdCampTrace"))
                            {
                                if(C->GetStaticMesh()->GetPathName()!=TEXT("/Game/Ravenwood/ReferenceArt/ColdCampTrace/SM_Raven_ColdCampTrace.SM_Raven_ColdCampTrace")||
                                   !C->IsRegistered()||!C->IsVisible()||!C->GetRelativeTransform().Equals(At,0.01)||C->GetCollisionEnabled()!=ECollisionEnabled::NoCollision){return false;}
                                ++Count;
                            }
                        }
                        return Count==(bControl?0:1);
                    };
                    if(!Confirm(T)){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_COLD_CAMP_CAPTURE mesh/plan mismatch"));PC->ConsoleCommand(TEXT("quit"));return;}
                    double BestScore=-1.e20;FVector2D Eye=P;double FloorZ=0;
                    FCollisionQueryParams Q(SCENE_QUERY_STAT(RavenColdCampView),true);Q.AddIgnoredActor(Player);
                    for(int32 I=0;I<16;++I)
                    {
                        const double A=I*PI/8.0;const FVector2D Pos=P+FVector2D(FMath::Cos(A),FMath::Sin(A))*275.0;
                        const FVector W=GetActorLocation()+FVector(Pos.X,Pos.Y,GroundHeightAt(Pos));FHitResult Floor;
                        if(!GetWorld()->LineTraceSingleByObjectType(Floor,W+FVector(0,0,160),W-FVector(0,0,160),FCollisionObjectQueryParams(ECC_WorldStatic),Q)||
                            Floor.GetActor()!=this||!Cast<UProceduralMeshComponent>(Floor.GetComponent())||Floor.ImpactNormal.Z<.82) { continue; }
                        const FVector PawnAt=Floor.ImpactPoint+FVector(0,0,Player->GetSimpleCollisionHalfHeight()+3.0);
                        if(GetWorld()->OverlapBlockingTestByChannel(PawnAt,FQuat::Identity,ECC_Pawn,FCollisionShape::MakeCapsule(Player->GetSimpleCollisionRadius(),Player->GetSimpleCollisionHalfHeight()-1.0),Q)) { continue; }
                        FHitResult Obstacle;const FVector Aim=GetActorLocation()+L+FVector(0,0,10.0);
                        if(GetWorld()->LineTraceSingleByChannel(Obstacle,PawnAt+FVector(0,0,60.0),Aim,ECC_Pawn,Q)) { continue; }
                        const double Score=Floor.ImpactNormal.Z*100.0-FMath::Abs(Floor.ImpactPoint.Z-(GetActorLocation().Z+L.Z));
                        if(Score>BestScore){BestScore=Score;Eye=Pos;FloorZ=Floor.ImpactPoint.Z;}
                    }
                    if(BestScore<=-1.e19) { continue; }
                    // Confirm unloading removes visual component and deterministic rebuild
                    // reinstalls the exact eligible plan. No fixture or spawned substitute.
                    TWeakObjectPtr<UStaticMeshComponent> BeforeTrace;
                    for(const TWeakObjectPtr<UActorComponent>& Weak:T->Parts)
                    {
                        UStaticMeshComponent* C=Cast<UStaticMeshComponent>(Weak.Get());
                        if(C&&C->GetStaticMesh()&&C->GetStaticMesh()->GetName()==TEXT("SM_Raven_ColdCampTrace")){BeforeTrace=C;}
                    }
                    RemoveStreamTile(K);
                    if(StreamTiles.Contains(K)||(BeforeTrace.IsValid()&&BeforeTrace->IsRegistered())){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_COLD_CAMP_CAPTURE unload failed meshStillRegistered=1"));PC->ConsoleCommand(TEXT("quit"));return;}
                    BuildStreamTile(K);const FStreamTile* Reload=StreamTiles.Find(K);
                    if(!Confirm(Reload)){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_COLD_CAMP_CAPTURE reload mismatch"));PC->ConsoleCommand(TEXT("quit"));return;}
                    Goal=P;Best=Eye;ColdCampFloorZ=FloorZ;ColdCampAimZ=GetActorLocation().Z+L.Z+10.0;bFound=true;
                    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_COLD_CAMP_CAPTURE control=%d tile=%d,%d tried=%d target=%s eye=%s aimZ=%.4f floorZ=%.4f residual=%.3f reloadStable=1 mesh=%d npc=0"),bControl,K.X,K.Y,Tried,*Goal.ToString(),*Best.ToString(),ColdCampAimZ,ColdCampFloorZ,Reload->ColdCampTraceResidual,bControl?0:1);break;
                }
                if(!bFound){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_COLD_CAMP_CAPTURE no safe generated trace tried=%d"),Tried);PC->ConsoleCommand(TEXT("quit"));return;}
            }
            else if (CaptureKind==11)
            {''')
one('''            if (CaptureKind==9)
            {
                Place.Z=WindthrowGroundZ+Player->GetSimpleCollisionHalfHeight()+3.0;''','''            if (CaptureKind==12)
            { Place.Z=ColdCampFloorZ+Player->GetSimpleCollisionHalfHeight()+3.0; }
            else if (CaptureKind==9)
            {
                Place.Z=WindthrowGroundZ+Player->GetSimpleCollisionHalfHeight()+3.0;''')
one('''            if (CaptureKind==11)
            {
                const double DeltaZ=GetActorLocation().Z+GroundHeightAt(Goal)+34.0-(Place.Z+60.0);''','''            if (CaptureKind==12)
            { Rotation.Pitch=FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(ColdCampAimZ-(Place.Z+60.0),Facing.Size())),-48.0,-12.0); }
            if (CaptureKind==11)
            {
                const double DeltaZ=GetActorLocation().Z+GroundHeightAt(Goal)+34.0-(Place.Z+60.0);''')
# Capture-only zero-live-NPC verification at both actual screenshot times; retain BA logs.
for phase in ('on','off'):
 old=f'''                    if(Count!=0) {{ UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SENESCENT_CAPTURE enemy isolation failed {phase}"));if(IsValid(PC)){{PC->ConsoleCommand(TEXT("quit"));}}return; }}
                }}'''
 new=old+f'''
                else if (CaptureKind==12)
                {{ const int32 Count=RavenSenescentCaptureEnemyCount(GetWorld());UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_COLD_CAMP_CAPTURE_NPC phase={phase} count=%d"),Count);if(Count!=0){{if(IsValid(PC)){{PC->ConsoleCommand(TEXT("quit"));}}return;}} }}'''
 one(old,new)
# Header byte-exact inserts (no normalize unrelated mixed EOL).
hr=h.read_bytes();newh=hr
for anchor,addition in [(b'int32 Trees = 0;',b'#if !UE_BUILD_SHIPPING\n        TOptional<FTransform> ColdCampTracePlan;\n        double ColdCampTraceResidual=0.0;\n#endif'),(b'TObjectPtr<UStaticMesh> StreamSenescentFern;',b'    UPROPERTY(Transient)\n    TObjectPtr<UStaticMesh> StreamColdCampTrace;')]:
 assert newh.count(anchor)==1;pos=newh.index(anchor)+len(anchor);sep=b'\r\n' if newh[pos:pos+2]==b'\r\n' else b'\n';newh=newh[:pos]+sep+addition.replace(b'\n',sep)+newh[pos:]
cr=c.read_bytes();cs=cr.decode('utf-8-sig').replace('\r\n','\n');oldc=cs
old='''    if(FParse::Value(FCommandLine::Get(),TEXT("RavenCapture="),ReferenceCapture)&&ReferenceCapture==11)
    {
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SENESCENT_CAPTURE_NPC spawnSuppressed=1 refillTimer=0"));
        return;
    }'''
assert cs.count(old)==1
cs=cs.replace(old,'''    if(FParse::Value(FCommandLine::Get(),TEXT("RavenCapture="),ReferenceCapture)&&(ReferenceCapture==11||ReferenceCapture==12))
    {
        if(ReferenceCapture==11){UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SENESCENT_CAPTURE_NPC spawnSuppressed=1 refillTimer=0"));}
        else{UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_COLD_CAMP_CAPTURE_NPC spawnSuppressed=1 refillTimer=0"));}
        return;
    }''')

def encode(source,raw):
 out=source.replace('\n','\r\n' if b'\r\n' in raw else '\n').encode('utf-8');return (b'\xef\xbb\xbf'+out) if raw.startswith(b'\xef\xbb\xbf') else out
result=encode(s,raw)
newblock=cs[cs.index('    if(FParse::Value(FCommandLine::Get(),TEXT("RavenCapture="),ReferenceCapture)&&(ReferenceCapture==11||ReferenceCapture==12))'):cs.index('\n#endif\n    SpawnPassiveBear',cs.index('    if(FParse::Value(FCommandLine::Get(),TEXT("RavenCapture="),ReferenceCapture)&&(ReferenceCapture==11||ReferenceCapture==12))'))]
old_bytes=old.encode('utf-8');new_bytes=newblock.encode('utf-8')
if cr.count(old_bytes)!=1:
 old_bytes=old_bytes.replace(b'\n',b'\r\n');new_bytes=new_bytes.replace(b'\n',b'\r\n')
assert cr.count(old_bytes)==1
newc=cr.replace(old_bytes,new_bytes,1)
assert newc.decode('utf-8-sig').replace('\r\n','\n')==cs

stage=P/'Stage';stage.mkdir(exist_ok=True)
for target,data in [(p,result),(h,newh),(c,newc)]: (stage/target.name).write_bytes(data)
for fn,before,after in [(p.name,orig,s),(c.name,oldc,cs)]:
 (P/(fn+'.diff')).write_text(''.join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='BA/'+fn,tofile='BD/'+fn)),encoding='utf-8')
manifest={'base_commit':subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip(),'base_tree':subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD^{tree}'],text=True).strip(),'sources':{t.name:{'base_sha256':hashlib.sha256(a).hexdigest(),'candidate_sha256':hashlib.sha256(b).hexdigest()} for t,a,b in [(p,raw,result),(h,hr,newh),(c,cr,newc)]},'capture':'-RavenCapture=12 -RavenColdCampCheck','opt_out':'-RavenNoColdCampTrace','qa_npc_gate_only':12}
(P/'RuntimeManifest.json').write_text(json.dumps(manifest,indent=2));print(json.dumps(manifest,indent=2))
