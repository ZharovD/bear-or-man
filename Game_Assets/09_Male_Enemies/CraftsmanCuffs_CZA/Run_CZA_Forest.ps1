param([ValidateSet('Control','Candidate')][string]$Variant='Candidate',[ValidateSet('Wet','Static','Route')][string]$Mode='Wet',[ValidateSet(314159,271828)][int]$Seed=271828,[Parameter(Mandatory=$true)][string]$RunId,[string]$CandidateHash)
$ErrorActionPreference='Stop'; $root='G:\Bear_or_man_UE59'; $audit=Join-Path $root 'Saved\CZ_Cuff_Audit\CraftsmanUE'
if($RunId -notmatch '^[A-Za-z0-9_-]+$'){throw 'Invalid RunId'}; if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,UnrealPak,AutomationTool,Blender,Bear_or_man -ErrorAction SilentlyContinue){throw 'Busy'}
if((git -C $root rev-parse HEAD) -ne 'a854ba1677d36bcc5ba90b9710c1238ffa722e86'){throw 'HEAD mismatch'}
$changes=@(git -C $root status --short);$mp="$root\Content\Ravenwood\Enemies\CH_Broad_Craftsman\CH_Broad_Craftsman.uasset";$j="$root\Content\Ravenwood\Enemies\CH_Tall_Ranger\Materials\M_CH_Tall_Ranger_jacket.uasset";$a="$root\Content\Ravenwood\Enemies\CH_Tall_Ranger\Materials\M_CH_Tall_Ranger_accent.uasset"
if((Get-FileHash $j).Hash -ne '98253A91CCBCE78E69F02777ED3122464B540CB9D01EB06B84709AAAC016D009' -or (Get-FileHash $a).Hash -ne 'D32C10E831592CD677FDB08F53B4A1D0AF0736AC0C4B79D259EDE1F750B9CE9B'){throw 'CN clothing not exact'}
if((Get-FileHash "$root\Content\Ravenwood\Enemies\CH_Tall_Ranger\CH_Tall_Ranger.uasset").Hash -ne 'EC3A6247202122454D580CF6E00766CA1C48691154A05EEF79DBE56F02A3F23B'){throw 'CR Ranger mesh not exact'}
if((Get-FileHash "$root\Content\Ravenwood\Enemies\CH_Average_Traveler\CH_Average_Traveler.uasset").Hash -ne '7596D8D5D2DA8C7F7B7C45E970679D265DF91F5EB176DB096800CB5F39055BDA'){throw 'CS Craftsman mesh not exact'}
if($Variant -eq 'Control'){if($changes.Count -ne 0 -or (Get-FileHash $mp).Hash -ne '196F0F646ABBBE8957F83A4C36B03DFC1B88DFF1A78DA7C30A97E84634C7ED9E'){throw 'Unexpected base'}}else{if($CandidateHash -notmatch '^[A-Fa-f0-9]{64}$' -or $changes.Count -ne 1 -or $changes -notcontains ' M Content/Ravenwood/Enemies/CH_Broad_Craftsman/CH_Broad_Craftsman.uasset' -or (Get-FileHash $mp).Hash -ne $CandidateHash){throw 'Unexpected candidate scope'}}
$run=Join-Path $audit $RunId;if(Test-Path $run){throw 'Exists'}; New-Item -ItemType Directory -Path $run|Out-Null;$log=Join-Path $run "$RunId.log";$start=[DateTime]::UtcNow
$flags=if($Mode -eq 'Wet'){'-RavenCapture=3 -RavenWindForce=0.06'}elseif($Mode -eq 'Route'){'-RavenPerfCapture -RavenPerfAutoQuit -RavenPerfTorch -RavenPerfRoute'}else{'-RavenPerfCapture -RavenPerfAutoQuit -RavenPerfTorch'}
$args="$root\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -WinX=1920 -WinY=0 -RavenSeed=$Seed $flags -abslog=$log"
$proc=Start-Process -FilePath 'G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe' -WorkingDirectory $root -ArgumentList $args -WindowStyle Normal -PassThru;Write-Host "CZA $Mode $Variant PID=$($proc.Id)";if(!$proc.WaitForExit(900000)){throw 'Timeout without terminating game'};if($proc.ExitCode -ne 0){throw "Actual exit $($proc.ExitCode)"}
if(Select-String -LiteralPath $log -Pattern 'Fatal error:|Assertion failed:|Ensure condition failed:|Failed to compile Material|Error compiling Material|LogShaderCompilers: Error:' -Quiet){throw 'Runtime failure'}
if($Mode -eq 'Wet'){foreach($shot in 'Raven_Ref_After_3_On.png','Raven_Ref_After_3_Off.png'){$f=Get-Item -LiteralPath "$root\Saved\Screenshots\WindowsEditor\$shot";if($f.LastWriteTimeUtc -lt $start -or $f.Length -le 10000){throw 'Stale capture'};Copy-Item -LiteralPath $f.FullName -Destination (Join-Path $run $shot)}}
Write-Host 'CZA actual exit=0'





