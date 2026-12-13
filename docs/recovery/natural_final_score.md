# Earned Level 7 results and victory

Run `ctest --test-dir build -R '^natural_final_score_original$' --output-on-failure`
with a release build. The test starts the actual application at the menu
with canonical data and dummy SDL audio/video. It extends the existing
[winning campaign](natural_campaign_clear.md), without changing its inputs
or seeding gameplay. Only the last 605 C++ frames are retained. The test
does not require private dumps, screenshots, DOSBox or a network connection.

## Reference

A separate silent DOSBox observation played the supplied executable
(SHA-256 `7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`)
from startup using campaign route
`fff85c863be809dcb0e4973f39dcdaa24e45ec5fdb63d55020a5c4e2cb444480`.
It crossed all six level transitions. At tick 23812 the player had one
health, 172 destruction credits and 151260 points. The Level 7 map was
140 by 52. The match ended with a bonus of 1720 and a total of 152980.

The observer recorded original drawing events, **not** host display frames.
The private ending manifest SHA-256 is `e754c9d87faf44fa8bc7d1812f8dc5b92eccea9602bedcbc8de960665e2038cf`.
Each group below has two independent SHA-256 digests in
[the comparison](../../tools/natural_final_score.py). The first hashes
concatenated 320 by 200 RGB images in event order, with no headers, masks or
rescaling. The second hashes the following little-endian projection per
event (`<IIIB18H`): zero-extended frame word at DS:78C2, RNG dword at
DS:1AFE, P1 score dword at DS:785A, reel phase at score +44, then nine
current and nine target words (score +4 and +24). Subtract the atlas word
at DS:2070 from each digit offset modulo 65536.

| DOS location | Observation | Count |
| --- | --- | ---: |
| 1000:1611 | Before each results text delay | 87 |
| 1000:2000 | Prepared score and subsequent reel updates | 41 |
| 1000:2049 | Settled result, before Return | 1 |
| 1000:1611 | Before each victory text delay | 90 |
| 1000:1CF8 | Victory, before the next key | 1 |

The original run verified restoration of the instrumented instructions,
including all eight bytes at 1611, and terminated the child. An earlier
capture failed its five-byte-only cleanup check and is not the reference.

## Behavior

- The final score update moves the thousands reel's offset from 448 to 456
  after the last gameplay presentation. Freezing the earlier pixels left
  30 wrong pixels at x=45..52, y=176..183 for all 87 text steps. The fix
  redraws ready score columns before freezing, without advancing another
  actor or reel. The separate C++ regression changed only those 30 pixels
  at ticks 23813..23996. The 353 corrected C++ result frames alone hash to
  `27c57567c649998073d2c9c49435b3e548c8213bc4a7c2fa688b0b6187b3154a`.
- At 2051 the original increments its progression byte to 8. The 829B
  check selects completion rather than loading an eighth map. The C++
  trace reports the retained map (7), not the DOS sentinel. The final
  gameplay tick stays 19929. The generated pattern advances the RNG from
  2612556510 to 1724225686, once, before the first victory line.
- 1B8C..1BC1 selects the small face for the first line and the large face
  for the second, both at 11-pixel spacing. The two fixed Italian captions
  precede the localized score heading and positive signed player scores.
  At 1622 a key cancels only the current line's delays. The later ReadKey
  is separate. The natural reference uses no typing skips.

The 40,800 microsecond C++ replay samples the first presentation at or
after each scheduled 81 ms text step, starting 500 ms into results or
immediately on victory. Faster reels use the existing update observer.
This tests drawing order and sampled state, not hardware timing. The second
Return, menu reset and subsequent fresh Level 1 are C++ regressions only.
The first Return after the restart (24410) lands inside the 31-step
Italian intro and skips typing. A second Return at 24412 acknowledges
the wait at 2C72. Play must begin at 24413, with four consecutive
gameplay frames through 24416. The campaign through victory and all
220 original comparisons are unchanged. See [timed end pages](timed_end_pages.md).
The natural comparison is one-player, Italian, and below the high-score
cutoff. It does not establish a two-player victory, record qualification,
audio or whole-game equivalence.
