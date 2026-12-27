param([Parameter(Mandatory=$true)][string]$CandidateRun)
$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.Drawing
$root='G:\Bear_or_man_UE59'; $audit=Join-Path $root 'Saved\CM_ScannedDeadfall_Audit'; $control=Join-Path $root 'Saved\CL_WetSurface_Audit\CL_RESTORED_NEAR_V1'
if($CandidateRun -notmatch '^[A-Za-z0-9_-]+$'){throw 'Invalid RunId'}; $candidate=Join-Path $audit $CandidateRun
function Roi($a,$b,$box){$sa=0.;$sb=0.;$mae=0.;$n=0; for($y=$box[1];$y -lt $box[3];$y+=2){for($x=$box[0];$x -lt $box[2];$x+=2){$p=$a.GetPixel($x,$y);$q=$b.GetPixel($x,$y);$sa+=.299*$p.R+.587*$p.G+.114*$p.B; $sb+=.299*$q.R+.587*$q.G+.114*$q.B;$mae+=[Math]::Abs([int]$p.R-[int]$q.R)+[Math]::Abs([int]$p.G-[int]$q.G)+[Math]::Abs([int]$p.B-[int]$q.B);$n++}};[pscustomobject]@{box=($box -join ',');n=$n;controlLuma=$sa/$n;candidateLuma=$sb/$n;MAE=$mae/(3*$n);deltaPct=$(if($sa -gt 0){100*($sb/$sa-1)}else{0})}}
$report=@()
foreach($seed in 314159,271828){
 $aLog=Join-Path $control "$seed-Wet3-Control.log";$bLog=Join-Path $candidate "$seed-Wet3-Candidate.log";$regex='RAVENWOOD_CAPTURE kind=3 pose=|RAVENWOOD_WET_TERRAIN |RAVENWOOD_BANK_MATERIAL '; $a=@((Select-String -LiteralPath $aLog -Pattern $regex).Line|ForEach-Object{$_.Substring($_.IndexOf('RAVENWOOD_'))});$b=@((Select-String -LiteralPath $bLog -Pattern $regex).Line|ForEach-Object{$_.Substring($_.IndexOf('RAVENWOOD_'))});if($a.Count -ne 3 -or $b.Count -ne 3 -or @(Compare-Object $a $b).Count -ne 0){throw "Pose/wet mismatch $seed"};$report+= [pscustomobject]@{seed=$seed;matched=$a}
 foreach($light in 'On','Off'){
  $aImg=[System.Drawing.Bitmap]::new((Join-Path $control "$seed-Wet3-Control-Raven_Ref_After_3_$light.png")); $bImg=[System.Drawing.Bitmap]::new((Join-Path $candidate "$seed-Wet3-Candidate-Raven_Ref_After_3_$light.png"));
  try {if($aImg.Width -ne 1920 -or $aImg.Height -ne 1080 -or $bImg.Width -ne 1920 -or $bImg.Height -ne 1080){throw 'Unexpected size'}
   $boxes=if($seed -eq 271828){@(@(845,536,900,555),@(990,565,1035,581),@(1075,602,1115,625),@(1240,553,1270,567),@(790,810,830,850),@(1155,245,1180,330),@(50,100,200,200))}else{@(@(700,650,760,710),@(1320,480,1380,560),@(50,100,200,200))}
   foreach($box in $boxes){$value=Roi $aImg $bImg $box;$report+=[pscustomobject]@{seed=$seed;light=$light;roi=$value}}
  }finally{$aImg.Dispose();$bImg.Dispose()}
 }
}
$report|ConvertTo-Json -Depth 6
