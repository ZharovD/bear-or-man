param([int]$Seed=314159)
$ErrorActionPreference='Stop';$root='G:\Bear_or_man_UE59';$audit=Join-Path $root 'Saved\BD_ForestTrace_Audit';$screen=Join-Path $root 'Saved\Screenshots\WindowsEditor'
if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,blender -ErrorAction SilentlyContinue){throw 'Other UE/build active'}
$exe='G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe';$records=@()
foreach($mode in @('Control','Candidate')){
 $opt=if($mode -eq 'Control'){'-RavenNoColdCampTrace'}else{''};$control=if($mode -eq 'Control'){1}else{0};$mesh=1-$control
 $log=Join-Path $root "Saved\Logs\Ravenwood_BD_Capture${mode}_${Seed}_20261226.log";if(Test-Path -LiteralPath $log){throw 'No overwrite'}
 $start=Get-Date;$p=Start-Process -FilePath $exe -ArgumentList "$root\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -RavenSeed=$Seed -RavenCapture=12 -RavenColdCampCheck $opt -abslog=$log" -WindowStyle Hidden -PassThru
 Write-Host "BD_CAP=$mode SEED=$Seed PID=$($p.Id)";if(!$p.WaitForExit(360000)){Write-Host 'TIMEOUT, sequence stopped without killing';exit 3};if($p.ExitCode -ne 0){exit $p.ExitCode}
 $cap=(Select-String -LiteralPath $log -Pattern "RAVENWOOD_COLD_CAMP_CAPTURE control=$control .*reloadStable=1 mesh=$mesh npc=0"|Select -Last 1).Line
 $pose=(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_CAPTURE kind=12 pose='|Select -Last 1).Line
 if(!$cap -or !$pose -or $cap -notmatch 'tile=(-?\d+,-?\d+)'){throw "Missing real capture/pose $mode"};$tile=$Matches[1]
 $sites=@(Select-String -LiteralPath $log -Pattern "RAVENWOOD_COLD_CAMP_SITE tile=$tile .*installed=$mesh terrainSamples=13 collision=0"|%{$_.Line});if($sites.Count -lt 2){throw 'No exact site rebuild proof'}
 $first=$sites[0].Substring($sites[0].IndexOf('tile='));$last=$sites[-1].Substring($sites[-1].IndexOf('tile='));if($first -ne $last){throw 'Site changed after reload'}
 foreach($marker in @('RAVENWOOD_COLD_CAMP_CAPTURE_NPC spawnSuppressed=1 refillTimer=0','RAVENWOOD_COLD_CAMP_CAPTURE_NPC phase=on count=0','RAVENWOOD_COLD_CAMP_CAPTURE_NPC phase=off count=0')){if(!(Select-String -LiteralPath $log -Pattern $marker -SimpleMatch -Quiet)){throw "Missing isolation marker $marker"}}
 $records+=@{mode=$mode;capture=$cap.Substring($cap.IndexOf('control='));pose=$pose.Substring($pose.IndexOf('pose='));site=$first}
 foreach($light in @('On','Off')){$f=Get-Item -LiteralPath (Join-Path $screen "Raven_Ref_After_12_${light}.png");if($f.LastWriteTime -lt $start){throw 'Stale proof'};$to=Join-Path $audit "BD_${Seed}_${mode}_${light}.png";if(Test-Path -LiteralPath $to){throw 'No overwrite proof'};Copy-Item -LiteralPath $f.FullName -Destination $to}
 Start-Sleep -Seconds 3
}
$a=$records[0];$b=$records[1];$aa=$a.capture -replace 'control=1','control=0' -replace 'mesh=0 npc=0','mesh=1 npc=0';$as=$a.site -replace 'installed=0','installed=1';if($aa -ne $b.capture -or $as -ne $b.site -or $a.pose -ne $b.pose){throw 'A/B target or pose differs'}
$records|ConvertTo-Json -Depth 4|Set-Content -LiteralPath (Join-Path $audit "BD_CaptureAB_${Seed}_QA.json") -Encoding UTF8
Write-Host "BD_CAPTURE_AB_PASS seed=$Seed exact real plan/pose and unload/rebuild"