from pathlib import Path
import hashlib,json,difflib
R=Path(r'G:\Bear_or_man_UE59');P=Path(__file__).parent
pins={
'Source/Bear_or_man/RavenHands.cpp':'3fee4bfb999a5b6672df5361b387c0b528c360fb9c8e41078f633e00414074c8',
'Source/Bear_or_man/RavenHands.h':'b1f31dc79f7050dbacd68f645d4b76217e426e8cad50af260f00a171a7274471',
'Source/Bear_or_man/Flashlight.cpp':'c3131b94c309640b686a7feb414915ca4ad4a1958724f6e04ecb0176fedb183d',
'Content/Ravenwood/ReferenceArt/HandsBS/SM_BS_Hands_Long.uasset':'91b23e65878a3605fac1a9699e124f99dd423c699706fd310e87f4446898f846',
'Content/Ravenwood/ReferenceArt/HandsBS/SM_BW_Hands_FlashlightOrganic.uasset':'892a9a63af2a3bcc8cfd5f61d4b0a1c254b68b877987e0f7c3ff2c3d60dc0740',
'Content/Ravenwood/ReferenceArt/HandsBS/M_BS_HandSkin.uasset':'8c43f754fde1ab2037822c8593eeed3b1d7f75336a49bffb0c5d8ec9a6a40f12'}
sha=lambda b:hashlib.sha256(b).hexdigest()
for k,v in pins.items():assert sha((R/k).read_bytes())==v,(k,'base changed')
base=(R/'Source/Bear_or_man/RavenHands.cpp').read_bytes()
eol=b'\r\n' if base.count(b'\r\n')==base.count(b'\n') else b'\n'
def rep(b,a,c):
    a=a.encode().replace(b'\n',eol);c=c.encode().replace(b'\n',eol)
    assert b.count(a)==1,(a,b.count(a));return b.replace(a,c)
f=rep(base,'''        if(InstallAuthoredHands(M,Pose)){return M;}''','''        // Long visual hand art only, with independent opt-out to the
        // accepted BS Long art. Keep the existing BW flashlight choice above
        // and every other pose, attachment, animation and gameplay untouched.
        if(!bFlashlight&&!bHeavy&&!bPistol&&!FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyLongHandOrganic"))&&
            InstallAuthoredHands(M,Pose,TEXT("SM_BX_Hands_LongOrganic"))){return M;}
        if(InstallAuthoredHands(M,Pose)){return M;}''')
for term in (b'NewObject<UProceduralMeshComponent>',b'SetCollisionEnabled',b'SetRelativeScale3D',b'SetOnlyOwnerSee',b'SetGenerateOverlapEvents',b'RavenLegacyFlashlightHandOrganic',b'SM_BW_Hands_FlashlightOrganic'):
    assert f.count(term)==base.count(term),(term,f.count(term),base.count(term))
stage=P/'Stage';stage.mkdir(exist_ok=True);(stage/'RavenHands.cpp').write_bytes(f)
(P/'RavenHands.cpp.diff').write_bytes(''.join(difflib.unified_diff(base.decode().splitlines(keepends=True),f.decode().splitlines(keepends=True),'a/RavenHands.cpp','b/RavenHands.cpp')).encode())
manifest=dict(base_head_parent_reported='6a2a74b',base=pins,stage_sha256=sha(f),builder_sha256=sha((P/'Build_BX_LongHandArt.py').read_bytes()),actual_blender_manifest_sha256=sha((P/'Candidate/BX_LongHandArt_Manifest.json').read_bytes()),importer_sha256=sha((P/'Import_BX_LongHandArt_UE_Actual.py').read_bytes()),source_only=True)
(P/'RuntimeManifest.json').write_text(json.dumps(manifest,indent=2));print(json.dumps(manifest,indent=2))
