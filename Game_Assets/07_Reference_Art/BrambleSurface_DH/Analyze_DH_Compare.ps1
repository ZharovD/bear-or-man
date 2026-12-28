param([Parameter(Mandatory=$true)][string]$Control,[Parameter(Mandatory=$true)][string]$Candidate,[Parameter(Mandatory=$true)][string]$Output,[ValidateSet(314159,271828)][int]$Seed=271828)
$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.Drawing
$a=[Drawing.Bitmap]::new($Control);$b=[Drawing.Bitmap]::new($Candidate)
$roi=if($Seed -eq 271828){@(720,520,1320,985)}else{@(650,430,1320,805)}
try{
 if($a.Width -ne 1920 -or $a.Height -ne 1080 -or $b.Width -ne $a.Width -or $b.Height -ne $a.Height){throw 'Expected identical 1920x1080 screenshots'}
 $sumA=0.;$sumB=0.;$greenA=0.;$greenB=0.;$n=0;$both=0;$delta=0.;$hiA=0;$hiB=0;$woodA=0.;$woodB=0.;$woodN=0
 for($y=$roi[1];$y -lt $roi[3];$y+=2){for($x=$roi[0];$x -lt $roi[2];$x+=2){
  $ca=$a.GetPixel($x,$y);$cb=$b.GetPixel($x,$y);$la=.2126*$ca.R+.7152*$ca.G+.0722*$ca.B;$lb=.2126*$cb.R+.7152*$cb.G+.0722*$cb.B
  if($ca.G -gt 35 -and $ca.G -gt 1.10*$ca.R -and $ca.G -gt 1.20*$ca.B){$n++;$sumA+=$la;$sumB+=$lb;$greenA+=$ca.G;$greenB+=$cb.G;$delta+=[Math]::Abs($la-$lb);if($ca.G -gt 190){$hiA++};if($cb.G -gt 190){$hiB++};if($cb.G -gt 1.10*$cb.R -and $cb.G -gt 1.20*$cb.B){$both++}}
  if($ca.R -gt 90 -and $ca.R -gt 1.02*$ca.G -and $ca.G -gt 1.15*$ca.B){$woodN++;$woodA+=$la;$woodB+=$lb}
 }}
 if($n -lt 1000 -or $woodN -lt 100){throw 'Insufficient control-selected pixel count'}
 $r=[ordered]@{seed=$Seed;dimensions=@(1920,1080);roi=$roi;sampleStep=2;controlGreenPixels=$n;candidateStillGreenFraction=$both/$n;controlMeanLuma=$sumA/$n;candidateMeanLuma=$sumB/$n;lumaChangePercent=100*($sumB/$sumA-1);controlMeanGreen=$greenA/$n;candidateMeanGreen=$greenB/$n;controlBrightGreenCount=$hiA;candidateBrightGreenCount=$hiB;meanAbsLumaDifference=$delta/$n;controlWarmPixels=$woodN;controlWarmMeanLuma=$woodA/$woodN;candidateWarmMeanLuma=$woodB/$woodN;warmLumaChangePercent=100*($woodB/$woodA-1);controlSHA256=(Get-FileHash $Control).Hash;candidateSHA256=(Get-FileHash $Candidate).Hash;note='Control-selected green and warm pixels inside shrub ROI; timing and wind may differ; not isolated material measures or full-scene FPS.'}
 $r|ConvertTo-Json|Set-Content -LiteralPath $Output -Encoding UTF8;$r|ConvertTo-Json
} finally{$a.Dispose();$b.Dispose()}