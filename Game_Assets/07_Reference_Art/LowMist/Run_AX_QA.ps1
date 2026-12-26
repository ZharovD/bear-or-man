$ErrorActionPreference='Stop'
Set-Location 'G:\Bear_or_man_UE59'
if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,cl,dotnet -ErrorAction SilentlyContinue){throw 'Another UE or build process is active.'}
$project='G:\Bear_or_man_UE59'; $engine='G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe'; $screen=Join-Path $project 'Saved\Screenshots\WindowsEditor'
$tests=@(
 @{Name='WetCaptureControl';Flags='-RavenCapture=3 -RavenNoLowMist';Capture=3;Mode=0},
 @{Name='WetCaptureDefault';Flags='-RavenCapture=3';Capture=3;Mode=1},
 @{Name='SpruceCaptureControl';Flags='-RavenCapture=1 -RavenNoLowMist';Capture=1;Mode=0},
 @{Name='SpruceCaptureDefault';Flags='-RavenCapture=1';Capture=1;Mode=1},
 @{Name='StreamControl';Flags='-RavenMushroomCheck -RavenStreamCheck -RavenLandmarkCheck -RavenWindthrowCheck -RavenNoLowMist';Capture=-1;Mode=0},
 @{Name='StreamDefault';Flags='-RavenMushroomCheck -RavenStreamCheck -RavenLandmarkCheck -RavenWindthrowCheck';Capture=-1;Mode=1},
 @{Name='WetControl';Flags='-RavenWetStreamCheck -RavenNoLowMist';Capture=-1;Mode=0},
 @{Name='WetDefault';Flags='-RavenWetStreamCheck';Capture=-1;Mode=1},
 @{Name='StaticControl';Flags='-RavenPerfCapture -RavenPerfAutoQuit -RavenPerfTorch -RavenNoLowMist';Capture=-1;Mode=0},
 @{Name='StaticDefault';Flags='-RavenPerfCapture -RavenPerfAutoQuit -RavenPerfTorch';Capture=-1;Mode=1},
 @{Name='RouteControl';Flags='-RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch -RavenNoLowMist';Capture=-1;Mode=0},
 @{Name='RouteDefault';Flags='-RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch';Capture=-1;Mode=1}
)
foreach($t in $tests){
 $log=Join-Path $project ('Saved\Logs\Ravenwood_AX_'+$t.Name+'_20261226.log')
 if(Test-Path -LiteralPath $log){throw ('Refusing overwrite: '+$log)}
 $arguments="$project\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -RavenSeed=314159 $($t.Flags) -abslog=$log"
 $start=Get-Date;$p=Start-Process -FilePath $engine -ArgumentList $arguments -WindowStyle Hidden -PassThru;Write-Host ('TEST='+$t.Name+' PID='+$p.Id)
 if(!$p.WaitForExit(360000)){Write-Host 'TIMEOUT, stop sequence without killing';exit 3}
 Write-Host ('TEST='+$t.Name+' EXIT='+$p.ExitCode);if($p.ExitCode -ne 0){exit $p.ExitCode}
 $required=if($t.Mode -eq 0){'RAVENWOOD_LOW_MIST mode=0 localStart=1000.0.*voxel=1'}else{'RAVENWOOD_LOW_MIST mode=1 localStart=450.0.*voxel=1'}
 if(!(Select-String -LiteralPath $log -Pattern $required -Quiet)){throw ('Missing confirmed fog marker '+$required)}
 if($t.Capture -ge 0){
  foreach($suffix in @('On','Off')){$n='Raven_Ref_After_'+$t.Capture+'_'+$suffix+'.png';$file=Join-Path $screen $n;if(!(Test-Path -LiteralPath $file) -or (Get-Item -LiteralPath $file).LastWriteTime -lt $start){throw ('Missing fresh capture '+$n)};$target=Join-Path $screen ('AX_'+$t.Name+'_'+$n);if(Test-Path -LiteralPath $target){throw ('Refusing overwrite '+$target)};Copy-Item -LiteralPath $file -Destination $target}
 }
 Start-Sleep -Seconds 3
}
