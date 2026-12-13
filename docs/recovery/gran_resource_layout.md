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
