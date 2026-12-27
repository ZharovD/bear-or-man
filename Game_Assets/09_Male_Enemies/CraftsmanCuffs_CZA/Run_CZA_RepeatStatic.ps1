$ErrorActionPreference='Stop';$root='G:\Bear_or_man_UE59';$q=Join-Path $root 'Saved\CZ_Cuff_Audit\CraftsmanUE'
$rel='Content\Ravenwood\Enemies\CH_Broad_Craftsman\CH_Broad_Craftsman.uasset';$live=Join-Path $root $rel;$backup=Join-Path $q ('PreImport_Backup\'+$rel);$candidate=Join-Path $q 'Candidate_CZA_Craftsman.uasset';$new='C1291EBDFF6E70B570A3F3DB8ACE9F6B313A1ABC06905BBD26EF4D94C6D5A111';$old='196F0F646ABBBE8957F83A4C36B03DFC1B88DFF1A78DA7C30A97E84634C7ED9E';$expected=' M Content/Ravenwood/Enemies/CH_Broad_Craftsman/CH_Broad_Craftsman.uasset'
function Idle {if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,UnrealPak,AutomationTool,Blender,Bear_or_man -ErrorAction SilentlyContinue){throw 'Busy'}}
function FileSha($path){(Get-FileHash -LiteralPath $path).Hash}
Idle;if((git -C $root rev-parse HEAD) -ne 'a854ba1677d36bcc5ba90b9710c1238ffa722e86' -or @(git -C $root status --short).Count -ne 1 -or (git -C $root status --short) -ne $expected -or (FileSha $live) -ne $new -or (FileSha $backup) -ne $old -or (Test-Path $candidate)){throw 'unexpected initial scope/hash'}
Copy-Item -LiteralPath $live -Destination $candidate;if((FileSha $candidate) -ne $new){throw 'archive mismatch'}
Copy-Item -LiteralPath $backup -Destination $live -Force;if((FileSha $live) -ne $old -or @(git -C $root status --short).Count){throw 'baseline restore mismatch'}
& "$q\Run_CZA_Forest.ps1" -Variant Control -Mode Static -Seed 314159 -RunId CZA_REPEAT_CONTROL_STATIC_V1
Idle;if((FileSha $live) -ne $old -or (FileSha $candidate) -ne $new -or @(git -C $root status --short).Count){throw 'baseline modified during runtime'}
Copy-Item -LiteralPath $candidate -Destination $live -Force;if((FileSha $live) -ne $new -or (git -C $root status --short) -ne $expected){throw 'candidate restore mismatch'}
& "$q\Run_CZA_Forest.ps1" -Variant Candidate -Mode Static -Seed 314159 -RunId CZA_REPEAT_CANDIDATE_STATIC_V1 -CandidateHash $new

