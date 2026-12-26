$ErrorActionPreference='Stop'
Set-Location 'G:\Bear_or_man_UE59'
if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,cl,dotnet -ErrorAction SilentlyContinue){throw 'Another UE or build process is active.'}
$project='G:\Bear_or_man_UE59'; $engine='G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe'
$tests=@(
 @{Name='WatchSmokeRetry'; Seed=314159; Flags='-RavenHumanSmoke -RavenHumanWatchCheck'},
 @{Name='HumanSmoke'; Seed=314159; Flags='-RavenHumanSmoke -RavenHumanGaitCheck'},
 @{Name='LifecycleSmoke'; Seed=314159; Flags='-RavenHumanLifecycleSmoke'},
 @{Name='GameplaySmoke'; Seed=314159; Flags='-RavenGameplaySmoke'},
 @{Name='RouteWatch'; Seed=314159; Flags='-RavenHumanWatchCheck -RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch'},
 @{Name='RouteLegacy'; Seed=314159; Flags='-RavenLegacyHumanWatch -RavenHumanWatchCheck -RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch'},
 @{Name='NaturalSeed2'; Seed=271828; Flags='-RavenHumanWatchCheck -RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch'}
)
foreach($t in $tests){
  $log=Join-Path $project ('Saved\Logs\Ravenwood_AV_'+$t.Name+'_20261226.log')
  if(Test-Path -LiteralPath $log){throw ('Refusing to overwrite previous QA log: '+$log)}
  $arguments = "$project\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -RavenSeed=$($t.Seed) $($t.Flags) -abslog=$log"
  $p=Start-Process -FilePath $engine -ArgumentList $arguments -WindowStyle Hidden -PassThru
  Write-Host ('TEST='+$t.Name+' PID='+$p.Id)
  if(!$p.WaitForExit(360000)){Write-Host ('TEST='+$t.Name+' TIMEOUT, stop sequence without killing'); exit 3}
  Write-Host ('TEST='+$t.Name+' EXIT='+$p.ExitCode)
  if($p.ExitCode -ne 0){exit $p.ExitCode}
  if($t.Name -eq 'WatchSmokeRetry') {
    if(!(Select-String -LiteralPath $log -Pattern 'RAVEN_HUMAN_WATCH_SMOKE.*pass=1' -Quiet)){throw 'Watch smoke marker did not pass; stop and inspect before remaining tests.'}
  }
  Start-Sleep -Seconds 3
}
