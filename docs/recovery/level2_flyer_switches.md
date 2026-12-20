# Two-player Level 2: flying enemy steering and ammunition state

Run `ctest -R '^level2_flyer_switches$' --output-on-failure` in a built test tree.
For a standalone check, use
`python -S -B tools/level2_flyer_switches.py --exe build/lezac_cpp --out build/check-flyer`.
The App starts at the menu with dummy SDL video/audio, production actor storage
and the original assets. No state adapter or RAM file is passed to the App.

## Observation boundary

The reference is a continuation of an archived DOSBox recording of
`tests/routes/two_player_handoff.route`, not four new DOSBox runs. The recording
starts with two players at the menu, seed 305441741. At tick 731 (logic frame
382, CS:7A57), the first Level 2 image and original machine state are inherited.
The private checkpoint archive SHA-256 is
`0ed5bdb44db7c6444c78be8846d40a54e3db9bc04921285bd6697276065acb37`.
The reference runner restored the five original observation call sites in
memory and checked all 43,552 relocated code bytes against the supplied
`LEZAC.EXE` (SHA-256
`7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`).
It executed the 16-bit code with Unicorn 2.1.4. No player, actor, terrain or
random state was injected after restoring the checkpoint.

The archive excludes VGA memory. The initial indexed buffer was reconstructed
from the archived RGB frame and DAC, using the original 8x8 bitmap at linear
16FE4 for the heart: palette entries 40 and 235 initially agree, but only 235
gives the correct animated red pixel. A control replay of the archived inputs
matched all 201 subsequent unmasked RGB frames (732..932, combined SHA-256
`7f30e0b81e7c0305c9ee7eaae2ce8fd5d54d56a353989dc31f33b6fda3e96954`)
and all 808 terrain planes at presentation and post-update. At 404 DS samples
the only byte differences were sound-interrupt state at 78C0, 799E, 79A0,
79A1, 79A2 and 79C4. The reference does not model asynchronous sound IRQs.

Inputs after the checkpoint change the original key bank at 7A13. The original
DOS time samples run through tick 919, then advance at the route's 40,800 us
step. The trace observes 7A57, 7EEA and 8283 (presentation, after non-players,
post-update). A medium bomb opens a passage; staggered jumps in the
two key banks distinguish the target choices. All four routes overlap. The
1,240 frame comparisons include four instances of the inherited first frame.
Nothing here establishes complete campaign, live keyboard, audio or wall-clock
equivalence.

## Decision checks

The first flyer has period 13, speed 270 and radius 61. The observer read the
signed deltas on the stack and the original branch addresses 710D (pursue)
or 712B (random). Distances are `|dx| + |dy|` before motion. The App checks
the resulting signed velocities after terrain response as well as the raw
actor bytes, not just the nearest player's coordinates.

| Route | Tick 986 | Tick 999 | Tick 1012 |
| --- | --- | --- | --- |
| p1-p2-p1 | 58/67: P1 | 54/49: P2 | 37/50: P1 |
| p2-p1-p2 | 65/60: P2 | 40/56: P1 | 52/37: P2 |
| at-radius | 61/67: random | 56/66: P1 | 68/55: P2 |
| tie | 58/67: P1 | 54/54: P1 | 37/42: P1 |

At the tie, the flyer was at (554,360), P1 at (516,344) and P2 at (514,346).
The original picked (-38,-16), not (-40,-14). At exactly the radius it used
two random draws instead of pursuing.

## Shared HUD words

A visible frame can match even when a value consumed later in the tick is
wrong. On active dirty panels, 7C65 reads the live player HUD origin, 3346
sets DS:2072, and 3163/3169 write the digit source (DS:2074) then decrement the
destination by nine. The count is clamped to 99 after sampling its low byte.
These values survive to 7EEA on all four routes, then player code overwrites them:

| Tick | Change | DS:2072 | DS:2074 |
| --- | --- | --- | --- |
| 731 | Both panels initialized, P2 last (99) | E4A3 | 9FF4 |
| 857 | P1 changed weapon (20) | E3EF | 9E34 |
| 874 | P1 used a charge (19) | E3EF | 9DF4 |

The App trace exposes the destination in the physical actor sidecar. Ordered
source/destination writes are tested separately by `hud_scratch` and the
owner wiring by `ammo_hud_app_original`. Reference digests are computed from
the original images and data: full actor storage including inactive tails,
tile then word planes, [logic frame, RNG, P1 score, P2 score], and the live
monster/debris/collapse tables. No RAM images or proprietary fixture bytes
are needed in the test tree.
