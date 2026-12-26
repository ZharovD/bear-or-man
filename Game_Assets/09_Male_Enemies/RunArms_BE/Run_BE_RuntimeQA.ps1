$ErrorActionPreference='Stop';$root='G:\Bear_or_man_UE59';$exe='G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe';$screen=Join-Path $root 'Saved\Screenshots\WindowsEditor'
if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,blender -ErrorAction SilentlyContinue){throw 'Other UE/build active'}
$tests=@(
 @{Name='GaitShowcase';Flags='-RavenMaleShowcase -RavenMaleShowcaseRequireKnee -RavenMaleShowcaseTag=BE_FinalGait';Tag='BE_FinalGait'},
 @{Name='IdleShowcase';Flags='-RavenMaleShowcase -RavenMaleIdleShowcase -RavenMaleShowcaseTag=BE_IdleControl';Tag='BE_IdleControl'},
 @{Name='Gait';Flags='-RavenHumanSmoke -RavenHumanGaitCheck';Marker='RAVEN_HUMAN_SMOKE PASS'},
 @{Name='Watch';Flags='-RavenHumanSmoke -RavenHumanWatchCheck';Marker='RAVEN_HUMAN_WATCH_SMOKE idle=1.*thenRun=1 thenHit=1 pass=1'},
 @{Name='Lifecycle';Flags='-RavenHumanLifecycleSmoke';Marker='RAVEN_HUMAN_LIFECYCLE.*dead=1 stayed=1 fallen=1'},
 @{Name='Route';Flags='-RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch';Marker='RAVENWOOD_FRAME_CAPTURE n='}
)
foreach($t in $tests){
 $log=Join-Path $root "Saved\Logs\Ravenwood_BE_$($t.Name)_20261226.log";if(Test-Path -LiteralPath $log){throw 'Refuse log overwrite'}
 $start=Get-Date;$p=Start-Process -FilePath $exe -ArgumentList "$root\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -RavenSeed=314159 $($t.Flags) -abslog=$log" -WindowStyle Hidden -PassThru
 Write-Host "BE_TEST=$($t.Name) PID=$($p.Id)";if(!$p.WaitForExit(360000)){Write-Host 'TIMEOUT, sequence stopped without killing';exit 3};Write-Host "BE_TEST=$($t.Name) EXIT=$($p.ExitCode)";if($p.ExitCode -ne 0){exit $p.ExitCode}
 if($t.ContainsKey('Tag')){
  if(!(Select-String -LiteralPath $log -Pattern 'RAVEN_MALE_SHOWCASE_PASS models=3 captures=3' -Quiet)){throw 'Actual showcase did not pass'}
  $files=@(Get-ChildItem -LiteralPath $screen -Filter "Raven_Male_Showcase_$($t.Tag)_*.png" -File|Where-Object {$_.LastWriteTime -ge $start});if($files.Count -ne 3){throw "Expected 3 new screenshots for $($t.Tag), found $($files.Count)"}
 }
 if($t.ContainsKey('Marker') -and !(Select-String -LiteralPath $log -Pattern $t.Marker -Quiet)){throw "Missing success marker for $($t.Name)"}
 if($t.Name -eq 'Route' -and !(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_PERF_TORCH samples=.*unlit=0' -Quiet)){throw 'Unlit samples'}
 Start-Sleep -Seconds 3
}