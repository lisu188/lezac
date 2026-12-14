# Live fragment and collapse retirement

The damage helpers use a 16-bit address, not a checked record index. If a
flagged target has no matching live record, the original lookup can retain
the word as the cursor. A later impact write can therefore change the
record being processed. These are seeded boundary cases, not a claim that
the shipped campaign naturally reaches every alias.

## Fragment pass

At 1000:4C96 and 4CA9, the two impact helpers can overwrite the cell in
the current eleven-byte record. At 4D09 and 4D1F, the retirement path
reads the cell again, doubles it in a word register, and clears bit 15
in that map word. It does not use the position saved before the impact.

For slot 200 at cell 392, the Y write for 94B9h goes to DS:292B, changing
the cell to 448. The X write for ABFFh goes to DS:292C, changing the
cell to 136 in the rightward case. The leftward case produces 8188h,
which addresses word-plane cell 392 after doubling. The regression also
tests slots 201, 255 and 1600, a non-aliasing control, a shifted successor
where capacity permits, and rest counts 98 and 99.

## Live queue limit

With no matching group, AB35h redirects the two impact writes to DS:207E
and 207F, the last debris slot. For instance, slot 201 at rest 99 with
vx = -57 moves left into that tag. Friction produces -56 (C8h), so the
new limit is 200 before the rest counter reaches 100. At 458D..45CE DOS
moves survivors only if the retiring slot precedes the limit. It always
decrements the limit at 45F2, then the main loop tests it again at 4947.
Here no bytes move and the new limit is 199. A host copy from the next
record to the earlier logical end would have a reversed range.

The 68 additional seeded cases cover slots 200, 201, 202 and 205, limits
199..207 and rest counts 98 and 99, with 55,584 output bytes pinned
separately. The live-only protocol cannot represent a final limit below
199, so it omits the four combinations of 199 and rest 99. The memory
unit checks the raw word directly, including the 199 to 198 decrement:
the low word remains readable even when the debris iteration range is
empty.

## Seeding into the shared bank

At 1000:375E the fragment seeder increments the raw limit. At 3783 it
selects the resulting one-based slot in the eleven-byte bank at DS:209E.
For example, a limit of 198 becomes 199. The new record starts at DS:2920,
in the last flame slot, not DS:292B (the first normal fragment). This
overwrites the eleven record bytes without changing the separate flame
mass at DS:78D6 + 198 or the number of active flames. The next accepted
seed uses slot 200. At 4784 the flame contact path also takes its velocity
destination from the raw limit, not the length of the visible fragment
range.

The bank test takes three samples per initial limit (0..200, 1599, 1600):
a fresh seed, a duplicate and a seed at the adjacent cell. It also runs
the original flame update at 1000:45FA for limits 0..198. Each sample
includes the result byte, seeder latch, shared cursor, flame count, raw
limit, all 1,601 physical records, all 199 separate mass bytes and both
16 by 16 map planes. The two output digests cover 808 samples, or
15,017,488 bytes. The old code differed on all 597 direct samples starting
below 199 and all 199 flame samples, but none of the 12 controls.
These are seeded DOS comparisons, not evidence that a specific campaign
route reaches every initial limit.

```sh
python3 -B tools/check_fragment_bank.py --original
python3 -S -B tools/check_fragment_bank.py --exe build/lezac_gameplay_api_test
ctest --test-dir build -R '^fragment_bank_original$' --output-on-failure
```

## Collapse pass

At 1000:5102, the group key, bounds, velocities and fractions are saved
for the step. The flags, rest timer, prior magnitude and mass remain live
through contact writes at 5292 and 53BE. For instance, a vertical impact
on 82FFh writes zero to DS:662D. The increment at 5530 now produces 1
rather than 95, preventing premature removal. Normal writeback at
5602..5651 replaces motion, bounds and magnitude, not all fifteen bytes.

The common signed-byte step at 3EDA is also inlined at 51D6 and 52AA.
Flames and fragments leave a cell delta in DS:2090. Collapse scans save
the cell delta at DS:2092 and double DS:2090 for the word plane. The
six scratch checks compare the bytes at 2090..2093, 78D2..78D5 and 208C
after diagonal motion, free fall, support, and left/right checks.

## Replay

Run from the repository root with silent SDL and a built C++ application:

```sh
python3 -B tools/check_fragment_retirement.py --original
python3 -S -B tools/check_fragment_retirement.py --exe build/lezac_cpp
ctest --test-dir build -R '^(fragment_retirement_original|fracture_motion_scratch|damage_lane_memory_unit|retained_record_queue)$' --output-on-failure
```

Only the first command requires Unicorn 2.1.4 and the supplied executable.
It reuses the pinned MZ loader, runs unmodified instructions and checks
the far memory image of the code and the return boundary. Both modes pin
the input and output SHA-256 separately for the 32 fragment and 36 collapse
cases. The 206,401 output bytes include the logical object and word planes,
live records, counts, random state and, for collapse, the destruction and
next-fragment counters. They do not include inactive slots, the whole data
segment, sound or rendered frames. The original C++ build differed in 12
fragment and 11 collapse cases.
