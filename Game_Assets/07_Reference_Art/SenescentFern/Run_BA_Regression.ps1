$ErrorActionPreference='Stop'
$root='G:\Bear_or_man_UE59'
if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,blender -ErrorAction SilentlyContinue){throw 'Another UE/build/Blender process active'}
$exe='G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe'
$audit=Join-Path $root 'Saved\BA_ForestDetail_Audit'
$tests=@(
 @{Name='StreamControl';Flags='-RavenStreamCheck -RavenMushroomCheck -RavenLandmarkCheck -RavenWindthrowCheck -RavenSenescentFernCheck -RavenNoSenescentFern'},
 @{Name='StreamCandidate';Flags='-RavenStreamCheck -RavenMushroomCheck -RavenLandmarkCheck -RavenWindthrowCheck -RavenSenescentFernCheck'},
 @{Name='WetCandidate';Flags='-RavenWetStreamCheck -RavenSenescentFernCheck'},
 @{Name='StaticControl';Flags='-RavenPerfCapture -RavenPerfAutoQuit -RavenPerfTorch -RavenNoSenescentFern'},
 @{Name='StaticCandidate';Flags='-RavenPerfCapture -RavenPerfAutoQuit -RavenPerfTorch'},
 @{Name='RouteControl';Flags='-RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch -RavenNoSenescentFern'},
 @{Name='RouteCandidate';Flags='-RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch'}
)
foreach($t in $tests){
 $log=Join-Path $root "Saved\Logs\Ravenwood_BA_$($t.Name)_20261226.log"
 if(Test-Path -LiteralPath $log){throw 'Refuse log overwrite'}
 $p=Start-Process -FilePath $exe -ArgumentList "$root\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -RavenSeed=314159 $($t.Flags) -abslog=$log" -WindowStyle Hidden -PassThru
 Write-Host "BA_TEST=$($t.Name) PID=$($p.Id)"
 if(!$p.WaitForExit(360000)){Write-Host 'TIMEOUT, sequence stopped without killing';exit 3}
 Write-Host "BA_TEST=$($t.Name) EXIT=$($p.ExitCode)"
 if($p.ExitCode -ne 0){exit $p.ExitCode}
 if($t.Name -like 'Stream*'){
  if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_SENESCENT_TILE' -Quiet)){throw 'Missing stream fern marker'}
  if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_SENESCENT_NEAR' -Quiet)){throw 'Missing near fern marker'}
 }
 if($t.Name -like '*Control' -or $t.Name -like '*Candidate'){
  if($t.Name -like 'Static*' -or $t.Name -like 'Route*'){
   if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_FRAME_CAPTURE n=' -Quiet)){throw 'No actual frame data'}
   if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_PERF_TORCH samples=.*unlit=0' -Quiet)){throw 'Torch sample check failed'}
  }
 }
 Start-Sleep -Seconds 3
}