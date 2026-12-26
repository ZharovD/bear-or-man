"""BG site-fix stage. Exact accepted BG live source; no live writes."""
import hashlib,json,sys,subprocess
from pathlib import Path
P=Path(sys.argv[1]).resolve();A=P/'Saved'/'BG_HorrorAudio_Audit';O=A/'SiteFixCandidate'
SRC=P/'Source'/'Bear_or_man';expected={'RavenForestAudio.cpp':'24c4b969db26ed23b6f17daa1b39109f478dfe5cb980824d9a54f60f2d02da4a','RavenForestAudio.h':'4523c8fac9f11b7208356935b4b80adb50f3ea2db763924202863e862612f638'}
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert not O.exists()
for n,h in expected.items():assert sha(SRC/n)==h,(n,'live BG baseline changed')
s=(SRC/'RavenForestAudio.cpp').read_text(encoding='utf-8')
def rep(old,new):
    global s
    assert s.count(old)==1,('anchor',old[:100],s.count(old))
    s=s.replace(old,new,1)
a=s.index('        // A wet sound is only available');b=s.index('    }\n\n    bool FState::IsEnabled()',a)
old=s[a:b]
new='''        // The narrow streamed pools are only 3.8-6.2m across (before
        // clipping) and 8.4-13m long. Prefer a more distant point, then
        // sample a separate nearer ring; each site must still hit actual
        // static terrain and the registered water triangle.
        struct FWetDripProbeStats
        {
            int32 Trials=0, Hits=0, ForestHits=0, UpwardHits=0, DryHits=0;
            int32 Ring=-1;
            float MaxDepth=0.f;
            FString LastComponent;
        };

        bool FindWetDripSite(ABearOrManCharacter* Player, AForestGenerator* Forest, FRandomStream& Rng,
            FVector& At, float& Depth, FWetDripProbeStats& Stats, bool bDiagnostics)
        {
            UWorld* World=Player->GetWorld();
            // The authored streamed/near terrain uses complex-as-simple
            // collision. Explicit triangle query, and local vertical bounds
            // avoid overhead canopy hits without ignoring any floor obstacle.
            FCollisionQueryParams Q(SCENE_QUERY_STAT(RavenWetDripSite),true,Player);
            const FCollisionObjectQueryParams Objects(ECC_WorldStatic);
            const float Angle0=Rng.FRandRange(-PI,PI);
            const FVector Origin=Player->GetActorLocation();
            for (int32 Ring=0;Ring<2;++Ring)
            {
                const int32 Count=Ring==0?6:8;
                const float MinRadius=Ring==0?400.f:200.f;
                const float MaxRadius=Ring==0?600.f:260.f;
                const float RingOffset=Ring==0?0.f:PI/8.f;
                for (int32 Trial=0;Trial<Count;++Trial)
                {
                    ++Stats.Trials;
                    const float Angle=Angle0+RingOffset+static_cast<float>(Trial)*(2.f*PI/Count);
                    const float Rad=Rng.FRandRange(MinRadius,MaxRadius);
                    const FVector P=Origin+FVector(FMath::Cos(Angle)*Rad,FMath::Sin(Angle)*Rad,0.f);
                    FHitResult Floor;
                    if (!World->LineTraceSingleByObjectType(Floor,P+FVector(0,0,350),P-FVector(0,0,600),Objects,Q)) { continue; }
                    ++Stats.Hits;
                    if (bDiagnostics) { Stats.LastComponent=GetNameSafe(Floor.GetComponent()); }
                    if (Floor.GetActor()!=Forest) { continue; }
                    ++Stats.ForestHits;
                    if (Floor.ImpactNormal.Z<=.5f) { continue; }
                    ++Stats.UpwardHits;
                    const FSurfaceSample Surface=Forest->SampleForestAudio(Floor.ImpactPoint);
                    Stats.MaxDepth=FMath::Max(Stats.MaxDepth,Surface.WaterDepthCm);
                    if (Surface.Surface!=ESurface::ShallowWater || Surface.WaterDepthCm<=2.5f)
                    {
                        ++Stats.DryHits;
                        continue;
                    }
                    Depth=Surface.WaterDepthCm;
                    At=Floor.ImpactPoint+FVector(0,0,Depth+5.f);
                    Stats.Ring=Ring;
                    return true;
                }
            }
            return false;
        }
'''
rep(old,new)
old='''            const auto TryWetDrip=[&](float PlayerDepth) -> bool
            {
                if (bLegacyWetDrip || Now<NextWetDripAllowed) { return false; }
                FVector At=FVector::ZeroVector; float Depth=0.f;
                if (!FindWetDripSite(Player,Forest.Get(),WetDripRandom,At,Depth)) { return false; }
                const TArray<int16> PCM=MakeWetDrips(WetDripRandom);
                UAudioComponent* Voice=PlaySpatial(Player,At,PCM,.34f,1800.f,WetDripRandom.FRandRange(.97f,1.04f));
                LastEvent=Voice; // replacement for the existing ambient voice, never layered'''
new='''            const TCHAR* WetReject=TEXT("not_attempted");
            const auto TryWetDrip=[&](float PlayerDepth) -> bool
            {
                if (bLegacyWetDrip) { WetReject=TEXT("legacy"); return false; }
                if (Now<NextWetDripAllowed) { WetReject=TEXT("cooldown"); return false; }
                FVector At=FVector::ZeroVector; float Depth=0.f;
                FWetDripProbeStats Stats;
                const bool bSite=FindWetDripSite(Player,Forest.Get(),WetDripRandom,At,Depth,Stats,bWetDripCheck);
                if (bWetDripCheck)
                {
                    UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_WET_DRIP_QA site event=%d found=%d probes=%d hits=%d forestHits=%d upwardHits=%d dryHits=%d maxDepthCm=%.2f ring=%d lastComponent=%s"),
                        Index,bSite,Stats.Trials,Stats.Hits,Stats.ForestHits,Stats.UpwardHits,Stats.DryHits,Stats.MaxDepth,
                        Stats.Ring,*Stats.LastComponent);
                }
                if (!bSite) { WetReject=TEXT("no_water_site"); return false; }
                const TArray<int16> PCM=MakeWetDrips(WetDripRandom);
                UAudioComponent* Voice=PlaySpatial(Player,At,PCM,.34f,1800.f,WetDripRandom.FRandRange(.97f,1.04f));
                // No spawned voice means no replacement: preserve old event
                // fallback and do not claim success or commit a wet cooldown.
                if (!Voice) { WetReject=TEXT("voice_null"); return false; }
                LastEvent=Voice; // replacement for the existing ambient voice, never layered'''
rep(old,new)
rep('Index,PlayerDepth,bBusy?TEXT("busy"):PlayerDepth<=2.5f?TEXT("dry_ground"):TEXT("no_water_site_or_cooldown"));','Index,PlayerDepth,bBusy?TEXT("busy"):PlayerDepth<=2.5f?TEXT("dry_ground"):WetReject);')
O.mkdir(parents=True)
(O/'RavenForestAudio.cpp').write_bytes(s.encode('utf-8'))
manifest={'version':'RAVEN_BG_WET_DRIP_SITE_FIX_V1','base_commit':subprocess.check_output(['git','-C',str(P),'rev-parse','HEAD'],text=True).strip(),'base_tree':subprocess.check_output(['git','-C',str(P),'rev-parse','HEAD^{tree}'],text=True).strip(),'baseline_sha256':expected,'candidate_sha256':{'RavenForestAudio.cpp':sha(O/'RavenForestAudio.cpp')},'unchanged_header_sha256':expected['RavenForestAudio.h'],'failed_actual_log_sha256':sha(P/'Saved'/'Logs'/'Ravenwood_BG_WetActual_20261226.log')}
(O/'BG_SiteFix_Manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
assert all(sha(SRC/n)==h for n,h in expected.items())
print(json.dumps(manifest,indent=2))
