# Earned Level 7 results and victory

Run `ctest --test-dir build -R '^natural_final_score_original$' --output-on-failure`
with a release build. The test starts the actual application at the menu
with canonical data and dummy SDL audio/video. It extends the existing
[winning campaign](natural_campaign_clear.md), without changing its inputs
or seeding later gameplay. The two retained windows overlap at the end of
the victory sequence. No private captures, DOSBox or network are needed
to run the comparison.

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
  is separate. The result and victory lines use no typing skips.

The 40,800 microsecond C++ replay samples the first presentation at or
after each scheduled 81 ms text step, starting 500 ms into results or
immediately on victory. Faster reels use the existing update observer.
This tests drawing order and sampled state, not hardware timing.
See also [timed end pages](timed_end_pages.md).

## Information and restart

A second observation followed the same winning input through 23812,
the results and victory keys, two information screens, the title and
a new game. The observer used the pinned original in a temporary directory
with dummy audio, DOSBox SHA-256
`9213fb131e11cb195bdff40c24513740ce497c5caf1cef1900ad1faad5c5026b`,
a private 640 by 480 Xvfb display and a 320 by 200 game window. As in the
[campaign observation](natural_campaign_clear.md), the starting RNG and
controller banks are controlled. No later gameplay state was injected.
The observer stopped at the original calls, captured before releasing
each stop, restored the changed instructions and verified process exit.
Two earlier attempts assumed the title followed 1CF8 directly and timed
out. Neither is used as the restart reference.

The successful private restart manifest (886 rows) hashes to
`d91d6d8ec41fca38d1fe44b2df2ed721948423e658ca1f82242f9f7815f44527`.
Each of the five new groups in `RESTART_DOS` hashes ordered RGB as above
and a little-endian `<III` per draw: DS:78C2 zero-extended, DS:1AFE,
DS:785A. The 875 new comparisons are:

| Event | C++ first tick | Drawing boundaries | RNG after setup |
| --- | ---: | ---: | ---: |
| 1611 then 22CD, first information screen | 24350 | 356 + 1 | 2005915470 |
| 1611 then 233F, second screen | 25060 | 324 + 1 | 2853834502 |
| 1611 then 23D5, title after 1408 ms fade | 25706 | 158 + 1 | 2853834502 |
| 1611 then 2C72, new Level 1 intro | 26058 | 29 + 1 | 692789182 |
| First four gameplay presentations | 26118 | 4 | 2493664624 |

The two replays use the same prefix and retain 23812..24351 and
24349..26121. Each fits the scout limit. All nine checkpoints and
three images in their overlap must agree. After Return on victory,
Return at each screen wait, and 1 at the settled title, Return at 26114
arrives during the 29th intro delay. The final two steps have no delay;
they are not counted as separately presented frames. Return at 26118
acknowledges the intro. The observer's four new-game frame indices are
local labels, not absolute DOS clock times. The comparison also checks
position, energy, both map planes, RNG and score at the input, presentation
and post-update stops of each new frame. It does not equate the input
clock with the presentation clock.

### Recovered behavior

- 1BC4 sets DS:208C. After any pending records, 2393 selects the same
  2226 call as the title's I handler at 241B. It passes slots 1..3,
  centered at y=20 with 10-pixel pitch. Each 01FC background takes eight
  RNG draws. Skipping the screens changed 886 pixels in the first
  playable restart frame, despite matching player coordinates.
- The [extractor](../../tools/extract_information.cmake) uses the
  fingerprinted source executable at configure time only. The first
  length-prefixed slot is at file offset 0xB21A (DS:008A), with stride
  0x100 and language offset 0xD00. The information screens use six
  Pascal payloads; the [instructions](title_text_banks.md) use eight more.
  Routine 216C splits on backslash, not on record boundaries;
  a line consisting of * alone starts the second screen. A trailing
  backslash adds no extra line. Italian has 356/324 steps and English
  348/276, including the five-cell trails.
- Routine 1619 polls after the current delay. The calibrated 81 ms
  applies on the returning title too. Using the separate 80 ms menu
  fixture advanced 90 sampled frames by one or two steps. The score
  remains 152980 through 23D5; starting the new game clears it, and
  77D2 clears the frame counter before the caption.

The natural comparison is one-player, Italian, and below the high-score
cutoff. English text and record routing have separate model tests.
The comparison does not establish a two-player victory, high-score entry,
all input timings, intermediate fade frames, audio or whole-game equivalence.
