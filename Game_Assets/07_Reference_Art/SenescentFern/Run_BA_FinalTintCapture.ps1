$ErrorActionPreference='Stop'
$root='G:\Bear_or_man_UE59';$audit=Join-Path $root 'Saved\BA_ForestDetail_Audit';$screen=Join-Path $root 'Saved\Screenshots\WindowsEditor'
if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,blender -ErrorAction SilentlyContinue){throw 'Other UE/build active'}
$log=Join-Path $root 'Saved\Logs\Ravenwood_BA_FinalTintCapture_20261226.log';if(Test-Path -LiteralPath $log){throw 'Log exists'}
$start=Get-Date;$p=Start-Process -FilePath 'G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe' -ArgumentList "$root\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -RavenSeed=314159 -RavenCapture=11 -RavenSenescentFernCheck -abslog=$log" -WindowStyle Hidden -PassThru
Write-Host "BA_FINAL_TINT_CAPTURE_PID=$($p.Id)";if(!$p.WaitForExit(360000)){exit 3};if($p.ExitCode -ne 0){exit $p.ExitCode}
$control=Join-Path $root 'Saved\Logs\Ravenwood_BA_CaptureFixCandidate_20261226.log'
foreach($marker in @('RAVENWOOD_SENESCENT_CAPTURE candidates=','RAVENWOOD_CAPTURE kind=11 pose=','RAVENWOOD_SENESCENT_CAPTURE_LEDGER','RAVENWOOD_SENESCENT_NEAR dry=')){
 $a=(Select-String -LiteralPath $control -Pattern $marker -SimpleMatch|Select-Object -Last 1).Line;$b=(Select-String -LiteralPath $log -Pattern $marker -SimpleMatch|Select-Object -Last 1).Line
 if(!$a -or !$b -or $a.Substring($a.IndexOf($marker)) -ne $b.Substring($b.IndexOf($marker))){throw "Marker mismatch $marker"}
}
foreach($marker in @('RAVENWOOD_SENESCENT_CAPTURE_NPC spawnSuppressed=1 refillTimer=0','RAVENWOOD_SENESCENT_CAPTURE_NPC phase=setup count=0','RAVENWOOD_SENESCENT_CAPTURE_NPC phase=on count=0','RAVENWOOD_SENESCENT_CAPTURE_NPC phase=off count=0')){if(!(Select-String -LiteralPath $log -Pattern $marker -SimpleMatch -Quiet)){throw "Missing NPC isolation marker: $marker"}}
foreach($light in @('On','Off')){$f=Get-Item -LiteralPath (Join-Path $screen "Raven_Ref_After_11_${light}.png");if($f.LastWriteTime -lt $start){throw 'Stale screenshot'};$to=Join-Path $audit "BA_FinalTint_${light}.png";if(Test-Path -LiteralPath $to){throw 'Refuse overwrite proof'};Copy-Item -LiteralPath $f.FullName -Destination $to}
Write-Host 'BA_FINAL_TINT_CAPTURE_PASS exact target and pose'