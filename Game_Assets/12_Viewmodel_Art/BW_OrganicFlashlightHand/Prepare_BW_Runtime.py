from pathlib import Path
import hashlib,json,difflib
R=Path(r'G:\Bear_or_man_UE59');P=Path(__file__).parent
pins={
'Source/Bear_or_man/RavenHands.cpp':'e624a52a60689cd8dd433c946303f584987a0c780a41dd7152a7fcd9da3a680a',
'Source/Bear_or_man/RavenHands.h':'b1f31dc79f7050dbacd68f645d4b76217e426e8cad50af260f00a171a7274471',
'Source/Bear_or_man/Flashlight.cpp':'c3131b94c309640b686a7feb414915ca4ad4a1958724f6e04ecb0176fedb183d',
'Content/Ravenwood/ReferenceArt/HandsBS/SM_BS_Hands_Flashlight.uasset':'5efadda9b926d293d1873f40d4bec44c1c9bc9bbc7b23172495879f2502d8d4f',
'Content/Ravenwood/ReferenceArt/HandsBS/M_BS_HandSkin.uasset':'8c43f754fde1ab2037822c8593eeed3b1d7f75336a49bffb0c5d8ec9a6a40f12',
'Content/Ravenwood/Props/SM_R18_Flashlight.uasset':'be538043b19eb624dec8a65737416c4ec5df43b3887d777ff5f0510160301b34'}
sha=lambda b:hashlib.sha256(b).hexdigest()
for k,v in pins.items():assert sha((R/k).read_bytes())==v,(k,'base changed')
base=(R/'Source/Bear_or_man/RavenHands.cpp').read_bytes()
eol=b'\r\n' if base.count(b'\r\n')==base.count(b'\n') else b'\n'
def rep(b,a,c):
    a=a.encode().replace(b'\n',eol);c=c.encode().replace(b'\n',eol)
    assert b.count(a)==1,(a,b.count(a));return b.replace(a,c)
f=rep(base,'''bool InstallAuthoredHands(UProceduralMeshComponent* M,const TCHAR* Pose)''','''bool InstallAuthoredHands(UProceduralMeshComponent* M,const TCHAR* Pose,const TCHAR* FlashlightArtwork=nullptr)''')
f=rep(f,'''    const FString Name=FString::Printf(TEXT("SM_BS_Hands_%s"),Pose);''','''    const FString Name=FlashlightArtwork?FString(FlashlightArtwork):FString::Printf(TEXT("SM_BS_Hands_%s"),Pose);''')
f=rep(f,'''    if(!FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyHands"))&&InstallAuthoredHands(M,Pose)){return M;}''','''    if(!FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyHands")))
    {
        // Flashlight visual only. Keep the four accepted BS meshes unmodified.
        // Missing/invalid organic art falls back to the exact accepted BS
        // flashlight hand, then the original procedural fallback if needed.
        if(bFlashlight&&!FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyFlashlightHandOrganic"))&&
            InstallAuthoredHands(M,Pose,TEXT("SM_BW_Hands_FlashlightOrganic"))){return M;}
        if(InstallAuthoredHands(M,Pose)){return M;}
    }''')
# No other function/body uses the new alternative; no change to components/scale/collision or any other pose.
for term in (b'NewObject<UProceduralMeshComponent>',b'SetCollisionEnabled',b'SetRelativeScale3D',b'SetOnlyOwnerSee',b'SetGenerateOverlapEvents'):
    assert f.count(term)==base.count(term),(term,f.count(term),base.count(term))
stage=P/'Stage';stage.mkdir(exist_ok=True);(stage/'RavenHands.cpp').write_bytes(f)
(P/'RavenHands.cpp.diff').write_bytes(''.join(difflib.unified_diff(base.decode().splitlines(keepends=True),f.decode().splitlines(keepends=True),'a/RavenHands.cpp','b/RavenHands.cpp')).encode())
manifest=dict(base=pins,stage_sha256=sha(f),builder_sha256=sha((P/'Build_BW_FlashlightHand.py').read_bytes()),actual_blender_manifest_sha256=sha((P/'Candidate/BW_FlashlightHand_Manifest.json').read_bytes()),importer_sha256=sha((P/'Import_BW_FlashlightHand_UE_Actual.py').read_bytes()),source_only=True)
(P/'RuntimeManifest.json').write_text(json.dumps(manifest,indent=2));print(json.dumps(manifest,indent=2))
