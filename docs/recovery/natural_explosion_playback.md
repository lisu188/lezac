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
  then half-open DS ranges 209E:6569, 6620:74C6 and 78D6:799D. That is
  21,566 bytes per boundary, with no gaps inside the three banks.
  Unallocated C++ storage reads as zero without growing the queues.

## Six differing startup bytes

The three earlier recordings and the two new ones use different DOS
recorder placements. The three earlier launches already had
`0d 01 92 01 02 72` at DS:4428..442D before gameplay, inside inactive
debris slot 828. The live bound never exceeds 218 on this route. The C++
storage has zeroes there. Neither the old nor the new recordings were
edited, and no startup bytes were injected into gameplay.

Menu-time controls located the recorder's INT 21h return frame. The old
COM runs at 0192 with SP=FFFE; 0192:FFF8 and 0D4F:4428 are the same
linear address. Adding a three-byte `mov sp,fffe` before the helper changed
the saved IP from 010D to 0110. Setting SP=FFDE instead moved the frame
to DS:4408. This left three older nonzero bytes at 442B..442D, so moving
only SP did not give a clear bank. Increasing the resident allocation
from 0100 to 0110 paragraphs moved the original six bytes to DS:4328.

For the two new full captures **only** the high byte of the paragraph
count in L1ORACLE.COM changed (file offset 7, 01 to 06). DOS now retains
0600 paragraphs. Game CS:DS changed from 02AD:0D4F to 07AD:124F; the
old stack address is below DS, and the initial debris bank is all zero.
Both runs match C++ on all 21,566,000 damage and counter bytes and
1,612,000 actor bytes. All 500 RGB presentations still match. The
older recordings continue to differ at exactly six bytes per boundary.
The regression guards slot 828 against both nonzero storage and live use.

This is a recorder placement control, not a claim about arbitrary DOS
startup memory. In a separate launch without the helper, 4428..442D
were zero but 54DB..54DD were not. See the independent
[startup capture](../../tests/fixtures/startup_map_original.json).

## Reproduction

Run `python3 -B tools/audit_explosion_capture.py CAPTURE` on each extracted
private archive. The [DOS-only audit](../../tools/audit_explosion_capture.py)
pairs the compressed DS stream with a SHA-256 over the concatenated
binary SHA-256 digests of its companion files in the listed order.
Each stream contains one 64 KiB image then 500 groups of pre, rendered
and post images. The audit checks the retained producer, route, handoff,
sequence, mapped state, live tables and decoded RGB against the existing
fixture. It hashes the complete DOS banks and the complete counters-plus-banks
stream separately for each placement. No C++ output enters those digests.

For the new captures the retained Level 2 route explorer used the original
DOSBox binary (SHA-256 `9213fb131e11cb195bdff40c24513740ce497c5caf1cef1900ad1faad5c5026b`)
and the one-byte recorder variant above (SHA-256
`701714780be9d892b87fd889748dc04a308602fc727df8c81a43093376ca32d7`).
The capture process supplied this COM instead of the default via
`level1_original.resident_program` during launch and prefix validation.
Both projected prefix hashes matched the existing Level 1 pin. The
historical prefix validator itself is unchanged and rejects the variant
outside that process. The audit pins the resulting prefix files directly.
Full snapshots remain private.

The broader `exact_explosion_sprite_playback` item remains open. This test
does not establish the other bomb types, all simultaneous chain reactions,
unobserved writes between boundaries, physical input or audio timing.
