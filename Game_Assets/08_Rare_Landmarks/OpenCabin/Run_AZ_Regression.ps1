$ErrorActionPreference='Stop'
Set-Location 'G:\Bear_or_man_UE59'
if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,cl,dotnet -ErrorAction SilentlyContinue){throw 'Another UE or build process is active.'}
$project='G:\Bear_or_man_UE59'; $engine='G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe'; $screen=Join-Path $project 'Saved\Screenshots\WindowsEditor'
$tests=@(
 @{Name='LandmarkControl';Seed=314159;Flags='-RavenLandmarkRender -RavenNoOpenCabin';CabinBoxes=1},
 @{Name='LandmarkDefault';Seed=314159;Flags='-RavenLandmarkRender';CabinBoxes=10},
 @{Name='WalkLegacyAudio';Seed=314159;Flags='-RavenCabinWalkCheck -RavenLegacyCabinAudio -RavenCabinAudioCheck -RavenHorrorAudioCheck'},
 @{Name='StreamControl';Seed=314159;Flags='-RavenMushroomCheck -RavenStreamCheck -RavenLandmarkCheck -RavenWindthrowCheck -RavenNoOpenCabin'},
 @{Name='StreamDefault';Seed=314159;Flags='-RavenMushroomCheck -RavenStreamCheck -RavenLandmarkCheck -RavenWindthrowCheck'},
 @{Name='WetDefault';Seed=314159;Flags='-RavenWetStreamCheck'},
 @{Name='StaticDefault';Seed=314159;Flags='-RavenPerfCapture -RavenPerfAutoQuit -RavenPerfTorch'},
 @{Name='RouteDefault';Seed=314159;Flags='-RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch'},
 @{Name='IdleControl';Seed=314159;Flags='-RavenMaleShowcase -RavenMaleIdleShowcase -RavenMaleShowcaseTag=AY_Control'}
)
foreach($t in $tests){
 $log=Join-Path $project ('Saved\Logs\Ravenwood_AZ_'+$t.Name+'_20261226.log')
 if(Test-Path -LiteralPath $log){throw ('Refusing overwrite: '+$log)}
 $arguments="$project\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -RavenSeed=$($t.Seed) $($t.Flags) -abslog=$log"
 $start=Get-Date;$p=Start-Process -FilePath $engine -ArgumentList $arguments -WindowStyle Hidden -PassThru;Write-Host ('TEST='+$t.Name+' PID='+$p.Id)
 if(!$p.WaitForExit(360000)){Write-Host 'TIMEOUT, stop sequence without killing';exit 3}
 Write-Host ('TEST='+$t.Name+' EXIT='+$p.ExitCode);if($p.ExitCode -ne 0){exit $p.ExitCode}
 if($t.ContainsKey('CabinBoxes')){
  $required='RAVENWOOD_LANDMARK_RENDER type=Cabin mesh=1 boxes='+$t.CabinBoxes+' rayHits='+$t.CabinBoxes+' reloadStable=1'
  if(!(Select-String -LiteralPath $log -Pattern $required -Quiet)){throw ('Missing confirmed capture marker '+$required)}
  if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_LANDMARK_RENDER type=Lookout mesh=1 boxes=4 rayHits=4 reloadStable=1' -Quiet)){throw 'Lookout collision regression'}
  foreach($label in @('Cabin','Lookout')){$f=Get-ChildItem $screen -Filter ('Ravenwood_Landmark_'+$label+'_314159_*.png') -File | Where-Object LastWriteTime -ge $start | Sort-Object LastWriteTime -Descending | Select-Object -First 1;if(!$f){throw ('Missing fresh capture '+$label)};Copy-Item -LiteralPath $f.FullName -Destination (Join-Path $screen ('AZ_'+$t.Name+'_'+$label+'.png'))}
 }
 if($t.Name -eq 'WalkLegacyAudio'){
  if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_CABIN_WALK pass=1 interior=1 floor=1 wall=1' -Quiet)){throw 'Legacy audio control walk failed'}
  if(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_CABIN_AUDIO_QA woodStep=' -Quiet){throw 'Legacy audio control unexpectedly wooden'}
 }
 if($t.Name -eq 'IdleControl'){
  if(!(Select-String -LiteralPath $log -Pattern 'RAVEN_MALE_SHOWCASE_PASS models=3 captures=3' -Quiet)){throw 'Idle control showcase failed'}
  $images=@(Get-ChildItem $screen -Filter 'Raven_Male_Showcase_AY_Control_*_IdlePhase*.png' -File|Where-Object LastWriteTime -ge $start)
  if($images.Count -ne 3){throw ('Expected three idle images, got '+$images.Count)}
 }
 Start-Sleep -Seconds 3
}
