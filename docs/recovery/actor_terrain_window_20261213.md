# Physical actor terrain window

This connects the object scan and edge rules described in
[actor contact](actor_contact_20261018.md) and
[actor tile flags](actor_tile_flags_20261019.md) to the App. It also unifies
the two variants of the [damage query](player_terrain_scratch_20261106.md).

## Runtime behavior

- `655B..65A2` saves the origin in `BP-42` and copies four rows into
  `DS:2048..2057`. X plus four wraps before the logical shift. The row,
  column and every resulting cell use 16-bit offsets, not map bounds.
- Movement uses this cached window. Ordinary actors test pairs, kind 13
  tests single cells, and the player step flags distinguish a lower-only
  obstruction. The motion prefix receives the same four bottom cells.
- Kind 4 tests cells at origin plus stride, then stride plus one further.
  Each glyph has a byte offset but its corresponding word uses a separately
  wrapped doubled offset. An unflagged word clears before the glyph;
  a flagged word stays intact and the glyph becomes 255.
- `6F90` and `7439` pass the saved origin to `56B6`. This is a fresh
  top-left, top-right, bottom-right, bottom-left read of the current plane,
  not a second coordinate calculation or a reuse of cached glyphs.
  Monsters take one for any solid cell; players take two for each solid
  top cell. Both take two per flame. Only players run the impulse lookup.

At width 60, position (468, 0) produces first inner cell 59. The right
column uses cells 60 and 120, not empty space. A flame and solid there
give delta -3 and last flame 60. At (468, 8), a right edge across the row
boundary changes horizontal velocity from 513 to -256. The old App failed
the new comparison at cursor 59.

## Reproduction

In the WSL recovery environment with the pinned Unicorn 2.1.4 library:

```sh
python3 -B tools/audit_actor_terrain.py
ctest --test-dir build -R '^monster_tile_damage_original$' --output-on-failure
```

The audit verifies the original executable and mapped engine, then runs the
relocated original at `1000:655B`. Fourteen seeded behavior-4 runs continue
to (but do not execute) `7517`, without injecting intermediate state. The
App uses allocated physical monster records with the legacy adapter off.
The comparison covers cached bytes, flags, final collision coordinates,
velocity, fractional carry, health, shared cursor, last flame, damage and
body-damage unit. Two runs additionally verify both orderings of a protected
and an unprotected pickup at cells 32708 and 32769. Each makes one pickup
sound request; the other twelve make none. The earlier 1,312-case original
test still checks zero requests from tile damage.

The mask sweep uses position (116, 8736), whose first inner cell is 65535.
For each of 16 positions, all 256 glyphs run with other cells zero. The
ordinary behavior-zero path stops at `6737`, then kind 13 behavior two at
`7018`. Bit order is top, bottom, left, right, then the two player step
bits where applicable. SHA-256 of the 8,192 bytes:
`f293ac13e2b35968860f899bd57d101f22b82ebdd4b1bea79159e069a88a20ed`.

The synthetic inputs are not a claim about natural frequency. They use
a zero object base offset, not arbitrary segmented pointers.
The comparisons do not establish all physical aliases, arbitrary two-player
play, timer scheduling or whole-game equivalence. No executable images,
full memory snapshots or screenshots are part of the patch.

## Movement replay boundary

The separate `nonplayer_motion_app_original` fixture supplies deltas at
`7018`, after target selection. In 66 of the 4,230 admitted rows the
inactive slot's (6000, 0) beats that supplied delta in a one-player game.
The replay checks that single-player decision first, then places a second
live player at the same position for just those rows. It verifies all
4,230 selected inputs before comparing the original motion outputs,
including the 30 divide faults. Gameplay target selection is unchanged.

## Wrapped walker impact and reward

Run the audit above and
`ctest --test-dir build -R '^monster_bomb_(kill_live|fallen_collector)$' --output-on-failure`.
The two App cases place the same item in a 12-column synthetic room and
seed a moving walker at (80,16). The flame positions in `walker_steps`
are inputs from that C++ room, **not** an original flame capture. The
audit carries position, velocity, fractions and the raw health byte across
13 separate original executions from `1000:655B` up to `7517`. It resets
the other locals and animation inputs each time. The tagged descriptors
identify the selected one-based sprite, not the original pointer value.

At clock 13 the inner scan starts at cell 35 and finds a flame at 36.
At clock 14 it starts at 36 and finds one at 49. Both hits take two;
the raw health byte goes from 3 to 1, then the signed sum goes negative.
The actor still moves right at 256 units, ends at (93,16) and selects
descriptor 49 (file sprite 48). The fatal write sets kind 12, behavior 2
and timer 25. On an even clock this leaves 49 more updates. The previous
expectation of sprite 47 after 14 updates predated linear terrain sampling.

The App checks all 13 input windows and resulting movement and health,
then the timer, the stored sprite, RNG and delayed reward. These are two
C++ collection controls. At (0,0) the player starts the death animation
at clock 42 but is still in global state 1 at 64. In the positive case an
enclosed space below the route keeps the collector alive. Both cases
explicitly move the player onto the reward at clock 63. At 64 both latch
the present, draw a velocity and convert the same slot to a kind-11 marker.
Only the living player gains 2,000 points and triggers the pickup sound request.
See [shared reward contacts](actor_player_contact_signed_word_2026-10-06.md#shared-reward-contacts)
for the original state gates. No natural-route, reward-trajectory or visual claim follows.
