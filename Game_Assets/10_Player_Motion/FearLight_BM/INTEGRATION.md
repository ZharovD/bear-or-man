# BM — modest passive fear difference from a functioning held light

Read-only audit: original default FearPerSecond=.5, fixed regardless of
light. Existing default PanicFearThreshold=.8, PanicDamagePerSecond=3.
Existing HUD shows the state, BK feedback reads actual fear. No previous
darkness/light-dependent growth found. AFlashlight has no battery or drain;
therefore a large bonus or fear immunity would be exploitable. The actual
choice of keeping a working light in hand offers small comfort only.

## Candidate behavior (not a photometric exposure measurement)
From exact accepted BI Character and existing flashlight baseline:
- Default .55 points/sec without a functioning selected light and .45
  with it (symmetric +/-10% around .5). Both states always grow if original
  tunable FearPerSecond is positive. 50/50 time weighted mean .5.
- Default time 0→80 fear: no light 145.45s, working light 177.78s,
  legacy160s. No change to existing health drain threshold/rate/respawn,
  all actual instantaneous fear additions/relief, UI or BK warning gates.
- Existing selected inventory item must be actual AFlashlight, owned by
  this character, in hand, not hidden, on. Actual BeamLight must be valid,
  registered, visible, bAffectsWorld true, Intensity>tiny epsilon.
  Getter-only change to flashlight; no new light asset, emission change,
  beam physics, battery, consumption, timer, collision or world trace.
  Does not estimate scene pixels, moonlight, shelter or occlusion.
- Specific rollback -RavenLegacyFearLight; also honors baseline flags.
  It restores exactly original passive rate. BI sprint behavior unchanged.

## Guarded staged files
Candidate/BearOrManCharacter.cpp, .h; Candidate/Flashlight.cpp, .h.
BM_Manifest.json exact accepted BI source and original flashlight hashes,
candidate hashes, protected BK audio snapshot. Apply only these four
after checking matching full old hashes and take local exact backups.
No RavenForestAudio/Content changes. Prepare_BM_FearLight.py staged
byte-preserving edits; Verify_BM_Static.py and BM_StaticQA.json PASS.
Confirmed all named actual BI movement/QA functions, ordinary controls,
camera/steps, old fear/HP APIs, panic HP block and flashlight action
exact. Flashlight.cpp differs only by new read-only getter; BK exact.
Numeric float32 reference across15/30/60/120fps measured .44998–.45002
and .55000 points/sec. Not actual engine validation.

## Actual opt-in engine test (not run)
Compile Development Editor Win64 fresh. Dedicated seed314159 standalone
-RavenFearLightCheck with normal audio, no conflicting smoke/water/motion/
capture/route flags. QA-only initial NPC spawn suppressed and explicitly
logged, production unchanged. Wait for actual normal inventory grant
(no new test flashlight). Actual SelectSlot picks existing flashlight.
Each phase measures real UpdateFear before/after and accumulated actual
DeltaSeconds for 1.2sec, health and total inventory count unchanged:
1. selected_off: selected=1 held=1 on=0 visible=0 working=0, rate .55.
2. selected_working: ordinary ToggleFlashlight F action; selected=1,
   held=1 on=1 visible=1 working=1, rate .45.
3. selected_on_beam_invisible: QA-only fault injection to actual existing
   beam component visibility, flag stays on, working=0, rate .55.
   Demonstrates no fake comfort from on flag.
4. unequipped: restore actual beam through existing SetOn(true), then
   actual empty slot SelectSlot (normal OnUnequipped turns off).
   selected=0 held=0 on=0 visible=0 working=0, rate .55.
Require each phase pass=1, actual measured within .015 points/s,
complete pass=1 phases=4 legacy=0, HP and item count exact.
Repeat same fixture with -RavenLegacyFearLight: all 4 actual state checks
still pass, all actual rates .5, complete pass=1 legacy=1.
Default tuning used here; fixture derives expected from actual FearPerSecond.
Invalid inventory/beam/health fails closed; do not change production gates
to satisfy fixture. Separate usual gameplay smoke/NPC/BK and normal route
tests after acceptance, including real torch state while walking and
switching items. No panic/consumption/weapon changes intended.

No UE/build/live Source/Content/Git/Blender/video performed by this audit.

## BM rebase after BK QA-only isolation (supersedes Candidate)
Use CandidateV2 ONLY after BK fixture isolation CPP has actually been
applied. New baseline Character.cpp d2d922dfeea684dd76911c20bdfe2f2b1986aad05cdda118eb24ade3330e85a7,
new rebased BM Character.cpp 084406f856f38aa5dd4e009e2e1f84a5c53c9d90f4224b586807a35ed6de4d60.
Other three baseline/candidate files unchanged. Exact full manifest in
CandidateV2/BM_Manifest.json, with original BM and BK fixture manifest
hashes and protected BK audio. Prepare_BM_Rebase_BK.py rebases from
staged source only, independent of concurrent live build. Remove the
sole inserted NS BK fixture guard from CandidateV2 cpp and it equals
previous BM candidate byte-for-byte; remove same guard from staged BK
baseline and it equals accepted BI. BM numerical and static behavioral
checks remain valid. Before apply, verify all four live baseline hashes.
No live source or UE touched by rebase.
