param([ValidateSet('Capture','Perf')][string]$Mode='Capture',[string]$RunId='20261226',[switch]$Reverse,[ValidateSet('All','NearGate','Remaining')][string]$CaptureGroup='All')
$ErrorActionPreference='Stop'
$root='G:\Bear_or_man_UE59';$audit=Join-Path $root 'Saved\CE_NearBeamAudit\QA';$screen=Join-Path $root 'Saved\Screenshots\WindowsEditor';
if($RunId -notmatch '^[A-Za-z0-9_-]+$'){throw 'Invalid RunId'}
function CheckIdle {if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,UnrealPak,AutomationTool,blender,Bear_or_man -ErrorAction SilentlyContinue){throw 'Other game/engine/build/art process active; do not interrupt user game'}}
CheckIdle
$exe='G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe';$tests=@()
$states=if($Reverse){@('Candidate','Control')}else{@('Control','Candidate')}
foreach($seed in @(314159,271828)){
 foreach($state in $states){
  $soft=if($state -eq 'Candidate'){'-RavenNearBeamSoft'}else{''}
  if($Mode -eq 'Capture'){
   $kinds=if($seed -eq 314159){@(13,1,3,10)}else{@(13,1,3)}
   foreach($kind in $kinds){
    $isGate=($seed -eq 314159 -and $kind -eq 13)
    if($CaptureGroup -eq 'NearGate' -and !$isGate){continue}
    if($CaptureGroup -eq 'Remaining' -and $isGate){continue}
    $life=if($kind -eq 13){'-RavenNearBeamLifecycleCheck'}else{''}
    $tests+=@{Name="Capture${kind}_${seed}_${state}";Seed=$seed;Kind=$kind;Flags="-RavenCapture=$kind -RavenNearBeamCheck -RavenWindForce=0.06 $life $soft"}
   }
  }else{
   $tests+=@{Name="Static_${seed}_${state}";Seed=$seed;Kind=0;Flags="-RavenPerfCapture -RavenPerfAutoQuit -RavenPerfTorch $soft"}
   $tests+=@{Name="Route_${seed}_${state}";Seed=$seed;Kind=0;Flags="-RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch $soft"}
  }
 }
}
foreach($t in $tests){
 CheckIdle
 $label=$t.Name;$seed=$t.Seed;$kind=$t.Kind;$log=Join-Path $root "Saved\Logs\Ravenwood_CE_${label}_${RunId}.log"
 if(Test-Path -LiteralPath $log){throw "No overwrite: $log"}
 if($kind){foreach($light in @('On','Off')){if(Test-Path -LiteralPath (Join-Path $audit "${label}_${light}_${RunId}.png")){throw 'No overwrite proof'}}}
 $start=Get-Date
 $proc=Start-Process -FilePath $exe -ArgumentList "$root\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -RavenSeed=$seed $($t.Flags) -abslog=$log" -WindowStyle Hidden -PassThru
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
Write-Host "CE_RUN_${Mode}_PASS process exits only; run analyzer and review actual appearance"
