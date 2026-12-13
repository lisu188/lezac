# Flame construction and retirement

The shipped `LEZAC.EXE` (52,384 bytes, SHA-256
`7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`)
dispatches at `1000:414A`. Each call to `1000:3FA6` produces one arc.
The signed velocities in [FlamePattern](../../src/gameplay/flame_pattern.hpp)
are the finite results of the original Real48 trigonometry and truncation.
For example, the first small ray is (79, 0), not (80, 0).

| Selector | Rays per origin | Lifetime | Initial variant | Mass |
| --- | --- | --- | --- | --- |
| 1 | 8 | 8 | 5 | 1 |
| 2 | 12 | 9 | 5 | 1 |
| 3 | 17 | 9 | 3 | 9 |
| 4 | 7, 6, 7, 6 | 58 | 10 | 221 |

Selector 4 emits arcs at cell offsets 0, 1, width and width + 1 in that
order, wrapping to 16 bits. The limit at `403B..4046` is 198 live slots,
so even a single arc may be truncated. Slot i (one-based) starts at
`DS:2093 + 11*i`. The constructor writes the cell at +0 and the velocities,
fractions, lifetime, glyph and variant at +4..+10. It leaves the word at
+2 untouched. Mass lives separately at `DS:78D5 + i`. The removal code at
`452A..4589` shifts both arrays without clearing the retired tail.

## Reproduction

The optional [producer](../../tools/capture_original_flame_patterns.py)
uses Unicorn 2.1.4 and the existing MZ loader. It checks the original file,
relocates the image, rejects interrupts and hardware I/O, and verifies code,
CS:IP and stack depth at the observation boundaries. No emulator is needed
for the normal C++ test.

```sh
export SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy
python3 -B tools/capture_original_flame_patterns.py --verify
cmake --build build --target lezac_gameplay_api_test
ctest --test-dir build --output-on-failure -R '^flame_patterns_original$'
```

The [eight fixture rows](../../tests/gameplay/flame_patterns_original.txt)
are independent FNV-1a 64-bit streams. Each starts at cbf29ce484222325,
XORs each byte then multiplies by 100000001b3 modulo 2^64. Words are
little-endian. Every observation covers these DS offsets in order:

| Offsets | Bytes |
| --- | --- |
| 2076 | 2 (live count) |
| 209E, 78D6 | 199 x 11 records, then 199 mass bytes, including an unused boundary slot |
| 2074, 799F, 78C0, 799E, 79C4 | 2, 1, 2, 1, 1 (sound request and latch) |
| 209A, 79CB | 2, 1 (shake duration and palette queue count) |

- **Capacity:** one stream per selector, fresh CPU for each starting count
  0 through 198. Even counts use cell 65535, odd counts cell 7550, width
  100. Distinct retained bytes expose accidental initialization. There are
  796 observations after the dispatcher returns.
- **Overlap:** one stream per starting count 0, 175, 197 and 198. Each map
  starts empty except for tile 66h and word 4001h at cells 7548 and 7552.
  For ticks 0 through 11, repeat selectors 4, 1, 3, 2 at cell `7550 + (tick % 3)`,
  observing each dispatch.
  For every tick 0 through 69, execute the original flame pass from
  `45FA` up to `492F`, including nested dispatches. Append the observation,
  then the complete 15,000-byte tile and 30,000-byte word planes. These
  streams cover 48 dispatches and 280 passes. No live flames remain at exit.

These are controlled subsystem comparisons, not complete frames or a
hardware audio test. The C++ behavior passed before and after the immutable
pattern refactor; this check does not establish a newly corrected mismatch.
