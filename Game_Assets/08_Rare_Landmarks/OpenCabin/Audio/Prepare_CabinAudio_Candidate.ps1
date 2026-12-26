[CmdletBinding()]
param([string]$Project='G:\Bear_or_man_UE59',
[string]$OutDir=(Join-Path $PSScriptRoot 'CabinAudioCandidate'))
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath $Project).Path
$base=Join-Path $root 'Source\Bear_or_man'
$audit=(Resolve-Path -LiteralPath $PSScriptRoot).Path
$dst=[IO.Path]::GetFullPath($OutDir)
if(!$dst.StartsWith($audit+'\',[StringComparison]::OrdinalIgnoreCase)){throw "Must stay inside audit folder: $dst"}
if(Test-Path -LiteralPath $dst){throw "Fresh output required: $dst"}
$latin=[Text.Encoding]::GetEncoding(28591)
function Read-BytesAsText([string]$File) { $latin.GetString([IO.File]::ReadAllBytes((Join-Path $base $File))) }
function Replace-One([string]$text,[string]$key,[string]$val){
    $i=$text.IndexOf($key,[StringComparison]::Ordinal)
    if($i -lt 0 -or $text.LastIndexOf($key,[StringComparison]::Ordinal) -ne $i){throw "Missing or ambiguous source anchor: $key"}
    $nl=if($text.Substring($i+$key.Length).StartsWith("`r`n")){"`r`n"}else{"`n"}
    $val=$val.Replace("`r`n","`n").Replace("`n",$nl)
    $text.Substring(0,$i)+$val+$text.Substring($i+$key.Length)
}
function Patch-Range([string]$text,[string]$start,[string]$end,[string]$new){
    $a=$text.IndexOf($start,[StringComparison]::Ordinal)
    if($a -lt 0 -or $text.LastIndexOf($start,[StringComparison]::Ordinal) -ne $a){throw "Bad start $start"}
    $b=$text.IndexOf($end,$a,[StringComparison]::Ordinal)
    if($b -lt $a){throw "Bad end $end"}
    $nl=if($text.Substring($a,$b-$a).Contains("`r`n")){"`r`n"}else{"`n"}
    $new=$new.TrimEnd().Replace("`r`n","`n").Replace("`n",$nl)
    $text.Substring(0,$a)+$new+$nl+$nl+$text.Substring($b)
}
$h=Read-BytesAsText 'RavenForestAudio.h'
$h=Replace-One $h 'enum class ESurface : uint8 { DryLitter, DampSoil, Stone, ShallowWater };' 'enum class ESurface : uint8 { DryLitter, DampSoil, Stone, ShallowWater, CabinWood };'
$h=Replace-One $h 'FRandomStream StepRandom;' @'
FRandomStream StepRandom;
        FRandomStream CabinStepRandom;
        FRandomStream CabinCreakRandom;
        int32 CabinStepsUntilCreak=0;
        int32 CabinStepCount=0;
        double NextCabinCreakAllowed=0.0;
'@
$c=Read-BytesAsText 'RavenForestAudio.cpp'
$c=Replace-One $c '#include "Components/AudioComponent.h"' @'
#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
'@
$c=Replace-One $c 'case ESurface::ShallowWater: return TEXT("water");' @'
case ESurface::ShallowWater: return TEXT("water");
            case ESurface::CabinWood: return TEXT("wood");
'@
$wood=$latin.GetString([IO.File]::ReadAllBytes((Join-Path $audit 'CabinWood.inc')))
$anchor='        // All samples are synthesized at the point of use from independently seeded noise.'
$c=Replace-One $c $anchor ($wood.TrimEnd()+"`n`n"+$anchor)
$c=Replace-One $c 'StepRandom.Initialize(static_cast<int32>(Seed ^ 0x8e66c12au));' @'
StepRandom.Initialize(static_cast<int32>(Seed ^ 0x8e66c12au));
        CabinStepRandom.Initialize(static_cast<int32>(Seed ^ 0x3cf249e1u));
        CabinCreakRandom.Initialize(static_cast<int32>(Seed ^ 0xb7135a8bu));
        CabinStepsUntilCreak=CabinCreakRandom.RandRange(5,9);
        CabinStepCount=0;
        NextCabinCreakAllowed=0.0;
'@
$play=$latin.GetString([IO.File]::ReadAllBytes((Join-Path $audit 'CabinPlayStep.inc')))
$c=Patch-Range $c '    void FState::PlayStep(ABearOrManCharacter* Player, float Gait)' '    void FState::UpdateAmbient(ABearOrManCharacter* Player)' $play
New-Item -ItemType Directory -Path $dst | Out-Null
$out=@{'RavenForestAudio.h'=$h;'RavenForestAudio.cpp'=$c}
$manifest=[ordered]@{base_commit=(git -C $root rev-parse HEAD);base_tree=(git -C $root rev-parse 'HEAD^{tree}');files=@()}
foreach($f in ($out.Keys | Sort-Object)){
    [IO.File]::WriteAllBytes((Join-Path $dst $f),$latin.GetBytes($out[$f]))
    $manifest.files+= [ordered]@{
        file=$f
        source_sha256=(Get-FileHash -LiteralPath (Join-Path $base $f) -Algorithm SHA256).Hash
        candidate_sha256=(Get-FileHash -LiteralPath (Join-Path $dst $f) -Algorithm SHA256).Hash
    }
}
$manifest | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $dst 'SHA256_MANIFEST.json') -Encoding utf8
Get-ChildItem -LiteralPath $dst | Select-Object Name,Length
