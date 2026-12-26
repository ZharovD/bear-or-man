from pathlib import Path
import hashlib,json,difflib
R=Path(r'G:\Bear_or_man_UE59');P=Path(__file__).parent
pins={
'Source/Bear_or_man/RavenHands.cpp':'f2a94c697fc0b60c8abb4906a6bbf317e2b03da4bd052bd7b1f13f123f0a579a',
'Source/Bear_or_man/RavenHands.h':'b1f31dc79f7050dbacd68f645d4b76217e426e8cad50af260f00a171a7274471',
'Source/Bear_or_man/Flashlight.cpp':'c3131b94c309640b686a7feb414915ca4ad4a1958724f6e04ecb0176fedb183d',
'Content/Ravenwood/ReferenceArt/HandsBS/SM_BS_Hands_Heavy.uasset':'2a4306b094e5ae6b5c534374dc8170dec3bf0f660d60a62ec8d334b9b787f3ee',
'Content/Ravenwood/ReferenceArt/HandsBS/SM_BY_Hands_PistolOrganic.uasset':'07360731b325b893f73927ac5419c44c43f63da52a47d6963334723fd583cb2d',
'Content/Ravenwood/ReferenceArt/HandsBS/SM_BW_Hands_FlashlightOrganic.uasset':'892a9a63af2a3bcc8cfd5f61d4b0a1c254b68b877987e0f7c3ff2c3d60dc0740',
'Content/Ravenwood/ReferenceArt/HandsBS/SM_BX_Hands_LongOrganic.uasset':'69276e2947edf9f654d89fde4ef19e38af0d295c09cc04d2452c092a9261aaf6',
'Content/Ravenwood/ReferenceArt/HandsBS/M_BS_HandSkin.uasset':'8c43f754fde1ab2037822c8593eeed3b1d7f75336a49bffb0c5d8ec9a6a40f12'}
sha=lambda b:hashlib.sha256(b).hexdigest()
for k,v in pins.items():assert sha((R/k).read_bytes())==v,(k,'base changed')
base=(R/'Source/Bear_or_man/RavenHands.cpp').read_bytes()
eol=b'\r\n' if base.count(b'\r\n')==base.count(b'\n') else b'\n'
def rep(b,a,c):
    a=a.encode().replace(b'\n',eol);c=c.encode().replace(b'\n',eol)
    assert b.count(a)==1,(a,b.count(a));return b.replace(a,c)
f=rep(base,'''        if(InstallAuthoredHands(M,Pose)){return M;}''','''        // Existing Heavy-designated decorative hand pose only. Independent
        // opt-out to accepted BS art, with BW, BX and BY choices above unchanged.
        if(!bFlashlight&&bHeavy&&!FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyHeavyHandOrganic"))&&
            InstallAuthoredHands(M,Pose,TEXT("SM_BZ_Hands_HeavyOrganic"))){return M;}
        if(InstallAuthoredHands(M,Pose)){return M;}''')
for term in (b'NewObject<UProceduralMeshComponent>',b'SetCollisionEnabled',b'SetRelativeScale3D',b'SetOnlyOwnerSee',b'SetGenerateOverlapEvents',b'RavenLegacyFlashlightHandOrganic',b'SM_BW_Hands_FlashlightOrganic',b'RavenLegacyLongHandOrganic',b'SM_BX_Hands_LongOrganic',b'RavenLegacyPistolHandOrganic',b'SM_BY_Hands_PistolOrganic'):
    assert f.count(term)==base.count(term),(term,f.count(term),base.count(term))
stage=P/'Stage';stage.mkdir(exist_ok=True);(stage/'RavenHands.cpp').write_bytes(f)
(P/'RavenHands.cpp.diff').write_bytes(''.join(difflib.unified_diff(base.decode().splitlines(keepends=True),f.decode().splitlines(keepends=True),'a/RavenHands.cpp','b/RavenHands.cpp')).encode())
manifest=dict(base_head_parent_reported='8ffe4b9',base=pins,stage_sha256=sha(f),builder_sha256=sha((P/'Build_BZ_HeavyHandArt.py').read_bytes()),actual_blender_manifest_sha256=sha((P/'Candidate/BZ_HeavyHandArt_Manifest.json').read_bytes()),importer_sha256=sha((P/'Import_BZ_HeavyHandArt_UE_Actual.py').read_bytes()),source_only=True)
(P/'RuntimeManifest.json').write_text(json.dumps(manifest,indent=2));print(json.dumps(manifest,indent=2))
