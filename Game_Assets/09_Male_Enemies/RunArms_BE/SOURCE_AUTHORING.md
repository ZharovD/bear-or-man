# BE: Run-only arm motion polish

Actual BB RunProfile has exaggerated horizontal reach and near-straight back
arm. BB WalkProfile is substantially better and left untouched. Existing
Build_Planted_Gaits.py assigns identical upper-arm +/-35 deg and forearm
-54 +/-9 deg rotations in rest axes despite very long oblique arm geometry.
BE uses the current Spine orientation, slight asymmetric offsets by variant,
compact forward/back shoulder swing and bent forearms both ways.

## Accepted candidate: CandidateV2 ONLY
Candidate was rejected in actual BB source mesh QA for broad torso penetration.
CandidateV2 widens Craftsman shoulder abduction slightly and keeps forearms
bent across the cycle. Three Run FBXs and editable .blend; original source
Run actions retained and candidate actions use '_Run_BE' suffix.
- Build_BE_RunArms.py; source exact existing PlantedGait blend.
- Compare_BE_BB_Poses.py; poses the actual accepted BB sleeve geometry against
  unchanged original closed jacket torso, 186 distal vertices per arm.
- CandidateV2/BE_Run_Manifest.json and BE_BB_Pose_QA.json: all checks.
- CandidateV2/BE_CH_*_{Before,After}_Phase{00,50}.png (12 Blender static
  source comparisons, not Unreal screenshots). Improvement visible,
  long original forearms and stylized bodies remain.

## Results
Only the four UpperArm_L/R and Forearm_L/R rotation quaternion tracks changed.
All other FCurves exact, including hand local rotation and all locations/scales.
All non-arm local/global matrices and feet world positions exact zero error
at 61/69/61 quarter-frame samples. Original Run timing 16/18/16 keys
at 24 fps, 0.625/0.708333333/0.625 sec. All original actions identical.
Original elbow angles 47.5-63; candidate 81-116 / 78-109 / 81-113 deg.
Actual BB distal minimum signed torso clearance 0.99/0.87/0.92 cm, zero
distal penetration samples. Intended proximal sleeve seam overlap preserved.
Not a proof of every surface/garment collision in the final UE runtime.

## Guarded importer (unexecuted)
Import_BE_RunArms_UE.py; only exact existing 3 Run packages. Default read-only.
Use isolated fresh UnrealEditor-Cmd process and matching local project.
Manifest and BB pose QA byte hashes locked to accepted CandidateV2.
81 protected disk hashes incl exact three BB meshes, three skeletons,
all 12 other animation packages, original source FBXs and shared materials;
three live original Run packages separately locked. Original Run FBXs untouched.
Exact three pre-import Run backups already present in PreImport_Backup,
mirroring Content paths with RunBackup_SHA256.json. Verified no sidecars.
No unrelated dirty packages accepted. Never use global Save All.

1. Clear RAVEN_BE_IMPORT and RAVEN_BE_SAVE; run Python preflight.
   Require RAVEN_BE_PREFLIGHT_OK.
2. Fresh process: RAVEN_BE_IMPORT=1; RAVEN_BE_SAVE unset. Import unsaved,
   verify actual original and candidate SOURCE/COMPRESSED poses every
   actual sampled frame, all non-arm locals including Hand, arm t/scale,
   both world feet translation, orientation, scale. Existing exact timing,
   track names (actual case-insensitive FName), property metadata and
   mesh/skeleton refs unchanged. Historic Ranger collapsed 'Armature'
   Root unit repair allowed only for confirmed 1x->100x signature.
   Tolerances are fixed: prior Ranger source local .00012, feet .12 cm;
   compressed local t/s .003, q .002, feet .35 cm. Compressed tighter
   than prior broad runtime tolerance; actual new test not yet performed.
   Do not widen automatically if test fails. Report observed diagnostics.
   Require RAVEN_BE_ALL_VALIDATED_DIRTY_RUN_ONLY, then close without saving.
3. Fresh process: RAVEN_BE_IMPORT=1 and RAVEN_BE_SAVE=1, same checks, explicit
   save only these three Run packages. Require RAVEN_BE_RUN_IMPORT_READY.
   Confirm dirty scope exact and zero after save; protected hashes unchanged.
   If a partial save errors, close and restore only exact old Run backups.

Then rerun actual in-game smoke, watch, lifecycle/hidden HP/passive bear,
RunProfile & WalkProfile studio comparison and normal route performance.
No UE launches, live edits, Git or videos performed by this audit.
