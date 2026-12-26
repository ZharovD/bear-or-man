$ErrorActionPreference='Stop'
Set-Location 'G:\Bear_or_man_UE59'
if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,cl,dotnet -ErrorAction SilentlyContinue){throw 'Another UE or build process is active.'}
$project='G:\Bear_or_man_UE59'; $engine='G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe'; $screen=Join-Path $project 'Saved\Screenshots\WindowsEditor'
$tests=@(
 @{Name='FinalLandmark';Seed=314159;Flags='-RavenLandmarkRender';Exact=$true},
 @{Name='FinalLandmarkSeed2';Seed=271828;Flags='-RavenLandmarkRender';Exact=$false},
 @{Name='FinalRoute';Seed=314159;Flags='-RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch';Perf=$true},
 @{Name='FinalRouteSeed2';Seed=271828;Flags='-RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch';Perf=$true}
)
foreach($t in $tests){
 $log=Join-Path $project ('Saved\Logs\Ravenwood_AZ_'+$t.Name+'_20261226.log')
 if(Test-Path -LiteralPath $log){throw ('Refusing overwrite: '+$log)}
 $arguments="$project\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -RavenSeed=$($t.Seed) $($t.Flags) -abslog=$log"
 $start=Get-Date;$p=Start-Process -FilePath $engine -ArgumentList $arguments -WindowStyle Hidden -PassThru;Write-Host ('TEST='+$t.Name+' PID='+$p.Id)
 if(!$p.WaitForExit(360000)){Write-Host 'TIMEOUT, stop sequence without killing';exit 3}
 Write-Host ('TEST='+$t.Name+' EXIT='+$p.ExitCode);if($p.ExitCode -ne 0){exit $p.ExitCode}
 if($t.ContainsKey('Exact')){
  $required=if($t.Exact){'RAVENWOOD_LANDMARK_RENDER type=Cabin mesh=1 boxes=10 rayHits=10 reloadStable=1'}else{'RAVENWOOD_LANDMARK_RENDER type=Cabin mesh=1 boxes=(1 rayHits=1|10 rayHits=10) reloadStable=1'}
  if(!(Select-String -LiteralPath $log -Pattern $required -Quiet)){throw ('Missing confirmed capture marker '+$required)}
  if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_LANDMARK_RENDER type=Lookout mesh=1 boxes=4 rayHits=4 reloadStable=1' -Quiet)){throw 'Lookout collision regression'}
  foreach($label in @('Cabin','Lookout')){$f=Get-ChildItem $screen -Filter ('Ravenwood_Landmark_'+$label+'_'+$t.Seed+'_*.png') -File | Where-Object LastWriteTime -ge $start | Sort-Object LastWriteTime -Descending | Select-Object -First 1;if(!$f){throw ('Missing fresh capture '+$label)};Copy-Item -LiteralPath $f.FullName -Destination (Join-Path $screen ('AZ_'+$t.Name+'_'+$label+'.png'))}
 }
 if($t.ContainsKey('Perf')){
  if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_FRAME_CAPTURE n=' -Quiet)){throw 'No actual frame data'}
  if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_PERF_TORCH samples=.*unlit=0' -Quiet)){throw 'Unlit torch samples'}
 }
 Start-Sleep -Seconds 3
}
