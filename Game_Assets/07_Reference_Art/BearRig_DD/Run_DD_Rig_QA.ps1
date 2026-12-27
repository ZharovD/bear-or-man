param([ValidateSet('Pose','Static','Route')][string]$Mode='Pose',[ValidateSet(314159,271828)][int]$Seed=314159,[Parameter(Mandatory=$true)][string]$RunId,[switch]$Reverse)
$ErrorActionPreference='Stop';$root='G:\Bear_or_man_UE59';$audit=Join-Path $root 'Saved\DD_BearRig_Audit'
if($RunId -notmatch '^[A-Za-z0-9_-]+$' -or (git -C $root rev-parse HEAD) -ne 'c9b41cd078a8a069d1c067856f493659c8c2d791'){throw 'Invalid inputs'}
$r=Get-Content "$audit\DD_UE_Save_Receipt_Repaired.json" -Raw|ConvertFrom-Json
foreach($p in ($r.assets.PSObject.Properties+$r.pins.PSObject.Properties)){if((Get-FileHash ("$root\Content\"+$p.Name.Substring(6).Replace('/','\')+'.uasset')).Hash -ne $p.Value){throw 'Asset hash'}}
if(@(git -C $root status --short --untracked-files=all).Count -ne 12 -or (Get-FileHash "$root\Source\Bear_or_man\EnemyCharacter.cpp").Hash -ne 'D3A781FD89BE0EA5D09C6D0A7BB3B94A5E496CFFF67F803432E8E8D5BA0DD4EC' -or (Get-FileHash "$root\Source\Bear_or_man\EnemyCharacter.h").Hash -ne 'E5E349D0F19B36E01AFC331B9D0DE582E4C195738E386DAE60B22C3DCCFC722A'){throw 'Source scope mismatch'}
$run=Join-Path $audit $RunId;if(Test-Path $run){throw 'RunId exists'};New-Item -ItemType Directory -Path $run|Out-Null
$kinds=if($Mode -eq 'Pose'){@('Candidate')}elseif($Reverse){@('Candidate','Control')}else{@('Control','Candidate')}
foreach($kind in $kinds){
 if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,UnrealPak,AutomationTool,Blender,Bear_or_man -ErrorAction SilentlyContinue){throw 'Busy'}
 $dir=Join-Path $run $kind;New-Item -ItemType Directory -Path $dir|Out-Null;$log=Join-Path $dir "$kind.log";$opt=if($kind -eq 'Control'){'-RavenLegacyBearRig'}else{''}
 $flags=switch($Mode){'Pose'{'-RavenDDPassiveArtCheck -RavenPerfCapture -RavenPerfAutoQuit -RavenPerfTorch'}'Static'{'-RavenPerfCapture -RavenPerfAutoQuit -RavenPerfTorch'}'Route'{'-RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch'}}
 $args="$root\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -WinX=1920 -WinY=0 -RavenSeed=$Seed $flags $opt -abslog=$log"
 $proc=Start-Process -FilePath 'G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe' -WorkingDirectory $root -ArgumentList $args -WindowStyle Normal -PassThru;Write-Host "DD $Mode $kind PID=$($proc.Id)"
 if(!$proc.WaitForExit(900000)){throw 'Timeout without terminating game'};if($proc.ExitCode -ne 0){throw "Actual exit $($proc.ExitCode)"}
 if(Select-String -LiteralPath $log -Pattern 'Fatal error:|Assertion failed:|Ensure condition failed:|Failed to compile Material|Error compiling Material|LogShaderCompilers: Error:' -Quiet){throw 'Runtime failure'}
 if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_FRAME_CAPTURE n=' -Quiet) -or !(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_PERF_TORCH samples=\d+ unlit=0' -Quiet)){throw 'Missing actual perf frame/torch evidence'}
 if(!(Select-String -LiteralPath $log -Pattern 'RAVEN_BEAR_PASSIVE spawn' -Quiet)){throw 'No actual passive bear spawn'}
 if($Mode -eq 'Pose'){
  $rig=@(Select-String -LiteralPath $log -Pattern 'RAVEN_DD_PASSIVE_RIG asset=/Game/Ravenwood/ReferenceArt/BearRig_DD/SK_Bear_DD.+bones=18 materials=8 scale=X=1\.000 Y=1\.000 Z=1\.000 collision=0 staticVisible=0')
  if($rig.Count -lt 1){throw 'Missing actual active visual rig marker'}
  $rows=@(Select-String -LiteralPath $log -Pattern 'RAVEN_DD_PASSIVE_POSE speed=(\S+) blend=(\S+) filtered=(\S+) rate=(\S+) time=(\S+) FL=(.+) FR=(.+) HL=(.+) HR=(.+)'|ForEach-Object {$g=$_.Matches[0].Groups;[pscustomobject]@{speed=[double]$g[1].Value;blend=[double]$g[2].Value;filtered=[double]$g[3].Value;rate=[double]$g[4].Value;time=[double]$g[5].Value;FL=$g[6].Value;FR=$g[7].Value;HL=$g[8].Value;HR=$g[9].Value}})
  $move=@($rows|Where-Object {$_.speed -gt 35 -and $_.filtered -gt 30});$idle=@($rows|Where-Object {$_.speed -lt 5 -and $_.blend -lt 7})
  if($rows.Count -lt 12 -or $move.Count -lt 4 -or @($move|Select-Object -ExpandProperty FL -Unique).Count -lt 3 -or @($move|Select-Object -ExpandProperty time -Unique).Count -lt 3){throw "Motion sample coverage insufficient rows=$($rows.Count) moving=$($move.Count) idle=$($idle.Count)"}
  [ordered]@{rigMarkers=$rig.Count;rows=$rows;moving=$move.Count;idle=$idle.Count;actualMotion=$true;physicsCollisionOff=$true;staticHidden=$true}|ConvertTo-Json -Depth 5|Set-Content -LiteralPath "$dir\DD_Pose_Runtime_Receipt.json" -Encoding UTF8
  Write-Host "DD actual positive pose markers moving=$($move.Count) idle=$($idle.Count)"
 }
 Write-Host "DD $Mode $kind actual exit=0"
}
