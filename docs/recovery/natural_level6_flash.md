# Natural Level 6 palette flash

Run `ctest --test-dir build --output-on-failure -R '^natural_level6_flash_original$'`.
The release application starts from the menu with dummy SDL video and audio.
The test takes the [seven-level keyboard route](natural_campaign_clear.md)
through tick 21389, checks the first five result reels and compares the last
1438 Level 6 frames with the original. The separate campaign regression keeps
its C++ baseline; it is not the source of the expected colors.

## Why the HUD changed

In the [instruction model](../../src/core/actor_finish.hpp) the visual-type-4
branch at `1000:423F` passes index zero and `DS:1AB6` / `DS:1ABA` to
`0495` at `424E..425A`. These are VGA colors (40,20,30) and (0,0,0).
The original requests the transition in the same two slots used by the HUD.
At tick 20958 the count at `DS:79CB` went from 0 to 1 between presentation
and post-update. At 20990 it stayed at 2; the indices at `DS:79CE` were
0 and 246, and the first color at `DS:79D2` had stepped to (38,18,28).

Before the fix, pixels differed on ticks 20959-20977 and 20991-21213,
all in rows 160-199. Using the shared queue restores the later completion
panel colors, since another request cannot enter a full queue. This alone
leaves 38 mismatched frames: the HUD band and icon wells must use palette
index zero instead of literal black. At tick 20993, for example, the original
renders those 9039 pixels as RGB (138,56,97). The test rejected both the old
renderer and the queue-only change.

## Original comparison

The DOS observation reached the Level 6 gate at tick 21389 with 8 items, 1495
destruction credits and two health. The input prefix SHA-256 is
`f8b0f9bae22618c0fe0127264a3308981651820f214aef656700d341abad0437`.
To obtain the expected digest, concatenate the original `rgb-<tick>.bin`
payloads in tick order, 19952 through 21389 inclusive. Each is 320 by 200,
top to bottom, three RGB bytes per pixel, without a header. SHA-256:
`c38c8659dabd291aafae27a13bb304ee8183d52f71b1e94e61be4fc74c1bf0fd`.
Both the Linux and native Windows builds reproduced it.

Private observation identities (SHA-256):

- Host: `9213fb131e11cb195bdff40c24513740ce497c5caf1cef1900ad1faad5c5026b`
- Capture metadata: `d08eac3ad1781644c24a3c88d5f32693ef22d868f046ba46c9e5fde8d8bc2607`
- Handoff rows: `0f843eb3126243dbf5be607b5a6acb403f9e5d3b927cd712694b713ec27cbc9b`
- Compressed observation: `560b30a900160b8c89f72daa9db3c22c4cc702d155a256f225b3f2100c3d6fb9`

The separate local comparison combined the earlier 720 frames (19232-19951)
with the fixed Linux replay (19952-21389). All 2158 RGB frames and 4316
presentation/post-update samples matched on the checked gameplay fields, map
planes, actor storage, queues and motion/HUD fields. The registered comparison
below covers the final 1438 frames, not that longer private interval. The
subsequent [boss comparison](natural_campaign_clear.md#boss-effect-playback)
covers Level 7 with its own clock, sprite bank and reference.

## Super playback

The same menu-to-exit replay now records the owned actor and damage tables.
Use `python3 -B tools/audit_level6_effects.py PATH_TO_PRIVATE_ZIP` to verify
the reference independently of C++ output. The [registered check](../../tools/natural_level6_flash.py)
requires only the pinned digests, the route, the original game data and
the five result reels. Both observation phases (present, then post-update)
are checked for ticks 19952 through 21389. The initial logic counter is 16799.

| Tick | Original post-update observation |
| --- | --- |
| 20559 | First Super placed. Inventory 2 to 1; actor 7, visual 9, pixel (381,410). |
| 20591 | Second Super placed. Inventory 1 to 0; first counter now 184. |
| 20958 | First expires, leaving 26 live flame records. |
| 20990 | Second expires while the first is active, leaving 52 live records. |
| 21005 | Last debris index increases from 820 to 835, replacing slot 828. |

The Super descriptor in BOMOMIMK.SPR is 16 by 16, pixel offset 38E5 hex,
hotspot zero. The native countdown starts at 200 on both launches. The
first actor update is odd, so each has 399 updates remaining, not 400.
The [C++ profiles](../../src/gameplay/explosion_profile.hpp) preserve the
four groups of 7, 6, 7 and 6 rays in creation order, including asymmetric
velocities. Both the timer and variant advance during the first update;
the first record after the first detonation has timer 57, variant 9 and mass 221.

The comparison binds all 1612 actor backing bytes per sample, plus the
[typed movement projection](../../tools/level6_monster_projection.py)
(8843 behavior-3 and 6944 behavior-4 observations), spawner fields, both
inventory blocks, selected icons and 12 placements. The raw damage checks
include 7048 live flame, 569769 debris and 39162 collapse observations and
the inactive records. These are sample counts, not unique actors or effects.

## Natural kind-4 starts

To reproduce the movement counts from the original, apply
`level6_monster_projection.original_rows` to each DS snapshot above and
select behavior 4. All such rows are kind 4, source 2, hotspot zero. Key
by the three AI words (fields 10 through 12, zero-based); the eight observed
profiles are unique within each boundary. Post-update rows equal the next
presentation's rows throughout the window. Matching profiles across each
update gives 3467 pairs, five appearances and five disappearances. Of those
pairs 235 are due for steering (`DS:78C2 % ai0 == 0`).

| First post-update | Logic clock | AI words | Updates until nonzero velocity | First vx, vy |
| --- | --- | --- | --- | --- |
| 20324 | 17171 | 11, 386, 51 | 0 | -356, -188 |
| 20384 | 17231 | 18, 444, 106 | 13 | 112, 140 |
| 21212 | 18059 | 14, 317, 105 | 1 | 176, 201 |
| 21272 | 18119 | 18, 421, 79 | 7 | 216, -360 |
| 21332 | 18179 | 16, 423, 86 | 13 | 175, 262 |

Each delay equals the distance to the next divisible clock, including the
current update. The four delayed starts hold pixel (488,344) with zero
fraction words and velocity until then. Check velocity rather than integer
displacement: both components can be below one pixel on the first step.
The separate [motion audit](native_flyer_motion.md#level-6-observation)
checks the RNG stream, player target and terrain against these endpoints.
It infers consistent draw pairs, not individual call sites.

## Slot 828

Each of the 2876 samples includes the same 21566 damage bytes as the
[Level 7 comparison](natural_campaign_clear.md#boss-effect-playback).
The untouched DOS stream is 62023816 bytes, SHA-256
`4cb8e955887de8526ca16aac4e0d8b7c620ca1c37803dcf143ab949a9d5c1d0f`.

The first 2107 samples differ from the App at exactly six addresses:
DS:4428..442D. The same bytes occur before gameplay in the
[Level 2 observation](natural_explosion_playback.md#six-differing-startup-bytes)
and at the first retained Level 5 sample in this archive. Their writer is
not established. The DOS audit requires `0d 01 92 01 02 72`, the App requires
zeroes and both require the live bound to remain below 828. For a second
digest the audit projects these six bytes to zero only in that inactive
interval. The C++ replay hashes every byte unchanged and must reproduce
`86ebdd3e08ffbad232ef7b5bb00ac75a89a51691df0a6561b821a2eb6e58d106`.

At tick 21005 post-update both sides require the complete 11-byte record
`2d 1d 55 c1 03 e5 03 e5 01 47 00`. All 769 remaining samples, starting
with that update, use the unmodified DOS bytes even after the slot retires.
This is not whole-RAM equality or evidence about writes between samples.
