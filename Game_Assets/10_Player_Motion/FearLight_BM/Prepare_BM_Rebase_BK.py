"""Rebase BM isolated candidate onto exact BK fixture-only Character guard."""
import hashlib,json,sys,subprocess
from pathlib import Path
P=Path(sys.argv[1]).resolve();A=P/'Saved'/'BM_FearMechanic_Audit';Old=A/'Candidate';O=A/'CandidateV2'
B=P/'Saved'/'BK_HorrorMechanic_Audit'/'FixtureIsolationCandidate'
assert not O.exists()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
m=json.loads((Old/'BM_Manifest.json').read_text(encoding='utf-8'));bk=json.loads((B/'BK_FixtureIsolation_Manifest.json').read_text(encoding='utf-8'))
assert m['version']=='RAVEN_BM_FEAR_LIGHT_V1' and bk['version']=='RAVEN_BK_FIXTURE_ISOLATION_V1'
assert m['baseline_sha256']['BearOrManCharacter.cpp']==bk['baseline_sha256']['BearOrManCharacter.cpp']
assert m['baseline_sha256']['BearOrManCharacter.h']==bk['baseline_sha256']['BearOrManCharacter.h']
assert all(m['protected_BK_audio_not_modified'][n]==bk['baseline_sha256'][n] for n in ('RavenForestAudio.cpp','RavenForestAudio.h'))
for n,h in m['candidate_sha256'].items():assert sha(Old/n)==h,(n,'old BM candidate changed')
base=(B/'BearOrManCharacter.cpp').read_bytes()
assert sha(B/'BearOrManCharacter.cpp')==bk['candidate_sha256']['BearOrManCharacter.cpp']
patch=b'''    if (FParse::Param(FCommandLine::Get(),TEXT("RavenFearBreathCheck")))
    {
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_FEAR_BREATH_QA npcSuppressed=1 fixtureOnly=1"));
        return;
    }
'''
assert base.count(patch)==1
assert hashlib.sha256(base.replace(patch,b'',1)).hexdigest()==m['baseline_sha256']['BearOrManCharacter.cpp']
old=(Old/'BearOrManCharacter.cpp').read_bytes()
anchor=b'''    if (FParse::Param(FCommandLine::Get(),TEXT("RavenDirectionalSprintCheck")))
    {
        UE_LOG(LogTemp,Display,TEXT("RAVENWOOD_PLAYER_MOTION_QA npcSuppressed=1 fixtureOnly=1"));
        return;
    }
'''
assert old.count(anchor)==1 and old.count(patch)==0
new=old.replace(anchor,anchor+patch,1)
assert new.replace(patch,b'',1)==old
O.mkdir(parents=True)
(O/'BearOrManCharacter.cpp').write_bytes(new)
for n in ('BearOrManCharacter.h','Flashlight.cpp','Flashlight.h'):
    (O/n).write_bytes((Old/n).read_bytes());assert sha(O/n)==m['candidate_sha256'][n]
out=dict(m)
out['version']='RAVEN_BM_FEAR_LIGHT_V2_BK_FIXTURE_REBASE'
out['base_commit_at_staging']=subprocess.check_output(['git','-C',str(P),'rev-parse','HEAD'],text=True).strip()
out['base_tree_at_staging']=subprocess.check_output(['git','-C',str(P),'rev-parse','HEAD^{tree}'],text=True).strip()
out['baseline_sha256']=dict(m['baseline_sha256'])
out['baseline_sha256']['BearOrManCharacter.cpp']=bk['candidate_sha256']['BearOrManCharacter.cpp']
out['candidate_sha256']={n:sha(O/n) for n in m['candidate_sha256']}
out['original_bm_manifest_sha256']=sha(Old/'BM_Manifest.json')
out['bk_fixture_manifest_sha256']=sha(B/'BK_FixtureIsolation_Manifest.json')
out['qualification']='exact staged BK QA-only baseline; no dependence on live source changing during staging. Verify matching four live hashes before apply.'
out['static_rebase_proof']='remove sole BK NS QA guard from rebased BM cpp => exact old BM cpp; other three candidates byte-identical; remove same guard from staged BK base => exact accepted BI cpp'
(O/'BM_Manifest.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print('RAVEN_BM_REBASE_STATIC_PASS',json.dumps(out,indent=2))
