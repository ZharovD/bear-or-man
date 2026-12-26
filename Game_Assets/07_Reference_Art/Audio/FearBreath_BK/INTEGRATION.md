# BK — a single subdued fear-breath cue

Read-only audit: Fear starts at 0, grows 0.5/sec, existing default panic gate
80% causes health loss. The actual character exposes GetFearPercent, AddFear
and real health getters. Current HUD shows a bar and percentage, no audible
physiological warning. AV human watch changes no fear; AT/AZ/BG already
cover forest footprints, brush, gust, rare branch/leaves/wood, timber creak
and actual wet drops. None provides a local player-breath cue. Do not add
another ambient loop, jumpscare, heartbeat or music.

## Accepted source candidate: CandidateV2 ONLY
Only RavenForestAudio.cpp/.h; strict BG baseline and candidate SHA256 in
BK_Manifest.json. Existing BI player movement files untouched.
- Original noise-only short uneven inhale/exhale (24kHz mono, 1.2s).
  No voiced words, tonal cue, external recording or music.
- Centered at player in 2D (not a creature/location), amount .26 and separate
  seeded FearBreathRandom. One short voice, StopDelayed, tracked and stopped
  at EndPlay. No new actor, tick, timer or game state variable.
- Actual GetFearPercent checked at most 4Hz. On rising to 65% one pulse,
  armed again only below52%, successful cue cooldown35s. Sustained high
  never repeats; rapid recross during cooldown consumes that transition.
  A recovered/expired/no-voice gate never claims success.
- Environment has priority: defer up to1.6s if existing rare event/wind
  playing, wind check due, or rare slot within1.3s; expire rather than spam.
  If a new ambient or gust later starts, stop local breath before its
  original voice. The old ambient timing/RNG/voice path stays unchanged.
- Production changes no fear, HP, HUD, camera, inputs, NPCs or footsteps.
  65% is a high-fear cue; actual panic threshold may be Blueprint-tuned.
  Specific rollback -RavenLegacyFearBreath; old legacy forest/baseline
  continue to disable all modern audio as before.

## Static and numeric checks (not UE/audio playback)
Prepare_BK_FearBreath.py creates CandidateV2 only from exact accepted BG.
Verify_BK_Static_DSP.py PASS, BK_StaticDSP_QA.json: all previous synthesis,
FindSoundSite/FindWetDripSite, step/cabin, old ambient block exact except
the three environment-priority callbacks and new cue update. Gate reference
covers below gate, one high cue, no repeat while high, rearm, rapid cooldown
suppression, later valid re-cross, busy delay/expiry, recovery and null voice.
32-seed deterministic double-precision noise reference: peak -14.7..-12.8dBFS,
RMS -29.4..-27.3 before gain (effective ~-41..-39dBFS at volume .26).
Zero endpoints, two short nonoverlapping breath envelopes. This is not a
claim of subjective breathing realism, engine PCM or audible playback.

## Real UE validation plan
Apply only CandidateV2 using exact full manifest hashes. Back up two old
RavenForestAudio files. Build fresh Development Editor Win64.
Run -RavenFearBreathCheck -RavenSeed=314159 in dedicated standalone session
with audio enabled, no conflicting RavenHorrorAudioCheck/wet/wind/smoke or
other fixture flags. NS-only check drives real existing AddFear API through
.45/.68 sustained/.40/.68 fast recross; no direct fake variable or bypass
of production threshold. Actual local GetFearPercent gates normal cue.
QA duration ~3.25s. Require:
- phase low no emitted; rise at actual ~.68, samples28800, voice=1,
  cooldown35; no sustained repeats; rearmed at .40;
  second high suppressed=cooldown and no second emitted.
- complete pass=1 legacy=0 emitted=1 rearmed=1 cooldownSkips=1,
  hpBefore==hpAfter. Null voice is emitted=0, fail. If foreign health change
  (normal NPC activity), fail and report; don't modify production fear.
- Repeat same explicit fixture with -RavenLegacyFearBreath:
  same real fear trajectory, complete pass=1 legacy=1 emitted=0 rearmed=0
  cooldownSkips=0, health unchanged.
- Optional normal fear progression/listening: no sound below65, one
  subtle local breath when high, no repeated loop, ambient/gust priority.
  If not convincingly human or audible at normal volume, reject/revise
  this isolated waveform, never compensate with loud scares.
- Re-run old BG wet crossing, old AT route/gust as needed, normal same-seed
  FHD torch route and gameplay smoke to ensure no accidental changes.
No Unreal/build/live files/Content/Git/Blender/video/audio recording used in
this audit.

## BK actual first fixture and QA-only isolation

Actual Ravenwood_BK_FearDefault_20261226.log confirmed emitted=1, voice=1,
rearmed=1 and suppressed=cooldown=1, but ordinary initial NPCs spawned
13.4–15.9m in fixture; slow startup allowed attack, actual fear .849 and
HP100→88.96; final pass0 reason=foreign_health_change. Do not waive this
health gate or change fear threshold/audio. FixtureIsolationCandidate
contains only exact BI Character.cpp with the five-line explicit
RavenFearBreathCheck guard inside existing !UE_BUILD_SHIPPING
SpawnTestEnemies gate, marker npcSuppressed=1 fixtureOnly=1.
Removing the sole insertion yields byte-exact previous BI source.
Manifest locks exact accepted BI cpp30ddfc4d... and new d2d922df...,
header and BK audio unchanged, failed log hash recorded. Apply only
this CPP and rerun same BK default/legacy fixtures. Normal play and every
other spawn mode unchanged; no global suppression.
