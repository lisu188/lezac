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
retained word 1234h, variant 5 and mass 1.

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

These are deliberately seeded instruction comparisons. They do not prove
that every boundary occurs in normal play, or establish whole-game visual,
audio or timing fidelity.
