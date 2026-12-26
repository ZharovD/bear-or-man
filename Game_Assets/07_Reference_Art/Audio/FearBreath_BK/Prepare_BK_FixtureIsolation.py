"""BK QA-only fixture isolation atop exact accepted BI. No live writes."""
import hashlib,json,sys,subprocess
from pathlib import Path
P=Path(sys.argv[1]).resolve();A=P/'Saved'/'BK_HorrorMechanic_Audit';O=A/'FixtureIsolationCandidate';S=P/'Source'/'Bear_or_man'
assert not O.exists()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
expected={'BearOrManCharacter.cpp':'30ddfc4da808a51b9567e864d1f404ff7808045e7796e8f3be97f0f46e95837f','BearOrManCharacter.h':'e37269de9e0b4c0e21effc9d0da9ce2d8f61d13beca0c26717be1c5f8dc29096','RavenForestAudio.cpp':'df86d2537bfde0557ee4b3b1350d4ed3ba45f2c6d46fcfb2f0accfbbceb1e174','RavenForestAudio.h':'dcfa7e743289d22d92cc742d01cb082579314b1e4b7e6c916bc26ad0cdb1c133'}
for n,h in expected.items():assert sha(S/n)==h,(n,'live source differs')
old=(S/'BearOrManCharacter.cpp').read_bytes()
anchor=b'''    if (FParse::Param(FCommandLine::Get(),TEXT("RavenDirectionalSprintCheck")))
    {
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_PLAYER_MOTION_QA npcSuppressed=1 fixtureOnly=1"));
        return;
    }
'''
patch=b'''    if (FParse::Param(FCommandLine::Get(),TEXT("RavenFearBreathCheck")))
    {
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_FEAR_BREATH_QA npcSuppressed=1 fixtureOnly=1"));
        return;
    }
'''
assert old.count(anchor)==1
start=old.index(b'void ABearOrManCharacter::SpawnTestEnemies()')
assert old.index(anchor)>old.index(b'#if !UE_BUILD_SHIPPING',start) and old.index(anchor)<old.index(b'#endif',start)
new=old.replace(anchor,anchor+patch,1)
assert new.replace(patch,b'',1)==old
O.mkdir(parents=True);(O/'BearOrManCharacter.cpp').write_bytes(new)
log=P/'Saved'/'Logs'/'Ravenwood_BK_FearDefault_20261226.log'
text=log.read_text(encoding='utf-8',errors='replace')
for fact in ('RAVENWOOD_FEAR_BREATH_QA emitted=1 count=1','rearmed=1','suppressed=cooldown','hpBefore=100.00 hpAfter=88.96 reason=foreign_health_change'):
    assert fact in text,fact
m={'version':'RAVEN_BK_FIXTURE_ISOLATION_V1','base_commit':subprocess.check_output(['git','-C',str(P),'rev-parse','HEAD'],text=True).strip(),'base_tree':subprocess.check_output(['git','-C',str(P),'rev-parse','HEAD^{tree}'],text=True).strip(),'baseline_sha256':expected,'candidate_sha256':{'BearOrManCharacter.cpp':sha(O/'BearOrManCharacter.cpp')},'failed_actual_log_sha256':sha(log),'static_proof':'remove sole inserted NS QA guard => exact original bytes; production spawn, fear, health, audio unchanged'}
(O/'BK_FixtureIsolation_Manifest.json').write_text(json.dumps(m,indent=2),encoding='utf-8')
assert all(sha(S/n)==h for n,h in expected.items())
print('RAVEN_BK_FIXTURE_ISOLATION_STATIC_PASS',json.dumps(m,indent=2))

