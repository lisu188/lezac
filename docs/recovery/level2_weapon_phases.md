# Two-player weapon switching, expiry and reentry

Run `ctest -R '^level2_(weapon_phases|flyer_switches)$' --output-on-failure`
in a test build, or run the thirteen weapon cases alone:

```sh
SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy python -S -B tools/level2_weapon_phases.py --exe build/lezac_cpp --out build/check-weapons
```

The App starts at its menu and gets the original assets and a key sequence,
not a saved game or an injected actor table. All thirteen references use the
[same tick 731 checkpoint and calibration](level2_flyer_switches.md#observation-boundary):
a DOSBox capture followed by 16-bit execution with Unicorn 2.1.4. The thirteen
overlapping routes give 3,114 complete RGB comparisons (thirteen inherited
first images) and 9,342 gameplay observations at 7A57, 7EEA and 8283. Five
also have independent DOSBox runs from startup, described below. Neither
method tests physical keys, real-time pacing, sound interrupts, arbitrary
input sequences or whole-game equivalence.

## Two-player blast recordings

The original EXE ran under DOSBox 0.74-3 with silent output, the controlled
initial RNG and normalized controls. There were no gameplay-state injections.
Each run traversed Level 1, results and the Level 2 handoff. The compared
windows start at tick 731. `burst-center`, `burst-offset`, `burst-late` and
`dual-key` end at 1002; `switch-reentry` ends at 1140. In total these are
1,498 full RGB frames and 2,996 presentation/post-update samples. Shared
prefixes are counted per route. The middle phase (7EEA) is still supported
by the 16-bit continuation, not a third DOSBox observation. Simultaneous
and staggered expiry do not prove that one blast can set off another bomb.

The ordinary test reads the pinned hashes, not the private archives.
`fresh_dosbox=0` means that the test itself does not launch DOSBox.
To recompute the additional hashes from the private backups without the port:

```sh
python -S -B tools/audit_level2_blast_capture.py /path/to/route/private-original.zip
```

The auditor authenticates each whole archive before parsing it and checks
the route, EXE, observer, recorder placement and frame sequence. Its
`boundary_actors` digest covers 1,612 bytes per sample, including retired
records, visuals and links. The `damage` digest covers DS:2076..2077 and
207E..2081 followed by the 21,560 bytes of flame, debris, collapse and
mass storage in [data-segment order](natural_explosion_playback.md).
The recorder reserves 0600 paragraphs. In all 2,996 samples, inactive
slot 828 at DS:4428..442D was zero, unlike the six bytes of recorder
residue in the older checkpoint. The comparison includes those bytes
and rejects a live slot 828. It does not edit the older recording.

The replay also compares typed bombs and transient animations with
physical actor and sprite records at all three phases, including the
signed animation direction. Across the thirteen routes this checks
7,047 bomb and 18,662 transient observations. The five DOSBox runs
account for 11,378 transient observations at the two sampled boundaries.

## Ordering

The old port incremented both counters before non-player actors. The original
selects a counter through DS:79BC (61CC or 6239) during a player's own update.
At 6813, holding both horizontal directions clears local motion input and
increments that byte. Release with a count of at least five requests sound,
marks the HUD icon dirty and looks for ammunition before firing. 68BD clears
the counter on release. The actor pass and the other player's turn must not
perform this work early. REA 6.8.0 with Ghidra 12.1.4 in WSL decoded these
complete windows against the supplied EXE; the exclusive ends and hashes
refer to the original code bytes, not a C++ binary match:

| CS:IP (CS 1000) | Instructions | SHA-256 |
| --- | ---: | --- |
| 61CC..61DA | 5 | `6fa84d543189748b82922c732c17924728f4b581b4efbaff402f084dcb2c47b7` |
| 6239..6245 | 4 | `7be6ac49ae9a684bd955f25f243b999815afee135435b45b79df942cbcff2262` |
| 6813..68EC | 72 | `6d0cd1631a39977ba3e59ecee77357bede7eb773c70e57d21e1101871a30fdf5` |
| 6B27..6C00 | 80 | `13a147a6f0d9eae634cda0d1f73e2cb3063a884ad68c527f18a4bfa9f776acc3` |
| 6C00..6CB8 | 71 | `56a33471b834656500fce95a157d929c9f67505572395fa22b4dc05a656f58ee` |
| 75A7..766D | 70 | `e7b6054a082e90ede3db62e98695140804ae91891563056b2d84f20bd0b2a8d2` |

## Counterexamples

- Jump and down normally cancel each other at 68C5. With both horizontal
  directions held, the jump at 6837 skips that cancellation. The jump input
  survives to 6B2D and the down input still suppresses idle at 6B71. For
  both players, P1 alone, P2 alone and neither holding the horizontal chord,
  tick 743 velocities are respectively (-848,-848), (-848,0), (0,-848),
  (0,0). The previous model missed 28 frames (744..771) in each of the
  first three cases.
- At tick 743, both counters are zero at 7EEA and one at 8283. Four ticks do
  not switch; five do. If both release and fire together at tick 748, both
  select medium, but only P1 spends a charge. Firing before release uses the
  previous type. Bomb owner checks are inferred from the firing inputs, order
  and inventory debits, not a separate native owner field.
- In the wall cases, P1 launches a medium bomb and P2 a small one. For the
  centered and offset placements both expire at 932. Delaying P2 by two
  ticks leaves two ticks on its fuse at 932, with 12 live flames. At 934
  that bomb expires and 20 flames are live. This is not a general rule for
  every blast interaction.
- In `switch-reentry`, 45 P1 shots and the switch chord leave both counters
  at five on tick 1014. Releasing P1 while inactive must not cycle yet.
  P1 cycles on reentry at 1081. P2 resumes at six on 1089 and cycles on 1093.
  Before the fix, ticks 1043 through 1082 each differed in 130 pixels inside
  the P1 icon and digits (x=120..136, y=164..189 on the 320x200 frame).

## Fragment allocation

The `burst-center` replay also exercises the next ordinary fragment ID from
`LIVELS.SCH`. At tick 972, both 7A57 and 7EEA still have two `0x8016`
words at zero-based cells 4760 and 4761 (x=60 and 61, y=47). At 8283 they
are `0xc01e` and `0xc01f`, including the damage bit. DS:78C4 advances from
`0x401e` to `0x4020`, DS:78C6 stays at 393 and DS:78C8 increases from zero
to two. These are checkpoints in the original continuation described above,
not a claim that every destruction path allocates IDs this way.

Two independent code windows show why the first embedded word is a cursor,
not a count of all high words. In the first window 3F7F reads DS:78C4,
3F8E stores the word through ES:DI and 3F91 increments DS:78C4. In the
second, 4FFF reads the cursor, 5002 stores it and 5025 increments it;
5005 separately increments DS:78C8. REA/Ghidra byte checks use the same
CS and exclusive-end convention as above:

| CS:IP (CS 1000) | Instructions | SHA-256 |
| --- | ---: | --- |
| 3F6F..3F95 | 12 | `df3761fb2ec3a49e337e79a6ce5ae434523e359d08a7cc8da7792d9bf3e283bf` |
| 4FF6..5029 | 17 | `1f0afd4ed5c45c259956eb1037f52242f658bcf92e5e969a0823dd23e96d2ebb` |

## Digests

`level2_pair_replay.py` also applies the original actor, terrain, RNG, score,
live table and RGB checks to both suites. For the weapon hash, append in
tick, phase, then P1/P2 order: four count bytes at DS:1B6C/1B70, selection
at 1B74/1B75 minus one, counter at 79B0/79B1 and fire latch at 1B7B/1B80.
For the flame hash, append the compact JSON array of nine fields from
`flame_state_projection.native_flames` at each phase, including empty arrays.
The thirteen weapon cases cover 10,900 live row observations. That projection
omits bytes +2..3 and inactive flame slots; the five recorded routes also
check them in the raw damage digest at the two boundaries above. Unrelated
memory is not compared. Expected digests come from the original recordings.
The compressed snapshots remain private.
