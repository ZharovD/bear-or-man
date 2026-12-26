from pathlib import Path
import hashlib, json, difflib
root=Path(r'G:\Bear_or_man_UE59')
out=Path(__file__).parent
pins={
'Source/Bear_or_man/ForestGenerator.cpp':'6dc88ad5c3f300f2f577177736e13d279fca5f0453c673d98a8629b13f9c9246',
'Source/Bear_or_man/BearOrManCharacter.cpp':'884ae1511af20fff5738457724bfe003c001200fd690e173d4d8bcc67090d3b4',
'Content/Ravenwood/ForestFloor/Materials/M_Raven_DampRoots.uasset':'4f712c7c4b4decc887d35ff136e2071241182a8bcf4a0f56c29f782cc5da8c45',
}
sha=lambda b:hashlib.sha256(b).hexdigest()
for k,v in pins.items():
    assert sha((root/k).read_bytes())==v, (k,'source changed')
def rep(s,a,b):
    a=a.encode(); b=b.encode()
    assert s.count(a)==1,(a[:120],s.count(a))
    return s.replace(a,b)
forest=(root/'Source/Bear_or_man/ForestGenerator.cpp').read_bytes()
char=(root/'Source/Bear_or_man/BearOrManCharacter.cpp').read_bytes()
f=forest
f=rep(f,'''    TArray<FTransform>& RavenSenescentCaptureRecords''','''    struct FRavenLimbRecord
    {
        FVector2D Start,End,Center;
        int32 First=0,Count=0,FirstIndex=0,IndexCount=0;
        uint32 GeometryCRC=0;
    };
    struct FRavenLimbCapture
    {
        TWeakObjectPtr<AForestGenerator> Owner;
        TWeakObjectPtr<UProceduralMeshComponent> Mesh;
        TArray<FRavenLimbRecord> Records;
    };
    FRavenLimbCapture& RavenLimbCapture(AForestGenerator* Owner)
    {
        static FRavenLimbCapture Capture;
        if (Capture.Owner.Get()!=Owner) { Capture=FRavenLimbCapture(); Capture.Owner=Owner; }
        return Capture;
    }
    uint32 RavenLimbPointCRC(const FVector& V,uint32 CRC)
    {
        const double Data[]={V.X,V.Y,V.Z};
        return FCrc::MemCrc32(Data,sizeof(Data),CRC);
    }
    TArray<FTransform>& RavenSenescentCaptureRecords''')
f=rep(f,'''CaptureKind >= 0 && CaptureKind < 13''','''CaptureKind >= 0 && CaptureKind < 14''')
f=rep(f,'''            double ColdCampFloorZ=0.0,ColdCampAimZ=0.0;''','''            double ColdCampFloorZ=0.0,ColdCampAimZ=0.0;
            double LimbFloorZ=0.0,LimbAimZ=0.0;''')
f=rep(f,'''            else if (CaptureKind==12)
            {
                const bool bControl=FParse::Param(FCommandLine::Get(),TEXT("RavenNoColdCampTrace"));''','''            else if (CaptureKind==13)
            {
                const bool bControl=FParse::Param(FCommandLine::Get(),TEXT("RavenNoSplitLimb"));
                const FRavenLimbCapture& Ledger=RavenLimbCapture(this);
                UProceduralMeshComponent* Mesh=Ledger.Mesh.Get();
                const FProcMeshSection* Section=Mesh?Mesh->GetProcMeshSection(0):nullptr;
                if (UseReferenceBaseline()||Rng.GetInitialSeed()!=UsedSeed||RavenSenescentCaptureEnemyCount(GetWorld())!=0||
                    !Mesh||!Section||!Mesh->IsRegistered()||!Mesh->IsVisible()||Mesh->GetCollisionEnabled()!=ECollisionEnabled::NoCollision||
                    !Mesh->GetMaterial(0)||Mesh->GetMaterial(0)->GetName()!=TEXT("M_Raven_DampRoots")||Ledger.Records.IsEmpty())
                { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SPLIT_LIMB_CAPTURE preflight failed"));PC->ConsoleCommand(TEXT("quit"));return; }
                double ScoreBest=-1.e20; int32 BestI=INDEX_NONE; double AspectBest=1, FloorError=0;
                for (int32 RI=0;RI<Ledger.Records.Num();++RI)
                {
                    const FRavenLimbRecord& Record=Ledger.Records[RI];
                    const int32 VertCount=bControl?24:37,IndexCount=bControl?90:180;
                    if (Record.Count!=VertCount||Record.IndexCount!=IndexCount||Record.First<0||Record.FirstIndex<0||
                        Record.First+Record.Count>Section->ProcVertexBuffer.Num()||Record.FirstIndex+Record.IndexCount>Section->ProcIndexBuffer.Num())
                    { UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SPLIT_LIMB_CAPTURE range mismatch"));PC->ConsoleCommand(TEXT("quit"));return; }
                    uint32 ActualCRC=0;
                    for(int32 I=0;I<Record.Count;++I){ActualCRC=RavenLimbPointCRC(Section->ProcVertexBuffer[Record.First+I].Position,ActualCRC);}
                    for(int32 I=0;I<Record.IndexCount;++I){const uint32 Index=Section->ProcIndexBuffer[Record.FirstIndex+I];if(Index<uint32(Record.First)||Index>=uint32(Record.First+Record.Count)){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SPLIT_LIMB_CAPTURE index mismatch"));PC->ConsoleCommand(TEXT("quit"));return;}ActualCRC=FCrc::MemCrc32(&Index,sizeof(Index),ActualCRC);}
                    if(ActualCRC!=Record.GeometryCRC){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SPLIT_LIMB_CAPTURE actual geometry CRC mismatch"));PC->ConsoleCommand(TEXT("quit"));return;}
                    const FVector2D P=Record.Center,Axis=(Record.End-Record.Start).GetSafeNormal();
                    if (P.SizeSquared()>FMath::Square(4600.0)) { continue; }
                    for(int32 I=0;I<16;++I)
                    {
                        const double A=I*PI/8.0;const FVector2D Dir(FMath::Cos(A),FMath::Sin(A));
                        const double Aspect=FMath::Abs(FVector2D::DotProduct(Dir,Axis));if(Aspect>.45){continue;}
                        const FVector2D Eye=P+Dir*210.0;
                        if(IsReliefTile(Eye)||TreeSpots.ContainsByPredicate([&](const FVector2D& V){return (V-Eye).SizeSquared()<FMath::Square(95.0);})) { continue; }
                        const FVector W=GetActorLocation()+FVector(Eye.X,Eye.Y,GroundHeightAt(Eye));FHitResult Floor;
                        FCollisionQueryParams Q(SCENE_QUERY_STAT(RavenLimbView),true);Q.AddIgnoredActor(Player);
                        if(!GetWorld()->LineTraceSingleByObjectType(Floor,W+FVector(0,0,130),W-FVector(0,0,130),FCollisionObjectQueryParams(ECC_WorldStatic),Q)||
                            Floor.GetActor()!=this||Floor.ImpactNormal.Z<.82) { continue; }
                        const UProceduralMeshComponent* FloorMesh=Cast<UProceduralMeshComponent>(Floor.GetComponent());
                        if(!FloorMesh||!FloorMesh->IsRegistered()||FloorMesh->GetCollisionEnabled()==ECollisionEnabled::NoCollision||
                            !StreamGround||FloorMesh->GetMaterial(0)!=StreamGround.Get()||FMath::Abs(Floor.ImpactPoint.Z-W.Z)>6.0) { continue; }
                        const FVector PawnAt=Floor.ImpactPoint+FVector(0,0,Player->GetSimpleCollisionHalfHeight()+3.0);
                        if(GetWorld()->OverlapBlockingTestByChannel(PawnAt,FQuat::Identity,ECC_Pawn,FCollisionShape::MakeCapsule(Player->GetSimpleCollisionRadius(),Player->GetSimpleCollisionHalfHeight()-1.0),Q)) { continue; }
                        FHitResult Obstacle;const FVector Aim=GetActorLocation()+FVector(P.X,P.Y,GroundHeightAt(P)+9.0);
                        if(GetWorld()->LineTraceSingleByChannel(Obstacle,PawnAt+FVector(0,0,60.0),Aim,ECC_Pawn,Q)){continue;}
                        const double Score=Floor.ImpactNormal.Z*100.0-40.0*Aspect-0.01*P.Size()-0.35*FMath::Abs(Floor.ImpactPoint.Z-(Aim.Z-9.0));
                        if(Score>ScoreBest){ScoreBest=Score;BestI=RI;Goal=P;Best=Eye;LimbFloorZ=Floor.ImpactPoint.Z;LimbAimZ=Aim.Z;AspectBest=Aspect;FloorError=FMath::Abs(Floor.ImpactPoint.Z-W.Z);}
                    }
                }
                if(BestI==INDEX_NONE){UE_LOG(LogTemp,Error,TEXT("RAVENWOOD_SPLIT_LIMB_CAPTURE no safe target records=%d"),Ledger.Records.Num());PC->ConsoleCommand(TEXT("quit"));return;}
                const FRavenLimbRecord& Record=Ledger.Records[BestI];
                UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SPLIT_LIMB_CAPTURE control=%d seed=%d count=%d target=%s eye=%s aimZ=%.4f floorZ=%.4f broadside=%.3f verifiedCRC=%08x actualVerts=%d actualTris=%d noCollision=1 npc=0 floorMaterial=%s floorError=%.3f"),bControl,UsedSeed,Ledger.Records.Num(),*Goal.ToString(),*Best.ToString(),LimbAimZ,LimbFloorZ,AspectBest,Record.GeometryCRC,Record.Count,Record.IndexCount/3,*GetNameSafe(StreamGround.Get()),FloorError);
            }
            else if (CaptureKind==12)
            {
                const bool bControl=FParse::Param(FCommandLine::Get(),TEXT("RavenNoColdCampTrace"));''')
f=rep(f,'''            if (CaptureKind==12)
            { Place.Z=ColdCampFloorZ+Player->GetSimpleCollisionHalfHeight()+3.0; }''','''            if (CaptureKind==13)
            { Place.Z=LimbFloorZ+Player->GetSimpleCollisionHalfHeight()+3.0; }
            else if (CaptureKind==12)
            { Place.Z=ColdCampFloorZ+Player->GetSimpleCollisionHalfHeight()+3.0; }''')
f=rep(f,'''            if (CaptureKind==12)
            { Rotation.Pitch=FMath::Clamp''','''            if (CaptureKind==13)
            { Rotation.Pitch=FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(LimbAimZ-(Place.Z+60.0),Facing.Size())),-55.0,-15.0); }
            if (CaptureKind==12)
            { Rotation.Pitch=FMath::Clamp''')
for phase in ('on','off'):
    f=rep(f,'''                FScreenshotRequest::RequestScreenshot(BaseName + TEXT("_'''+('On' if phase=='on' else 'Off')+'''.png"), false, false);''','''                if(CaptureKind==13)
                {const int32 Count=RavenSenescentCaptureEnemyCount(GetWorld());UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SPLIT_LIMB_CAPTURE_NPC phase='''+phase+''' count=%d"),Count);if(Count!=0){if(IsValid(PC)){PC->ConsoleCommand(TEXT("quit"));}return;}}
                FScreenshotRequest::RequestScreenshot(BaseName + TEXT("_'''+('On' if phase=='on' else 'Off')+'''.png"), false, false);''')
f=rep(f,'''        int32 Sticks = 0;
        auto AddStick = [&](const FVector2D& Start, const FVector2D& End, float Radius, float Bend)''','''        int32 Sticks = 0, LimbEligible=0,LimbApplied=0;
        const bool bLimbControl=FParse::Param(FCommandLine::Get(),TEXT("RavenNoSplitLimb"));
#if !UE_BUILD_SHIPPING
        int32 LimbCaptureKind=INDEX_NONE;
        const bool bLimbCapture=FParse::Value(FCommandLine::Get(),TEXT("RavenCapture="),LimbCaptureKind)&&LimbCaptureKind==13;
        const bool bLimbQA=bLimbCapture||FParse::Param(FCommandLine::Get(),TEXT("RavenSplitLimbCheck"));
        uint32 LitterPlacementCRC=0;
        if(bLimbCapture){RavenLimbCapture(this).Records.Reset();RavenLimbCapture(this).Mesh.Reset();}
#endif
        auto AddStick = [&](const FVector2D& Start, const FVector2D& End, float Radius, float Bend,int32 Group,bool bMain)''')
f=rep(f,'''            const int32 FirstVert = BarkVerts.Num();
            for (int32 K = 0; K < Rings; ++K)''','''            const int32 FirstVert = BarkVerts.Num();
#if !UE_BUILD_SHIPPING
            const int32 FirstIndex=BarkFaces.Num();
            if(bLimbQA){const double Data[]={Start.X,Start.Y,End.X,End.Y,Radius,Bend,Spin,double(Group),bMain?1.0:0.0};LitterPlacementCRC=FCrc::MemCrc32(Data,sizeof(Data),LitterPlacementCRC);}
#endif
            const FVector2D Center=(Start+End)*0.5+Across*Bend;
            const uint32 LimbHash=RavenHookHash(uint32(Rng.GetInitialSeed())^0x8c1f3a79u^(uint32(Group)*0x9e3779b9u));
            bool bEligible=bMain&&Len>=90.0&&LimbEligible<12&&LimbHash%100u<66u&&
                HabitatAt(Center,Rng.GetInitialSeed())!=ERavenwoodHabitat::WetHollow&&MeadowOpenness(Center,Rng.GetInitialSeed())<.39f;
            // Keep selection independent of the opt-out. Require every ring to lie on modest contiguous dry terrain.
            if(bEligible)
            {
                float Low=StartZ,High=StartZ;
                for(int32 K=0;K<=4;++K)
                {
                    const double T=K*.25;const FVector2D XY=FMath::Lerp(Start,End,T)+Across*Bend*FMath::Sin(T*PI);
                    const float G=GroundHeightAt(XY);Low=FMath::Min(Low,G);High=FMath::Max(High,G);
                    if(IsReliefTile(XY)||IsReliefTile(XY+Across*9.0)||IsReliefTile(XY-Across*9.0)){bEligible=false;break;}
                }
                bEligible=bEligible&&High-Low<Len*.26;
            }
            if(bEligible){++LimbEligible;}
            if(bEligible&&!bLimbControl)
            {
                // A rare thick weathered limb in the existing no-collision section. No new location,
                // material, draw batch or RNG. Both cut/fractured ends closed with irregular dark bark.
                constexpr int32 BRings=5,BSides=6;
                const float Base=FMath::Clamp(Radius*2.7f,4.7f,6.6f);
                const double Phase0=double((LimbHash>>8)&255u)/255.0*2.0*PI;
                FVector Centers[BRings];
                for(int32 K=0;K<BRings;++K)
                {
                    const double T=double(K)/(BRings-1);
                    const FVector2D XY=FMath::Lerp(Start,End,T)+Across*Bend*FMath::Sin(T*PI);
                    const double R=Base*(1.0-.54*T)*(1.0+.11*FMath::Sin(T*2.0*PI+Phase0));
                    const double Ground=GroundHeightAt(XY);
                    Centers[K]=FVector(XY.X,XY.Y,Ground+R*.33);
                    for(int32 J=0;J<=BSides;++J)
                    {
                        const int32 Side=J%BSides;
                        const double U=double(J)/BSides;
                        const double A=2.0*PI*double(Side)/BSides-.5*PI;
                        const FVector N(Across.X*FMath::Cos(A),Across.Y*FMath::Cos(A),FMath::Sin(A));
                        const double Rib=1.0+.17*FMath::Sin(3.0*A+Phase0)+.09*FMath::Cos(2.0*A+T*4.0+Phase0);
                        const double Axial=K==0?R*.18*FMath::Sin(2.0*A+Phase0):K==BRings-1?R*.72*FMath::Sin(2.0*A+Phase0)+R*.32*FMath::Cos(A+1.6*Phase0):0.0;
                        BarkVerts.Add(Centers[K]+N*(R*Rib)+FVector(Along.X,Along.Y,0)*Axial);
                        BarkNormals.Add(N.GetSafeNormal());BarkUV.Add(FVector2D(T*Len/105.0+Spin,U));
                        BarkColors.Add(FLinearColor::White);
                        BarkTangents.Add(FProcMeshTangent(FVector(Along.X,Along.Y,(EndZ-StartZ)/Len),false));
                        if(K>0&&J<BSides)
                        {
                            const int32 V=FirstVert+(K-1)*(BSides+1)+J,Far=V+BSides+1;
                            BarkFaces.Append({V,Far,V+1,V+1,Far,Far+1});
                        }
                    }
                }
                for(int32 Cap=0;Cap<2;++Cap)
                {
                    const int32 Ring=Cap==0?0:BRings-1,BaseV=FirstVert+Ring*(BSides+1),Mid=BarkVerts.Num();
                    BarkVerts.Add(Centers[Ring]);BarkNormals.Add(FVector(Along.X,Along.Y,0)*(Cap==0?-1.0:1.0));
                    BarkUV.Add(FVector2D(Spin+double(Ring)*Len/((BRings-1)*105.0),.5));BarkColors.Add(FLinearColor::White);
                    BarkTangents.Add(FProcMeshTangent(FVector(Across.X,Across.Y,0),false));
                    for(int32 J=0;J<BSides;++J)
                    { if(Cap==0){BarkFaces.Append({Mid,BaseV+J,BaseV+J+1});}else{BarkFaces.Append({Mid,BaseV+J+1,BaseV+J});} }
                }
                ++LimbApplied;
            }
            else
            {
            for (int32 K = 0; K < Rings; ++K)''')
f=rep(f,'''            ++Sticks;
        };
        for (int32 Group = 0; Group < 63; ++Group)''','''            }
#if !UE_BUILD_SHIPPING
            if(bLimbCapture&&bEligible)
            {
                FRavenLimbRecord Record;Record.Start=Start;Record.End=End;Record.Center=Center;
                Record.First=FirstVert;Record.Count=BarkVerts.Num()-FirstVert;Record.FirstIndex=FirstIndex;Record.IndexCount=BarkFaces.Num()-FirstIndex;
                for(int32 I=FirstVert;I<BarkVerts.Num();++I){Record.GeometryCRC=RavenLimbPointCRC(BarkVerts[I],Record.GeometryCRC);}
                for(int32 I=FirstIndex;I<BarkFaces.Num();++I){const uint32 Index=uint32(BarkFaces[I]);Record.GeometryCRC=FCrc::MemCrc32(&Index,sizeof(Index),Record.GeometryCRC);}
                RavenLimbCapture(this).Records.Add(Record);
            }
#endif
            ++Sticks;
        };
        for (int32 Group = 0; Group < 63; ++Group)''')
f=rep(f,'''            AddStick(Spot, Spot + Heading2D * Length, Thickness, Bend);''','''            AddStick(Spot, Spot + Heading2D * Length, Thickness, Bend,Group,true);''')
f=rep(f,'''                AddStick(Here, Here + Fork * ForkLength, Thickness * 0.61f, -Bend * 0.56f);''','''                AddStick(Here, Here + Fork * ForkLength, Thickness * 0.61f, -Bend * 0.56f,Group,false);''')
f=rep(f,'''                UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_WOOD_LITTER pieces=%d tris=%d"), Sticks, BarkFaces.Num() / 3);''','''                UE_LOG(LogTemp, Display, TEXT("RAVENWOOD_WOOD_LITTER pieces=%d tris=%d"), Sticks, BarkFaces.Num() / 3);
#if !UE_BUILD_SHIPPING
                if(bLimbCapture){RavenLimbCapture(this).Mesh=Litter;}
                if(bLimbQA){UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SPLIT_LIMB pieces=%d eligible=%d applied=%d control=%d tris=%d placementCRC=%08x litterFinalSeed=%d noCollision=%d"),Sticks,LimbEligible,LimbApplied,bLimbControl,BarkFaces.Num()/3,LitterPlacementCRC,LitterRng.GetCurrentSeed(),Litter->GetCollisionEnabled()==ECollisionEnabled::NoCollision);}
#endif''')
# Original Character.cpp block uses LF, preserve source bytes elsewhere.
c=rep(char,'''    if(FParse::Value(FCommandLine::Get(),TEXT("RavenCapture="),ReferenceCapture)&&(ReferenceCapture==11||ReferenceCapture==12))''','''    if(FParse::Value(FCommandLine::Get(),TEXT("RavenCapture="),ReferenceCapture)&&(ReferenceCapture==11||ReferenceCapture==12||ReferenceCapture==13))''')
c=rep(c,'''        else{UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_COLD_CAMP_CAPTURE_NPC spawnSuppressed=1 refillTimer=0"));}''','''        else if(ReferenceCapture==12){UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_COLD_CAMP_CAPTURE_NPC spawnSuppressed=1 refillTimer=0"));}
        else{UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_SPLIT_LIMB_CAPTURE_NPC spawnSuppressed=1 refillTimer=0"));}''')
assert f.count(b'\r\n')==forest.count(b'\r\n')
assert c.count(b'\r\n')==char.count(b'\r\n')
# Candidate uses exactly one existing section, no changes to any callsites outside the audited capture/litter.
for term in (b'NewObject<UProceduralMeshComponent>',b'CreateBatch(',b'CreateMeshSection_LinearColor(',b'LitterRng.FRand'):
    assert f.count(term)==forest.count(term),(term,f.count(term),forest.count(term))
stage=out/'Stage';stage.mkdir(exist_ok=True)
outputs={}
for name,base,new in [('ForestGenerator.cpp',forest,f),('BearOrManCharacter.cpp',char,c)]:
    (stage/name).write_bytes(new);outputs[name]=sha(new)
    diff=''.join(difflib.unified_diff(base.decode('utf-8',errors='surrogateescape').splitlines(keepends=True),new.decode('utf-8',errors='surrogateescape').splitlines(keepends=True),'a/'+name,'b/'+name))
    (out/(name+'.diff')).write_bytes(diff.encode('utf-8',errors='surrogateescape'))
(out/'Manifest.json').write_text(json.dumps({'base':pins,'stage':outputs,'script':sha(Path(__file__).read_bytes()),'source_only':True,'actual_test_pending':True},indent=2),encoding='utf-8')
print(json.dumps(outputs,indent=2))
