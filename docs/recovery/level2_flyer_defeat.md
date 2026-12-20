# Level 2: one-tick flyer outcomes

Run `ctest -R '^(level2_flyer_defeat|natural_explosion_guard)$' --output-on-failure`
in a test build, or run the App comparisons directly:

```sh
SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy python -S -B tools/level2_flyer_defeat.py --exe build/lezac_cpp --out build/check-defeat
```

## Input and result

All three two-player routes share the [approach](level2_flyer_switches.md)
and one extra P1 shot at tick 983. Input tick numbers denote the event, not
the first visible change. The normal App starts at the menu with original
assets and a route, without a saved state or actor adapter.

| Route | Next P1 shot | P2 shot | Last tick | Result |
| --- | ---: | ---: | ---: | --- |
| flyer-survives | 1080 | none | 1250 | The flyer retains four health. |
| flyer-fades | 1081 | 1157 | 1250 | No reward. The fade ends at 1234. |
| flyer-reward | 1081 | 1156 | 1410 | A present appears and expires without collection. |

These are alternative control sequences, not a claim that a particular
key always produces a particular drop. The two fatal runs agree through
the kill. At the end of the non-player pass at 1147 the stored health byte
is 1 (two health), the displayed zero-based sprite is 42 and the animation
clock has rewound to 254. At 1148 the same slot becomes kind 12, behavior
2. Its health byte stays 1; the typed HP is zero. The first spawner's
available count changes from 0 to 1. The source, motion, animation data
and inactive tails are part of the physical comparison.

The countdown starts at byte 25 and decrements on odd logic ticks. For
this entry phase that is 50 updates: at 1198 presentation the byte and
the remaining update count are both 1. After the actor pass, the original
scratch byte DS:79A3 was 35 in the fade route and 51 in the reward route.
Those values were read at 7EEA in the 16-bit continuation, not inferred
from the post-update scratch byte overwritten by player code.

The first outcome retains C++ order 14 through a kind-0 fade with timer
18, then compacts the walker into the vacated slot. The second keeps
order 14 as kind 19 with timer 100 and initial vertical velocity -200.
At 1398 it becomes a fade starting on zero-based sprite 73, not the
immediate fade's sprite 68. The change is displayed at 1399. The original
has physical slots, not the C++ logical order number.

## Reference boundaries

Each route has two original references. A fresh silent DOSBox run from
startup with controlled initial RNG and normalized controls covered
presentation and post-update. The [recorder placement and raw banks](level2_weapon_phases.md#two-player-blast-recordings)
are unchanged. `tools/audit_level2_blast_capture.py` checks the pinned
private ZIPs, recomputes RGB and physical digests, and needs no C++ output.
The CTest itself launches only the port (`fresh_dosbox=0`).

A separate [calibrated 16-bit continuation](level2_flyer_switches.md#observation-boundary)
covers the intermediate non-player phase as well. At all three phases the
original live projection includes both spawners (bytes 9, 10 and 27 of
each 30-byte record) and the existing walker, flyer, collapse and debris
tables. The test compares typed conversions against physical slots; full
actor digests guard the raw data independently. Across overlapping routes
this is 1,720 full 320x200 frames, 3,440 DOSBox boundaries and 5,160
three-phase samples. It covers 300 corpse and 600 reward observations.
This does not prove direct player contact, every death or drop, audio IRQ
timing, physical input or whole-game equivalence.

## Original code

REA 6.8 and Ghidra 12.1.4 in WSL decoded 216 instructions from the
supplied EXE (`7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`).
CS is 1000; end offsets are exclusive. The loaded bytes matched the MZ
image at segment 1000. Reversing the listed fixups at 7672, 767C, 7736
and 7742 within the windows gave the following on-disk hashes. The
full 52,384-byte original also round-tripped across all 468 MZ fixups.
This is loader verification, not a byte-identical C++ executable.

| Path | IP | Instructions | File SHA-256 |
| --- | --- | ---: | --- |
| hit-check | 741E..745B | 20 | `a1e2c39eed78157224c176fc676ace1b65f2667dc69f748e276b7e83ad538d1f` |
| impact | 745B..74BB | 36 | `f1873752fad536080f966c5b5b3175467e8873d06fb31a4dee93ba07d0b976ee` |
| fatal | 74BB..74FF | 20 | `3e0b533301d98cf8aa4bead8c3ca43970b83de93ad1e3aaca26933e08584bc9f` |
| survive | 74FF..7517 | 9 | `1d3c3624ccbe1fc2b72a33aaf765b4ccdbaaf7bde47146bfe881b29005f7a5de` |
| fade | 760D..766D | 35 | `121e426ae2987b461e6946e4645c757fb08408398eff73269a21bab10e611b3b` |
| roll | 766D..7698 | 13 | `8345ded3d734d94506e440696f354582da4de91e12b71117892ca402d6eea68b` |
| reward | 769A..76F4 | 30 | `64be33f25e12e35555307c48bf43d177336fe3580f4db01b2102e0fa08e0bf4b` |
| particles | 76F4..777F | 53 | `055c9fb605312306114256be8732406c413b79d301f84f9f67a691c24a31f999` |

Ghidra had no listing instruction at 7698. The two file bytes `EB 1A`
are excluded: 7693 branches to 769A and 7695 jumps to 760D. They are
not counted as decoded instructions.
