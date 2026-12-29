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
