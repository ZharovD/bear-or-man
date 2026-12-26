$ErrorActionPreference='Stop';$root='G:\Bear_or_man_UE59';$exe='G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe'
if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,blender -ErrorAction SilentlyContinue){throw 'Other UE/build active'}
$tests=@(
 @{Name='WetActual';Flags='-RavenWetDripCheck -RavenWetStreamCheck -RavenAudioWetWalk -RavenHorrorAudioCheck'},
 @{Name='DryQA';Flags='-RavenWetDripCheck -RavenPerfCapture -RavenPerfAutoQuit -RavenPerfTorch'},
 @{Name='LegacyWet';Flags='-RavenLegacyWetDripAudio -RavenWetDripCheck -RavenWetStreamCheck -RavenAudioWetWalk -RavenHorrorAudioCheck'},
 @{Name='OldAmbientControl';Flags='-RavenLegacyWetDripAudio -RavenHorrorAudioCheck -RavenPerfCapture -RavenPerfAutoQuit -RavenPerfTorch'},
 @{Name='OldAmbientDefault';Flags='-RavenHorrorAudioCheck -RavenPerfCapture -RavenPerfAutoQuit -RavenPerfTorch'},
 @{Name='RouteControl';Flags='-RavenLegacyWetDripAudio -RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch'},
 @{Name='RouteCandidate';Flags='-RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch'}
)
foreach($t in $tests){
 $log=Join-Path $root "Saved\Logs\Ravenwood_BG_SiteFix$($t.Name)_20261226.log";if(Test-Path -LiteralPath $log){throw 'Refuse log overwrite'}
 $p=Start-Process -FilePath $exe -ArgumentList "$root\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -RavenSeed=314159 $($t.Flags) -abslog=$log" -WindowStyle Hidden -PassThru
 Write-Host "BG_TEST=$($t.Name) PID=$($p.Id)";if(!$p.WaitForExit(360000)){Write-Host 'TIMEOUT, sequence stopped without killing';exit 3};Write-Host "BG_TEST=$($t.Name) EXIT=$($p.ExitCode)";if($p.ExitCode -ne 0){exit $p.ExitCode}
 if($t.Name -eq 'WetActual'){
  if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_WET_AUDIO_WALK complete reached=1' -Quiet)){throw 'Actual water walk failed'}
  $hits=@(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_WET_DRIP_QA.*emitted=1.*voice=1');if($hits.Count -ne 1){throw "Expected actual single wet drop, found $($hits.Count)"}
  if($hits[0].Line -notmatch 'playerDepthCm=([\d.]+) sourceDepthCm=([\d.]+) distanceM=([\d.]+).*cooldown=([\d.]+) samples=13920 voice=1'){throw 'Invalid wet drop sample'}
  if([double]$Matches[1] -le 2.5 -or [double]$Matches[2] -le 2.5 -or [double]$Matches[3] -lt 2 -or [double]$Matches[3] -gt 6 -or [double]$Matches[4] -lt 95 -or [double]$Matches[4] -gt 150){throw 'Wet drop placement invalid'}
 }
 if($t.Name -eq 'DryQA'){
  if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_WET_DRIP_QA.*emitted=0.*reason=dry_ground' -Quiet)){throw 'No actual dry control'}
  if(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_WET_DRIP_QA.*emitted=1' -Quiet){throw 'Dry control produced drop'}
 }
 if($t.Name -eq 'LegacyWet'){
  if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_WET_AUDIO_WALK complete reached=1' -Quiet)){throw 'Legacy actual walk failed'}
  if(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_WET_DRIP_QA.*emitted=1' -Quiet){throw 'Opt-out drip unexpectedly emitted'}
 }
 if($t.Name -like 'Route*'){
  if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_FRAME_CAPTURE n=' -Quiet)){throw 'No frame capture'}
  if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_PERF_TORCH samples=.*unlit=0' -Quiet)){throw 'Unlit torch samples'}
 }
 Start-Sleep -Seconds 3
}