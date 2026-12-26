$ErrorActionPreference='Stop'
$root='G:\Bear_or_man_UE59'
if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,blender -ErrorAction SilentlyContinue){throw 'Another UE/build/Blender process active'}
$exe='G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe'
$audit=Join-Path $root 'Saved\BA_ForestDetail_Audit'
$screen=Join-Path $root 'Saved\Screenshots\WindowsEditor'
$records=@()
foreach($mode in @('Control','Candidate')){
 $opt=if($mode -eq 'Control'){'-RavenNoSenescentFern'}else{''}
 $expected=if($mode -eq 'Control'){'SM_Scan_Fern_02'}else{'SM_Raven_SenescentFern_01'}
 $log=Join-Path $root "Saved\Logs\Ravenwood_BA_CaptureFix${mode}_20261226.log"
 if(Test-Path -LiteralPath $log){throw 'Refuse log overwrite'}
 $start=Get-Date
 $p=Start-Process -FilePath $exe -ArgumentList "$root\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -RavenSeed=314159 -RavenCapture=11 -RavenSenescentFernCheck $opt -abslog=$log" -WindowStyle Hidden -PassThru
 Write-Host "BA_CAPTURE=$mode PID=$($p.Id)"
 if(!$p.WaitForExit(360000)){Write-Host 'TIMEOUT, sequence stopped without killing';exit 3}
 if($p.ExitCode -ne 0){throw "Game exit $($p.ExitCode)"}
 $line=(Select-String -LiteralPath $log -Pattern "RAVENWOOD_SENESCENT_CAPTURE candidates=.*asset=$expected"|Select-Object -Last 1).Line
 $pose=(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_CAPTURE kind=11 pose='|Select-Object -Last 1).Line
 $near=(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_SENESCENT_NEAR dry='|Select-Object -Last 1).Line
 if(!$line -or !$pose -or !$near){throw "No verified capture marker $mode"}
 $ledger=(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_SENESCENT_CAPTURE_LEDGER'|Select-Object -Last 1).Line
 if($ledger -notmatch 'mode=(\d+) recorded=(\d+) matched=(\d+) near=(\d+) actualBatch=(\d+) seed=314159'){throw 'No actual ledger marker'}
 $ledgerMode=[int]$Matches[1];$recorded=[int]$Matches[2];$matched=[int]$Matches[3];$nearCount=[int]$Matches[4]
 if($recorded -ne $matched -or $nearCount -lt 1 -or $ledgerMode -ne $(if($mode -eq 'Control'){0}else{1})){throw 'Invalid actual ledger'}
 foreach($marker in @('RAVENWOOD_SENESCENT_CAPTURE_NPC spawnSuppressed=1 refillTimer=0','RAVENWOOD_SENESCENT_CAPTURE_NPC phase=setup count=0','RAVENWOOD_SENESCENT_CAPTURE_NPC phase=on count=0','RAVENWOOD_SENESCENT_CAPTURE_NPC phase=off count=0')){if(!(Select-String -LiteralPath $log -Pattern $marker -SimpleMatch -Quiet)){throw "Missing NPC isolation marker: $marker"}}
 if($near -notmatch 'dry=(\d+) healthy02=(\d+) total02=(\d+) loaded=(\d+) seed=314159'){throw 'Invalid near count marker'}
 $dry=[int]$Matches[1];$healthy=[int]$Matches[2];$total=[int]$Matches[3];$loaded=[int]$Matches[4]
 if($dry+$healthy -ne $total -or ($mode -eq 'Control' -and ($dry -ne 0 -or $loaded -ne 0)) -or ($mode -eq 'Candidate' -and ($dry -lt 1 -or $loaded -ne 1))){throw 'Unvalidated near replacement'}
 $records+=@{mode=$mode;recorded=$recorded;matched=$matched;nearCount=$nearCount;target=$line.Substring($line.IndexOf('candidates=')).Split(' asset=')[0];pose=$pose.Substring($pose.IndexOf('pose='));total=$total;dry=$dry;healthy=$healthy;loaded=$loaded;line=$line}
 foreach($light in @('On','Off')){$f=Get-Item -LiteralPath (Join-Path $screen "Raven_Ref_After_11_${light}.png");if($f.LastWriteTime -lt $start){throw 'Stale screenshot'};$to=Join-Path $audit "BA_Fix_${mode}_${light}.png";if(Test-Path -LiteralPath $to){throw 'Refusing overwrite proof'};Copy-Item -LiteralPath $f.FullName -Destination $to}
 Start-Sleep -Seconds 3
}
# Exact target, eye, score and real camera for both modes; compare all except asset name.
$a=$records[0];$b=$records[1]
$ta=$a.line.Substring($a.line.IndexOf('candidates=')) -replace 'asset=.*$','';$tb=$b.line.Substring($b.line.IndexOf('candidates=')) -replace 'asset=.*$',''
if($a.total -ne $b.total -or $a.recorded -ne $b.recorded -or $a.nearCount -ne $b.nearCount -or $b.dry -ne $b.recorded -or $ta -ne $tb -or $a.pose -ne $b.pose){throw 'A/B not matched; do not claim matched comparison'}
$records|ConvertTo-Json -Depth 4|Set-Content -LiteralPath (Join-Path $audit 'BA_CaptureAB_Fix_QA.json') -Encoding UTF8
Write-Host "BA_CAPTURE_AB_PASS total02=$($a.total) alternate=$($b.dry)"