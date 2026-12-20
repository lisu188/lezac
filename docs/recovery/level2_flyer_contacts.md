# Two-player Level 2: contact before motion

Run `ctest -R '^(level2_flyer_contacts|level2_flyer_defeat|natural_explosion_guard)$' --output-on-failure`
from a test build. The four input routes start at the title menu. The
App uses the normal actor storage and original assets. All four follow
the [same approach](level2_flyer_switches.md) until the first bomb.
The route names refer to the player receiving contact, not the player
releasing a key.

| Route | N pressed | Insert every 27 ticks | Movement release at 1108 | Contacts P1/P2 | Health deductions P1/P2 |
| --- | ---: | --- | --- | --- | --- |
| flyer-threshold | 966 | 1005..1302 | none | 106/86 | 47/27 |
| flyer-first | 966 | 1005..1086 | Right | 106/0 | 47/0 |
| flyer-second | 966 | 1005..1086 | X | 0/86 | 0/27 |
| flyer-pair | 958 | 1005..1302 | none | 43/45 | 43/41 |

Both fire keys are tapped for one tick at a time. The counts come from
the [calibrated 16-bit continuation](level2_flyer_switches.md#observation-boundary).
A write watch on each counter identified kind 2, behavior 4 in physical
record 1BD4 for all 472 increments. Health deductions here count the 232
one-point debits at 7F75 only. Other causes of damage are not counted.

## Contact is not the health change

At 7A57..7A6A the original clears DS:79E8/9 (damage counts) and
DS:79AE/F (pickup latches). The monster computes both distances before
moving. A player with global state 1 can register a hit even during
behavior 2, the death animation. The independent increments at 63F0
and 6491 occur before the later player pass decides whether to subtract.

* At 1136 on flyer-threshold the flyer is at (549,368), P1 at (542,368)
  and P2 at (539,368). The first player is hit, the second is ten pixels
  away and is not. Both are hit on 1137. P2 at 1157 and P1 at 1166 are
  exactly nine pixels away and register hits. These are horizontal edges.
* P2 dies on 1180 but remains eligible through 1239. P1 dies on 1207
  and remains eligible through 1266. The player waiting at the spawn
  point no longer receives the increment. The two release controls keep
  the contact schedule of the continuing player and remove the other.
* On flyer-pair, the final two increments happen at 1187. P1 loses two
  health at 7011 (8 to 6) and one at 7F75 (6 to 5). P2 is already in
  behavior 2 and stays at 100. The original code write watch establishes
  the intermediate 6, not the rendered HUD or the end-of-tick check.

## Both latches, no grant

On flyer-pair, order 14 becomes kind 12 during update 1187. The remaining
count is already 49 and the animation starts on 41. It counts down to 1
at 1235. At 1236 it is a kind-22 reward at (584,368). It lasts one update.

At 1237 both players overlap that reward during their death animations.
Each path tests its own empty latch, then subtracts 18 from the saved
kind, not the mutated actor kind. Addresses 6405 and 64A6 write 4 to
both latches. Order 14 becomes a kind-11 marker at (584,372). The latches
read 4 after the non-player pass, at post-update, and at presentation
on 1238. They clear on the following non-player pass. Neither inventory
changes, and the scores stay 8290 and 6690. This case does not imply a
live player would also lose the grant.

## Observation boundaries

Four [silent DOSBox recordings](level2_weapon_phases.md#two-player-blast-recordings)
cover 2,360 overlapping 320x200 frames at ticks 731..1320. There are
4,720 direct samples of the actor and damage storage and four contact
bytes at presentation and post-update. Run
`tools/audit_level2_blast_capture.py` on the private archives to check
the archive identities, original assets, inputs, observer, frame
sequence, latches and digest projections independently of the port.
The compressed recordings and memory images are not test inputs.

The separate checkpoint continuation also supplies the intermediate
non-player pass. It checks 7,080 samples across three phases, including
physical actor storage, both terrain planes, RNG, scores, both players,
inventory, pending damage, pickup bytes, effects and flames. The opt-in
`--pickup-latches` campaign scout includes retained damage storage;
ordinary damage and campaign traces do not gain any fields. The test
compares the two DOSBox boundaries and three continuation phases with
separate contact digests. Both hash the bytes in P1 damage, P2 damage,
P1 pickup, P2 pickup order. CTest replays C++ against recorded references;
it does not launch DOSBox. Normalized controls do not establish physical
key timing, audio interrupt fidelity, all levels or other actor kinds.

## Original code

REA 6.8 and Ghidra 12.1.4 in WSL decoded 287 instructions (776 bytes)
from the supplied 52,384-byte executable, SHA-256
`7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`.
CS is 1000, end offsets are exclusive, and hashes cover the on-disk
windows before relocation. Fixups in these windows are 644C, 645A,
64ED, 64FB, 7134 and 7146. Reversing all 468 MZ relocations reproduced
the entire original file. That verifies the loader, not binary equality
of the native C++ executable.

| Window | IP | Instructions | File SHA-256 |
| --- | --- | ---: | --- |
| players | 62C5..6350 | 45 | `c0a26ed1d375786723bbbb1bae8b0124cee4d5332ab638d5108a1c927a854408` |
| first-hit | 63BE..63F6 | 22 | `9a9b383b375b1e440641415bd2aef93441163c25c62433b5e65b182e8aa82d95` |
| first-pickup | 63F6..645F | 35 | `695ada94724fcdfaa9e5094e3cf866a8d60b9d18ad0257392e5f6946dee65d29` |
| second-hit | 645F..6497 | 22 | `15def8f07db5bd44702182e80715962d33d15f6c8556599cbcacc97113f3c07e` |
| second-pickup | 6497..6500 | 35 | `6f05c1ba39caba44eb3faf7e5728c0994a913f2ac8f6b986e7a08636786e160a` |
| select | 6500..654E | 41 | `180922f2fb6c2b1066733b95af41247c1cd516542aa8906ff4f18a2030875fdd` |
| steer | 70D7..7152 | 58 | `749a4fc939cf34d96cded1bf9f5c39f85acdb24327c9ea85aadcd49e37d52a3c` |
| clear | 7A57..7A6B | 4 | `a9bab6854fc919ceb8cf2e3d4761b504da9741e86bdba9a6c03ee3ed842145d7` |
| charge | 7F34..7F92 | 25 | `ebd04769fe71c04295f8a70d2706f7b922bd3ff1d498e547baa556ab895f45fb` |
