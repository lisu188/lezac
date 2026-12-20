# Natural Level 5 clear and Level 6 entry

Ordinary inputs from Level 1 collect all eight Level 5 pickups and break the
eastern supports before the western ones. No save, level selection, objective
counter write, or seeded boss state is used. Both registered inputs have the
same gameplay prefix. Only the longer input acknowledges the results and the
Level 6 intro.

| Route tick / boundary | Original DOS observation |
| --- | --- |
| 14853 | Last shared frame with the eastern-eighth recording |
| 15572 post-update | Destruction changes from 640 to 657; target 643, eight pickups, 6 HP |
| 15593 presentation | Both HUD completion flags are on; the collapse queue is not empty |
| 15770 post-update | The last collapse retires; Level 5 is eligible for results |
| Level 5 score reels | 58 samples; score 80010 at settlement |
| 16501 through 16515 | First 15 playable frames of Level 6, 180 by 64 cells, player at (1344,432) |

Two independent DOSBox replays overlap at tick 15573. Their RGB hash and
mapped states agree, including the live HUD flags and occupied-record digest.
Both original sessions restored their observers and exited. The hashes of the
two capture reports, row streams and private DS archives are recorded in
`source_hashes` inside the compact reference. No RAM dumps or screenshots are
needed for the registered tests.

The Level 5 exit replay also checks 2,754 kind-3 updates and 5,508 flyer
sprite samples over the 918 frames. There are 209 far steering decisions
(15 simultaneous pairs) and two [close pursuits](natural_level5_entry.md#close-pursuit).
The latter give velocities (383,248) at 15315 and (-84,449) at 15326,
without advancing the seed. Isolated execution of the original movement
code reproduced the position, velocity and fraction on all 2,754 steps.

To recheck the ordered actor, sprite and spawner digest from the two
private DOS folders, run:

```sh
python3 -B tools/verify_level5_gate_flyers.py "$DOS_THRESHOLD" "$DOS_HANDOFF"
```

The verifier checks both projections of tick 15573 in both archives,
then counts that tick once. The full DS images differ at 27 byte offsets
per boundary; no whole-segment equality is claimed.

WSL REA with Ghidra 12.1.4 matched the shipped instruction bytes for the
two flags and empty-queue predicate at 1000:8283..8297, the level increment
at 1000:2051..2054, and the final-level check at 1000:829B..82A1 (inclusive).
That static evidence identifies the branches; the timing above comes from DOS.

Run the two original comparisons and the fixture controls with:

```sh
ctest --test-dir build --output-on-failure -R '^natural_(level5_combined_gate_original|level6_entry_(original|fixture))$'
```

The two gameplay windows compare all 933 presented RGB frames (320 by 200)
and both observation boundaries: frame, RNG, player motion and health,
inventory, score, counters, HUD, tile and word planes, occupied debris and
collapse records, and the nine declared flame fields. The fifth reel is
compared sample by sample for player, index, phase, score and RNG, not for
every transition pixel or elapsed millisecond. DOS acknowledges prompts at
their own waits; the port route uses Return at ticks 16370 and 16500.
Inactive slots, remaining Level 6 play, Level 7 and whole-game parity are
outside these observations.

### First Level 6 objective

The continuation begins at the last verified entry frame, tick 16515.
Moving left and jumping at 16558 reaches two different pickups with 6 HP:

| Post-update tick | Cleared tile (column, row) | Score | Objective counter |
| --- | --- | --- | --- |
| 16589 | 114 at (148,55) | 80010 to 81010 | 0 to 0 |
| 16608 | 111 at (140,54) | 81010 to 83010 | 0 to 1 |

DOS sets DS:79B4 to 111 on this level; eight objectives are required.
REA/Ghidra matched the 13 shipped bytes at 1000:6D68..6D74 (inclusive):
the touched tile is compared with DS:79B4 and only an equal tile increments
the word at DS:2088. The runtime evidence, not the disassembly alone, ties
the two score transitions to this input.

The former port also checked the player's new position after movement. This
rewrote cells (142,53) and (142,54) one tick early, before the pickup. DOS
leaves their tiles at (37,38) through tick 16589's presentation and writes
(97,96) in that tick's update. REA/Ghidra matched the 36 original bytes at
1000:6D29..6D4C: read the cached cell, call the keyed trigger for tile
0x72, then process consumption. The 35 bytes at 1000:574E..5770 mask
the key, request sound at cursor 0x27 with selector 6, and restore the
shared cursor. This verifies request routing, not an audible waveform.

The new DOS capture repeats all 15 previously checked Level 6 entry frames.
Only the following 121 rows are added to the reference. The registered replay
compares the shared frame and that tail, both state boundaries, every RGB
frame, and all five score reels. There is no Level 6 clear in this recording.

### Western launch pad and objectives two through four

The original campaign was played again from startup with the same input
through tick 16635. All 136 prior Level 6 frame rows repeated. Starting at
the shared frame 16636, the continuation goes west and uses Down on the
launch pad at column 58, row 56. The vertical velocity changes from +1456
to -2000 at tick 16803. REA/Ghidra on WSL matched all 49 shipped bytes at
1000:691F..694F (inclusive): the velocity write, sound request, and marker
constructor call. No speaker output or physical input is part of this test.

| Tick | Objective cell | DOS counter | HP |
| --- | --- | --- | --- |
| 16905 | (28,55) | 1 to 2 | 6 |
| 17029 | (29,33) | 2 to 3 | 6 |
| 17077 | (42,24) | 3 to 4 | 6 |

The CTest compares 458 consecutive RGB frames through tick 17093, both mapped
gameplay boundaries, and all five prior result-reel sequences. For the pad
marker the reference follows each live 38-byte actor's visual index to its
8-byte visual record and checks the sprite-91 descriptor against the original
descriptor table. The replay compares position, fractional carry, velocity,
timer, sprite, kind, mode and seven animation fields, including absence before
construction and after retirement. The marker is present at 18 boundaries.
This input earns no destruction credit; neither a sixth clear nor every actor
field is claimed. Only the input and compact DOS projections are checked in.

### Upper rooms, off-screen consumption and the eighth objective

The original was replayed from startup with ordinary key-state input. It
repeated all 593 previously captured Level 6 frames. Starting at the shared
tick 17093, the remaining four objective awards occur during these updates:

| Tick | Tile 111 cell | Counter |
| --- | --- | --- |
| 17196 | (83,29) | 4 to 5 |
| 17396 | (94,13) | 5 to 6 |
| 17825 | (132,26) | 6 to 7 |
| 18102 | (61,25) | 7 to 8 |

DOS still shows completion flags (0,0) at both boundaries of tick 18102.
At 18103 it presents (1,0): all objectives, but zero destruction credit.
Health remains 6 through 18197; this is not a Level 6 clear. REA/Ghidra on
WSL matched the 42 bytes at 1000:31BC..31E5 and the 45 bytes at
1000:3218..3244 that set the two separate HUD flags.

At 17265 an off-screen kind-four monster at (540,405) consumes tile
109, word 16505 at (67,50). DOS clears both map planes in that update.
The former port cleared that cell seven ticks late. It passed the interior
body cell to the object consumer, but the original saves the **top-left
of the 4-by-4 edge scan** before motion and adds the map width to that
cursor for the first object probe. The second probe advances another
width plus one. REA/Ghidra matched the 42 and 99 shipped bytes at
1000:655B..6584 and 1000:732C..738E respectively. The former port first
differed visually at tick 18094, long after the first map divergence.

The regression checks 1,105 consecutive RGB frames, both mapped state
boundaries per frame, the launch marker, and all five preceding score-reel
sequences. For live spawned monsters it compares kind, behavior, source,
hotspot and visual coordinates, velocity and fraction, three AI words,
health, seven animation fields and the separately latched visible sprite.
The original visual slot points to a descriptor matched in the original
sprite table; the displayed sprite is not inferred from the animation cursor.
These checks do not cover every byte of inactive records, subsequent terrain
destruction, or the Level 7 boss. Raw memory and full screenshots stay private.

## First 263 destruction credits

The terrain route continues from tick 18197 to 19232 without a level skip
or a memory seed. All eight objectives remain collected and health stays at
six. The first five destruction credits appear after the update at 18314.
At 19232 DOS has 263 credits against the 1090 required for a clear.
The HUD shows 8%, not the fraction of the clear requirement: it periodically
updates the percentage against the original 2724-cell baseline. The last
credit increase occurs after the last HUD refresh in this capture.

The terrain regression compares 1036 RGB frames, both map planes and the
present and post-update state at every tick. A separate actor comparison
checks the physical player, actor, visual and link storage, including unused
slots, counts and the shared result word. Hashed DOS observations are
joined to typed actors and production-owned bytes from the same C++ run.
Only the key route, numeric observations and digests are distributed.
REA/Ghidra on WSL matched the shipped denominator load at 1000:7966,
numerator load at 1000:7970, factor of 100 at 1000:7985 and display store at
1000:7997. This does not establish a Level 6 clear or a Level 7 transition.

The live C++ terrain percentage is computed in the core progress module.
The map decoder borrows its physical word plane; neither ownership nor the
gameplay update phase changes. Do not feed the live value directly to the
display. REA/Ghidra matched all 22 shipped bytes at 1000:7903..7918:
the original increments DS:78C2, divides the new unsigned word by 30,
and branches past the DS:79B5 store on a nonzero remainder. At tick 19232,
263 of 2724 cells gives a live 9%, while DOS still displays 8%.

## Retreat to 500 credits

The next keyboard route ends at tick 19642 with eight objectives, six
health and 500 destruction credits. The last visible percentage is 17.
The regression checks 411 consecutive RGB frames, both map planes and
the production-owned actor records at 822 present/post-update boundaries.
At the shared frame (19232) the measured state, backing digests, planes
and RGB match the previous original capture. The two entire 64 KiB data
segments were not identical; full memory equivalence is not claimed.

At 19342 post-update the former port had zero instead of -158 in a newly
inactive particle's horizontal velocity (DS:1E86). The live particle had
already moved correctly; neither its on-screen position nor the frame
exposed the mismatch. The producer used to assign its typed horizontal
speed only after construction. In the same ordered pass a removal shifted
slots before that particle's first update, preserving the wrong inactive
bytes. REA/Ghidra on WSL matched the original random argument pushes and
call at 1000:7738..773E and 1000:7744..7752, both velocity clamps at
1000:2FC1..3000 and the word stores at 1000:302F..3042. Both axes now
enter the same constructor; there is no repair of unused slots.

## Four-cell fracture and the 20000-tick boundary

The frontier route continues from 19642 through 20500. It uses the
bounded campaign reader; the ordinary short-route limit stays at 20000.
The shared frame, including both phases of the physical actor backing,
matches the retreat capture. The 859 RGB frames and 1718 state boundaries
cover the HUD refresh from 17 to 18 at 19653 and the later four-cell
fracture. At 19839 the original shows 500 credits before the update and
504 after it. Columns 113 and 114 of rows 40 and 41 change from word
32877 to distinct fragment words, with tile 73 in all four cells.
All eight objectives and six health remain, but the second completion
latch is still clear. This route does not establish a Level 6 exit.

The live credit is a word, not just a word-sized export. The original
stores the fragment word, increments DS:78C8, writes the frame-selected
tile, stores the cell in DS:2074 and increments DS:78C4 (1000:4FFF..5028).
Separately, running the original collapse updater on the two-cell
magnitude-64 fixture with starting credits 65533, 65534 and 65535
produced 65535, 0 and 1. These were seeded CPU tests, not campaign
states. A final cast in the old replay writer hid the difference between
a wrapped live word and an oversized integer.

## Western shaft: 733 credits and two consecutive hits

The western-shaft input branches from the retreat recording, not from
the 504-credit frontier. Both inputs share 884 key events and the frame at
19642 (500 credits, eight objectives, six health). The next input goes left
instead of right. DOS loses one health after the update at 19792 and one
more at 19793, retaining all eight objectives. At 20596 the destruction
counter changes from 724 to 733 during the update. At 21500 the collapse
queue is empty and the HUD still shows 26 percent of the original 2724
cells. The destruction flag is clear: 357 more credits are needed for 1090.

The natural_level6_western_shaft_original test checks 1859 consecutive
320 by 200 RGB frames and 3718 presentation and post-update state samples,
including both map planes, health, HUD latches, and the same physical
actor storage as the retreat recording. It also checks all five preceding
result reels. The shared frame is counted once when combining windows:
the route from 16501 through 21500 covers 5000 Level 6 gameplay frames,
not every intervening menu or transition in the campaign. Only the input,
numeric observations and hashes are distributed. This is not a Level 6
clear, a Level 7 transition, or proof of whole-game timing or sound.
