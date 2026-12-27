$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$P='G:\Bear_or_man_UE59\Saved\DF_Lookout_Audit'
$a=[Drawing.Bitmap]::new((Join-Path $P 'DF_Control_Lookout.png'))
$b=[Drawing.Bitmap]::new((Join-Path $P 'DF_Candidate_Lookout.png'))
function Luma($pixel){.2126*$pixel.R+.7152*$pixel.G+.0722*$pixel.B}
function Roi($a,$b,$x0,$y0,$x1,$y1){
    $sa=0.;$sb=0.;$d=0.;$n=0
    for($y=$y0;$y -lt $y1;$y+=4){for($x=$x0;$x -lt $x1;$x+=4){
        $la=Luma $a.GetPixel($x,$y);$lb=Luma $b.GetPixel($x,$y)
        $sa+=$la;$sb+=$lb;$d+=[Math]::Abs($la-$lb);$n++
    }}
    [ordered]@{controlMean=$sa/$n;candidateMean=$sb/$n;meanAbsLumaChange=$d/$n;sampleCount=$n}
}
function Pole($bmp){
    $long=0.;$across=0.;$n=0
    for($y=360;$y -lt 810;$y+=2){
        $cx=[int][Math]::Round(907-($y-360)*.064)
        $nx=[int][Math]::Round(907-($y+1-360)*.064)
        for($dx=-8;$dx -le 8;$dx+=2){
            $p=Luma $bmp.GetPixel($cx+$dx,$y)
            $q=Luma $bmp.GetPixel($nx+$dx,$y+1)
            $r=Luma $bmp.GetPixel($cx+$dx+1,$y)
            $long+=[Math]::Abs($p-$q);$across+=[Math]::Abs($p-$r);$n++
        }
    }
    [ordered]@{alongMeanGradient=$long/$n;acrossMeanGradient=$across/$n;alongAcrossRatio=$long/[Math]::Max(.000001,$across);sampleCount=$n}
}
try{
 if($a.Width -ne 1920 -or $a.Height -ne 1080 -or $b.Width -ne $a.Width -or $b.Height -ne $a.Height){throw 'Expected paired 1920x1080 screenshots'}
 $metrics=[ordered]@{description='Actual same-seed and same-camera screenshots; temporal lighting/vegetation may differ. ROI metrics descriptive only, not a performance benchmark.';dimensions=@(1920,1080);towerROI=(Roi $a $b 850 250 1240 970);distantROI=(Roi $a $b 1370 500 1750 900);poleControl=(Pole $a);poleCandidate=(Pole $b);controlSHA256=(Get-FileHash (Join-Path $P 'DF_Control_Lookout.png')).Hash;candidateSHA256=(Get-FileHash (Join-Path $P 'DF_Candidate_Lookout.png')).Hash}
 $metrics|ConvertTo-Json -Depth 5|Set-Content -LiteralPath (Join-Path $P 'DF_ImageMetrics.json') -Encoding UTF8
 $metrics|ConvertTo-Json -Depth 5
 $w=409;$h=837;$canvas=[Drawing.Bitmap]::new($w*2+30,$h+70)
 $g=[Drawing.Graphics]::FromImage($canvas)
 $font=[Drawing.Font]::new('Arial',16);$small=[Drawing.Font]::new('Arial',10)
 $white=[Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(237,240,240))
 try{
   $g.Clear([Drawing.Color]::FromArgb(17,20,23))
   $src=[Drawing.Rectangle]::new(846,142,$w,$h)
   $g.DrawString('BEFORE / ДО',$font,$white,10,8)
   $g.DrawString('AFTER / ПОСЛЕ',$font,$white,($w+20),8)
   $g.DrawImage($a,[Drawing.Rectangle]::new(10,42,$w,$h),$src,[Drawing.GraphicsUnit]::Pixel)
   $g.DrawImage($b,[Drawing.Rectangle]::new($w+20,42,$w,$h),$src,[Drawing.GraphicsUnit]::Pixel)
   $g.DrawString('Actual UE5.9 captures | same camera / seed 2047931393 | wood UV only',$small,$white,10,($h+47))
   $canvas.Save((Join-Path $P 'DF_Tower_Before_After.jpg'),[Drawing.Imaging.ImageFormat]::Jpeg)
 }finally{$white.Dispose();$small.Dispose();$font.Dispose();$g.Dispose();$canvas.Dispose()}
}finally{$a.Dispose();$b.Dispose()}
