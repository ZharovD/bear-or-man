param([string]$RunId='CE_Default_V1')
$ErrorActionPreference='Stop'
$root='G:\Bear_or_man_UE59';$audit=Join-Path $root 'Saved\CE_NearBeamAudit\QA';$screen=Join-Path $root 'Saved\Screenshots\WindowsEditor';
if($RunId -notmatch '^[A-Za-z0-9_-]+$'){throw 'Invalid RunId'}
function CheckIdle {if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,UnrealPak,AutomationTool,blender,Bear_or_man -ErrorAction SilentlyContinue){throw 'Other game/engine/build/art process active; do not interrupt user game'}}
CheckIdle
$manifest=Get-Content -Raw (Join-Path $root 'Saved\CE_NearBeamAudit\DefaultCandidate\DefaultManifest.json') | ConvertFrom-Json
$live=Join-Path $root 'Source\Bear_or_man'
foreach($n in @('Flashlight.h','ForestGenerator.cpp')){
 if((Get-FileHash (Join-Path $live $n) -Algorithm SHA256).Hash.ToLower() -ne $manifest.base_source.$n){throw "Source guard $n"}
}
if((Get-FileHash (Join-Path $live 'Flashlight.cpp') -Algorithm SHA256).Hash.ToLower() -ne $manifest.candidate_flashlight_cpp){throw 'Default source guard'}
if((Get-FileHash (Join-Path $root 'Content\Ravenwood\ReferenceArt\NearBeam_CE\M_CE_NearBeamSoft.uasset') -Algorithm SHA256).Hash.ToLower() -ne $manifest.material_sha256){throw 'Material guard'}
$exe='G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe';$tests=@()
$states=@('Control','Candidate')
foreach($seed in @(314159,271828)){
 foreach($state in $states){
  $soft=if($state -eq 'Control'){'-RavenLegacyNearBeam'}else{''}
  $kind=if($seed -eq 314159){13}else{3}
  $life=if($kind -eq 13){'-RavenNearBeamLifecycleCheck'}else{''}
  $tests+=@{Name="Capture${kind}_${seed}_${state}";Seed=$seed;Kind=$kind;Flags="-RavenCapture=$kind -RavenNearBeamCheck -RavenWindForce=0.06 $life $soft"}
 }
}
foreach($t in $tests){
 CheckIdle
 $label=$t.Name;$seed=$t.Seed;$kind=$t.Kind;$log=Join-Path $root "Saved\Logs\Ravenwood_CE_${label}_${RunId}.log"
 if(Test-Path -LiteralPath $log){throw "No overwrite: $log"}
 if($kind){foreach($light in @('On','Off')){if(Test-Path -LiteralPath (Join-Path $audit "${label}_${light}_${RunId}.png")){throw 'No overwrite proof'}}}
 $start=Get-Date
 $proc=Start-Process -FilePath $exe -ArgumentList "$root\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -WinX=1920 -WinY=0 -RavenSeed=$seed $($t.Flags) -abslog=$log" -WindowStyle Normal -PassThru
 Write-Host "CE_TEST=$label PID=$($proc.Id)"
 if(!$proc.WaitForExit(360000)){throw 'Timeout; stopped sequence without killing engine'}
 Write-Host "CE_TEST=$label EXIT=$($proc.ExitCode)"
 if($proc.ExitCode -ne 0){exit $proc.ExitCode}
 if(Select-String -LiteralPath $log -Pattern 'Fatal error:|Assertion failed:|Ensure condition failed:|Failed to compile Material|Error compiling Material|LogShaderCompilers: Error:' -Quiet){throw "Engine/shader failure: $label"}
 if($kind){
  foreach($marker in @("RAVENWOOD_CAPTURE kind=$kind pose=","RAVENWOOD_CE_DEPTH_VIEW kind=$kind","RAVENWOOD_CE_BEAM phase=")){
   if(!(Select-String -LiteralPath $log -Pattern $marker -SimpleMatch -Quiet)){throw "Missing marker $marker"}
  }
  if($kind -eq 13 -and !(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_CE_LIFECYCLE .*pass=1' -Quiet)){throw 'Missing successful actual lifecycle'}
  foreach($light in @('On','Off')){$f=Get-Item -LiteralPath (Join-Path $screen "Raven_Ref_After_${kind}_${light}.png");if($f.LastWriteTime -lt $start){throw 'Stale capture'};Copy-Item -LiteralPath $f.FullName -Destination (Join-Path $audit "${label}_${light}_${RunId}.png")}
 }
 Start-Sleep -Seconds 3
}
Write-Host "CE_DEFAULT_TARGETED_RUN_PASS process exits only; run analyzer and review actual appearance"
