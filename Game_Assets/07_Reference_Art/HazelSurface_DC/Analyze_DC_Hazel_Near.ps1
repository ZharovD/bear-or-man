param([Parameter(Mandatory=$true)][string]$Control,[Parameter(Mandatory=$true)][string]$Candidate,[Parameter(Mandatory=$true)][string]$Output)
$ErrorActionPreference='Stop';Add-Type -AssemblyName System.Drawing
$a=[Drawing.Bitmap]::new($Control);$b=[Drawing.Bitmap]::new($Candidate)
try{
 if($a.Width -ne 1920 -or $a.Height -ne 1080 -or $b.Width -ne $a.Width -or $b.Height -ne $a.Height){throw 'Expected paired 1920x1080 screenshots'}
 $sumA=0.;$sumB=0.;$greenA=0.;$greenB=0.;$n=0;$both=0;$delta=0.;$hiA=0;$hiB=0
 # Central hazel-only ROI selected from control view; avoid fern at right and sky.
 for($y=390;$y -lt 790;$y+=2){for($x=750;$x -lt 1190;$x+=2){
    $ca=$a.GetPixel($x,$y);$cb=$b.GetPixel($x,$y)
    if($ca.G -lt 35 -or $ca.G -lt 1.10*$ca.R -or $ca.G -lt 1.20*$ca.B){continue}
    $n++;$la=.2126*$ca.R+.7152*$ca.G+.0722*$ca.B;$lb=.2126*$cb.R+.7152*$cb.G+.0722*$cb.B
    $sumA+=$la;$sumB+=$lb;$greenA+=$ca.G;$greenB+=$cb.G;$delta+=[Math]::Abs($la-$lb)
    if($ca.G -gt 190){$hiA++};if($cb.G -gt 190){$hiB++}
    if($cb.G -gt 1.10*$cb.R -and $cb.G -gt 1.20*$cb.B){$both++}
 }}
 if($n -lt 2000){throw 'Insufficient control green pixels'}
 $r=[ordered]@{dimensions=@(1920,1080);roi=@(750,390,1190,790);sampleStep=2;controlGreenPixels=$n;candidateStillGreenFraction=$both/$n;controlMeanLuma=$sumA/$n;candidateMeanLuma=$sumB/$n;lumaChangePercent=100*($sumB/$sumA-1);controlMeanGreen=$greenA/$n;candidateMeanGreen=$greenB/$n;controlBrightGreenCount=$hiA;candidateBrightGreenCount=$hiB;meanAbsLumaDifference=$delta/$n;controlSHA256=(Get-FileHash $Control).Hash;candidateSHA256=(Get-FileHash $Candidate).Hash;note='Control-selected central green pixel ROI, non-identical actors/foliage motion may cause small paired differences; not a whole-image metric.'}
 $r|ConvertTo-Json|Set-Content -LiteralPath $Output -Encoding UTF8;$r|ConvertTo-Json
} finally {$a.Dispose();$b.Dispose()}
