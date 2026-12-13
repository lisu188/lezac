# GRAN.MST resource layout

The shipped Level 7 group is 399 bytes (SHA-256
`3f0cf17706d557ca863d6e39bfa6641fba777a88815ba3f0a22e5ac89e0e39e2`).
The seven 57-byte blocks in the original JSON export preserve bytes. They
are **not** seven independently decodable actors. Concatenate the blocks
before parsing. Both resource-loading paths retain that lossless format.

The [Ghidra loader notes](../GHIDRA_NOTES.md) identify the level gate at
`1000:2E78` and the file reader at `1000:08A5`. The latter reads the following
sections in order. All offsets are decimal and zero-based.

| Start | Size | Meaning |
| ---: | ---: | --- |
| 0 | 1 | Actor count N = 7 |
| 1 | 266 | N records of 38 bytes; byte 1 within each record selects a visual |
| 267 | 7 | N one-based sprite descriptors in visual order |
| 274 | 28 | N pairs of signed little-endian 16-bit offsets (dx, dy) in visual order |
| 302 | 1 | Motion-link count M = 6 |
| 303 | 96 | M records of 16 bytes; first two bytes select target and self visuals |

The length is `2 + 43*N + 16*M`. The [resource decoder](../../src/resources/gran_layout.hpp)
reads both counts and checks that every byte is consumed. The gameplay
entry point additionally requires the shipped shape. Visual slots must form
a permutation; the reader never sorts the actor records.

| Actor index | Visual index | Sprite | dx | dy | Position at (100, 100) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 (head) | 4 | 40 | 0 | 0 | (100, 100) |
| 1 | 5 | 42 | -8 | 18 | (92, 118) |
| 2 | 6 | 43 | 39 | 17 | (139, 117) |
| 3 | 3 | 45 | -12 | 16 | (88, 116) |
| 4 | 2 | 45 | -7 | 10 | (93, 110) |
| 5 | 1 | 46 | 42 | 4 | (142, 104) |
| 6 | 0 | 46 | 38 | 10 | (138, 110) |

All six file links target visual 4. With two existing player visuals, this
becomes runtime slot 6. The [gameplay loader](../../src/gameplay/gran_group.hpp)
applies this rebase when appending the group, not while decoding the resource.
Actor and link rows stay byte-preserving so that fields not yet understood
are not silently zeroed or interpreted.

Run `ctest --test-dir build -R '^gran_group_original$' --output-on-failure`
to check the shipped mapping, truncations, incorrect counts, signed extrema,
and complete actor/visual/link storage against 24 original loader cases.
This tests loader behavior, not every field's meaning or game-wide fidelity.

## Motion links

The [gameplay decoder](../../src/gameplay/boss_motion_link.hpp) reads each
16-byte link after rebasing. Byte offsets are decimal. Word fields are
signed and little-endian. The original loop at `1000:432A..4529` computes
the following outputs before actor motion:

| Offset | Spring (mode other than FF hex) | Orbit (mode FF hex) |
| --- | --- | --- |
| 0, 1 | Target, self visual | Target, self (not read for motion) |
| 2, 3 | Gain, mode | Phase increment, mode |
| 4, 5 | Unused by this branch | Unsigned radii X, Y |
| 6 | Unchanged | Phase, advanced modulo 128 before sampling |
| 7, 9 | X and Y offset words | X and Y offset words |
| 11, 13 | Output velocity adjustments | Output coordinates |
| 15 | Signed Y bias after multiplication | Unused by this branch |

Springs multiply (target minus self plus offset) by the gain. For an orbit,
add the offset to the target, then add a truncated wave product on each
axis. X takes the sample 32 phases ahead of Y. Both products use the
[Pascal startup table](../../src/core/scaled_sine.hpp), not host trigonometry.
The outputs retain the low word. The shared pattern renderer uses radius 8.

The original `1000:2714..2767` initializer fills DS:7BDA with 128 Real48
samples (768 bytes, SHA-256
`466aea5bff071d610e66710d74d2ddecc79853ece03a4ae038113e83609e72d8`).
For each nonzero sample, restore the hidden bit in the 40-bit significand,
shift left by the exponent byte minus 119 and apply the sign. This gives
the exact sample times 2^49. Integer division after multiplication agrees
with the original Real48 routine for this table and every byte radius.
This shortcut is not a general Pascal floating-point implementation.

All four shipped orbits have radii (1, 7). The peak magnitude is less than
one, so X always truncates to zero. This explains the vertical-only motion
in the lockstep capture. It does **not** make byte 4 unused: at updated
phase 0, radius 2 gives X displacement 1 and radius 255 gives 254.

### Validation

- `ctest --test-dir build -R '^(boss_links_(unit|original)|boss_lockstep_evidence|pattern_fill_unit)$'`
  checks the complete radius sweep, the gameplay class against 1684 link
  rows in 1410 successful original calls, the four shipped orbits over 512
  phases and all 6400 pattern step combinations. The three stack errors
  stay in the [instruction tests](boss_links_20261018.md), not the gameplay class.
- On Linux with the pinned Unicorn 2.1.4 runtime,
  `python3 -B tools/audit_gran_orbit.py` regenerates the sweep using the
  original initializer and 2048 calls to the unchanged link loop. Each call
  uses 16 orbit links, an anchor at zero and zero offsets. Iterate radii
  0..255 on both axes, then updated phases 0..127. Concatenating the signed
  X and Y output words produces 131072 bytes, SHA-256
  `85e1a2992e28cf1bff1958c6c8f79f67657c324a80ac4ba8e0d06ea087320420`.
  31822 pairs have nonzero X. The frozen corpus also covers unequal radii.
  This is a controlled instruction experiment, not 32768 natural encounters.
