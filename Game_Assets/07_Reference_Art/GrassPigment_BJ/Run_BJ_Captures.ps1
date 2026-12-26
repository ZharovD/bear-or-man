param([ValidateSet('Control','Candidate')] [string]$Mode)
$ErrorActionPreference='Stop';$root='G:\Bear_or_man_UE59';$audit=Join-Path $root 'Saved\BJ_VegetationSurface_Audit';$screen=Join-Path $root 'Saved\Screenshots\WindowsEditor'
if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,blender -ErrorAction SilentlyContinue){throw 'Other UE/build active'}
foreach($kind in @(11,12,3)){
 $log=Join-Path $root "Saved\Logs\Ravenwood_BJ_Capture${kind}_${Mode}_20261226.log";if(Test-Path -LiteralPath $log){throw 'No overwrite'}
 $start=Get-Date;$p=Start-Process -FilePath 'G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe' -ArgumentList "$root\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -RavenSeed=314159 -RavenCapture=$kind -abslog=$log" -WindowStyle Hidden -PassThru
 Write-Host "BJ_CAPTURE=$kind MODE=$Mode PID=$($p.Id)";if(!$p.WaitForExit(360000)){Write-Host 'TIMEOUT, sequence stopped without killing';exit 3};if($p.ExitCode -ne 0){exit $p.ExitCode}
 $marker=if($kind -eq 11){'RAVENWOOD_SENESCENT_CAPTURE candidates='}elseif($kind -eq 12){'RAVENWOOD_COLD_CAMP_CAPTURE control=0'}else{'RAVENWOOD_CAPTURE kind=3 pose='}
 $target=(Select-String -LiteralPath $log -Pattern $marker -SimpleMatch|Select -Last 1).Line;$pose=(Select-String -LiteralPath $log -Pattern "RAVENWOOD_CAPTURE kind=$kind pose=" -SimpleMatch|Select -Last 1).Line
 if(!$target -or !$pose -or !(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_GROUND_MATERIAL M_Raven_WetForestSoil' -SimpleMatch -Quiet)){throw 'Missing actual target/pose/ground marker'}
 if($Mode -eq 'Candidate'){$old=Join-Path $root "Saved\Logs\Ravenwood_BJ_Capture${kind}_Control_20261226.log";$priorTarget=(Select-String -LiteralPath $old -Pattern $marker -SimpleMatch|Select -Last 1).Line;$priorPose=(Select-String -LiteralPath $old -Pattern "RAVENWOOD_CAPTURE kind=$kind pose=" -SimpleMatch|Select -Last 1).Line;if($target.Substring($target.IndexOf($marker)) -ne $priorTarget.Substring($priorTarget.IndexOf($marker)) -or $pose.Substring($pose.IndexOf('pose=')) -ne $priorPose.Substring($priorPose.IndexOf('pose='))){throw "A/B pose differs kind=$kind"}}
 foreach($light in @('On','Off')){$f=Get-Item -LiteralPath (Join-Path $screen "Raven_Ref_After_${kind}_${light}.png");if($f.LastWriteTime -lt $start){throw 'Stale proof'};$to=Join-Path $audit "BJ_${kind}_${Mode}_${light}.png";if(Test-Path -LiteralPath $to){throw 'No overwrite proof'};Copy-Item -LiteralPath $f.FullName -Destination $to}
 Start-Sleep -Seconds 3
}
Write-Host "BJ_CAPTURE_${Mode}_PASS actual targets and poses"