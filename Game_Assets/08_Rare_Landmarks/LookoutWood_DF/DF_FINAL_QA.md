# DF — Weathered lookout wood (accepted 27 Dec 2026)

The old beams and legs displayed repeated transverse plank seams; ladder rungs used the light split-wood face material. Existing CC0 rough-wood and plank textures have grain along image V. The prior source UV placed member length along U, making timber look tiled. DF fixes this visual asset only.

## Implementation and scope

- Immutable original Timber_UV_Variants Blender mesh. New tower-only Blender and FBX sources included. Original geometry SHA-256 89874b448a3594c31d1ee7ddc3cf905007a97a642ccca579a9947b77a68bb766, 1104 triangles, original dimensions 3.3778700828552246 × 4.620584487915039 × 8.206321716308594 m, origin zero, exact geometry unchanged.
- Rotate/scale sampling along the physical timber grain. Each rectangular face samples the inside of a scanned plank, not repeated seams. Rough-wood UV compensates existing UE material tiling. 308 side faces: 8 logs, 48 planks, 15 ladder rungs. Rung sides use existing weathered wood; retain end caps. Thirteen roof components untouched. No new textures, material definitions, draw sections, triangle count, collision geometry or navigation.
- Only live package changed: Content/Ravenwood/ReferenceArt/RareLandmarks/SM_Raven_HunterWatchtower.uasset. Actual transient FBX import and LOD0 transplant in UE 5.9 verified bounds, triangle count, material paths/slots, sections, LODs, UV count and collisions. Temporary source not saved. All neighboring landmark packages byte-identical.
- Existing placement, rare landmark probability, open/closed cabin, flashlight, radio and gameplay code unchanged. Ladder remains existing non-interactive visual scenery, no new access or collision behavior.

## Actual verification

| Test | Result |
|---|---|
| Blender headless export | Exit 0; exact geometry digest and original dimensions |
| Unreal actual editor Python import | Exit 0, RAVENWOOD_DF_TOWER_READY, source save 0 |
| Control seed 2047931393 Full HD | Exit 0; lookout mesh1 boxes4 rayHits4 reloadStable1; closed cabin mesh1 boxes1 hits1 reloadStable1 |
| Candidate seed 2047931393 Full HD | Exit 0; same lookout and cabin proof; matched game images included |
| Candidate seed 314159 Full HD | Exit 0; lookout mesh1 boxes4 rayHits4 reloadStable1; open cabin mesh1 boxes10 hits10 reloadStable1 |
| Source/neighbor safety | Only tower asset changed; before/after hashes checked |

Actual matched before/after crop shows grain running along beams, no repeated transverse plank grid, and the second seed shows muted rung faces. Narrow aligned pole image patch gradient along/across ratio went from 1.241 to 0.534; mean tower ROI luma 44.33 to 44.99, distant ROI mean absolute luma change 0.156. Descriptive screenshot metrics, not general lighting or FPS claims. No performance gain asserted. Cooked DD package remains an earlier immutable build.

## Reproduce / handoff

The actual scripts used in Saved/DF_Lookout_Audit are preserved here. Set ROOT / project path for your checkout if needed. Run Build_DF_Lookout_UV.py in Blender background with a fresh Saved/DF_Lookout_Audit, preserving source and previous outputs. Before attempting import, back up exact existing live target and verify its version; never reimport full cabin/tower set. Installer requires a fresh transient source and checked original LOD0 conditions. Run UE -RavenLandmarkRender -RavenLandmarkCheck with seed 2047931393 and 314159, obtain actual process exit plus images. Preserve tested look, layout and collision; later changes permitted only with comparable QA. See DF_Verification.json for actual log proof lines and path hashes. Source texture attribution remains in the existing Rare Landmarks material source documentation.
