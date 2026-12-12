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
planes, actor storage, queues and motion/HUD fields. The registered test
checks the 1438-frame RGB window and prior reels, not those private state
samples. The first 93 Level 7 frames also matched visually, but six linked
actors already differ in storage after the first update. Neither this test
nor the C++ campaign result establishes original boss or timing parity.
