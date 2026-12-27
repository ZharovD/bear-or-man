$ErrorActionPreference='Stop';$root='G:\Bear_or_man_UE59';$audit=Join-Path $root 'Saved\DC_HazelSurface_Audit';$mesh="$root\Content\Ravenwood\ForestFloor\Meshes\SM_Understory_Hazel.uasset";$r=Get-Content "$audit\DC_UE_Save_Receipt_V2.json" -Raw|ConvertFrom-Json
$old="$audit\Backup\SM_Understory_Hazel.uasset";$candidate="$audit\Backup\SM_Understory_Hazel_DC_Candidate.uasset"
if((git -C $root rev-parse HEAD) -ne '9f78a12738ebb47604743c410316f1e9a0e2441b' -or (Get-FileHash $mesh).Hash -ne $r.meshNew -or (Get-FileHash $old).Hash -ne $r.meshOld -or (Test-Path $candidate)){throw 'Invalid before pair'}
Copy-Item -LiteralPath $mesh -Destination $candidate;if((Get-FileHash $candidate).Hash -ne $r.meshNew){throw 'Candidate backup mismatch'}
& "$audit\Run_DC_Hazel_QA.ps1" -Variant Candidate -Version V2 -Mode Static -Seed 271828 -RunId DC_V2_PERF_STATIC
if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,UnrealPak,AutomationTool,Blender,Bear_or_man -ErrorAction SilentlyContinue){throw 'Busy'}
if((Get-FileHash $mesh).Hash -ne $r.meshNew){throw 'Mesh changed before swap'}
Copy-Item -LiteralPath $old -Destination $mesh -Force
try{
 if((Get-FileHash $mesh).Hash -ne $r.meshOld){throw 'Control restore mismatch'}
 & "$audit\Run_DC_Hazel_QA.ps1" -Variant Control -Version V2 -UnreferencedCandidate -Mode Static -Seed 271828 -RunId DC_OLD_PERF_STATIC
}
finally{
 if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,UnrealPak,AutomationTool,Blender,Bear_or_man -ErrorAction SilentlyContinue){throw 'Busy, do not overwrite running asset'}
 if((Get-FileHash $mesh).Hash -eq $r.meshOld -and (Get-FileHash $candidate).Hash -eq $r.meshNew){Copy-Item -LiteralPath $candidate -Destination $mesh -Force}
 else{throw 'Unexpected file change, do not overwrite'}
 if((Get-FileHash $mesh).Hash -ne $r.meshNew){throw 'Final exact candidate restore failed'}
 Write-Host 'DC candidate mesh restored exactly'
}
