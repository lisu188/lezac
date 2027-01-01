# Continuous Level 5 exit comparison

This is the single-player input in `tests/fixtures/natural_level6_entry/gate.route`,
from startup through the Level 5 result trigger. It forks from the eastern
demolition input at 12962. The DOS recording runs continuously after four
level handoffs, including result reel lengths 42, 34, 58, 42. There is no
player repositioning or hint from the original in the App replay.

## What is compared

The 3,500 presentations (12271..15770 inclusive) contain 224,000,000 RGB
pixels. Presentation and post-update each contribute one of 7,000 samples.
The reference binds both map planes (110 x 62), the player clock, random
seed, target position, velocity, fractions, health, score, objective counts,
both inventories and the two HUD completion flags. Ordered monster and
spawner projections include visible sprite indices. Separately, each sample
includes 1,612 bytes of physical actor, visual, link and counter storage and
21,566 bytes of damage storage including bounds. Inactive slots are included.
The original's unused debris record at DS:4427 stays zero; nothing is masked.

The App retains at most 2,048 ticks per scout run. Both windows start the
game afresh, with the first input truncated at 13875. At this common tick
the checker requires the same four checkpoint rows, physical records,
actor order and RGB bytes. It counts that tick once and keeps one running
effect history. A mismatch retains both sets of diagnostics.

- The original records 12 bomb placements, 1,146 live bomb observations,
  7,762 other transient observations and 30 portal-marker observations.
- Across those same boundaries there are 1,744 flame, 373,195 debris and
  48,340 collapse observations. These count occupied records, not unique
  particles.
- The objective and destruction HUD flags appear at presentations 14913
  and 15593 respectively. Results wait for collapse retirement at 15770
  post-update: eight pickups, 657 destroyed cells, six HP and score 73440.

## Before player movement

The [instruction replay](natural_campaign_clear.md#post-actor-instruction-replay)
also runs from each of the 3,500 presentations here. The C++ checker binds
the tick, all 1,612 actor bytes, RNG seed and both planes (77,266,000 bytes
in order), plus 186,575 live debris and 24,170 live collapse records.
This is the state at `7EEA`, not another captured DOS phase. It includes
the last link byte even when the player update would hide a difference.

The [shared scratch check](natural_campaign_clear.md#shared-scratch)
covers DS:2074 and DS:661E. Of 116 clock polls, 26 present a HUD digit
address and 90 retain an elapsed time. Only 8 of those times survive
to the player handoff. All post-update words and all three ink samples
per tick are compared against DOS or the instruction replay.

## Ordered walker and flyer contacts

Both readers predict a tick from its presentation and test the result at
post-update. The DOS audit reads DS, the object plane and the sprite
descriptor table. The App check uses its own positions, live records and
map. The original hashes of both phases remain mandatory. These are
additional tests on the same 3,500 frames, not additional recordings.

The game completes its spawner loop before processing movement. Each
successful row takes [four random words](spawner_physical_construction_20261009.md#parameter-draws-2026-12-26)
in source order. Tick 12526 has three spawns; at 14438 the new walker
takes four words before a flyer turns using the next two. No search for
a matching subsequence is allowed. Other operations can consume more
words after steering.

- The four flyer spawns are included in 9,567 live steps. There are 739
  turns, including 11 close pursuits, 53 ticks with two turns and one with
  three. One turn overrides a floor reflection. Five hits include one
  conversion. Both phases contribute 19,227 live or converted flyer
  sprite observations.
- The three walkers contribute 3,768 updates including six landings,
  eight ledge reversals, 51 wall reflections, 16 hits and three fatal
  conversions. Two walkers with the same AI words overlap for 1,812
  ticks. The check pairs them by order, not by their shared speed.
- The animation cursor and displayed sprite differ on 133 updates without
  damage. At 12537 landing selects walking indices 45..46 while index 43
  is still shown. At 14413 the wall reflects velocity from -260 to +130.
  The left walking pair remains selected but the hit displays index 48,
  using the new direction. These indices are zero-based.

REA 6.8.0 with Ghidra 12.1.4 in WSL byte-checked 312 instructions across
`1000:7159..732B` and `1000:738F..752F` inclusive (884 bytes, one segment
relocation at 71EE). Undoing all 468 MZ relocations reproduced the
52,384-byte original. This verifies the mapping, not runtime coverage of
every branch in those ranges.

## Timers and slot reuse

The DOS-only audit and App comparison each run `level5_timed_motion.py`
over the same 3,500 ticks. In addition to the complete storage hashes,
the check predicts each timed record and its visual from the preceding
presentation. It follows the changing loop bound, including fragments
that move on their creation tick. Slot indices below exclude both players.

- Seven small and five medium throws give 275 and 298 motion updates.
  Small bombs use four single-cell probes. At 14865 the small bomb near
  column 108 reflects from +1623 to -811. At 13922 a medium bomb inherits
  +1212 from the player's incoming +808 before the player reflects to
  -404. The throw check uses the recorded player motion and terrain;
  it does not reconstruct the player's inputs.
- Four corpses make 196 updates. Rolls 35, 94, 71 and 15 at ticks 13414,
  14398, 14466 and 14598 yield no drop, big diamond, first aid and no
  drop respectively. The two rewards last 200 updates each. The diamond
  expires on the same tick as the last corpse, the first aid at 14666.
- Earlier far turns account for ten random words before bursts. For a
  corpse, two further draws select the reward and sound before velocity
  draws. All 37 fragments come from the ordered prefix, not a search for
  matching values. No spawner runs successfully on a burst tick here.
- The 3,933 behavior-5 visits include 37 first moves, 935 sprite
  advances, 37 direction reversals and 174 removals. Animation advances
  replace only the pixel offset. Removal shifts 181 surviving effects
  and eight timed actors to lower slots during their updates.
- At 14398 and 15496 two particles are appended before two older
  effects retire. Both inactive copies of the final particle retain
  timer 15, zero fractions and descriptor 13. The live particle already
  has timer 14 and descriptor 70. All 86,604 inactive record/visual
  pairs across this window are checked, including the four copies.

REA 6.8.0 with Ghidra 12.1.4 in WSL checked 273 instructions (802 bytes)
across half-open `1000:2F9F..30A3`, `65DA..6715` and `6BD5..6CB8` for
construction, terrain and placement. Another 204 instructions (594
bytes) cover `3358..346B`, `6053..615A` and `65A2..65DA` for removal,
animation and expiry. Each window matched the loaded bytes and the
unrelocated file. This is route-specific: no large or Super throw,
other reward type, full-pool allocation failure, arbitrary overlapping
burst or two-player path is established here. New score and stationary
markers are checked for record format, not a prediction of their cause.

## The portal is not a launch pad

At 15309 post-update a stationary kind-11 behavior-5 marker appears at
(344,72). Its frames are 74..79 (SPR indices 73..78), starting with
animation [74,74,79,2,2,1,1]. It first advances at 15310, then every third
update. The eight-count timer decrements on odd logic ticks. Presentation
15324 still shows it; that tick's update removes it. Kind and frame alone
are not unique: the same animation also occurs on other transient records.

REA 6.8.0 with Ghidra 12.1.4 in WSL decoded and byte-checked three
half-open ranges in the original MZ image. The portal constructor tail
`1000:5A1C..5A69` sets timer 8 and passes the final frame from DS:006D
(79) to `1000:06AB..0709`. The launch-pad tail `1000:6932..6964` instead
pushes 91, sets timer 5 and clears the animation mode. All 79 instructions
matched the loaded bytes, including the relocation at 06B4. Reversing all
468 loader relocations reproduced the entire original 52,384-byte file.
This is a check of the disassembly mapping, not a C++ binary identity claim.
See also [controlled marker writeback](marker_storage_writeback_2026-10-09.md).

## Recheck

```sh
SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy ctest --test-dir build -V -R '^(natural_level5_storage_(guard|original)|level5_actor_contacts|level5_timed_motion)$'
python3 -S -B tools/audit_level5_storage.py "$PRIVATE_DOS_CAPTURE"
```

The first command needs the normal App build and original assets, not the
private recording. The second uses the pinned capture manifest and 14
compressed 250-tick archives, not C++ output. The private recorder ran
`python3 -B level5_continuous_dos_20261220.py "$PRIVATE_DOS_CAPTURE" capture`
in the dedicated WSL checkout with its temporary runtime, Xvfb 640x480,
dummy SDL audio, null OpenAL, a 320x200 DOSBox window and the relocated
0600-paragraph observation loader (CS 07AD, DS 124F). The capture manifest
binds the recorder, loader, DOSBox, route, assets and archive bytes. Restore
and child termination were confirmed. Neither snapshots nor screenshots
are shipped with this check.

This is evidence for one input at fixed 40,800 microsecond steps, not
physical keyboard timing, every write between boundaries, the other forks
or two-player combinations. It does not close any whole-game evidence item.
