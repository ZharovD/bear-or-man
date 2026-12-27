$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$root='G:\Bear_or_man_UE59\Saved';$P=Join-Path $root 'DG_CabinWood_Audit';$D=Join-Path $root 'DF_Lookout_Audit'
function Luma($pixel){.2126*$pixel.R+.7152*$pixel.G+.0722*$pixel.B}
function Roi($a,$b,$x0,$y0,$x1,$y1){
    $sa=0.;$sb=0.;$d=0.;$n=0
    for($y=$y0;$y -lt $y1;$y+=4){for($x=$x0;$x -lt $x1;$x+=4){
        $la=Luma $a.GetPixel($x,$y);$lb=Luma $b.GetPixel($x,$y)
        $sa+=$la;$sb+=$lb;$d+=[Math]::Abs($la-$lb);$n++
    }}
    [ordered]@{controlMean=$sa/$n;candidateMean=$sb/$n;meanAbsLumaChange=$d/$n;sampleCount=$n}
}
function Compare-Captures($old,$new,$out,$rect,$caption){
 $a=[Drawing.Bitmap]::new($old);$b=[Drawing.Bitmap]::new($new)
 try{
  if($a.Width -ne 1920 -or $a.Height -ne 1080 -or $b.Width -ne $a.Width -or $b.Height -ne $a.Height){throw 'Expected real paired FullHD screenshots'}
  $x=$rect[0];$y=$rect[1];$w=$rect[2];$h=$rect[3]
  $canvas=[Drawing.Bitmap]::new($w*2+30,$h+70);$g=[Drawing.Graphics]::FromImage($canvas)
  $font=[Drawing.Font]::new('Arial',16);$small=[Drawing.Font]::new('Arial',10);$white=[Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(237,240,240))
  try{
   $g.Clear([Drawing.Color]::FromArgb(17,20,23))
   $src=[Drawing.Rectangle]::new($x,$y,$w,$h)
   $g.DrawString('BEFORE / ДО',$font,$white,10,8)
   $g.DrawString('AFTER / ПОСЛЕ',$font,$white,($w+20),8)
   $g.DrawImage($a,[Drawing.Rectangle]::new(10,42,$w,$h),$src,[Drawing.GraphicsUnit]::Pixel)
   $g.DrawImage($b,[Drawing.Rectangle]::new(($w+20),42,$w,$h),$src,[Drawing.GraphicsUnit]::Pixel)
   $g.DrawString($caption,$small,$white,10,($h+47))
   $canvas.Save($out,[Drawing.Imaging.ImageFormat]::Jpeg)
  }finally{$white.Dispose();$small.Dispose();$font.Dispose();$g.Dispose();$canvas.Dispose()}
  [ordered]@{control=(Split-Path $old -Leaf);candidate=(Split-Path $new -Leaf);controlSHA256=(Get-FileHash $old).Hash;candidateSHA256=(Get-FileHash $new).Hash;roi=$rect;descriptiveROI=(Roi $a $b $x $y ($x+$w) ($y+$h))}
 }finally{$a.Dispose();$b.Dispose()}
}
$interior=Compare-Captures (Join-Path $P 'DG_Control_Bench.png') (Join-Path $P 'DG_Candidate_Bench.png') (Join-Path $P 'DG_Interior_Before_After.jpg') @(605,165,790,875) 'Actual UE5.9 walk check | same seed 314159 | grain direction and weathered wood'
$exterior=Compare-Captures (Join-Path $D 'DF_314159_Cabin.png') (Join-Path $P 'DG_Candidate_314159_Cabin.png') (Join-Path $P 'DG_Exterior_Before_After.jpg') @(520,175,868,745) 'Actual UE5.9 landmark check | same seed 314159 | original cabin geometry preserved'
$closed=Compare-Captures (Join-Path $D 'DF_Candidate_Cabin.png') (Join-Path $P 'DG_Candidate_2047931393_Cabin.png') (Join-Path $P 'DG_Closed_Before_After.jpg') @(1015,230,530,650) 'Actual UE5.9 landmark check | same seed 2047931393 | closed fallback preserved'
[ordered]@{description='Real captured frames, crops only; temporal lighting may differ. ROI metrics descriptive only, no FPS claim.';interior=$interior;exterior=$exterior;closed=$closed}|ConvertTo-Json -Depth 7|Set-Content -LiteralPath (Join-Path $P 'DG_ImageMetrics.json') -Encoding UTF8
