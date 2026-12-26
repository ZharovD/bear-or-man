from pathlib import Path
import hashlib,json,difflib
P=Path(r'G:\Bear_or_man_UE59');A=P/'Saved/CE_NearBeamAudit';D=A/'DefaultCandidate';live=P/'Source/Bear_or_man'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
pins=json.loads((A/'Candidate/SourceManifest.json').read_text())['candidate_source_sha256']
for name,h in pins.items():assert sha(live/name)==h
mat=P/'Content/Ravenwood/ReferenceArt/NearBeam_CE/M_CE_NearBeamSoft.uasset'
assert sha(mat)=='936849943052b2618303576a195662eda2e0b97fecf29b9a8820bd577749c441'
src=(live/'Flashlight.cpp').read_bytes()
def replace_exact(s,old,new):
 for nl in (b'\r\n',b'\n'):
  a=old.replace(b'\n',nl);b=new.replace(b'\n',nl)
  if s.count(a)==1:return s.replace(a,b)
 raise ValueError(old)
out=replace_exact(src,b'    // Bounded optional experiment; no work or mutation in ordinary default play.\n    if(!FParse::Param(FCommandLine::Get(),TEXT("RavenNearBeamSoft")) ||\n        FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyNearBeam")) ||',b'    // CE accepted for ordinary local held play; historical opt-in remains compatible.\n    // Explicit legacy or baseline always wins, including over the historical flag.\n    if(FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyNearBeam")) ||')
out=replace_exact(out,b'phase=%s requested=%d applied=%d held=%d',b'phase=%s requested=%d optIn=%d legacy=%d applied=%d held=%d')
out=replace_exact(out,b'Phase,FParse::Param(FCommandLine::Get(),TEXT("RavenNearBeamSoft"))?1:0,NearBeamAppliedMaterial?1:0,',b'Phase,(!FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyNearBeam"))&&!FParse::Param(FCommandLine::Get(),TEXT("RavenBaseline")))?1:0,\n        FParse::Param(FCommandLine::Get(),TEXT("RavenNearBeamSoft"))?1:0,\n        (FParse::Param(FCommandLine::Get(),TEXT("RavenLegacyNearBeam"))||FParse::Param(FCommandLine::Get(),TEXT("RavenBaseline")))?1:0,NearBeamAppliedMaterial?1:0,')
(D/'Flashlight.cpp').write_bytes(out)
(D/'Flashlight.cpp.diff').write_text(''.join(difflib.unified_diff(src.decode().splitlines(True),out.decode().splitlines(True),fromfile='old/Flashlight.cpp',tofile='new/Flashlight.cpp')),encoding='utf-8')
r=(A/'Candidate/UE_CE_MaterialReceipt.json')
m=dict(version='CE_DEFAULT_CANDIDATE_PENDING_ACTUAL',base_source=pins,candidate_flashlight_cpp=sha(D/'Flashlight.cpp'),material_sha256=sha(mat),material_receipt_sha256=sha(r),default_local_held=True,legacy_flags=['RavenLegacyNearBeam','RavenBaseline'],historical_optin_compatible=True)
(D/'DefaultManifest.json').write_text(json.dumps(m,indent=2),encoding='utf-8')
print(json.dumps(m,indent=2))
