param([ValidateSet('Capture','Regression','Perf','All')][string]$Mode='Capture',[string]$RunId='20261226')
$ErrorActionPreference='Stop'
$root='G:\Bear_or_man_UE59';$audit=Join-Path $root 'Saved\BR_ForestPolish_Audit\RebasedUnderCD\QA';$screen=Join-Path $root 'Saved\Screenshots\WindowsEditor';
if($RunId -notmatch '^[A-Za-z0-9_-]+$'){throw 'Invalid RunId'}
if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,UnrealPak,AutomationTool,blender,Bear_or_man -ErrorAction SilentlyContinue){throw 'Other game/engine/build/art process active; do not interrupt user game'}
$exe='G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe';$tests=@()
foreach($seed in @(314159,271828)){foreach($state in @('Control','Candidate')){
 $old=if($state -eq 'Control'){'-RavenNoSplitLimb'}else{''}
 if($Mode -in @('Capture','All')){
  $tests+=@{Name="Capture13_${seed}_${state}";Seed=$seed;Kind=13;Flags="-RavenCapture=13 -RavenSplitLimbCheck -RavenWindForce=0.06 -RavenDarkDeadfallCheck -RavenWindthrowCheck $old"}
 }
 if($Mode -in @('Regression','All')){
  $tests+=@{Name="Stream_${seed}_${state}";Seed=$seed;Kind=0;Flags="-RavenStreamCheck -RavenLandmarkCheck -RavenMushroomCheck -RavenCoverCRC -RavenSplitLimbCheck -RavenDampTrunkCheck -RavenDarkDeadfallCheck -RavenWindthrowCheck $old"}
  $tests+=@{Name="Wet_${seed}_${state}";Seed=$seed;Kind=0;Flags="-RavenWetStreamCheck -RavenSplitLimbCheck -RavenDampTrunkCheck -RavenDarkDeadfallCheck -RavenWindthrowCheck $old"}
  if($seed -eq 314159){
   $tests+=@{Name="Wind_${seed}_${state}";Seed=$seed;Kind=0;Flags="-RavenWindCheck -RavenPerfCapture -RavenPerfAutoQuit -RavenPerfTorch $old"}
   $tests+=@{Name="Contact_${seed}_${state}";Seed=$seed;Kind=0;Flags="-RavenGrassContactCheck $old"}
  }
 }
 if($Mode -in @('Perf','All')){
  $tests+=@{Name="Static_${seed}_${state}";Seed=$seed;Kind=0;Flags="-RavenPerfCapture -RavenPerfAutoQuit -RavenPerfTorch $old"}
  $tests+=@{Name="Route_${seed}_${state}";Seed=$seed;Kind=0;Flags="-RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch $old"}
 }
}}
foreach($t in $tests){
 if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,UnrealPak,AutomationTool,blender,Bear_or_man -ErrorAction SilentlyContinue){throw 'Other app active; sequence stopped without killing it'}
 $label=$t.Name;$seed=$t.Seed;$kind=$t.Kind;$log=Join-Path $root "Saved\Logs\Ravenwood_BR_${label}_${RunId}.log"
 if(Test-Path -LiteralPath $log){throw "No overwrite: $log"}
 if($kind){foreach($light in @('On','Off')){if(Test-Path -LiteralPath (Join-Path $audit "${label}_${light}_${RunId}.png")){throw 'No overwrite proof'}}}
 $start=Get-Date
 $proc=Start-Process -FilePath $exe -ArgumentList "$root\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -RavenSeed=$seed $($t.Flags) -abslog=$log" -WindowStyle Hidden -PassThru
 Write-Host "BR_TEST=$label PID=$($proc.Id)"
 if(!$proc.WaitForExit(360000)){throw 'Timeout; stopped sequence without killing engine'}
 Write-Host "BR_TEST=$label EXIT=$($proc.ExitCode)"
 if($proc.ExitCode -ne 0){exit $proc.ExitCode}
 if(Select-String -LiteralPath $log -Pattern 'Fatal error:|Assertion failed:|Ensure condition failed:|Failed to compile Material|Error compiling Material|LogShaderCompilers: Error:|RAVENWOOD_SPLIT_LIMB_CAPTURE (preflight failed|range mismatch|index mismatch|actual geometry CRC mismatch|no safe target)' -Quiet){throw "Engine/shader or BR proof failure: $label"}
 if($kind){
  if(!(Select-String -LiteralPath $log -Pattern "RAVENWOOD_CAPTURE kind=$kind pose=" -SimpleMatch -Quiet)){throw 'Missing actual camera pose'}
  if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_SPLIT_LIMB_CAPTURE control=' -SimpleMatch -Quiet)){throw 'Missing actual target geometry proof'}
  foreach($light in @('On','Off')){$f=Get-Item -LiteralPath (Join-Path $screen "Raven_Ref_After_${kind}_${light}.png");if($f.LastWriteTime -lt $start){throw 'Stale capture'};Copy-Item -LiteralPath $f.FullName -Destination (Join-Path $audit "${label}_${light}_${RunId}.png")}
 }
 Start-Sleep -Seconds 3
}
Write-Host "BR_RUN_${Mode}_PASS process exits only; run analyzer and review actual appearance"
