$ErrorActionPreference='Stop';$root='G:\Bear_or_man_UE59';$exe='G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe'
if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,blender -ErrorAction SilentlyContinue){throw 'Other UE/build active'}
$tests=@(
 @{Name='StreamControl';Flags='-RavenStreamCheck -RavenMushroomCheck -RavenLandmarkCheck -RavenWindthrowCheck -RavenSenescentFernCheck -RavenColdCampCheck -RavenNoColdCampTrace'},
 @{Name='StreamCandidate';Flags='-RavenStreamCheck -RavenMushroomCheck -RavenLandmarkCheck -RavenWindthrowCheck -RavenSenescentFernCheck -RavenColdCampCheck'},
 @{Name='WetCandidate';Flags='-RavenWetStreamCheck -RavenColdCampCheck'},
 @{Name='StaticControl';Flags='-RavenPerfCapture -RavenPerfAutoQuit -RavenPerfTorch -RavenNoColdCampTrace'},
 @{Name='StaticCandidate';Flags='-RavenPerfCapture -RavenPerfAutoQuit -RavenPerfTorch'},
 @{Name='RouteControl';Flags='-RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch -RavenNoColdCampTrace'},
 @{Name='RouteCandidate';Flags='-RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch'}
)
foreach($t in $tests){
 $log=Join-Path $root "Saved\Logs\Ravenwood_BD_$($t.Name)_20261226.log";if(Test-Path -LiteralPath $log){throw 'Refuse log overwrite'}
 $p=Start-Process -FilePath $exe -ArgumentList "$root\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -RavenSeed=314159 $($t.Flags) -abslog=$log" -WindowStyle Hidden -PassThru
 Write-Host "BD_TEST=$($t.Name) PID=$($p.Id)";if(!$p.WaitForExit(360000)){Write-Host 'TIMEOUT, sequence stopped without killing';exit 3};Write-Host "BD_TEST=$($t.Name) EXIT=$($p.ExitCode)";if($p.ExitCode -ne 0){exit $p.ExitCode}
 if($t.Name -like 'Stream*' -and !(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_EDGE_CHECK' -Quiet)){throw 'Missing edge verification'}
 if($t.Name -eq 'WetCandidate' -and !(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_WET_STREAM_QA.*ground=1' -Quiet)){throw 'Missing ground verification'}
 if($t.Name -like 'Static*' -or $t.Name -like 'Route*'){
  if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_FRAME_CAPTURE n=' -Quiet)){throw 'No frame capture'}
  if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_PERF_TORCH samples=.*unlit=0' -Quiet)){throw 'Unlit torch samples'}
 }
 Start-Sleep -Seconds 3
}