# BI — grounded directional sprint, not slower stop or camera shake

Actual movement audit: WalkSpeed=500 cm/s, SprintSpeed=900 cm/s, MaxAcceleration
1900, BrakingDecelerationWalking=2150, GroundFriction=6.5,
BrakingFriction=4.5/FrictionFactor=1, sprint speed ramp .28/.20s.
Existing real-distance alternating footfalls, camera translation under ~1cm,
and grass contact follows actual capsule at 30Hz. Braking is already firm,
slower release would worsen slide. Current Shift sets only a boolean; all
input directions previously reached full 900 cm/s. Backward sprint at full
speed particularly looks weightless and removes a useful horror tradeoff.

## Production change
One existing MaxWalkSpeed target calculation: only while sprint flag on,
SprintSpeed>WalkSpeed, real movement component grounded, Controller valid
and actual processed GetCurrentAcceleration nonzero. Compare normalized
intent to control yaw forward. Smoothstep boost = 0% backward, 38% side,
100% forward (of difference SprintSpeed-WalkSpeed). Current defaults:
forward 900, forward diagonal 848.64, side 652, backward diagonal 531.48,
backward 500 cm/s. No input remap, no new forced camera/rotation, no added
movement delay, no change to walking, forward sprint, acceleration/braking,
air control, jump, fear, NPCs, footsteps, grass or other game systems.
Existing speed ramp and FOV/steps use actual motion as before. With no
intent, existing stop physics remains authoritative. Legacy/old baseline
flags revert only this target calculation: -RavenLegacyDirectionalSprint,
also honors RavenBaseline/RavenReferenceBaseline.

## Staged files
Candidate/BearOrManCharacter.cpp, .h and BI_Manifest.json, exact original
CPP/H hashes and candidates. Preserve original non-ASCII bytes/mixed EOL.
Prepare_BI_DirectionalSprint.py fails if base files differ.
Verify_BI_Static.py and BI_StaticQA.json: exact untouched movement settings,
camera, step feedback, landing, arms, fear, input bindings/handlers, sprint
callbacks, respawn, rest of Tick and old normal route. Numeric curve
20,001 sampled points monotonic and smooth including all junctions.
Flat 30/60/120fps reference unchanged brake stop, <83cm sprint, zero speed
after .6s. This is not actual UE physics/runtime evidence.

## Actual opt-in UE fixture (unexecuted)
Apply ONLY exact hashes from manifest, back up two live files, compile
Development Editor Win64. Run -RavenDirectionalSprintCheck -RavenSeed=314159
in a fresh standalone game, no route/smoke/capture/other fixture flags.
QA-only NPC spawn suppressed and explicitly logged to avoid combat affecting
movement measurement; normal NPC spawning untouched. QA finds real safe 15m+
floor/capsule swept lane. A start reset to proven real floor between phases
is QA-only; all measured movement uses original MoveForward/MoveRight and
StartSprint/StopSprint callbacks, real capsule movement, fixed control yaw,
no teleport or forced velocity while measuring. One lane used for:
walk_back, sprint_forward, sprint_side, sprint_back; each settle .3s,
drive 1.35s, actual upper/lower steady speed and cap measured at tail,
release both movement and sprint and verify actual braking .6s later.
Require all four phase pass=1 and complete pass=1. Expected motion caps
500 / 900 / 652 / 500, intent dot -1 / +1 / 0 / -1, final no sprint,
releaseCap500, stopSpeed <25cm/s, no bad ground and stopTravel<180cm.
Repeat fresh with -RavenLegacyDirectionalSprint: expected 500/900/900/900;
same ordinary control, lane, timings and release conditions. Log actual
metrics; fail if blocked/invalid terrain, not proof speed logic failed.
If fixture fails no_clear_real_lane, adjust only actual QA lane search,
not production cap or depth/floor/obstacle validation.
Then ordinary diagnostic-free production route A/B, same seed/FHD/torch,
usual real gameplay smoke, no forced camera changes. Existing RavenPerfRoute
does not sprint, uses actual input and matching control yaw, unchanged path.
No UE launches/builds/live edits/Git/Blender/video in this audit.
