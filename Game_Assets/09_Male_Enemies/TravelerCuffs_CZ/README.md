# CZ — Traveler jacket cuff seam repair

Cosmetic fictional NPC clothing only. Parent commit `6ef71c7a664e8c5385171215057bf7019046d415`. This preserves the accepted CW anatomical hands, CV pockets, CT face set, existing animation, rig, collision/physics and gameplay. Do not replace these with the old disconnected cuffs.

## What changed
The two old 20-vertex rigid cuff cylinders intersected the 16-vertex sleeve end ring, creating visible polygonal spikes. Removed those separate cuffs, moved only the two sleeve end rings proximally, removed their caps, and attached seven rounded taper/hem rings via continuous topology. Weights transition from Forearm to Hand, with material slot 4 retained. The final rim remains seated on the existing hand. No other vertices, faces, UVs, edges, weights, skeleton or materials changed. The new source is 10,003 vertices / 19,736 triangles versus 9,819 / 19,360, i.e. +184 vertices / +376 triangles.

## Source and assets
`TravelerV1/` contains the exact Blender and FBX sources and quantitative pose/roundtrip reports. Build and audit scripts were executed on G:\Bear_or_man_UE59 using Blender 5.2.1 / UE 5.9. They are intentionally strict about the accepted input hash and source-only work paths; to reproduce, start from parent commit, create fresh Saved/CZ_Cuff_Audit folders, and keep the original asset backup. `CZ_CurrentPackages.json` records all 69 protected pre-import NPC packages. The two diagnostic JSON logs are exact old-vs-new repeated Unreal imports (2550 rows including retargeted and source modes, all transforms equal). The save script refuses any differences from those verified rows and saves only the chosen skeletal mesh.

Before: `CEDBD2F95ED76BA480339830B852AF2A191CCDF6CD596BDA2A1C8AC5311F63E5`.
After: `7596D8D5D2DA8C7F7B7C45E970679D265DF91F5EB176DB096800CB5F39055BDA`.

## Verified checks
- 65 existing poses across Idle/Walk/Run/Attack/Death: exactly zero movement outside cuff and terminal ring, no new body intersections, no distal finger collisions and wrist seating maintained.
- FBX fresh import: 16 bones, 12 materials, one UV layer, normalized weights, zero degenerates, exact bounds.
- Unreal fresh unsaved old and new FBX reimports: diagnostic SHA256 `EFE74DF5AEAE085FA90B029B09C52FAA612623C556776D5B46898997662D798C` both. 2550 pose transforms exactly equal in every tested mode. UE imported vertices 12638→12823, 17 bone refs, ordered 12 materials, five existing clips unchanged. Disk checks confirm all remaining NPC packages match.
- Cold runtime studio: three actual captures, 28 pose/knee/pass markers exactly match the CY accepted baseline.
- Full-HD stationary torch: 64.33 FPS (CY baseline 65.12), p95 16.390 ms, no frames >33 ms. Route 58.92 FPS / 143.90m / eight tiles / one reset (CY baseline 54.96 FPS / 147.78m / nine tiles / zero reset); different traversal, not evidence that cuffs increase FPS. No sustained regression apparent.

- Wet forest seed 271828 actual exit 0; water surface ready and normal flashlight on/off screenshots produced.
