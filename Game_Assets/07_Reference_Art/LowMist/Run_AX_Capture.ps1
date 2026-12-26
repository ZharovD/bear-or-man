$ErrorActionPreference='Stop'
Set-Location 'G:\Bear_or_man_UE59'
if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,cl,dotnet -ErrorAction SilentlyContinue){throw 'Another UE or build process is active.'}
$project='G:\Bear_or_man_UE59'; $engine='G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe'; $screen=Join-Path $project 'Saved\Screenshots\WindowsEditor'
foreach($mode in @('Control','Default')){
  $opt=if($mode -eq 'Control'){'-RavenNoLowMist'}else{''}
  $log=Join-Path $project ('Saved\Logs\Ravenwood_AX_Capture10_'+$mode+'_20261226.log')
  if(Test-Path -LiteralPath $log){throw ('Refusing overwrite: '+$log)}
  $arguments="$project\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -RavenSeed=314159 -RavenCapture=10 $opt -abslog=$log"
  $start=Get-Date; $p=Start-Process -FilePath $engine -ArgumentList $arguments -WindowStyle Hidden -PassThru
  Write-Host ('TEST='+$mode+' PID='+$p.Id)
  if(!$p.WaitForExit(360000)){Write-Host 'TIMEOUT, stop sequence without killing'; exit 3}
  Write-Host ('TEST='+$mode+' EXIT='+$p.ExitCode)
  if($p.ExitCode -ne 0){exit $p.ExitCode}
  $required=if($mode -eq 'Control'){'RAVENWOOD_LOW_MIST mode=0 localStart=1000.0.*voxel=1'}else{'RAVENWOOD_LOW_MIST mode=1 localStart=450.0.*voxel=1'}
  if(!(Select-String -LiteralPath $log -Pattern $required -Quiet)){throw ('Missing confirmed fog marker '+$required)}
  if(!(Select-String -LiteralPath $log -Pattern 'RAVENWOOD_LOW_MIST_CAPTURE goal=' -Quiet)){throw 'Missing capture marker'}
  foreach($n in @('Raven_Ref_After_10_On.png','Raven_Ref_After_10_Off.png')){$file=Join-Path $screen $n;if(!(Test-Path -LiteralPath $file) -or (Get-Item -LiteralPath $file).LastWriteTime -lt $start){throw ('Missing fresh capture '+$n)};$target=Join-Path $screen ('AX_'+$mode+'_'+$n);if(Test-Path -LiteralPath $target){throw ('Refusing overwrite '+$target)};Copy-Item -LiteralPath $file -Destination $target}
  Start-Sleep -Seconds 3
}
