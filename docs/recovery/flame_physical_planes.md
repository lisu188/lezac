# Flame movement across physical map boundaries

The pass at 1000:45FA..492E uses a segment-relative cell, not a checked
(x, y) map coordinate. At 4679 the low word of the movement sum becomes the
target. The tile at 4688 and the old glyph at 46EE use that full 16-bit
index. The separate word access at 4724 doubles the index in a 16-bit
register. Damage seeding at 4751 receives the **original** target, including
its high bit. Expiry at 490D reads the current cell, which need not be the
source of this step.

The earlier C++ loop fabricated a solid tile with no word past the end of
the level and discarded out-of-bounds stamps. It failed 28 of 32 controlled
cases; the four ordinary interior controls agreed. The production loop now
uses the same physical map allocation and damage seeder as falling fragments.
For a chain tile it keeps the original tile code for movement, but reads the
word again after the chain writes, as at 46DA and 472C.

## Chains on damaged tiles

The original compares the target word with 7FFFh at 469F. A larger word
leaves the incoming flame in place, writes FFh to the tile at 46AF, and
starts a selector-1 explosion at 46D7. It does **not** clear the word.
Movement still tests the saved tile code (66h). Damage instead uses the
word read at 472C, after the write and the explosion call.

On the test heap, tile 63536 is the low byte of its own word. A write of
FFh turns 8066h into 80FFh and C066h into C0FFh. The old and new tags
identify different live records. Using the earlier word can give the same
map and flame count but send the impulse to a different record.

The 40 additional rows use three live records per case. Twenty select
collapse slots 1..3 and twenty select debris slots 200..202. Of these,
16 use the shared byte. The other 24 include duplicate tags and unrelated
newer records. The rightward case selects the middle record. With ray
velocity (79, 0), mass 3 and incoming (-40, 13), the original stores
(-14, 10) for collapse weight 11 or (49, 3) for debris weight 1.
Diagonal impacts exercise signed word overflow in the collapse blend.
Ten upward cases retire the incoming flame after starting the eight rays.

REA 6.8.0 with Ghidra 12.1.4 on WSL matched all 1,300 bytes of 467
instructions at 1000:403B..4149 and 452A..492E, accounting for 13 MZ
relocations there. The 76 bytes at 468E..46D9 have SHA-256
`290d5d621a2195afbbc5856e88988c0cd5e8831a03f6a28732a750ab8dfb0ba1`.
This static check is separate from the CPU execution below.

## Reproduction

The optional [capture program](../../tools/capture_original_flame_planes.py)
uses the pinned MZ loader and instruction observer in
[OriginalUpdater](../../tools/capture_original_debris_wrap.py). With Unicorn
2.1.4 installed in an analysis environment:

```sh
python3 -B tools/capture_original_flame_planes.py --verify
ctest --test-dir build --output-on-failure -R '^flame_physical_planes_original$'
```

The capture relocates the supplied 52,384-byte LEZAC.EXE (SHA-256
`7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`).
Each case starts a fresh CPU at 1000:45FA and stops at 1000:492F before
the debris pass. The original integrator, chain constructor, seeder and
retirement routines execute without code patches or call substitutions.
The compiled test needs neither Unicorn nor private snapshots.

Each [row](../../tests/gameplay/flame_planes_original.txt) gives the case
name, start cell, X and Y step, target byte and word, timer, flame glyph,
original source byte, then two 64-bit FNV-1a digests. Both sides seed a
blank 60 by 33 map, with the word view 2,000 bytes after the tile view.
The source byte, target byte and target word are written in that order.
The step components multiply velocities of 79 and fractions of 100, with
retained word 1234h and variant 5. The first 32 cases use mass 1.
The 40 flagged cases append the incoming flame mass and expected final
shared cursor (DS:2074) in decimal, then the **initial** three records
as hex bytes in ascending slot order. The C++ replay loads those bytes
directly, without choosing the expected matching record.

- The first digest covers the entire 65,536-byte object view followed by
  the entire 65,536-byte word view, including overlapping bytes.
- The second covers three little-endian live counts (flames, debris and
  collapses), the 11-byte flame records with one mass byte each, then
  the 11-byte fragment and 15-byte collapse records in slot order.
  A lone retired flame is checked through its retained first slot.

For example, the fragment at 8002h must flag word 2 while retaining 8002h
in its record. At cell 63536 the target object byte and low byte of its own
word are the same physical byte. Neither case can be modeled by clipping
the cell to the visible map.

The 72-row LF fixture has SHA-256
`59530c25d82e1dbd16e599a083018bfbc3905f35b668e4dad164d55972048618`.
These are deliberately seeded instruction comparisons. They do not prove
that every boundary occurs in normal play, or establish whole-game visual,
audio or timing fidelity.

## Impacts on loaded spawners

When both searches at 3A7E and 3B18 miss, DS:2074 retains the flagged word.
The flame pass uses that value without the fragment helper's 4E20 bias.
The two byte stores start at `6617h + 15 * word` for collapse or
`2097h + 11 * word` for debris, modulo 65536. Collapse weight comes from
eight bytes beyond the first store, which can be in a different record.

The spawner loop indexes 30-byte records from DS:74A8 starting at one.
Source 1 therefore starts at DS:74C6, immediately after 250 collapse
records. Its first 15 bytes overlap the extra retained collapse record
used by standalone memory probes. The live game routes reads and writes
to loaded rows, updates their counter projections immediately, and reads
the constructor arguments from the same row as the countdown. This does
not change the level template. An unbound probe still has its original
251st collapse slot.

Three examples with a right-moving flame, mass 1 and incoming phase 0:

- F062h writes 39 and 0 at DS:74CD..74CE. The second byte disables
  source 1. Its countdown reaches zero without creating an actor or
  drawing random numbers for that source.
- D91Eh changes the countdown to 39 and the reset byte to zero. The
  next spawner pass decrements 39 to 38 rather than spawning.
- F064h changes source 1's animation delay to 39 and source 2's low X
  byte to zero. Both still spawn, but the actor and visual bytes differ.

The [separate capture](../../tools/capture_original_flame_spawners.py)
runs from 45FA to 492F and then 7A57 to 7C3D with the same data segment and a fresh
spawner stack. These are two controlled calls, not consecutive frames.
The input duplicates the Level 1 source with countdown 1 and uses the
shipped descriptor table and seed 12345678h. The 130 full-bank cases
exhaust the flagged words whose two-byte destination intersects eight
rows; 14 more use one or two sources, including six chain stamps and
two out-of-bank controls. Eight sources are a capacity test, not a
shipped level. The generator checks both write addresses and compares
14 registers and all 1 MiB of guest memory with and without the extra
write observer. It does not publish guest memory.

A left-moving impact on C1D6h writes the high byte of source Y at
DS:74C9. For tiles 67h and 66h the two added controls give signed visual
Y values -9816 and -15704. The visual bytes alone cannot detect an unsigned
C++ position. The original actor entry (6053 through 62C5) sign-extends
actor +14h and subtracts it from Y in a word register, so the kind-1
collision coordinates are -9822 and -15710. The replay checks this
projection before motion. Separate controlled source words include
X=FFFFh (-1) and Y=8000h (32762 after subtracting 6). No shipped source
has to wrap in this way.

Each [fixture row](../../tests/gameplay/flame_spawners_original.txt) gives
the hexadecimal tag, decimal source count, target tile, X/Y velocity, mass,
incoming phase and final actor count, then hexadecimal RNG state and four
FNV-1a digests. The digests cover all loaded spawner bytes after impact
and after spawning, then all active 38-byte enemy and 8-byte visual rows
in slot order. The C++ replay also checks the shared cursor and live
counter projections. This does not establish natural reachability, behavior
for arbitrary corrupted monster kinds, or persistence of unloaded rows.

```sh
python3 -B tools/capture_original_flame_spawners.py --verify
ctest --test-dir build --output-on-failure -R '^(flame_spawners_original|damage_lane_memory_unit)$'
```

The 144-row LF fixture has SHA-256
`86abb997978bcf38bd8862d29608b2d6336cd5e40c801b61a83a5ac34f6fb320`.
