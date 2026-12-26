$ErrorActionPreference='Stop'
Set-Location 'G:\Bear_or_man_UE59'
if(Get-Process UnrealEditor,UnrealEditor-Cmd,UnrealBuildTool,cl,dotnet -ErrorAction SilentlyContinue){throw 'Another UE or build process is active.'}
$project='G:\Bear_or_man_UE59'; $engine='G:\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe'; $screen=Join-Path $project 'Saved\Screenshots\WindowsEditor'
$tests=@(
 @{Name='SnagControl'; Flags='-RavenCapture=8 -RavenBrokenSnagCheck -RavenNoBrokenSnag'; Captures=@('Raven_Ref_After_8_On.png','Raven_Ref_After_8_Off.png')},
 @{Name='SnagDefault'; Flags='-RavenCapture=8 -RavenBrokenSnagCheck'; Captures=@('Raven_Ref_After_8_On.png','Raven_Ref_After_8_Off.png')},
 @{Name='H0Cap7'; Flags='-RavenCapture=7 -RavenHighlightRollOff=0'; Captures=@('Raven_Ref_After_7_On.png','Raven_Ref_After_7_Off.png')},
 @{Name='HDefaultCap7'; Flags='-RavenCapture=7'; Captures=@('Raven_Ref_After_7_On.png','Raven_Ref_After_7_Off.png')},
 @{Name='StreamControl'; Flags='-RavenStreamCheck -RavenLandmarkCheck -RavenBrokenSnagCheck -RavenNoBrokenSnag'; Captures=@()},
 @{Name='StreamDefault'; Flags='-RavenStreamCheck -RavenLandmarkCheck -RavenBrokenSnagCheck'; Captures=@()},
 @{Name='WetDefault'; Flags='-RavenWetStreamCheck'; Captures=@()},
 @{Name='PerfControl'; Flags='-RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch -RavenNoBrokenSnag -RavenHighlightRollOff=0'; Captures=@()},
 @{Name='PerfHighlight'; Flags='-RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch -RavenNoBrokenSnag'; Captures=@()},
 @{Name='PerfSnag'; Flags='-RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch -RavenHighlightRollOff=0'; Captures=@()},
 @{Name='PerfDefault'; Flags='-RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenPerfTorch'; Captures=@()}
)
foreach($t in $tests){
  $log=Join-Path $project ('Saved\Logs\Ravenwood_AU_'+$t.Name+'_20261226.log')
  if(Test-Path -LiteralPath $log){throw ('Refusing to overwrite previous QA log: '+$log)}
  $args = "$project\Bear_or_man.uproject /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1920 -ResY=1080 -NoSplash -RavenSeed=314159 $($t.Flags) -abslog=$log"
  $start=Get-Date
  $p=Start-Process -FilePath $engine -ArgumentList $args -WindowStyle Hidden -PassThru
  Write-Host ('TEST='+$t.Name+' PID='+$p.Id)
  if(!$p.WaitForExit(360000)){Write-Host ('TEST='+$t.Name+' TIMEOUT, stop sequence without killing'); exit 3}
  Write-Host ('TEST='+$t.Name+' EXIT='+$p.ExitCode)
  if($p.ExitCode -ne 0){exit $p.ExitCode}
  foreach($n in $t.Captures){$file=Join-Path $screen $n;if(!(Test-Path -LiteralPath $file) -or (Get-Item -LiteralPath $file).LastWriteTime -lt $start){throw ('Missing fresh capture '+$n)}; $target=Join-Path $screen ('AU_'+$t.Name+'_'+$n); if(Test-Path -LiteralPath $target){throw ('Refusing to overwrite '+$target)}; Copy-Item -LiteralPath $file -Destination $target}
  Start-Sleep -Seconds 3
}
