# GRAN.MST resource layout

The shipped Level 7 group is 399 bytes (SHA-256
`3f0cf17706d557ca863d6e39bfa6641fba777a88815ba3f0a22e5ac89e0e39e2`).
The seven 57-byte blocks in the original JSON export preserve bytes. They
are **not** seven independently decodable actors. Concatenate the blocks
before parsing. Both resource-loading paths retain that lossless format.

The [Ghidra loader notes](../GHIDRA_NOTES.md) identify the level gate at
`1000:2E78` and the file reader at `1000:08A5`. The latter reads the following
sections in order. All offsets are decimal and zero-based.

| Start | Size | Meaning |
| ---: | ---: | --- |
| 0 | 1 | Actor count N = 7 |
| 1 | 266 | N records of 38 bytes; byte 1 within each record selects a visual |
| 267 | 7 | N one-based sprite descriptors in visual order |
| 274 | 28 | N pairs of signed little-endian 16-bit offsets (dx, dy) in visual order |
| 302 | 1 | Motion-link count M = 6 |
| 303 | 96 | M records of 16 bytes; first two bytes select target and self visuals |

The length is `2 + 43*N + 16*M`. The [resource decoder](../../src/resources/gran_layout.hpp)
reads both counts and checks that every byte is consumed. The gameplay
entry point additionally requires the shipped shape. Visual slots must form
a permutation; the reader never sorts the actor records.

| Actor index | Visual index | Sprite | dx | dy | Position at (100, 100) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 (head) | 4 | 40 | 0 | 0 | (100, 100) |
| 1 | 5 | 42 | -8 | 18 | (92, 118) |
| 2 | 6 | 43 | 39 | 17 | (139, 117) |
| 3 | 3 | 45 | -12 | 16 | (88, 116) |
| 4 | 2 | 45 | -7 | 10 | (93, 110) |
| 5 | 1 | 46 | 42 | 4 | (142, 104) |
| 6 | 0 | 46 | 38 | 10 | (138, 110) |

All six file links target visual 4. With two existing player visuals, this
becomes runtime slot 6. The [gameplay loader](../../src/gameplay/gran_group.hpp)
applies this rebase when appending the group, not while decoding the resource.
Actor and link rows stay byte-preserving so that fields not yet understood
are not silently zeroed or interpreted.

Run `ctest --test-dir build -R '^gran_group_original$' --output-on-failure`
to check the shipped mapping, truncations, incorrect counts, signed extrema,
and complete actor/visual/link storage against 24 original loader cases.
This tests loader behavior, not every field's meaning or game-wide fidelity.

## From storage to gameplay

The actor slots own the positions and animation bytes after loading. The
group's sprite IDs are in visual order; the actor's current animation cursor
does not necessarily identify the visible sprite. At `1000:625C..62B6`, the
original reads X and Y from the selected visual, subtracts the signed actor
byte at +20 from Y, and keeps the low 16 bits. Actor words +6 and +8 are
signed velocities. Only the low bytes at +10 and +12 supply the fractional
carries. The shipped file sets these motion fields and the hotspot to zero.

With one existing link, the six new serials are 2 through 7. Both the
typed list and the physical update must still visit serial 1. In a controlled
orbit starting at phase 22 with gain 1, the original advanced to 23. Keeping
only the new links in the typed list wrote the first new phase (9) there
instead.

`gran_actors_original` compares the gameplay projection for 0, 1 or 23 prior
actors and 0 or 1 prior links. Six loads use unchanged data. Twelve more
exercise nonzero motion, signed hotspot extrema and coordinate wrap with
in-memory controls. Run `python3 tools/audit_gran_actors.py --api build/lezac_gameplay_api_test`
with the pinned Linux Unicorn runtime to reproduce all 11,052 comparison
bytes. It executes the original loader with the existing DOS read contract,
then starts each of seven actor entries and one link update independently
from that loaded state. This is not a continuous frame or evidence that the
controlled conditions occur in normal play.

## Motion links

The [gameplay decoder](../../src/gameplay/boss_motion_link.hpp) reads each
16-byte link after rebasing. Byte offsets are decimal. Word fields are
signed and little-endian. The original loop at `1000:432A..4529` computes
the following outputs before actor motion:

| Offset | Spring (mode other than FF hex) | Orbit (mode FF hex) |
| --- | --- | --- |
| 0, 1 | Target, self visual | Target, self (not read for motion) |
| 2, 3 | Gain, mode | Phase increment, mode |
| 4, 5 | Unused by this branch | Unsigned radii X, Y |
| 6 | Unchanged | Phase, advanced modulo 128 before sampling |
| 7, 9 | X and Y offset words | X and Y offset words |
| 11, 13 | Output velocity adjustments | Output coordinates |
| 15 | Signed Y bias after multiplication | Unused by this branch |

Springs multiply (target minus self plus offset) by the gain. For an orbit,
add the offset to the target, then add a truncated wave product on each
axis. X takes the sample 32 phases ahead of Y. Both products use the
[Pascal startup table](../../src/core/scaled_sine.hpp), not host trigonometry.
The outputs retain the low word. The shared pattern renderer uses radius 8.

[ActorSlots](../../src/gameplay/actor_slots.hpp) loads the complete one-based
table and refreshes both visual indices after compaction. The loop at
`1000:7EBB` checks the link count, not the live actor count. Even after the
last retirement the links can read coordinates left in an inactive row.
The `actor_slots_binding_contract` test covers two removals in a single tick,
continued motion from the retained row and writes to the original serials.

The original `1000:2714..2767` initializer fills DS:7BDA with 128 Real48
samples (768 bytes, SHA-256
`466aea5bff071d610e66710d74d2ddecc79853ece03a4ae038113e83609e72d8`).
For each nonzero sample, restore the hidden bit in the 40-bit significand,
shift left by the exponent byte minus 119 and apply the sign. This gives
the exact sample times 2^49. Integer division after multiplication agrees
with the original Real48 routine for this table and every byte radius.
This shortcut is not a general Pascal floating-point implementation.

All four shipped orbits have radii (1, 7). The peak magnitude is less than
one, so X always truncates to zero. This explains the vertical-only motion
in the lockstep capture. It does **not** make byte 4 unused: at updated
phase 0, radius 2 gives X displacement 1 and radius 255 gives 254.

### Validation

- `ctest --test-dir build -R '^(boss_links_(unit|original)|boss_lockstep_evidence|pattern_fill_unit)$'`
  checks the complete radius sweep, the gameplay class against 1684 link
  rows in 1410 successful original calls, the four shipped orbits over 512
  phases and all 6400 pattern step combinations. The three stack errors
  stay in the [instruction tests](boss_links_20261018.md), not the gameplay class.
- On Linux with the pinned Unicorn 2.1.4 runtime,
  `python3 -B tools/audit_gran_orbit.py` regenerates the sweep using the
  original initializer and 2048 calls to the unchanged link loop. Each call
  uses 16 orbit links, an anchor at zero and zero offsets. Iterate radii
  0..255 on both axes, then updated phases 0..127. Concatenating the signed
  X and Y output words produces 131072 bytes, SHA-256
  `85e1a2992e28cf1bff1958c6c8f79f67657c324a80ac4ba8e0d06ea087320420`.
  31822 pairs have nonzero X. The frozen corpus also covers unequal radii.
  This is a controlled instruction experiment, not 32768 natural encounters.

## Applying segment motion

The link update above computes the output words. The separate caller at
`1000:6367..63BE` consumes up to three serials per kind-31 actor (bytes
14, 15, 16), stopping at the first zero. Serial 128 selects link 128;
only larger serials subtract 128 and reverse the spring impulse.

- At `1000:58C2` and `58D3`, add each signed impulse to the velocity
  **as a word**. Then subtract the mode from the magnitude only if the
  signed word absolute value exceeds the mode. The absolute value of
  -32768 still reads as -32768 to the signed comparison. For example,
  32767 + 1 with mode 82 gives -32768, not 32685. Each serial sees the
  preceding serial's result.
- At `1000:5967..5995`, an orbit replaces the two pixel coordinates and
  zeroes both velocities. It does not write the fractional bytes or
  mirror the position.

Run `ctest --test-dir build -R '^actor_precontact_original$' --output-on-failure`.
The [comparison](../../tests/core/actor_precontact_test.cpp) selects all 500
successful direct kind-31 calls from the [original precontact corpus](actor_precontact_20261018.md).
It reconstructs the production actor from input bytes, applies the decoded
links, then checks the original stack locals at the 654E handoff: coordinates
at BP-44 and BP-46, velocity at BP-12 and BP-14, and fractions at BP-16 and
BP-17 (decimal offsets).

These calls use 1329 link applications including 150 orbit applications.
Saturating addition followed by wide absolute value disagreed with the
original velocity in 82 cases. Clearing fractions on orbit disagreed in
54 cases. The controls include synthetic serials, speeds and offsets that
are not claimed to occur on the [natural Level 7 route](natural_campaign_clear.md).
The bounded gameplay lookup still skips references beyond its supplied
link array; the comparison supplies all 128 addressable links.

## Head contact and steering

For the kind-30 head, actor bytes 14 and 15 are the width and height in
tiles (5 by 4 in the shipped group), not link serials. The signed hotspot
at byte 20 is subtracted from visual Y before measuring player deltas or
scanning the box. [BossHeadContact](../../src/gameplay/boss_head_contact.hpp)
keeps the perimeter flags through the damage call.

- `1000:62DA..6350` and `6500..654E`: only player state 1 supplies a
  position. Subtract each coordinate as a word. Take each absolute value
  as a signed word (-32768 remains negative), then add in 32 bits. Player
  one wins equal distances. The head reads only the resulting X delta at
  BP-4. Inactive slots write X = 6000 but leave their Y locals untouched.
- `1000:5CE5..5E59`: shift the two coordinate words right by three
  logically and wrap the row-major offset to a word. Scan one cell outside
  each edge. Tile values 1..76 block every edge; 77..82 block only below.
- `1000:5E59..5EF4`: on each multiple of 29 of the shared word clock,
  draw the roar roll even on odd ticks. Request cursor 105 at priority 4
  only for a roll above 70 on an even tick. Draw speed 150..949, positive
  only for X > 0. On the floor draw an upward speed of 300..1799.
- `1000:5FC1..6050`: after damage, add 64 to vertical speed only off the
  floor. Wrap **before** checking the direction against the four saved
  edges. Reflect an incoming speed by negating its half truncated toward
  zero. Thus 32704 under a ceiling becomes -32768 and then +16384.

Run `ctest --test-dir build -R '^(actor_contact_(unit|original)|autoplayer_boss_level7_dummy|boss_lockstep_evidence)$' --output-on-failure`.
The [production comparison](../../tests/core/actor_contact_test.cpp) rebuilds
2405 successful direct boss contacts from the original 6053 inputs. It
checks both selected deltas, tile origin, four edge flags, seed and roar
request count before the first damage-counter store, and both velocities
at the 73E5 handoff. Of those calls, 144 take the periodic branch and
64 overflow the gravity addition. These are controlled inputs, not counts
of events on the natural route.

Another 1,591 direct actors exercise the same calculation. The C++ comparison
checks all four words at BP-4, -6, -8 and -10 for all 3,996 calls, including
64 with both players inactive. In 23 of those, the second Y replaces the
first. The expected values come from the original endpoint, but the two
retained Y inputs come strictly from the stack before the 6053 prologue.

The [target audit](../../tools/audit_actor_targets.py) starts at 6053 and
stops at 654E for all nine combinations of player states 0, 1 and 2, ten
coordinate pairs and nine possible values per retained word. All 7,290
selected X/Y pairs (29,160 bytes, SHA-256
`0676bdd77f1a7d134be75424a08ec4a8c16365d063a878374073366b4d127430`)
are checked against the gameplay selector. Run
`python3 -B tools/audit_actor_targets.py --api build/lezac_gameplay_api_test`
with the pinned Unicorn installation to repeat the byte comparison.
The registered `actor_targets_original` test also checks the stream digest.

In this controlled matrix, supplying zero instead changes 3,306 results,
666 with exactly one active player. An inactive slot with Y = -32768 can
beat a nearby player because its signed distance is 6000 - 32768. This
does not measure the frequency in play. Without an original caller frame
the high-level game continues to use zero, never the previous tick's data.
The live boss autoplayer also checks that a waiting player's old position to the left
does not override the positive sentinel. In a separate original 6053 to
73E5 probe, tick 29 with seed zero, no blocking edges and states (2, 0)
produced X = 6000 and horizontal velocity +606.

These comparisons do not establish parity for arbitrary stale stack data
or all possible routes. The natural Level 7 comparison remains a separate
full-frame test.

## Head damage

The head treats actor byte 36 as unsigned HP and byte 2 as lives. At
`1000:5EF4..5FB3`, sample columns 0, 2, ... of each row of the same tile
box as the edge scan. Each object byte 117 increments the **byte** at
DS:661E and stores its cell in DS:2072. Zero is a valid cell. A wrapped or
negative count skips the hit; the cell write still happened.

For a positive signed count, `1000:3A56` searches the 11-byte flame records
backwards. A match updates DS:2074 with a one-based slot. A miss retains
the previous cursor. Read the mass byte at DS:78D5 plus that cursor, with
word wrap, and double the damage byte when mass exceeds one. Compare the
sign-extended result with unsigned HP using strict greater-than before
decrementing lives. Subtract the damage byte from HP modulo 256. At 5FB3
the lives check also runs without a hit: FF triggers the conversion at
5BCC, replacing byte 2 with timer 60.

### Empty list

There is no zero-count guard. The original decrements the word count
before multiplying by 11, producing DX:BX = 000A:FFF5. It subtracts 11
from BX per miss but retains DX for the unsigned division. The fourth
probe reads the cell just stored by the scan, so the search cannot pass
it. All addresses below are hexadecimal, relative to DS.

| First matching address | Cursor | Mass address |
| --- | --- | --- |
| 2093 | 0000 | 78D5 |
| 2088 | FFFF | 78D4 |
| 207D | FFFE | 78D3 |
| 2072 | FFFD | 78D2 |

Eight controlled executions of the original 6053..73E5 path placed cell
648 at each address with mass 1 or 3. Starting at 255 HP with one flame
tile gave 254 or 253 HP respectively. This is a byte-addressed lookup,
not a negative array index.

### Checks

Run `ctest --test-dir build -R '^(actor_contact_unit|actor_contact_original|boss_physical_ownership|natural_campaign_clear_cpp)$' --output-on-failure`.
The [gameplay test](../../tests/core/actor_contact_test.cpp) checks the
damage counter, last hit cell when written, HP, life or conversion timer,
and resulting cursor across the 2405 direct head calls. There are 443
boxes with flame tiles and 48 empty-list lookups. The App diagnostic
forces the first three probes to miss and checks doubled damage via 78D2.

In the private [natural campaign](natural_campaign_clear.md) recording,
1428 head updates include 123 damaging ticks, 14 with doubled damage.
All 123 last cells have a matching live slot. The final hit at tick 23547
deals two points with one remaining. This route does not exercise empty
lists on a hit, oversized synthetic boxes, or every possible DS alias.
