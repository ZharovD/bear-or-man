param([ValidateSet('Control','Final')][string]$Mode='Control')
$ErrorActionPreference='Stop'
Set-Location 'G:\Bear_or_man_UE59'
if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,cl,dotnet -ErrorAction SilentlyContinue){throw 'Another UE or build process is active.'}
$project='G:\Bear_or_man_UE59'; $engine='G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe'; $screen=Join-Path $project 'Saved\Screenshots\WindowsEditor'
$log=Join-Path $project ('Saved\Logs\Ravenwood_AZ_Wood'+$Mode+'_20261226.log')
if(Test-Path -LiteralPath $log){throw 'Log already exists; preserve evidence'}
$flag=if($Mode -eq 'Final'){'-RavenCabinAudioLongCheck'}else{''}
$args="$project\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -RavenSeed=314159 -RavenCabinWalkCheck -RavenCabinAudioCheck -RavenHorrorAudioCheck $flag -abslog=$log"
$start=Get-Date;$p=Start-Process -FilePath $engine -ArgumentList $args -WindowStyle Hidden -PassThru;Write-Host ('AZ_WOOD_'+$Mode+'_PID='+$p.Id)
if(!$p.WaitForExit(360000)){throw 'Timeout; leave actual process intact'}
Write-Host ('AZ_WOOD_'+$Mode+'_EXIT='+$p.ExitCode);if($p.ExitCode -ne 0){exit $p.ExitCode}
if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_CABIN_WALK pass=1 interior=1 floor=1 wall=1' -Quiet)){throw 'Actual walk proof absent'}
if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_CABIN_AUDIO_QA.*support=floor.*voice=1' -Quiet)){throw 'No actual wood floor footstep voice'}
if($Mode -eq 'Final'){
 if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_CABIN_WALK_LONG legs=6' -Quiet)){throw 'Missing actual walk loops'}
 if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_CABIN_AUDIO_QA.*creak=1.*voice=1' -Quiet)){throw 'No naturally due creak confirmed'}
}
foreach($label in @('Interior','Bench')){
 $pic=Join-Path $screen ('Raven_OpenCabin_'+$label+'.png')
 if(!(Test-Path -LiteralPath $pic) -or (Get-Item -LiteralPath $pic).LastWriteTime -lt $start){throw ('Fresh '+$label+' image missing')}
 $target=Join-Path $screen ('AZ_Wood'+$Mode+'_'+$label+'.png');if(Test-Path $target){throw ('Target exists: '+$target)}
 Copy-Item -LiteralPath $pic -Destination $target
}
