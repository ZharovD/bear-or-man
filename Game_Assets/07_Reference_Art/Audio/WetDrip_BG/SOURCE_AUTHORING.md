# BG: local wet-pocket surface drops (original non-musical SFX)

AT already covers grounded dry/damp/stone/splash, contact rustle, actual wind
gust and distant branch, leaves, wood; AZ covers cabin wood/creak. Another
branch/crackle would be repetition. One absent natural wet-hollow cue is a
brief two-drop surface plop, placed at actual water, not character footsteps
or a global rain loop. This is intentionally a small atmospheric variation.

## Production behavior
No new cadence or concurrent ambient voice. At an existing rare slot only,
after original distant terrain placement succeeded, optionally replace that
slot with two quiet off-beat surface drops. Uses separate seeded RNG and up to
six radial static floor probes 4-9.5 m from player; actual Forest actor hit,
upward normal, and registered water triangle depth >2.5 cm via the existing
SampleForestAudio function. Emitter is 5 cm above actual water plane.
If no valid site, old event unchanged. Cooldown 95-150 s for replacement.
Short 0.58s procedural mono, .34 volume, 18m linear falloff. No new actor,
collision, timer, tick loop, music, asset or gameplay RNG. LastEvent reused.
Old random event type/interval/site/PCM/pitch draws still exactly consumed
if replaced. Old RavenHorrorAudioCheck cadence deliberately bypasses new
variation; weather and other procedural streams unchanged.

## Candidate
Only Candidate/RavenForestAudio.cpp, .h; BG_Manifest.json exact baseline and
candidate SHA256. Prepare_BG_WetDrip.py can restage against the exact baseline,
not arbitrary later source. Verify_BG_Static_DSP.py static and numerical
reference PASS. Source unchanged functions include Grain/Bell, all four forest
footsteps/cabin, all old ambient wave synthesis, voice setup, FindSoundSite,
PlayStep, Stop and complete gust tail. Double-precision reference for 32 seeds
peak -15.7..-12.3 dBFS, RMS -37.3..-35.9 before .34 volume and attenuation;
two irregular distinct pulses 0.162..0.316s apart, zero endpoints/no clipping.
Not engine PCM or audible playback proof.

## Optional engine acceptance (not executed)
Require live CPP e24da2bc38cb8d0a005c143b09149de08c5263932891c7b18caa1f7f6771a81f,
header 85e9fc296c848bca946f6854cbc5d999f1dd51b66d3475dc71e5e2c9bcad5dc8;
check full hashes from manifest prior to applying. Back up these two files,
copy only candidates, build Development Editor Win64 fresh.
- RavenWetDripCheck + RavenWetStreamCheck + RavenAudioWetWalk,
  fixed seed314159; optionally RavenHorrorAudioCheck for existing step logs.
  New QA may retry every 1.1s but only when actual player floor depth >2.5cm.
  Same production placement and synthesis; no fake water/site.
  Look for RAVENWOOD_WET_DRIP_QA emitted=1, positive playerDepthCm,
  sourceDepthCm >2.5, distanceM 4-9.5, samples13920, voice=1, cooldown95-150.
  Once emitted, QA next ambient delayed to cooldown. No success claim if
  no water site or voice=0; check actual existing wet crossing and adjust
  only QA fixture if required, never bypass source depth gate.
- RavenWetDripCheck dry route (no teleport) should show dry_ground/no emit.
- RavenLegacyWetDripAudio disables only BG, preserves AT/AZ.
  Combined with old RavenHorrorAudioCheck must exactly reproduce old
  branch/leaves/wood sequence; no extra voices.
- Standard route A/B, same seed/FHD/torch, with and without rollback, normal
  no-diagnostics production event schedule; no extra persistent tick.
  Listen subjectively in actual game for a subtle water drip, not a jump
  scare or new repetitive sound. Reject if inaudible, artificial or crowded.

No Unreal/build, live edits, Git, audio recording or audio deliverables.

## BG site fix after actual first run (supersedes 4–9.5 m placement range)

Actual Ravenwood_BG_WetActual_20261226.log: tile -2,-8, 120 rendered water
triangles, ground hit, crossing 17.17m reached=1, 16 positive floor samples
max42.63cm. Water starts along5.65 and ends12.38 (approx 7m of long axis).
At event4 actual playerDepth41.07 and event5 12.47, both failed site search.
The source pocket RadiusU=420–650cm, RadiusV=190–310cm before clipping.
Old single radial ring 4–9.5m therefore commonly misses this narrow pool
even from its center. Actual procedural floor is WorldStatic, complex-as-simple.
No evidence to weaken the depth gate.

SiteFixCandidate/RavenForestAudio.cpp ONLY:
- Preferred six evenly stratified probes at 4–6m; fallback only on failure,
  eight probes at 2–2.6m. Absolute maximum fourteen bounded traces at a
  qualifying rare slot. Same separate WetDripRandom; no new timers/actors.
- Explicit WorldStatic complex floor query, local vertical bounds +350/-600cm
  relative to player actor to avoid distant canopy. Every source still
  requires actual Forest actor hit, upward normal >.5, actual registered
  water triangle ShallowWater and depth >2.5cm, emitter at actual plane+5cm.
- One QA site line per attempt: found, probes, hits, forestHits, upwardHits,
  dryHits, maxDepthCm, ring (-1 reject/0 far/1 near), lastComponent.
  Failure explicit dry_ground/busy/cooldown/no_water_site/voice_null.
- Null voice returns false BEFORE LastEvent/cooldown, preserving the original
  ambient slot fallback and avoiding false emitted success.
- Old AT/AZ sound synthesis, step/cabin/gust and normal event RNG/type/site/
  pitch/interval blocks byte-identical to current BG. Static fix check passed.

Manifest BG_SiteFix_Manifest.json locks source cpp current 24c4b969...,
header 4523c8fa... (unchanged); replacement cpp 53e83676...
Only copy this CPP after confirming exact full hash. No header copy necessary.
Prepare_BG_SiteFix.py provides reproducible fail-closed stage. Actual failed
log hash recorded. No Unreal/build run by audit.

Re-run same fixed seed and wet crossing. Success only if site found=1,
probes<=14, sourceDepthCm>2.5, distanceM 2–6, samples13920, emitted=1, voice=1,
and real crossing remains positive. Dry route should still never emit.
If no site, inspect trace vs depth reject counts; do not fake a hit or
relax source polygon/positive-depth predicate. If fallback ring near=1,
expected distanceM 2–2.6; preferred far=0 means 4–6. Voice null must report
emitted=0 and not mark emitted. Production legacy control remains unchanged.
