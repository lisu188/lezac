# Natural Level 2 explosion playback

This is evidence for one ordinary gameplay path, not all explosion selectors,
all collision histories, or whole-game fidelity. The test replays the
[existing route](../../tests/fixtures/natural_level2/route.txt) from tick 1
with the same initial RNG seed, SDL input and original intro wait. Tick 743
starts retention only. No flame, actor, level, damage, or collision state
is injected. Audio and video use dummy drivers.

```sh
ctest --test-dir build --output-on-failure -R '^natural_explosion_(playback|guard)$'
```

## What is on the screen

The bomb is kind 15 (inventory index 2). The first blast is already present
at the post-update boundary of 908 but not in the frame drawn on 908. At
909 the center and three particles share (208, 368); a fourth particle is
at (208, 369). RGB alone cannot identify all five descriptors. Indexes
below are zero-based in BOMOMIMK.SPR.
The first byte is the record count (91); each record has width, height and
width times height pixel bytes. The runtime descriptor has the two dimensions
and a little-endian offset into the concatenated pixels, excluding all headers.
For example, 16 by 16 sprites 68 and 78 have offsets 0x3E7D and 0x487D.

| Presentation ticks | Observed DOS playback |
| --- | --- |
| 830-908 | Live bomb, before replacement by the center effect. |
| 909 | Center (kind 0) displays 68, four kind-11 particles display 69. All 17 flame records are live. |
| 910-924 | An additional kind-11 particle starts on 73 and reaches 78. The first collapse record appears on 913. |
| 917 | No live flames remain. Particle animation and terrain collapse continue. |
| 936 | The four original particles show 78 with direction byte FF (-1). Center still displays 77. |
| 937-939 | Only the center remains, now on 78. |
| 940-944 | Center cycles to 68 for three frames and 69 for two more. |
| 945 | No blast actor remains. Debris and collapse queues are still live. |

## Physical comparison

`--replay-explosion-scout` adds read-only damage storage to the production-owned
actor replay, with no legacy actor seeding. The regression checks ordinary
input, timing, all 500 RGB presentations and 1,000 mapped boundaries at
presentation and post-update. At each boundary it verifies:

- The [actor backing layout](../../tools/campaign_actor_backing.py), including
  both players, inactive rows, visual guard, links, counters and result. The
  1,612 bytes are hashed in order without substitutions.
- Actor slot order and typed bomb, flame and transient observations. The latter
  check positions, velocities, fraction words, kind, timer, hotspot, sprite,
  all seven animation bytes and signed direction. Totals across both phases:
  158 bomb, 272 flame, 374 transient observations (including 48 kind-10 records).
- Damage storage in original byte order: 199 flame slots, 1,402 debris slots,
  250 collapse slots and 199 mass bytes. This includes the inactive tails,
  the retained word at flame +2, and the guards at slots 199 and 1601.
  The comparison hashes the three live bound words at 2076, 207E, 2080,
  then half-open DS ranges 209E:4428, 442E:6569, 6620:74C6 and 78D6:799D.
  Unallocated C++ storage reads as zero without growing the queues.

## Six differing startup bytes

The full raw banks are **not identical**. Each original observer launch already
has `0d 01 92 01 02 72` at DS:4428..442D before gameplay, inside inactive
debris slot 828. These are the only six nonzero bytes in the initial debris
bank. The values are consistent with an interrupt return IP of 010D
(immediately after the resident helper's INT 21h), resident CS of 0192 and
flags 7202. This is a provenance clue, not an instruction-level write trace.
The independent unpatched [startup capture](../../tests/fixtures/startup_map_original.json)
has zeroes at those addresses. The live debris bound never exceeds 218
during the comparison.

The DOS audit checks the startup bytes separately at every compared boundary,
also hashing the **entire** DOS banks including those bytes. The C++ replay
requires zeroes there and rejects a live bound reaching 828. No observer
residue is copied into C++. The test reports six differing startup bytes per
boundary; any new use of the slot requires fresh evidence.

## Reproduction

The [DOS-only audit](../../tools/audit_explosion_capture.py) accepts the
three pinned private extension streams. Run `python3 -B tools/audit_explosion_capture.py CAPTURE`
on each extracted original capture. The streams start with one 64 KiB image
and contain 500 groups of pre, rendered and post images. The audit checks
the route and handoff, the native sequence, DS consistency, mapped state,
live tables and decoded RGB against the existing fixture before checking
the raw hashes. No C++ output enters those hashes. The three DOS runs agree
on all compared bytes, including the six-byte difference from C++. Whole RAM
is neither published nor assumed identical between launches.

The broader `exact_explosion_sprite_playback` item remains open. This test
does not establish the other bomb types, all simultaneous chain reactions,
unobserved writes between boundaries, physical input or audio timing.
