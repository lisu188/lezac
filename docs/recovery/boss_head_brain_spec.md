# Level-7 Boss Head Routine (`1000:5CB0`)

Follow-up: [continuous original replays](boss_continuous_runtime_2026-09-06.md)
now confirm the shared-clock/motion path and correct the production clock,
sprite indexing and draw order. Subsequent [defeat traces](boss_defeat_runtime_2026-09-06.md)
cover the fatal conversion chain, [small-bomb hits](boss_impact_runtime_2026-09-08.md)
cover surviving-head links, and [largest-bomb traces](boss_mass_runtime_2026-09-08.md)
cover doubled damage and player death/reentry waiting. The
[controlled full-health combat capture](boss_active_combat_runtime_2026-10-01.md)
adds ordinary firing and three input-driven reentries over 800 updates without
reducing head health or planting a bomb. The subsequent
[controlled full-health defeat](boss_extended_combat_runtime_2026-10-01.md)
matches 3,200 updates through fatal conversion, explosion and cleanup.
The [natural single-player campaign](natural_campaign_clear.md#live-head-motion)
now covers the full-health fight through defeat and the final gate, including
14 doubled debits. This is one route, not every mixed-mass interaction.

REA 6.8.0 with Ghidra 12.1.4 decoded all 304 instructions from
`1000:5CB0` through the `RET 2` at `1000:6050` (last byte `6052`).
After undoing the five relocations in this window, all 931 bytes match
`LEZAC.EXE` at file offsets `0x6420..0x67C2` (MZ image base `0x0770`).
The on-disk window SHA-256 is
`06695f4342b3ef5d3107581231efd620bee8ec3a844b442bd6399d289f2bc4fd`.
Reversing all 468 relocations also restores the complete 52,384-byte input.
This byte check is independent of the runtime observations.

The routine is reached from the behavior-6 dispatch at `1000:6555`, identifying
it as the level-7 boss-head update rather than the generic contact scanner used
in older notes. The caller executes `push bp`, so callee `[BP+4]` is the caller
frame pointer. `SS:[caller_bp+4]` is the active actor far pointer; negative
offsets used by `1000:5CB0` are actor-update caller locals.

## Recovered Fields

- Actor word `+0x0E`: packed scan extents; low byte is width and high byte is
  height.
- Caller locals `-0x2E` and `-0x2C`: collision Y/X positions. Subtract the
  signed hotspot at actor offset 20 from visual Y before shifting by three.
- Caller local `-0x2A`: cached tile-map base index.
- Caller locals `-0x22`, `-0x21`, `-0x23`, `-0x24`: top, bottom, left, and
  right collision flags, respectively.
- Caller locals `-0x0E` and `-0x0C`: vertical and horizontal signed velocities,
  loaded from actor words `+0x08` and `+0x06`.
- Caller locals `-0x04`/`-0x06`: selected player's X/Y delta. Locals
  `-0x08`/`-0x0A` initially hold player 2's delta.
- `DS:C204 = 140`: tile-map row stride, not a velocity-integration step.
- `DS:C1E0`: far pointer to the level tile map.
- `DS:78C2`: global tick/state value used by the periodic RNG gate.
- `DS:661E`: overlap count for tile value `0x75`.
- `DS:2072`: last overlapping tile-map index.
- RNG `0920:13A8`: Turbo Pascal `Random(L)`, pinned by
  `--debug-turbo-random`.

## Exact Control Flow

1. Build the tile-map base index:

   ```text
   base = (caller[-0x2E] >> 3) * DS:C204 + (caller[-0x2C] >> 3)
   ```

2. Scan all four edges of the packed width/height rectangle:

   | Edge | Start | Step | Samples | Solid range | Flag |
   | --- | --- | --- | --- | --- | --- |
   | top | `base - stride` | `+1` | width | `1..0x4C` | `-0x22` |
   | bottom | `base + height*stride` | `+1` | width | `1..0x52` | `-0x21` |
   | left | `base - 1` | `+stride` | height | `1..0x4C` | `-0x23` |
   | right | `base + width` | `+stride` | height | `1..0x4C` | `-0x24` |

   The comparisons are inclusive ranges. Values `0x4C` and `0x52` are upper
   bounds, not the only colliding tile values.

3. Before the behavior dispatch, `1000:62F5..6346` computes each active
   player's X/Y delta from the actor. `1000:6500..654D` compares
   `abs(dx) + abs(dy)` and copies player 2's pair into `-0x04`/`-0x06` only
   when player 2 is strictly nearer; ties retain player 1.

4. At `1000:5E59`, divide `DS:78C2` by 29 and enter the stochastic branch only
   when the remainder is zero. Inside that branch:

   - `Random(100) > 70` and an even `DS:78C2` request cursor `0x69` at priority
     4 through the sound latch at `1000:165A`.
   - If caller delta `-0x04 > 0`, set horizontal velocity
     `-0x0C = Random(800) + 150`.
   - Otherwise set horizontal velocity `-0x0C = -150 - Random(800)`.
   - If the bottom collision flag is set, set
     vertical velocity `-0x0E = -300 - Random(1500)`.

5. Clear `DS:661E`, scan every row and every second column, count
   every tile equal to `0x75`, and retain the last matching index in `DS:2072`.
   If the count is nonzero, call `1000:3A56`. The returned/indexed state at
   `DS:[DS:2074 + 0x78D5]` conditionally doubles the count.

6. Compare the count with actor byte `+0x24`. A greater count decrements actor
   byte `+0x02`; the count is then subtracted from actor byte `+0x24`.
   The routine calls `1000:5A75` with selector `0x2F`. Actor byte `+0x02`
   reaching `0xFF` calls `1000:5BCC`.

7. Apply gravity and collision reflection:

   - When the bottom flag is clear, add `0x40` to vertical velocity `-0x0E`.
   - A top collision while velocity is negative, or a bottom collision while
     velocity is positive, replaces vertical velocity with
     `-(velocity / 2)`.
   - The equivalent left/right tests replace horizontal velocity `-0x0C` with
     `-(velocity / 2)`.

## Controlled Head Writeback

The `actor_targets_original` test also runs twelve controlled Level 7
updates through `updateMonsters` with the loaded GRAN head. The reference
starts with the private campaign presentation at tick 22,124, using the
[actor replay](../../tools/audit_level7_actor_pass.py) image and synthetic
stack. Set the loop index at `DS:2082` to 1, start at `1000:7ECB` and stop
at `7EE4` after the return from `6053`. With the original input, the complete
38-byte head at `DS:1BD4` and eight-byte visual at `DS:C24E` agree with
the recorded post-update state.

For each [test case](../../tests/gameplay_api_test.cpp), keep seed
`3DF10481`, replace the clock, velocities, fraction words and visual XY,
and place both player visuals at the listed deltas. Both states are 1
except the waiting player (2). Clear the map planes and place the selected
tile only at the last cell of each marked edge (top, bottom, left, right).
Two instruction replays, with and without execution hooks, agree on the
data segment and target locals. The C++ checks compare both motion records,
the typed head and the final seed.

At clock 18,241 a nearer player 2 reverses the head; an equal distance
retains player 1. With vertical velocity -411 and no floor, gravity gives
-347. Ceiling tile 76 reflects this to +173; tile 77 lets it pass.
`73FD` and `741B` add the carry into **word** coordinates before the
visual writes at `754A` and `7553`. The physical record already wrapped,
but the C++ head previously kept 32768 instead of -32768. Both axes now
wrap in either direction. These limits and the two-player ceiling cases
are controlled inputs, not observations of natural play.

## Defeat Runtime Evidence

The [2026-09-06 continuous defeat replay](boss_defeat_runtime_2026-09-06.md)
confirms fatal HP/life underflow, selector `0x2F` as decoded sprite 46 with
signed hotspot -4, and conversion into moving kind-14 timed bombs. The
`1000:5BCC` argument 1000 is a tile-trigger key passed to `1000:5740`, not
a score award. Four seeded cases cover both shared-clock parities and
visible/offscreen starting positions through complete actor cleanup.

The [2026-09-08 nonfatal replay](boss_impact_runtime_2026-09-08.md) adds four
180-update surviving-head cases. It confirms repeated HP subtraction with
byte wrap and zero-based life loss, continued animation with the signed -4 hotspot,
and link inputs from visual Y rather than collision Y. Both spring endpoints
and orbital anchors use that visual coordinate.

## Remaining Runtime Work

The static branch structure and constants above are pinned, but several
semantic details still need wider live confirmation: all `1000:3A56` mass
cases, other natural routes and two-player combat. The natural motion check
predicts positions and reflections from terrain; it does not sample the
caller's four collision flags directly. Player death/reentry during ordinary
combat has the controlled input-latch coverage linked above.

For lockstep validation, seed original `DS:1AFE` and port `randomSeed_`
identically, hold player/input state constant, and capture the boss position,
both velocities, four collision flags, actor bytes, and RNG seed every frame.
Promote exact trajectory and phase behavior only after those traces match.
