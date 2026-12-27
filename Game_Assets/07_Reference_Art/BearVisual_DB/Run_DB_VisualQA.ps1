param([ValidateSet('Near','Static','Route')][string]$Mode='Near',[ValidateSet(314159,271828)][int]$Seed=271828,[Parameter(Mandatory=$true)][string]$RunId,[switch]$Reverse)
$ErrorActionPreference='Stop';$root='G:\Bear_or_man_UE59';$audit=Join-Path $root 'Saved\DB_BearVisual_Audit'
if($RunId -notmatch '^[A-Za-z0-9_-]+$'){throw 'Invalid RunId'}
if((git -C $root rev-parse HEAD) -ne 'ebd4dac62b3f8ba63ac306833239749a6e8ba6ab'){throw 'HEAD differs'}
$r=Get-Content "$audit\DB_UE_Import_Receipt.json" -Raw|ConvertFrom-Json
foreach($prop in $r.assets.PSObject.Properties){$file="$root\Content\"+$prop.Name.Substring(6).Replace('/','\')+'.uasset';if((Get-FileHash $file).Hash -ne $prop.Value){throw 'Asset hash mismatch'}}
if((Get-FileHash "$root\Content\Models\Bear\SM_BrownBear.uasset").Hash -ne $r.originalAssetSHA256){throw 'Old source changed'}
if(@(git -C $root status --short --untracked-files=all).Count -ne 9){throw 'Unexpected file scope'}
$source="$root\Source\Bear_or_man\EnemyCharacter.cpp";$h=(Get-FileHash $source).Hash;if($h -ne (Get-Content "$audit\DB_IntegratedSourceSHA.txt").Trim()){throw 'Source hash mismatch'}
$run=Join-Path $audit $RunId;if(Test-Path $run){throw 'RunId exists'};New-Item -ItemType Directory -Path $run|Out-Null
$kinds=if($Reverse){@('Candidate','Control')}else{@('Control','Candidate')}
foreach($kind in $kinds){
 if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,UnrealPak,AutomationTool,Blender,Bear_or_man -ErrorAction SilentlyContinue){throw 'Busy'}
 $dir=Join-Path $run $kind;New-Item -ItemType Directory -Path $dir|Out-Null;$log=Join-Path $dir "$kind.log";$start=[DateTime]::UtcNow
 $opt=if($kind -eq 'Control'){'-RavenLegacyBearVisual'}else{''};$candidate=if($kind -eq 'Candidate'){1}else{0}
 $flags=switch($Mode){'Near'{'-RavenCapture=4 -RavenWindForce=0.06'}'Static'{'-RavenPerfCapture -RavenPerfAutoQuit -RavenPerfTorch'}'Route'{'-RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch'}}
 $args="$root\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -WinX=1920 -WinY=0 -RavenSeed=$Seed -RavenDBBearVisualCheck $flags $opt -abslog=$log"
 $proc=Start-Process -FilePath 'G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe' -WorkingDirectory $root -ArgumentList $args -WindowStyle Normal -PassThru;Write-Host "DB $Mode $kind PID=$($proc.Id)"
 if(!$proc.WaitForExit(900000)){throw 'Timeout without terminating game'};if($proc.ExitCode -ne 0){throw "Actual exit $($proc.ExitCode)"}
 if(Select-String -LiteralPath $log -Pattern 'Fatal error:|Assertion failed:|Ensure condition failed:|Failed to compile Material|Error compiling Material|LogShaderCompilers: Error:' -Quiet){throw 'Runtime failure'}
 $rows=@(Select-String -LiteralPath $log -Pattern "RAVEN_DB_BEAR_VISUAL candidate=$candidate asset=.+ slots=8 dynamicMaterials=8 scale=")
 if($rows.Count -lt 1){throw 'Missing expected actual bear art marker'}
 if($Mode -eq 'Near'){foreach($shot in 'Raven_Ref_After_4_On.png','Raven_Ref_After_4_Off.png'){$f=Get-Item -LiteralPath "$root\Saved\Screenshots\WindowsEditor\$shot";if($f.LastWriteTimeUtc -lt $start -or $f.Length -le 10000){throw 'Stale capture'};Copy-Item -LiteralPath $f.FullName -Destination (Join-Path $dir $shot)}}
 else{if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_FRAME_CAPTURE n=' -Quiet) -or !(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_PERF_TORCH samples=\d+ unlit=0' -Quiet)){throw 'Missing actual perf frame/torch evidence'}}
 Write-Host "DB $Mode $kind actual exit=0 artMarkers=$($rows.Count)"
}
