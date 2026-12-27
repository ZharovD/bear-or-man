# DG — Abandoned cabin wood, accepted 27 Dec 2026

Both original rare cabin variants displayed transverse grid seams and striped wood, including floor, bench, log walls and bright diagonal shutters. DG fixes grain along physical timber and adds a muted aged end-grain material for both variants, not a new building or gameplay system.

## Isolated implementation

- Closed cabin: original exact source geometry SHA-256 f8f6c7b5c85000fb5740654be0ae9094ed3eaae2215f7890abb785ad625beb18, 6096 triangles, 872 side faces and 136 endcaps retuned; 66 logs, 51 planks, 2 braces. Open cabin: original SHA a9fe4d64d2b6d42a002e3dc5322898197d84a63d5798643985e12e57dd6ccf13, 6552 triangles, 1020 side faces and 138 endcaps; 68 logs, 84 planks, 1 brace. Pivot, geometry and original dimensions exact; roof 238 components, moss 18 and void 1 unchanged per cabin.
- Existing CC0 rough wood and weathered plank texture direction corrected, each board side samples one plank interior. Former bright brace sides use existing weathered planks; cap UV varies per piece. Added original monotonic growth-ring field with fine high-pass detail from the already licensed Rough_Wood source (V2); V1 maps were rejected for overly smooth rings and never imported. V2 maps reproduced by Build_DG_EndGrain_V2.py, with explicit SHA of source and output maps. Normal map GL, UE flips green. One isolated material and three new textures, original shared material definitions untouched.
- Actual UE old/imported/new canonical triangle-position CRC at 0.01cm quantization matches exactly for both meshes. Original render triangle counts, bounds, pivots, LODs, UV count, sections and collision metadata verified. Only endgrain material slot path changed. Exact runtime collision boxes, doorway orientation, radio objective, forest generation and code unchanged. Six live packages only: two cabin meshes, new DG_EndGrain material and three texture packages. All other RareLandmarks file hashes unchanged, including DF tower. Temporary imports were not saved.

## Verified actual tests

| Test | Result |
|---|---|
| Blender source export and V2 map generation | two processes exit 0; exact geometry digest and dimensions |
| Unreal editor import | exit 0; RAVENWOOD_DG_READY live_cabins=2 new_assets=4 temporary_source_saved=0; actual triangle CRC equal |
| Control open cabin walk seed314159 | exit 0; interior1 floor1 wall1; 4 wood voices, 3 floor/1 tread |
| Candidate open cabin walk seed314159 | exit 0; interior1 floor1 wall1; 4 wood voices, 3 floor/1 tread |
| Candidate exterior seed314159 | exit 0; open cabin mesh1 boxes10 rayHits10 reloadStable1, lookout4/4 reloadStable1 |
| Candidate exterior seed2047931393 | exit 0; closed fallback mesh1 boxes1 rayHits1 reloadStable1, lookout4/4 reloadStable1 |

Real Full HD matched screenshots show longitudinal log grain, no tiled checkerboard on boards and floor, muted shutter brace, and more neutral end grain. Control exterior images are from the immediately preceding DF live session; DF changed only the lookout and documents, both original cabins identical. Interior uses a fresh control and candidate real walk test. Images cropped only; no retouching. No FPS improvement claimed; benchmark before/after needed if making that claim. Latest standalone DD remains earlier immutable archive, current source DG is newer.

## Reproduce / handoff

The actual scripts used in Saved/DG_CabinWood_Audit are preserved here. Set project path for your checkout. Run Build_DG_CabinWood.py first (it generates initial V1 map files as part of source pipeline; do not install V1), then Build_DG_EndGrain_V2.py in a fresh audit folder, preserving earlier evidence. Candidate Blender and FBX sources are included, as are accepted V2 maps in Maps_V2. Before any new asset import, verify actual previous package hashes, backup both live assets and check branch/current ownership. Import script is specifically for the tested pre-DG baseline; do not rerun it over DG without deliberate adaptation and verification. Use existing open-cabin walk and audio checks, and existing landmark render check in both seeds. Do not overwrite validated geometry using old full cabin/tower import. See DG_Verification.json for actual log proof lines, package hashes and test exits.
