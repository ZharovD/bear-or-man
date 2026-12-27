# CM — weathered scanned deadfall

A clearly visible problem in the actual seed 271828 wet-hollow frame was a pale golden scanned trunk crossing the brook. The existing `RavenwoodBrookDeadfall` batch uses `SM_Scan_Fallen_01`. Actual UE preflight confirmed the original `M_Scan_Fallen` material has exactly one mesh referencer, one slot, three scanned textures, 15,999 LOD0 triangles; base Multiply, normal TextureSample, roughness Clamp, specular Constant, no emissive or WPO. This is separate from the earlier CD splintered-pine slot override.

Only the existing scanned log material's base color is toned: luma-based gain 0.54–0.70, saturation 0.70, subtle neutral tint. Existing texture samplers, normal/roughness/specular, mesh, geometry, collision, placements, water, fog, flashlight, plants, AI and gameplay are unchanged. Actual renderer-enabled editor save succeeded (0 errors, 0 warnings), protected mesh and three texture file hashes unchanged. Original material SHA256 `0AED540929C4197516A9FF9E877F133A109293C817F0CF3739DCA6A220B7ADA6`; accepted material `66F0001B1390E3646F81740D9B5BD7EFE122FB87B9DAAB3F692DC4CD2AF37633`.

## Actual rendered comparison

Control/candidate wet capture 3 both seeds 314159 and 271828, full-HD flashlight On/Off, all four launches exit 0. Each seed has exact same logged camera pose, wet-cut/fern/crossing-log counts. In seed 271828 four sampled log areas had measured display luma changes -20.39%, -21.50%, -19.73%, -26.05%; nearby ground MAE 0.453, tree MAE 0.165 and outside-cone MAE 0.123. In seed 314159 sampled non-target areas MAE ≤0.292. Actual screenshots show a less golden, more damp-looking trunk, recognizable texture and shape intact. NPC movement is naturally different between separate runs. Sample patches are framebuffer measurements, not physical ray proof. The actual four 271828 stills are included. No claim that all assets or the entire game are photorealistic.

## Regression and performance

Actual 8 WetStream/Stream runs exit 0; exact fixed seed, wet terrain, scan props, forest floor, mushroom, landmark and tall understory markers. Both WetStream ground/depth/z-error checks exactly match. Twelve edge checks retain collision=1. Ground detail common keys 78,87,77,80 exact; 314159 stream had 3 control-only keys, not a claim of identical full sets. Wet-bank common keys 6,1,3,1 exact. Safe condensed analyzer output included; complete logs and CSVs remain local, not published.

Actual 8 normal full-HD performance runs exit 0, all torch samples lit. Static/route FPS: seed314159 control 66.90/59.58, candidate 61.35/56.86; seed271828 control 58.13/53.81, candidate 59.76/54.23. The first 314159 static loss did not repeat: reverse-order control 62.27 FPS (p95 17.198ms, p99 17.970ms), candidate 64.09 (p95 16.709, p99 17.190). Route travel and resets differed modestly. No universal FPS gain, cost-free or perfect equivalence claim. Final restored accepted candidate exact file, actual seed271828 wet capture exit 0. Accepted on visible art benefit and no repeatable material slowdown; do not lower other quality settings.

## Collaboration

Historical install script is retained for review, not blindly rerunnable on the accepted asset: it deliberately requires the exact original material hash, exactly one mesh referencer and three textures, read-only by default. Keep the existing accepted material unless a later actual visual A/B justifies replacement. The QA script refers to local Saved audit locations. No source/runtime settings, new branches, or other assets changed by the material itself. Existing standalone CE package is an earlier immutable tested version, not a newly rebuilt CM package.
