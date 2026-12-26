$ErrorActionPreference='Stop'
Set-Location 'G:\Bear_or_man_UE59'
if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,cl,dotnet -ErrorAction SilentlyContinue){throw 'Another UE or build process is active.'}
$project='G:\Bear_or_man_UE59'; $engine='G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe'; $screen=Join-Path $project 'Saved\Screenshots\WindowsEditor'
$tests=@(
 @{Name='CaptureControl'; Flags='-RavenCapture=9 -RavenWindthrowCheck -RavenNoWindthrowSurface'; Capture=$true},
 @{Name='CaptureDefault'; Flags='-RavenCapture=9 -RavenWindthrowCheck'; Capture=$true},
 @{Name='StreamControl'; Flags='-RavenMushroomCheck -RavenStreamCheck -RavenLandmarkCheck -RavenWindthrowCheck -RavenNoWindthrowSurface'; Capture=$false},
 @{Name='StreamDefault'; Flags='-RavenMushroomCheck -RavenStreamCheck -RavenLandmarkCheck -RavenWindthrowCheck'; Capture=$false},
 @{Name='WetDefault'; Flags='-RavenWetStreamCheck'; Capture=$false},
 @{Name='StaticControl'; Flags='-RavenPerfCapture -RavenPerfAutoQuit -RavenPerfTorch -RavenNoWindthrowSurface'; Capture=$false},
 @{Name='StaticDefault'; Flags='-RavenPerfCapture -RavenPerfAutoQuit -RavenPerfTorch'; Capture=$false},
 @{Name='RouteControl'; Flags='-RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch -RavenNoWindthrowSurface'; Capture=$false},
 @{Name='RouteDefault'; Flags='-RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch'; Capture=$false}
)
foreach($t in $tests){
  $log=Join-Path $project ('Saved\Logs\Ravenwood_AW_'+$t.Name+'_20261226.log')
  if(Test-Path -LiteralPath $log){throw ('Refusing overwrite: '+$log)}
  $arguments="$project\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -RavenSeed=314159 $($t.Flags) -abslog=$log"
  $start=Get-Date; $p=Start-Process -FilePath $engine -ArgumentList $arguments -WindowStyle Hidden -PassThru
  Write-Host ('TEST='+$t.Name+' PID='+$p.Id)
  if(!$p.WaitForExit(360000)){Write-Host ('TEST='+$t.Name+' TIMEOUT, stop sequence without killing'); exit 3}
  Write-Host ('TEST='+$t.Name+' EXIT='+$p.ExitCode)
  if($p.ExitCode -ne 0){exit $p.ExitCode}
  if($t.Capture){
    $required=if($t.Name -eq 'CaptureControl'){'RAVENWOOD_WINDTHROW_CAPTURE.*material=M_Floor_DampSoil'}else{'RAVENWOOD_WINDTHROW_CAPTURE.*material=M_Raven_Windthrow_RootSoil'}
    if(!(Select-String -LiteralPath $log -Pattern $required -Quiet)){throw ('Missing confirmed capture marker '+$required)}
    foreach($n in @('Raven_Ref_After_9_On.png','Raven_Ref_After_9_Off.png')){$file=Join-Path $screen $n;if(!(Test-Path -LiteralPath $file) -or (Get-Item -LiteralPath $file).LastWriteTime -lt $start){throw ('Missing fresh capture '+$n)};$target=Join-Path $screen ('AW_'+$t.Name+'_'+$n);if(Test-Path -LiteralPath $target){throw ('Refusing overwrite '+$target)};Copy-Item -LiteralPath $file -Destination $target}
  }
  Start-Sleep -Seconds 3
}
