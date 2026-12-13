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
