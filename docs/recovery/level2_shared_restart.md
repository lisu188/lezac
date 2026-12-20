# Level 2: the last restart decision

Run `ctest -R '^(level2_shared_restart|level2_restart_return|natural_explosion_guard)$' --output-on-failure`
from a test build. All five routes start the App at the menu. The two-player
prefix is the [paired death approach](level2_reentry.md). X and Right stay
down across the restart; the route does not synthesize their release.

## What happens at 230

Both players reach (540, 360). In the 16-bit continuation, 7011 writes
health 2, 0, 254 on successive updates for each player. Zero does not
trigger this death check: the unsigned comparison at 7FA0 sees 254 above
200. At 1260 for P2 and 1264 for P1, 3134 writes 100. The reserve losses
follow 60 updates later. The shared wait starts at 1324 and reaches 229
at the end of 1552. It is an 8-bit counter at DS:79B9, distinct from the
two 16-bit wrapping countdowns in the player records.

| Route | Event at 1552 | Active after the prepass at 1553 | Counter at next boundary |
| --- | --- | --- | ---: |
| last-first | P1 fire | P1 | 0 |
| last-second | P2 fire | P2 | 0 |
| last-both | Both fire | P1 only | 0 |
| last-wait | None | Neither | 230 |
| timeout-return | None; Return at 1630 | Neither | 230 |

At 7A57 and 7EEA the counter still reads 229. If either player reenters,
7F2F resets the counter later in the update. A successful P1 return
consumes both latches before the P2 test. With neither fire key, 7EF8
increments to 230, both global states become 1 and control reaches 77DC.
The physical records still show behavior 2 until the caption is acknowledged.
Their retained words are 65307 and 65303. Selection returns to the small
bomb, not to the previous selection; inventory counts are conserved.

## Held keys

At presentation on 1553, the ten bytes at DS:1B78 are
`00 00 01 00 00 00 00 01 00 00` on both timeout routes. They are all
zero at the 2C72 caption wait. 2B4E..2B85 resets both input banks and
2B9A..2BA4 clears DS:79B0/79B1. There was no intervening break event.
InputMapper masks held directions until another make, including a repeat.
It does not modify SDL's physical keyboard. The fire latches and chord
counters belong to gameplay. The clear happens before the caption, not
when Return dismisses it.

Previously, the C++ players walked right without new input. The first
changed physical actor bytes were at 1631 after the update, integer
positions changed at 1633 and RGB diverged at 1634. At 1652 P2 took a
spurious 200-point pickup, changing both map planes and RNG. There were
167 differing gameplay frames out of 993. The corrected route keeps
both players at (64, 368) and (96, 368), with scores 6790 and 6440.
The test checks the first resumed actor sample separately and compares
the complete sequence, including the 170 updates through 1800.

## Boundaries and limitations

Five independent [silent DOSBox recordings](level2_weapon_phases.md#two-player-blast-recordings)
cover 4,426 overlapping gameplay frames and 8,852 paired samples of
1,612 actor bytes and 21,566 retained damage bytes. The recording at
1553 on the two timeout routes uses the completed caption wait instead
of a normal post-update return. The Return route supplies BIOS 1C0D there.
Only the finished 320x200 caption is compared, not 77 frames of DOS
time. C++ ticks 1554..1630 are presentation only. The logic clock
remains 1204; the first resumed gameplay frame is 1205. The counter
is still 230 at presentation and resets to 0 at the end of that update.

The first four routes also check 10,299 state samples. The
[calibrated continuation](level2_flyer_switches.md#observation-boundary)
supplies the intermediate non-player boundary. On last-wait it stops
at 77DC before the reload; the caption state comes from the actual
DOSBox recording. The Return route uses the two DOSBox boundaries per
gameplay frame, not an extrapolation through DOS interrupts.
`tools/audit_level2_blast_capture.py` authenticates the private archives
before parsing and checks the recorded digests independently of C++.
CTest uses those digests, not new DOSBox runs. These are normalized
inputs, not evidence about physical key timing, sound IRQs, reserve
exhaustion, arbitrary levels or whole-game equivalence.

## Original code

REA 6.8 and Ghidra 12.1.4 in WSL decoded 271 instructions (869 bytes)
from the supplied 52,384-byte executable, SHA-256
`7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`.
CS is 1000. End offsets are exclusive. Hashes below are of the file
windows before relocation. Loaded windows account for MZ fixups at
2C52, 2C5D, 2C75, 30AC and 77E2. Reversing all 468 fixups reproduces
the original file; this loader check is not a binary match of the port.

| Window | IP | Instructions | File SHA-256 |
| --- | --- | ---: | --- |
| damage-scan | 56B6..5715 | 34 | `63d7907e48d39e81ad5b4a102321d93f02a8c4535b77837a3a59dc9bb418cfc1` |
| terrain | 6F90..6FFD | 34 | `1559f37272a4aff98183ca0c7655b966c4dd9302ea173c725dc144feeb1bcecf` |
| health | 6FFD..7018 | 10 | `e933c2dae031450f06f9884f3b3051deeacbfaeb321a90b58d580ee4e7e676ed` |
| fallback | 7EEA..7F34 | 20 | `b271c6275c9bcf3cf194e4a52ca8dcbb340340ea70a05b0d8f6449ac705c6fe1` |
| active | 7F34..7F92 | 25 | `ebd04769fe71c04295f8a70d2706f7b922bd3ff1d498e547baa556ab895f45fb` |
| death-check | 7F92..7FDB | 23 | `19d818c2a519495dc10249a8fc9be72ba41105be9ec8cc471ac81dc26c90d091` |
| death | 30A3..313D | 53 | `51dfa32801c667ebaff4379c18e3900ac15cc9c7642297534d0cdcd1c887ec54` |
| restart | 77DC..77F4 | 7 | `21f7e742977836746f14b5d1cde262417442039233497fd96497c6226d4cbde4` |
| gate | 2AF2..2B0F | 6 | `51ffface7f989d1b33c3bd71015311f9b1b88fa4ce34304832168698c432543d` |
| input | 2B4E..2B85 | 12 | `2beae44eb0ca2cf9f19126bccb76d7bb1c37a969b67cc19dadf3c90c36871b60` |
| inventory | 2B85..2BB9 | 15 | `742060d37a626b81fa42501cba1714d4e090799e1c2437a85c6390e4330d28b9` |
| caption | 2C36..2C77 | 25 | `085df7216b4726a19801c14a9b243eb342563198acfd80123cbcec75470fc131` |
| read-key | 2C77..2C89 | 7 | `0b0d962c8e4a4d03329b30f4f32e0323866c88993a3192b18e8227e6992b3a2c` |
