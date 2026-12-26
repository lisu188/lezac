# Natural Level 4 clear and Level 5 entry

The route starts at the Level 1 menu and clears the first four levels in
sequence. In Level 4 it takes the tower portal, collects three objectives,
crosses to the west side, and places a Medium charge at the foot of the
remaining structure before retreating. It reaches 305 destruction credits at
tick 11295 and settles at 345. At the results boundary (11470) both original
completion flags are set and the collapse queue is empty. The player has
16 health, zero reserves and five Medium charges.

The original enters Level 5 at native frame 9847 with RNG 2963948926. The first
playable update is native frame 9848 (port route tick 12271); the player is at
(312, 264), has 57640 points, and still has the same health and Medium charges.
Level 5 itself is not cleared. The first-objective continuation uses one Small
charge followed by rightward movement and a jump. At tick 12337 the original
consumes tile 0x6B at column 47, row 24. The count changes from zero to one
and the score rises from 57640 to 58140. Destruction advances to 2, 4 and 18
at ticks 12431, 12477 and 12505; it is not credited at the pickup itself.
At tick 12508 the player is at (370, 208), with 16 health, 58340 points,
199 Small charges and five Medium charges. The next clear requires eight
objectives and 643 destruction credits.

## What is compared

- The permanent test replays the full input prefix from the menu. It checks
  42, 34, 58 and 42 ordered score-reel samples for Levels 1-4 respectively
  (score, phase and RNG; not result-screen pixels).
- The registered CTest compares ticks 12271-12508: all 238 full 320x200 RGB
  presentations, 476 mapped states and 952 ordered C++ checkpoints. Mapped state
  includes the native counter, RNG, player motion and fractional carry, health,
  inventory, score, objective and destruction counters, and both map planes.
- The original eight entry rows are unchanged. A new complete DOS replay
  reproduced them and the earlier score reels; its compressed public fixture
  contains **only the next 230 rows**. The first pickup capture's Level 5
  DS archive was retained privately (SHA-256
  `5b973350f4a0da78ca11307a0167a8afc3cf86d06b40fa86c34d4d802dac5ed2`).
  To run just the old eight-frame regression, invoke the Python replay without
  `--first-objective`.
- A separate WSL REA/Ghidra check matched 79 bytes in four original
  instruction ranges, including the score lookup, tile consumption and the
  conditional increment of the objective count at `1000:6D71`. This is a
  static byte check corroborated by the observed state change, not a CPU
  trace of every instruction on that tick.
- Separately, the private Linux and Windows replays matched DOS across the
  181-frame Level 4 gate window, ticks 11290-11470. This window is **not**
  rechecked by the new CTest. Independent DOS runs produced identical gate
  observation rows (SHA-256
  `f5b3b038d0b936923e9849cf9563a30846cc6858a93d636cfcae8ab91220abd4`).
- The earlier capture stopped on its Level-4-only map guard at the Level 5
  intro. Its failure was retained. A fresh capture permitted the original
  110x62 Level 5 map, recorded eight playable frames, restored all observer
  hooks and confirmed child termination. The natural campaign does not load
  a gameplay save state; the original harness uses the existing seeded start,
  normalized control banks and menu/results acknowledgements. These results
  do not prove physical input, wall-clock timing, audio waveform parity or
  whole-game fidelity.

The public fixture contains an ordinary input route and a digest/field
projection, not RAM, original screenshots or game assets. The exporter
reconstructs the reference from the two pinned private original capture
artifacts, without reading any C++ observations. The first eight original DS
pairs are retained privately (compressed archive SHA-256
`289e23029fc4df492dc253eee93828c04d5848387023a1bdedf856c1739f8cc6`).

```sh
ctest --test-dir build --output-on-failure -R '^natural_level5_entry_(original|fixture)$'
```

## Two-objective turnback

The separate `natural_level5_turnback_original` test starts from the same
seeded campaign opening, without a gameplay save state. It takes the left
pickup first and reverses direction. In this DOS capture the right objective
at column 47 moved from row 24 to 25 at tick 12395 and to row 26 at tick
12415. These are post-update transitions, not the next presented image.

| Tick | Tile removed | Score before | Score after | Objectives |
| ---: | --- | ---: | ---: | ---: |
| 12326 | (26,30), 0x6B | 57740 | 58240 | 1/8 |
| 12416 | (47,26), 0x6B | 58840 | 59340 | 2/8 |

Both unmodified Windows and Linux C++ replays matched DOS for all 238
320x200 images and 476 mapped states from tick 12271 through 12508, and
for 176 earlier score-reel samples (not reel pixels). Each pickup changed
exactly one tile between presentation and post-update. At 12508 the player
was at (372,104), with 16 HP, 59540 points and 18 destroyed cells.
This is not a Level 5 clear or a claim about all input routes.

The turnback shares its first 22 DOS rows with the existing first-objective
reference. Only the 216 different rows are stored in `turnback.json.gz`.
To reproduce the compact fixture from the private, closed DOS capture:

```sh
python3 -B tools/natural_level5_turnback.py export "$DOS_CAPTURE" "$NEW_FIXTURE"
ctest --test-dir build --output-on-failure -R '^natural_level5_turnback_(original|fixture)$'
```

The private Level 5 archive contains 476 full DS snapshots. Its SHA-256 is
`4f6c367306dae25b6956e80712403b93537dc895e4e6d4868e17b5e3b2020282`.
No raw snapshots, screenshots or game executable are part of this fixture.

### Descent to the fourth pickup

The registered turnback replay now follows the same inputs through tick 12508,
then continues through tick 12936. It checks all 666 Level 5 images, both
mapped states per tick, and the same 176 earlier score-reel samples.
The standalone `replay` without `--descent` still checks the shorter route.

| Tick | Tile removed | Score before | Score after | Objectives |
| ---: | --- | ---: | ---: | ---: |
| 12726 | (33,21), 0x6B | 59540 | 60040 | 3/8 |
| 12783 | (22,19), 0x6B | 60140 | 60640 | 4/8 |

Two independent DOS runs agreed on the 225 overlapping rows from 12508
through 12732. Across the 428 new ticks, each unmodified Windows and Linux
C++ replay matched all 320x200 pixels and all 856 mapped DOS states. At
12936 the player had 16 HP, 77 destroyed cells and 60640 points. Level 5
was still in progress.

The new rows include player one's idle byte (DS:1B8A) and drop countdown
word (DS:1B96), read at presentation and after update. The idle byte wraps
from 255 to 0 at tick 12721; the two drops beginning at ticks 12711 and
12726 have post-update countdowns 3, 2, 1, 0. No C++ output enters the
fixture generator. To reproduce the new tail from the closed DOS capture:

```sh
python3 -B tools/natural_level5_turnback.py export "$DOS_CAPTURE" "$NEW_FIXTURE" --descent
```

The exporter verifies the private archive of 858 snapshots before reading
the counters. Its SHA-256 is
`08c13d736f303f8c995a9acb87dce9c66227e6984e1562887a9e2aa4f51773e5`.

### Eastern fork to the fifth pickup

The eastern route agrees with the descent inputs through tick 12784, then
crosses to the opposite side of the upper room. The fifth pickup is at tile
(63,28). On tick 12960 its removal awards 500 points (65740 to 66240).
The pickup is **not** the only map change on that update: tile 71 also moves
from (24,28) to (25,28). Both full tile maps and all three cell changes are
checked. At tick 13072 the player still has 8 HP, three medium bombs, 77
destroyed cells, and five of eight objectives.

The standalone eastern replay plays from the ordinary Level 1 start. It retains ticks
12784 through 13072: 289 gameplay frames, 578 mapped states and 176 preceding
score-reel samples. The first row, including its idle and drop counters,
must match the independently captured descent route. Only the 288 new
original rows are stored in `east.json.gz`. The two routes diverge, so the
longer descent test is retained independently.

#### Close pursuit

The same 289 frames check 867 live kind-3 updates and 1,734 flyer sprite
samples. The ordered actor digest also binds the walkers and all three
spawners. Of 70 steering decisions, 61 take two random words each and
nine target the player directly. There are six simultaneous pairs, 12
floor reflections and one same-tick steering override.

The registered `natural_level5_east_original` test runs `--demolition`.
It checks both phases of ticks 12784 through 13072 against the eastern
actor digest, then continues the terrain check through 13488. The separate
demolition export starts at 13072 and cannot establish the earlier motion.

- At 12853, using the presented player at (358,128) yields velocity
  (-258,99). The later position (360,128) would give (-257,102).
- At 12867, steering produces (-222,165) **before** the left wall changes
  it to (111,165). The final position is (420,104).
- At 12895, the first turn uses words 12118 and 60387. The second targets
  the player directly, leaving the other six draws outside the flyer check.

Isolated execution of the original 1000:705B..741E (exclusive end) from
the recorded actors, seed and matching tile planes reproduced all 867
positions, velocities and fractional carries. No near turn advanced the
seed. The independent integer norm is a check of these observed vectors,
not a replacement for the [native Real48 path](native_flyer_motion.md).
The exporter verifies the digest from the private DOS snapshots, while
the registered replay needs only the checked-in reference and game assets.

```sh
python3 -B tools/natural_level5_turnback.py export "$DOS_CAPTURE" "$NEW_FIXTURE" --east
ctest --test-dir build --output-on-failure -R '^(level5_flyer_motion|natural_level5_(east_original|turnback_fixture))$'
```

### Demolition after the eastern pickup

The demolition route keeps the eastern inputs through tick 13072 and spends
the three remaining Medium charges. The player survives with 8 HP and five
objectives. The destruction counter changes seven times:

| Tick | Before | After |
| ---: | ---: | ---: |
| 13245 | 77 | 86 |
| 13369 | 86 | 96 |
| 13400 | 96 | 103 |
| 13435 | 103 | 112 |
| 13455 | 112 | 130 |
| 13473 | 130 | 144 |
| 13474 | 144 | 146 |

The level has 988 cells in its destruction denominator. It requires 65%
destruction (643 credits) **and** all eight objects. At 146 credits the
display reads 14%; that is 22.7% of the required destruction.

The exporter checks the original tile and word planes before and after each
of these updates and at both endpoints. Between endpoints, groups 28, 36,
42, 43, 45, 55 and 56 lose 9, 7, 14, 18, 2, 9 and 10 cells respectively.
It counts a cell with its active-hit flag set as still present. No physical
group grows. Rows 35 and 36 in columns 19 through 69 are unchanged, and the
objects at (56,45), (29,48) and (38,48) survive. This route does not clear
a path through that floor or complete Level 5.

The registered eastern CTest now retains ticks 12784 through 13488: 705
gameplay presentations, 1410 mapped states, and 2820 ordered checkpoints.
Only the 416 new DOS rows after the overlap enter the compact public fixture.
Re-export requires the closed original capture, private snapshot archive and
the raw compressed planes, not a C++ replay:

```sh
python3 -B tools/natural_level5_turnback.py export "$DOS_CAPTURE" "$NEW_FIXTURE" --demolition
```

### Sixth pickup in the lower room

The lower route forks at tick 12962, before the demolition route. It breaks
through the eastern side and comes back under the structure. At tick 13677
the player moves from (450,364) to (448,362). Tile 107 at (56,45) is the
only tile removed on the update; the count goes from five to six and the
score goes from 67840 to 68340. At 13704 there are 8 HP, two Medium
charges, 154 destruction credits and two more objects, at (29,48) and
(38,48). Neither those objects nor the destruction quota are optional.

The independent original capture retains ticks 12961 through 13704. Its
first row must agree with the prior eastern capture, including both motion
counters. Only the next 743 rows are added. The lower-room CTest checks all
744 presentations, 1488 mapped states, 2976 ordered C++ checkpoints and
the four earlier levels' 176 score-reel samples. These are automated
ordinary-input replays, not a physical-input or whole-game claim.

A separate WSL REA/Ghidra check matched 49 decoded instructions (162 bytes)
against the original executable: contact-base setup, the four-corner map
walk, the item-consumption call, and the conditional objective increment.
This identifies the code; the observed score, tile and counter transition
come from the independent DOS execution.

```sh
python3 -B tools/natural_level5_turnback.py export "$DOS_CAPTURE" "$NEW_FIXTURE" --lower
ctest --test-dir build --output-on-failure -R '^natural_level5_(lower_original|turnback_fixture)$'
```

### Seventh pickup in the western room

The western route repeats the lower-room controls through tick 13681, four
updates after pickup six. It then crosses the upper platform to the west and
drops into the left room. On tick 13875 the objective at (29,48) disappears;
no other tile changes on that update. The score rises from 69340 to 69840.
At 13896 the score is 70640, with seven objects, 154 destruction credits,
8 HP and two Medium charges. The central objective at (38,48) remains.

A separate DOS campaign capture records all 936 frames from 12961 to
13896, including the 721-frame overlap with the sixth-pickup capture.
The exporter checks that overlap, including both original motion counters,
and verifies the tile-plane evidence for **both** pickups. Only 215 new
original rows are stored. The registered west replay now compares the full
capture from 12961: 936 images, 1,872 mapped states and 3,744 ordered
checkpoints, including the tile changes at both pickups. The separate lower
test still checks its own divergent ending. Neither branch clears Level 5.

The two closed DOS captures agree on all 721 shared presentations and their
mapped states. An independent comparison of the 1442 complete shared DS
snapshots found 33 to 37 differing bytes per snapshot, at 40 distinct
offsets across the window. Those include DS:2074, DS:799E and bytes above
DS:FF35. No whole-segment match or audio/timer equivalence is claimed.
The cause of every differing byte has not been established.

#### West flyer motion

The west export hashes the three source counters per spawner, ordered
monster projections and displayed sprites from the pinned DOS data segment
at presentation and after update. The replay compares the same fields for
9,280 monster records, including 5,536 samples from the two flyer sources.
This includes the timed form after conversion, not the whole actor table.
The SHA-256 covers the ordered stream, not the other route's DS bytes.

The motion check predicts 2,720 live kind-3 updates from the preceding
actor state, the verified tile plane, the original clock and the first RNG
words. At 1000:6643 the lower contact includes tiles 1..82. At 1000:7062
the flyer tests the same cells against 1..76 before steering at 1000:70D7.
Sixteen downward velocities reflect, including one overwritten by steering.
At 13014 the signed division takes 161 to -80, leaving a Y fraction of 195.
Of 213 far retargets, 17 pairs share a tick. At 12979 two actors from the
same source take (120,200) and (-233,247) in physical order.

Five hits include the conversion at 13365; the timed record disappears at
13414. A replacement spawns at (480,72) on 13454 with AI words (15,416,100)
and five HP. This check does not establish close pursuit, two-player targeting,
all possible sources, or equivalence of unsampled frames.

```sh
python3 -B tools/natural_level5_turnback.py export "$DOS_CAPTURE" "$NEW_FIXTURE" --west
ctest --test-dir build --output-on-failure -R '^(level5_flyer_motion|natural_level5_(west_original|turnback_fixture))$'
```

### Falling objective in the central room

The final Level 5 object starts at (38,48). On the independent no-pickup
control, the floor collapses below it: at tick 14336 it is at (38,50), at
14343 it is at (38,53), and at 14344 it is at (38,54). By 14455 it is at
(37,54). The player has 8 HP, seven objects and 316 destruction credits.
The muted stock Linux and Windows replays each match the 581 DOS images,
1162 mapped states and 176 earlier score-reel samples on this control.
This is not the same route as collecting all eight objects.

On the pickup route the player approaches before the debris settles. At tick
14346 the original credits the eighth object at (38,54), increases the
score from 75390 to 75890, and retains 3 HP. During that same update an
eight-cell-wide roof section moves down one row and the neighboring item
advances from tile 118 to 119. The exporter and replay check the full tile
plane against that transformation. At 14360 the score is 79090, health is
3 and 234 of the required 643 destruction credits have been earned. All
objects are gone, but Level 5 has not been cleared.

The independent original and both native stock releases agree on all 486
complete presentations, 972 mapped states and four prior score reels in
the capture. The two new DOS routes agree on their 420 common frames and
mapped states, not their complete 64 KiB data segments. Relative to the
seventh-pickup fixture, input first differs at 13876 and takes effect on
the next update. Only 484 new reference rows are stored; the registered
test replays from Level 1 and compares the last shared frame and that tail.
Raw memory and screenshots are not included.

The registered fallen-object replay also checks the active debris and collapse
queues on both sides of each update, ticks 13876 through 14360 inclusive.
The 970 fingerprints are derived directly from the pinned original data
segments. Each SHA-256 covers the little-endian route tick (4 bytes), phase
(0 = present, 1 = post-update), the two count words at DS:207E, all 11 bytes
of each live debris record from DS:292B, then all 15 bytes of each live
collapse record from DS:6620 in storage order. The first count includes
the 199-slot index base. This covers 127,325 debris bytes and 52,005 collapse
bytes across the window. The DOS exporter checks the fingerprints against
the private archive; the replay constructs them independently from C++ fields.
No inactive slots, flame records or other routes are covered by this check.

### Western demolition threshold, without a level clear

This route does **not** take the falling eighth object. The falling-floor
capture and the pickup route first differ in input at tick 14294; that frame
is still shared. Continuing the no-pickup route reaches 316 credits at 14455.
A second eastern objective appears at (102,57) at 14964, but the collected
count stays at seven. By 15000 the player has 531 credits and 8 HP. The
route then returns west through the portal and spends one Small charge.
Credits go from 635 to 645 at tick 15242 and reach 662 at 15250. At 15264
the player is at (266,296) with 8 HP, seven objects and 195 Small charges.
The display still reads 64% when the counter crosses. At presentation on
15263 it reaches 67% and the original sets the destruction flag; the
objective flag stays off. There is no results screen or Level 6 entry.

The registered replay starts from Level 1 and compares every frame from
14294 through 15264, including both joins between the three independent
DOS captures. The exporter checks each capture's route identity, the four
prior score reels and matching original rows on its overlap. Only the
161, 545 and 264 new rows respectively are stored. The final tail adds the
original HUD cache, two completion flags and live collapse count to each
presentation and post-update state. The ordinary scout trace still exposes
the cache, collapse count and outro state. The fallen-object and demolition
replays additionally select `--replay-level1-hud-scout`. At presentation
and post-update only, it records the two live C++ presentation flags as
`hud_completion: [all_objects, destruction]`. These are not inferred from
the number of pickups, credits or displayed percentage.

The original exporter checks DS:79C5 and DS:79C6 directly in the pinned
snapshots. On the pickup route the pair first changes from [0,0] to [1,0]
at presentation 14347, one tick after the award. On the demolition route it
first becomes [0,1] at presentation 15263, 21 ticks after the credit
threshold is crossed. The two replays cover 485 and 971 frames respectively,
with two samples per frame. Neither route observes [1,1] or a level clear.

WSL REA/Ghidra matched the shipped destruction-flag comparison and write
at 1000:3218..3244 (45 bytes) and the results gate at 1000:8283..8297
(21 bytes). The latter tests DS:79C5 and DS:79C6, then requires the word
at DS:2080 to be zero. These instruction windows are a static check; the
per-frame timing comes from the original capture.

```sh
python3 -B tools/natural_level5_turnback.py export "$FLOOR_CAPTURE" "$NEW_FLOOR" --falling-floor
python3 -B tools/natural_level5_turnback.py export "$EAST_CAPTURE" "$NEW_EAST" --eastern-drop
python3 -B tools/natural_level5_turnback.py export "$WEST_CAPTURE" "$NEW_WEST" --west-threshold
ctest --test-dir build --output-on-failure -R '^natural_level5_(west_threshold_original|turnback_fixture)$'
```

```sh
python3 -B tools/natural_level5_turnback.py export "$DOS_CAPTURE" "$NEW_FIXTURE" --fallen
ctest --test-dir build --output-on-failure -R '^natural_level5_(fallen_original|turnback_fixture)$'
```

### Eastern eighth pickup

The `--eastern-eighth` input continues from the falling-floor capture at
14455, with the original western pickup still at (37,54). Two Small
charges shatter the eastern floor; the tile at (99,57) becomes a pickup
at 14896. This is a different object from the one at (102,57) on the
demolition route. At 14934 the player collects it. The entire tile-plane
change on that update is (99,57): 107 to 0; the western pickup stays put.
The score rises from 72940 to 73440. The pickup flag first sets at
presentation 14935, with destruction still incomplete.

The regression compares the 494 consecutive frames from 14455 to 14948,
their presentation and post-update states, and the four earlier results
sequences. It also checks the occupied debris and collapse records and
the nine declared fields of every active flame, not inactive slots or
the entire data segment. It ends alive with 6 HP, 8/8 objects and 489/643 destruction
credits. There is no Level 5 exit or Level 6 entry in this recording.

```sh
python3 -B tools/natural_level5_turnback.py export "$EIGHTH_CAPTURE" "$NEW_FIXTURE" --eastern-eighth
ctest --test-dir build --output-on-failure -R '^natural_level5_(eastern_eighth_original|turnback_fixture)$'
```
