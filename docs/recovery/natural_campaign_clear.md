# Natural seven-level C++ campaign

Run the release application through all seven levels with SDL keyboard events:

```sh
ctest --test-dir build --output-on-failure -R '^natural_campaign_clear_cpp$'
```

The [route](../../tests/fixtures/natural_campaign_clear.route) starts a one-player game
from the menu. It does not load a save, seed a boss encounter, grant inventory,
select a later level or restore a captured state. The replay starts at tick 1;
22120 only limits when full frames and state records begin to be retained.
Audio and video use dummy SDL drivers. Allow 2 GiB of temporary space.

| C++ tick | Event |
| --- | --- |
| 20421 | A pickup in the lower room grants the fourth inventory type. |
| 20993 | Level 6 destruction crosses the required 1090 cells. |
| 21003 | The HUD registers both Level 6 objectives. |
| 21389 | The last collapse retires with 1495 credits and two health. |
| 22120 | Level 7 starts with a head and six linked actors. |
| 23547 | All seven change to debris. |
| 23666 | The last boss debris retires. |
| 23758 | The player collects the required item above the eastern passage. |
| 23812 | The final results begin with one health and 172 destruction credits. |
| 24165 | The final settled score is 152980. |

The Level 6 timings above come from a separate overlapping C++ trace of this
input. The registered check requires all seven result sequences in order and
each settled score. It also checks the final level's actor transitions and
the phase and input order across 7831 checkpoints.

## Original Level 7 gameplay

The DOS observation used the supplied LEZAC.EXE in a temporary game directory
on a private 640 by 480 X display with dummy audio. The campaign observer
applied the route's gameplay events to the original key banks and handled
the six result/intro waits at their own boundaries. This is not a physical
keyboard or wall-clock timing test. No C++ state or actor seed went into DOS.
The host restored the observation hooks and confirmed child termination.

The first active Level 7 frame was 18237 (route tick 22120). Both versions
reached the final gate at frame 19929 (tick 23812): both objectives met,
no pending collapse, 172 destruction credits, one health and 151260 points.
This gameplay observation stops there. The 353 subsequent C++ frame payloads
(23813-24165) are checked separately, including the last HUD advance under
the results text. A [second DOS observation](natural_final_score.md) verifies
the final 152980 and 220 drawing and key-wait boundaries. Those events do
not correspond one-to-one with the fixed-rate C++ frames.

The [test](../../tools/natural_campaign_clear.py) hashes four DOS streams in
ascending tick order. It reads no private archives at test time.

- RGB: 1693 consecutive 320 by 200 RGB payloads, with no headers.
- Gameplay: 3386 samples, presentation then post-update. Each is the compact,
  key-sorted ASCII JSON object from the Level 7 handoff rows, without a newline.
  It includes frame, RNG, player position, velocity, fractions, health, inventory,
  score, objectives, flags, collapse count, level, dimensions, and SHA-256 of
  each of the tile and word planes. The port must report integral pixel positions.
- Storage: concatenate the same phases' 1612-byte records using
  [original_backing](../../tools/campaign_actor_backing.py), including players,
  inactive tails, visual and link rows, counts and shared result.
- Damage: 3386 complete samples in presentation then post-update order.
  See [boss effect playback](#boss-effect-playback) below.

The Linux and native Windows releases matched these streams. This is one
ordinary single-player route, not a claim about all gameplay or audio.

## Boss effect playback

The campaign check uses `--damage-storage` in the same replay as the actor and
RGB checks. The extra recording is opt-in. The fourth digest includes the
three little-endian count words at 2076, 207E and 2080, followed by DS ranges
[209E,6569), [6620,74C6) and [78D6,799D), in hex. Each of the 3386 boundaries
contributes 21566 bytes (73022476 total). This includes inactive flame,
debris and collapse records, guard slots and all retained mass bytes.
Unlike [the Level 2 observation](natural_explosion_playback.md), slot 828
now contains gameplay history. No byte or interval is excluded.

To verify the reference directly with the retained original, run
`python3 -B tools/audit_boss_effects.py PATH_TO_PRIVATE_ZIP`. The
[audit](../../tools/audit_boss_effects.py) checks the private capture fingerprint,
frame clocks, RGB, actor backing and complete damage stream without loading a
C++ replay. The full damage SHA-256 is
`b6b5817838d11db9bebd0c657fb7a4a4c84e291f7848dca10a09dec5469992fa`.

### Boss hit cells

A separate digest checks the C++ `after_nonplayers` result on the 123
ticks when the head loses HP. Later player updates reuse DS:2072, so the
four recorded streams above cannot check this intermediate word on their
own. The expected cell is **derived**, not a direct mid-frame DOS sample:
the archive audit uses the original presentation's head position, signed
hotspot, 5 by 4 box and object plane. It takes the final flame in the
[original scan order](gran_resource_layout.md#head-damage). The App side
selects ticks independently, by comparing the two recorded boundary HP
bytes. Hash each tick and cell as consecutive little-endian 16-bit words,
including the fatal hit. The SHA-256 of the resulting 492 bytes is
`a23b1b5b62b80e8055a41d05b28a74c262714b1d39d0a8f585db199ba00aff4c`.
The previous build passed the four boundary checks but failed this one.

### Live head counters

The original head stores its low health byte at actor offset 36 and a
reserve at offset 2. Compare these with the live head's trace entries
`health[0]` and `health[2]` at 1,428 presentations and 1,427 nonfatal
post-update boundaries. At tick 22,264 the low byte goes from 10 to 8;
at 22,266 the pair changes from (3, 1) to (254, 0). The generic monster
fields retained their initial (10, 1) at both transitions. The previous
trace disagreed at 2,566 of the 2,855 boundaries even though the physical
records and gameplay frames matched DOS. Only the diagnostic projection
changes. On the fatal update the head becomes kind 14, so offset 2 and
`health[2]` are again the ordinary timer (60), not the reserve.

### Six segment links

The [GRAN file layout](gran_resource_layout.md) ends in six 16-byte links.
At `1000:7EBB` a nonzero count at DS:79F9 calls `432A` before the actor
pass. Read coordinates from the **presentation**, not the moved head.
The two springs multiply the relative displacement plus offset by the gain
and add a signed Y bias. The four orbits advance a 7-bit phase and use
the original Real48 sine table at DS:7BDA (X is 32 samples ahead).
The independent [orbit sweep](../../tools/audit_gran_orbit.py) covers
all 32,768 phase/radius pairs. No host trigonometric approximation is used.

On this route each of the six live segments uses exactly one forward serial
at actor offset 14 (`6362..63BD`). The spring response at `5872` only
subtracts resistance from magnitudes strictly above the threshold.
An orbit replaces the position and clears velocity, retaining the fractional
words. Before the fatal hit the checker predicts all 38 actor bytes and
eight visual bytes for 2,854 spring and 5,708 orbit steps, including 833
animation advances. At tick 22,120 the first spring gives (60, -50) in
8.8 units, moving (92, 118) to (92, 117) with remainders (60, 206).

The links themselves keep updating through tick 23,812, including the
fatal tick and after cleanup. At `3441` and `3453` removing a visual
decrements only indices **above** the removed one. At 23,666 removing
8 and 2 moves target 6 to 5 but leaves self 2 alone. At 23,678 slots 4
and 2 both precede self 5, moving it to 3. At 23,750 only the two player
visuals remain active, yet the links read (1022, 243) from physical row 2.

Run `python -B tools/audit_boss_effects.py <private-level7.zip>` to check
the DOS presentation and post-update records and all 3,386 sine tables.
`natural_campaign_clear_cpp` checks the same predictions at the earlier
C++ `after_nonplayers` handoff. Both cover 10,158 links, 158 phase wraps,
26 rebased records after effect removals, and 60 reads outside the active
visual count. The intermediate C++ boundary is a prediction, not a third
DOS sample. This does not cover arbitrary GRAN groups or two-player play.

### Which flame wins

The optional Level 7 damage trace adds `boss_scratch`: the physical
DS:2074 word and DS:661E byte. Neither location belongs to the boss
exclusively. At the nonplayer handoff check the debit on **every** live
update. Only check the owner if there was a hit. Scan columns 0, 2 and
4 of the four rows in order. Search the live flame array **backwards**
for the final sampled cell. If that slot's mass exceeds one, double the
number of samples, not just the contribution from that slot.

- 1,428 updates, 236 samples on 123 hits, 14 doubled, 267 total damage.
- At 22,264 slots 1, 2 and 12 share cell 5788. At 22,472 slots 1, 2,
  16 and 17 share cell 5841. The winning slots are 12 and 17.
- A debit strictly greater than the low byte borrows from the reserve.
  At 23,547 defeat overwrites the cursor with the sound request 61 before
  the handoff. The low byte wraps from 1 to 255 and the timer is 60.

For each live tick the independent DOS audit packs `<HH7B`: tick, final
cell, one-based slot, mass, debit, and the low byte and reserve/timer at
each boundary. No hits use zeros for the four contact fields. The original
positions and flames come from the presentation, the resulting counters
from post-update. On the C++ side check the collision origin against the
physical visual and signed hotspot, derive the contact from the typed map
and flames, and check the actual handoff. This tests an intermediate
result **derived** from DOS, not an original mid-frame capture.

### Shared scratch

Compare the ink at all 3,386 gameplay boundaries (including 31 at the
first presentation) and both cursor samples except for 52 elapsed times.
Each tick contributes the presentation tick and cursor as `<HH` followed
by `<HBHB` for tick, presentation ink, post-update cursor and ink.
On 52 of the 57 clock polls the first pair goes to its own digest:
the fixed replay step and the observed DOS clock differ.
The DOS audit identifies elapsed hundredths from the two clock samples.
The other five polls retain the HUD digit source 0x9DB4 and are compared
directly. The C++ elapsed digest is a regression, not clock equivalence.
The comparison ends at 23,812; no result-screen DOS scratch is inferred.

Levels 5 and 6 use the same check, with `actor_scratch` instead of
`boss_scratch` on each non-input checkpoint. The two values are the
DS:2074 word and DS:661E byte. The DOS audit subtracts the previous
post-update clock from the current presentation clock modulo 65,536.
The C++ checker independently recognizes all ten HUD digit sources
(`0x9db4 + digit * 64`), not just zero. Of 279 polls across both levels,
53 display a digit source and 226 retain a clock sample. Each clock
stream is pinned separately. Original instruction replay excludes only
the 18 unmodified clock words at `7EEA`: the other 208 were overwritten
before player movement and must match. These checks cover the pinned
routes, not arbitrary timer values that might alias a glyph address.

### Ordered sound requests

The damage replay records every call to the priority latch, including
rejected requests. At entry to `1000:165A`, read the word at `DS:2074`
and byte at `DS:799F`. Compare the C++ attempts in two batches per tick:
presentation to `7EEA`, then `7EEA` to `8283`. Each batch hashes a
little-endian 32-bit tick and one-byte count followed by the ordered
`<HB` cursor and selector pairs. Empty batches still contribute a header.

| Level | Updates | Before player movement | Later in the update |
| --- | ---: | ---: | ---: |
| 5 | 3,500 | 16 | 3,502 |
| 6 | 4,889 | 48 | 6,707 |
| 7 | 1,693 | 75 | 547 |

At tick 23,547 both requests occur before player movement: (39, 6)
then (61, 12). The final cursor alone cannot distinguish the two calls
from just the second one. The 10,895 calls are derived from replay of
the original instructions, not a recording of interrupt timing, accepted
requests or speaker output. Result screens are outside this comparison.

### Live head motion

The [motion check](../../tools/level7_boss_motion.py) predicts the 38 actor
bytes and eight visual bytes on all 1,427 updates from 22120 to 23546.
The [original head routine](boss_head_brain_spec.md) scans a five-by-four
box using collision Y. Its floor accepts tiles 1..82; the other edges
accept 1..76. There are 328 updates with floor contact, 24 horizontal
reflections and 163 vertical reflections. These are derived from the
map, not sampled edge flags. No ceiling reflection occurs on this route.

On tick 22264 the first hit changes the signed hotspot from zero to -4.
The normal sprite returns at 22270 but the offset stays -4. Nine of the
122 nonfatal hits coincide with a normal animation refresh. The hit
sprite wins all nine. The fatal hit is checked separately below.

The same check accounts for the nonplayer RNG on all 1,693 gameplay updates:

- The 50 turns consume a sound roll and speed roll each, plus 17 jump
  rolls. Of these turns, 21 go right. The sound roll advances the seed
  even on odd ticks. This is not a test of audible playback.
- The defeat constructor takes six draws. Across the fight and cleanup,
  63 bursts produce 149 particles, two draws per velocity pair. Each
  particle runs immediately, so its timer is 14 and its fractions
  already contain the low bytes of its signed velocities.
- Ticks 23110 and 23342 have both a turn and a burst. Reversing their
  order changes the velocities. Ticks 23630 and 23642 each have two bursts.

The 421 draws predict the App's seed at `after_nonplayers`. DOS records
the start and end of the whole update, including later RNG users. The
archive audit checks the predicted velocities and surviving bytes there,
without requiring the final DOS seed to equal the intermediate App seed.

### Defeated boss motion

From ticks 23547 to 23666 the same route checks 656 updates of the head
and six linked actors. The [archive audit](../../tools/audit_boss_effects.py)
predicts each 38-byte actor and its eight visual bytes from the original
presentation, then compares them to the DOS post-update records. The
[campaign test](../../tools/natural_campaign_clear.py) applies those rules to
the C++ presentation and checks the earlier `after_nonplayers` handoff.
There is no intermediate DOS sample here. The camera has moved off
the boss at the fatal hit, so the pixels alone cannot show this change.

- At 23547 the head animation delay advances before the group changes
  behavior. The call at `1000:5fbe` reaches `1000:5bcc`. Six consecutive
  draws from seed 1984990490 give timers 48, 42, 48, 43, 45, 42 and
  leave seed 2829378348. The head gets 60. All seven move immediately.
- The hotspot at actor offset 20 is signed on both read and write
  (`1000:629d`, `1000:7517`). At tick 23565 the head's visual Y of 309
  means collision Y 313. The floor and right wall turn velocity
  (774, 628) into (-366, 0) in fixed-point units. The new visual
  position is (841, 308). An unsigned read predicts (847, 312).
- All seven retire into explosions on five ticks: 23630, 23632,
  23636, 23642 and 23666. At the last one two older effects using
  visuals 8 and 2 expire. Only the latter precedes the head's visual.
  The removal loop at `1000:3358` adjusts its reference from 6 to 5.

These include 82 gravity steps, eight landings, 37 braking steps and
328 timer decrements. The 649 surviving records account for the 1,298
boundary observations below; the two counts are not additional routes.
This does not test arbitrary terrain, seeds or intervening writes.

### Post-actor instruction replay

The archive has no screenshot or DS dump at `1000:7EEA`. Reproduce that
point with [the offline interpreter check](../../tools/audit_level7_actor_pass.py).
For each tick from 22120 through 23812, start a fresh copy of the canonical
MZ code with the captured presentation DS and both map planes. Use synthetic
registers and stack. Run from `7A57` to the exit of the nonplayer loop
at `7EEA`, then resume to `8283` without injecting the later state. Only
VGA palette writes are accepted and counted. No device input, interrupts,
game code patches, or calls to the port are part of the replay.

At the split the two C++ builds and both independent instruction replays
agree on 1,693 records. Hash a little-endian 16-bit tick followed by the
1,612 bytes of physical actor storage, the 32-bit RNG seed, 7,280 object
bytes and 14,560 word-plane bytes. The order and empty slots matter.
The live damage comparison includes 39,739 debris and 4,613 collapse
observations, using the [native field order](../../tools/natural_level2.py).
It does not compare the inactive damage bank at this extra sample.

Track writes to the shared word at `DS:2074` on all 57 clock polls. Of the
52 with a clock value at presentation, 44 carry it unchanged and eight
overwrite it before the split. Compare the 44 carried values to each run's
own presentation, already checked by the separate elapsed digests. Compare
the other 1,649 words and all 1,693 ink bytes directly across sources.

At the end of each update the actor backing, RNG and both map planes
match the archive. Of the 1,693 complete data segments, 1,289 match
byte for byte. Across the other 404 updates the only differing addresses
are `78C0..78C1`, `799E`, `79A0..79A2` and `79C4`. Pin the complete computed
post-update stream and the complete bytewise XOR with the DOS observations,
including those differences. This does not establish interrupt or sound timing.

Run the optional audit on Linux with the private archive and the interpreter
pinned by `tools/requirements-unicorn-linux.txt`:

```sh
env SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
  python3 -B tools/audit_level7_actor_pass.py "$LEVEL7_ARCHIVE"
```

The regular `natural_campaign_clear_cpp` CTest only needs the reference
digests. Neither private recordings nor an interpreter are needed to run it.

### Reusing the replay on Levels 5 and 6

The [Level 5](natural_level5_storage.md#before-player-movement) and
[Level 6](natural_level6_storage.md#before-player-movement) comparisons
use the same split and byte order. The DOS captures have `CS=07AD` and
`DS=124F`, instead of `CS=02AD` and `DS=0D4F`. Check the captured PSP, clock,
dimensions, and both pairs of map pointers before executing the relocated
code. Read the later DOS boundary only after the replay reaches `8283`.

| Level | Updates | Entire post-update DS equal | DS different | Terrain changed by 7EEA |
| --- | ---: | ---: | ---: | ---: |
| 5 | 3,500 | 3,064 | 436 | 0 |
| 6 | 4,889 | 4,309 | 580 | 10 |

All post-update actor bytes, seeds and planes match. The differences are
confined to the same seven addresses as on Level 7 and are included in
the pinned XOR streams. These two C++ traces expose no boss scratch pair.
The replay checks cursor and ink internally; it does not claim C++ equality
for those fields or the inactive damage slots at the split.

Use the original capture **directories** with the optional interpreter:

```sh
env SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
  python3 -B tools/audit_level7_actor_pass.py --level 5 "$LEVEL5_CAPTURE"
env SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy \
  python3 -B tools/audit_level7_actor_pass.py --level 6 "$LEVEL6_CAPTURE"
```

### Why the physical rows matter

The [typed comparison](../../tools/campaign_effect_playback.py) checks the
presentation and post-update state at every tick from 22120 through 23812:

- 56 ordinary placements give 5064 bomb observations at three inventory
  indices. Both 39 and 40 remaining ticks encode counter 20. Recover ticks
  as twice actor byte +2 minus the parity of the next update (the observed
  clock at presentation or clock + 1 after update). Verify the first
  placement's +4 X bias; subsequent positions use the visual X unmodified.
- Kind 11 includes 58 launch-pad marker observations alongside the transient
  population. Constructor frame 91 selects zero-based PROVA.SPR index 90,
  a 12 by 10 image with hotspot 6. The checks merge the two typed owners
  by physical order and verify all 14029 transient observations separately
  from the marker count. This includes the post-update boundary at 22524.
- At 23547 post-update the head and six segments are now kind 14, behavior 2.
  These 1298 converted observations share the ordinary bomb layout but retain
  their monster timers, collision Y and signed hotspot. Compare both sources
  together without treating the seven segments as new inventory uses.
- The live tables contribute 8896 flame, 79479 debris and 9226 collapse
  observations. The raw comparison also covers all retired records. The
  48-flame peak occurs during cleanup, not during the initial hit.

Run `ctest --test-dir build -R '^boss_effect_playback_guard$'` for negative
controls. For the fourth inventory type see the [Level 6 Super comparison](natural_level6_flash.md#super-playback).
These routes do not establish every animation on other maps, all writes
between observations or physical input timing.

### Timed actors between updates

The [Level 7 timer check](../../tools/level7_campaign_timers.py) starts each
tick from the presentation sample. It uses the pre-update map, sprite bank,
frame counter and RNG seed, not the next tick's actor list. The DOS archive
brackets an update; only the C++ trace has an extra `after_nonplayers`
sample. The middle sample is a prediction, not a third DOS observation.

- The loop at `1000:7ECB` reads the current count on each iteration. Expiry
  at `65C3` compacts actors and visuals separately, then `65C6` rewinds
  the cursor. A survivor can shift twice and still move once (23678).
  Burst fragments appended at `7750` run before the loop finishes. Ten
  updates both retire actors and append particles.
- In 1693 updates the check follows 3181 moving timers and 7192 transient
  steps, including all 149 particles from 63 bursts. There are 2329
  animation advances, 149 reversals, 71 wraps and 244 expiries. Compare
  10129 surviving timed records with their visuals and 30576 inactive
  slot pairs. The first conversion of the seven boss parts is separate.
- The middle sample exposes 89 additional tail slots reused later in
  the tick: 56 throws, 15 score popups, 15 smoke markers and three pad
  markers. At 23529 left input slows the player's X speed from 954 to
  890. The throw uses 1335 before wall reflection changes the player
  to -445. At 23776 the pickup uses the original cell but places its
  popup at Y 242, ten pixels below the snapped Y of 232.

The check verifies smoke alignment and constructor fields. It does not
infer every fracture origin from the bracketing maps: the cell at (480,
320) is empty in both samples of tick 22596. These are route-specific
observations, not a claim about all levels or arbitrary input.

## First differences

- At 22120 the first presentation has the loader's 6 in each segment's +2.
  The original kind-31 path at 1000:6362 resets it to 250. Behavior 5 at
  65A8..65B1 subtracts DS:78C2 bit zero, independently of prior state. The
  original contact paths at 63EA and 648B do not convert kind 31 to a pickup.
- At 22345-22511 the old HUD differed by 126 pixels on every frame. Sprite
  59 in PROVA.SPR matches the original 16 by 16 icon. BOMOMIMK.SPR is the
  wrong bank for this level. The previous C++ gameplay hash was not used
  to derive the new original reference.
- At 23548 the old link outputs froze. The original caller at 1000:7EBB
  checks DS:79F9, not the actor kinds. The links keep reading the rebased
  physical visual rows after conversion. The recovered 432A instruction loop
  agrees with all 1693 frames, including the last 265 after conversion.

Private capture fingerprints (SHA-256):

- Host: `9213fb131e11cb195bdff40c24513740ce497c5caf1cef1900ad1faad5c5026b`
- Metadata: `a9b29edca6795ffd43d5864f8dd6928dedcbdcd5b839f70bb24827f104bc5b82`
- Handoff rows: `3cf80f228503be9fa2cec25b847b5276a7215431b624b815e4d293f5411549d2`
- Compressed observation: `674e3c632ce30c3bbcc4d27eb1414374a5231bf7cd6ef7caf3a66784aa6810d7`
