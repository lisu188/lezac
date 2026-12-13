# Physical player pickups and trigger records

The [actor window](actor_terrain_window_20261213.md) saves the origin, not
the objects that will be collected. The player reads the map again at each
of four offsets. The first is origin + stride + 1; the next three add 1,
add stride and subtract 1, all as 16-bit words. Marker positions use the
motion locals at this point, which may have changed since the scan.

At width 60, (468, 0) visits 59, 60, 120 and 119. A clipped lookup would
miss 60 and 120. With glyphs 103, 104, 111, 113 and words 0, 0x8002,
0x8001, 3 respectively, the original awards 7,150 points, constructs
four actors in that order and leaves glyphs 0, 255, 255, 0. The score
wraps from 0xfffffff0 to 0x1bde. A second sweep starts at 65535, so its
next cell is zero. The doubled word address wraps independently.

## LIVELS.SCH trigger rows

After the 30-byte spawner and 7-byte portal tables, each trigger row is
14 bytes. The first three little-endian words are an inclusive lower
bound, upper bound and trigger key. Four source glyphs follow, then the
four corresponding replacements. The loaded table starts at DS:77CE.

- 5740..57B0 masks the input key to 15 bits, requests sound with the
  score cursor saved, then selects the **last** matching row.
- 57B9..586E visits cells 1 through DS:78BA inclusive. The count is 1980
  for level 1; the last read can therefore reach decoder tail data.
  Compare the low 15 bits of each map word to the bounds. Skip zero
  sources and read the glyph again after each substitution.
- 6D29..6D4D invokes this helper on glyph 114 *before* calling 5AFD.
  A rule can turn the triggering object into another pickup or create
  a pickup later in the same scan. The mixed controls use duplicate keys
  and chained substitutions to distinguish the order. The duplicate
  key rows are synthetic, not an assertion about the shipped tables.

## Shared consumer

The player and kind-4 monsters use the same 5AFD operation. Each visit
resets scratch glyph, sprite result and seed flag, including misses.
DS:0002 and DS:001A contain the 12 score and sprite words respectively.
The consumer adds the score to DS:2074. Monsters also add the sprite;
the player instead uses that sprite to create a pickup effect. The
player writes the signed effect offsets to DS:78D2/78D4 and retains
the high-sound flag at DS:79AB. Unprotected words clear before the
object byte. Protected words stay unchanged; the glyph becomes 255.

## Reproduce

Run the App from the repository root with a built executable. The optional
second step uses the existing WSL Unicorn 2.1.4 recovery environment.

```sh
SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy build/lezac_cpp --debug-player-pickup-window /tmp/player-pickups.bin
python3 -B tools/audit_player_pickups.py --actual /tmp/player-pickups.bin
ctest --test-dir build -R '^(player_pickup_window_app|pickup_post_init_original|monster_object_consume_original)$'
```

The audit checks the original executable and mapped engine, restores
the shipped points and sprite tables over the motion producer's synthetic
values, and executes the original continuously from 655B. Both players
use behavior zero at this boundary (61FC). The 2,048 single-glyph cases
stop at 6E42, before pending bonuses. Eleven mixed cases run to 732C
and compare against the App player update after the terrain read.
The projection includes score, objective count, RNG, scratch and cursor
values, debris count, object and word changes, plus effect positions,
vertical speeds, kinds, timers and sprite IDs. The 83,485 bytes hash to
`6aeb725d81da6bf8c64c3eb3c9bcdbecc497d4d483d7afa404205523130d3e74`.

The controls use separate object and word segments. They do not prove
every heap alias, visible sprite pixel, physical input or timing. The
campaign and full-frame comparisons are independent tests.
