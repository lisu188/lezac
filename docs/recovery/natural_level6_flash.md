# Natural Level 6 palette flash

Run `ctest --test-dir build --output-on-failure -R '^natural_level6_(blast_approach|flash)_original$'`.
Each test starts the release application at the menu with dummy SDL video
and audio, follows the [seven-level keyboard route](natural_campaign_clear.md)
and checks the first five result reels. Both use original DOS observations,
not the separate campaign regression's C++ baseline.

The [continuous Level 6 check](natural_level6_storage.md) also covers the
preceding 2,731 ticks, binds both replay joins and compares the same exit.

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

The approach covers ticks 19232 through 19952 inclusive, starting at logic
counter 16079. The input prefix SHA-256 is
`8c075b9a05ae490042ec5116fc456a74901617b70713e77041bc01bdf0b05ef1`;
the 721 original presentations in the same format hash to
`d02c18ab537139008360428e07bfa3ed4b96e014b3c843bdebb4b9c25d4d2ce3`.

These two windows stay within the 2048-frame replay limit. Both include
tick 19952, so the 721 and 1438 frames cover **2158 distinct presentations**
and **4316 distinct samples**. At the join, the two runs also agreed on the
full four-phase trace and actor records in separate Linux and Windows checks.
The [boss comparison](natural_campaign_clear.md#boss-effect-playback)
covers Level 7 with its own clock, sprite bank and reference.

Private DOS observations (SHA-256):

- Host: `9213fb131e11cb195bdff40c24513740ce497c5caf1cef1900ad1faad5c5026b`
- Handoff rows (both recordings): `0f843eb3126243dbf5be607b5a6acb403f9e5d3b927cd712694b713ec27cbc9b`
- Earlier metadata: `d08eac3ad1781644c24a3c88d5f32693ef22d868f046ba46c9e5fde8d8bc2607`
- Earlier archive: `560b30a900160b8c89f72daa9db3c22c4cc702d155a256f225b3f2100c3d6fb9`
- Relocated recorder metadata: `cc7b4d83a3d6107b599cdd03a383aa610e3bcb3962423aec3f0a5ee3d705d23b`
- Relocated recorder archive: `0c9a4ef949d27fe19c4220b8ba0a7711be20a65192a3efe5af1537db2a1bee9d`

## Super playback

Use `python3 -B tools/audit_level6_effects.py PATH_TO_PRIVATE_ZIP` to verify
either original recording independently of C++ output. The
[registered checks](../../tools/natural_level6_flash.py) need no private
archive. They compare both presentation and post-update, including the RNG,
player coordinates, map planes, inventory, physical and typed actors and
damage storage. The approach includes five placements, 560 live flame,
128986 debris and 19098 collapse observations.

The following counts and movement analysis refer to the **exit window**
only (19952 through 21389, initial logic counter 16799).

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

Each sample includes the same 21566 damage and counter bytes as the
[Level 7 comparison](natural_campaign_clear.md#boss-effect-playback).
The two windows cover 93,078,856 such bytes and 6,957,392 actor backing
bytes, counting the shared tick once.

The earlier recorder left `0d 01 92 01 02 72` at DS:4428..442D. The
[Level 2 placement controls](natural_explosion_playback.md#six-differing-startup-bytes)
locate these bytes in the recorder's INT 21h return frame. For the new DOS
run, only the helper's resident paragraph count changed (0100 to 0600 hex,
file offset 7 in L1ORACLE.COM). This places that stack below the game's DS.
The game executable, assets and keyboard route are unchanged. Both original
recordings have identical RGB, actor, inventory and motion digests.

The audit hashes both recordings as captured. In the exit window the
earlier raw damage digest is
`4cb8e955887de8526ca16aac4e0d8b7c620ca1c37803dcf143ab949a9d5c1d0f`.
The new DOS bytes directly give
`86ebdd3e08ffbad232ef7b5bb00ac75a89a51691df0a6561b821a2eb6e58d106`,
previously obtained by projecting out the six bytes. The approach digest is
`5c5c22062b4846aaad3a7dff9082f04791c71df008511d3099a580d65aa0d4c1`.
C++ matches both new digests without replacing or excluding any bytes.

- Before first use, 3547 distinct samples show slot 828 (DS:4427..4431)
  above the last live index. All 11 bytes are zero in the new
  capture and C++; the earlier capture has the six return-frame bytes.
- At tick 21005 the bound moves from 820 to 835. The post-update record is
  `2d 1d 55 c1 03 e5 03 e5 01 47 00`. Slot 828 is live for 472 samples.
- At tick 21241 the bound moves from 836 to 824. All 297 remaining samples
  retain `51 13 7d c1 00 01 00 00 00 49 00` outside the active range.

This does not establish whole-RAM equality, a universal DOS startup state
or the order of writes between samples.
