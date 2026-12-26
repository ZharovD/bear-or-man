$ErrorActionPreference='Stop';$root='G:\Bear_or_man_UE59';$audit=Join-Path $root 'Saved\BD_ForestTrace_Audit';$screen=Join-Path $root 'Saved\Screenshots\WindowsEditor'
if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,blender -ErrorAction SilentlyContinue){throw 'Other UE/build active'}
$log=Join-Path $root 'Saved\Logs\Ravenwood_BD_FinalRetuneCapture_20261226.log';if(Test-Path -LiteralPath $log){throw 'No overwrite'}
$start=Get-Date;$p=Start-Process -FilePath 'G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe' -ArgumentList "$root\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -RavenSeed=314159 -RavenCapture=12 -RavenColdCampCheck -abslog=$log" -WindowStyle Hidden -PassThru
Write-Host "BD_RETUNE_CAPTURE_PID=$($p.Id)";if(!$p.WaitForExit(360000)){exit 3};if($p.ExitCode -ne 0){exit $p.ExitCode}
$old=Join-Path $root 'Saved\Logs\Ravenwood_BD_CaptureCandidate_314159_20261226.log';foreach($marker in @('RAVENWOOD_COLD_CAMP_CAPTURE control=0','RAVENWOOD_CAPTURE kind=12 pose=','RAVENWOOD_COLD_CAMP_SITE tile=-16,16')){
 $a=(Select-String -LiteralPath $old -Pattern $marker -SimpleMatch|Select -Last 1).Line;$b=(Select-String -LiteralPath $log -Pattern $marker -SimpleMatch|Select -Last 1).Line
 if(!$a -or !$b -or $a.Substring($a.IndexOf($marker)) -ne $b.Substring($b.IndexOf($marker))){throw "Marker mismatch $marker"}
}
foreach($marker in @('RAVENWOOD_COLD_CAMP_CAPTURE_NPC spawnSuppressed=1 refillTimer=0','RAVENWOOD_COLD_CAMP_CAPTURE_NPC phase=on count=0','RAVENWOOD_COLD_CAMP_CAPTURE_NPC phase=off count=0')){if(!(Select-String -LiteralPath $log -Pattern $marker -SimpleMatch -Quiet)){throw "Missing NPC marker $marker"}}
foreach($light in @('On','Off')){$f=Get-Item -LiteralPath (Join-Path $screen "Raven_Ref_After_12_${light}.png");if($f.LastWriteTime -lt $start){throw 'Stale proof'};$to=Join-Path $audit "BD_FinalRetune_${light}.png";if(Test-Path -LiteralPath $to){throw 'No overwrite proof'};Copy-Item -LiteralPath $f.FullName -Destination $to}
Write-Host 'BD_FINAL_RETUNE_CAPTURE_PASS exact real plan/pose and reload'