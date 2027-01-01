# Continuous Level 6 campaign

Ticks 16501..21389 inclusive comprise 4,889 gameplay presentations from
the first playable frame through the update that enters the results screen.
The original was recorded in one run from the title, not from saved memory.
The 2,158 overlapping [western retreat and exit](natural_level6_flash.md)
presentations and both map planes at each of their 4,316 boundaries were
byte-identical to the earlier relocated recording. The 2,731 preceding
ticks extend **that recording**. Some of these were already covered by
shorter Level 6 tests. The counts are not additive.

## Evidence

- Original `LEZAC.EXE`: 52,384 bytes, SHA-256
  `7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`.
- Private DOSBox SHA-256
  `9213fb131e11cb195bdff40c24513740ce497c5caf1cef1900ad1faad5c5026b`.
  [Relocated resident recorder](natural_level6_flash.md#slot-828), 0600
  paragraphs, SHA-256
  `701714780be9d892b87fd889748dc04a308602fc727df8c81a43093376ca32d7`.
  Capture producer SHA-256
  `8045ce2c2ea8017ef6e5d7978633ef932f5e885811b52bb585fa02782cff8d69`.
- Private `capture.json` SHA-256
  `f22b721d3b399399731ecb5e0555e6eb443e433118e373eb17954a4084c8d673`.
  It pins 20 compressed segments (19 of 250 ticks, one of 139), original
  canonical assets, the host and recorder, and the five completed reels
  (42, 34, 58, 42, 58 frames). The capture restored the instrumented
  locations and closed the child. No game assets, DS dumps, or frames
  were added for this check.
- [Campaign input](../../tests/fixtures/natural_campaign_clear.route)
  through tick 21389: seed 305441741, step 40800 microseconds. The
  prefix includes all events with event time below the last tick.
  The replay holds eight collected objectives, 1,495 destroyed units,
  and two health points at the exit. It makes 22 bomb placements.

The [original audit](../../tools/audit_level6_storage.py) computes reference
digests without executing the C++ port. Its input is the private directory,
including the exact manifest. The [App replay](../../tools/natural_level6_storage.py)
needs no private files. Both use the following byte order:

1. RGB: 320 by 200, eight bits per channel, row-major, once per tick.
2. All other streams: `present`, then `post_update` per tick. The 1,612
   physical bytes include the player records, other actors, visuals,
   auxiliary slots, counts and shared result. Typed actor and spawner
   projection follows [campaign_actor_backing](../../tools/campaign_actor_backing.py).
3. Player: little-endian logic clock, RNG, signed visual X/Y and velocities,
   unsigned fractions, health, score, collected and destroyed counts,
   inventory and the two HUD completion flags. The logic clock is tick
   minus 3153. The map stream contains all 11,520 object bytes followed by
   all 23,040 word-plane bytes at each boundary.
4. Damage: the three bounds and all 21,560 bank bytes, including unused
   storage. Slot 828 stays untouched through presentation 21005, is first
   overwritten during that tick, and retires during tick 21241. The
   9,009 boundaries before first use and the later inactive tail are
   both checked.

The App starts at the title three times, retaining 16501..18100,
18100..19952 and 19952..21389. Each join must agree on every checkpoint,
including input, after-nonplayer state, physical slot bytes, typed order
and displayed pixels. The two repeated ticks count only once. The existing
approach and exit checks remain independent.

```sh
python3 -B tools/audit_level6_storage.py PRIVATE_DOS_DIRECTORY
SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy ctest --test-dir build -V -R '^natural_level6_storage_(original|guard)$'
```

## Red flyers

All nine flyers on this route use the second 30-byte source in
`LIVELS.SCH`. Count a birth when the remaining budget decreases; read
the first three AI words at record offset 14 and HP minus one at offset
36 on that update. A newborn is updated immediately. The next steering
delay is `(-(tick - 3153)) % period`, not a private timer started at birth.
The speed is in 8.8 units; the near test uses a strict Manhattan distance
in pixels. These observations describe this route, not every possible seed.

| Birth tick | Period | Speed | Radius | HP | Updates to turn |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 16756 | 18 | 352 | 100 | 8 | 5 |
| 16816 | 15 | 339 | 85 | 5 | 2 |
| 16876 | 11 | 385 | 94 | 5 | 5 |
| 18984 | 19 | 369 | 93 | 4 | 15 |
| 20324 | 11 | 386 | 51 | 8 | 0 |
| 20384 | 18 | 444 | 106 | 4 | 13 |
| 21212 | 14 | 317 | 105 | 6 | 1 |
| 21272 | 18 | 421 | 79 | 5 | 7 |
| 21332 | 16 | 423 | 86 | 7 | 13 |

All four sources first spawn on tick 16756. At 17469 two red walkers are
only five pixels apart, at (561,88) and (556,88). A separate red flyer at
(406,312) removes the item from cell (51,40). The player is at (707,112).
Count physical rows, not apparent silhouettes or visible pickups.

## Ordered flight

The [flight check](../../tools/level6_campaign_flight.py) runs separately on
the original bytes and the App's physical actor records. It predicts 12,676
updates including nine births, 31 moves to earlier slots after removals,
25 damaging contacts and six conversions. For each update it compares the
entire 38-byte actor and eight-byte visual. The App also checks the typed
order, AI, movement, animation, contact flags and remaining timers, including
corpses until reward conversion. These are the same 4,889 frames as above.

The original decrements the byte timer before testing it (1000:7A9B).
Each successful source draws four words (7B5C, 7B76, 7B90, 7BAD) before
any monster steers. At 708E..70B6 a solid floor can reflect downward
movement before 70D7 checks the shared clock. There are 36 reflections
and 318 contacts with a platform but no solid floor. The flag is set in
both cases. At 749A..74FD a lethal hit disables animation and installs
kind 12, behavior 2 and countdown 25 without updating the HP byte.

There are 17 near and 859 far decisions. Unlike the [earlier endpoint
check](native_flyer_motion.md#level-6-observation), no search for a matching
velocity is permitted. On tick 20346 the small bomb at zero-based slot 8
expires before the flyer at slot 11. From seed 972940174 the first four
high words produce fragment velocities (142,-69) and (145,234). The next
two words, 62541 and 37618, produce (-377,176) at speed 386. The flyer
ends at (479,349) with fractions (24,29). Using the first pair instead
would give (-144,-19). The final draw of this tick is not attributed here.
This is a prediction from observed boundaries, not instruction tracing.
The integer pursuit check covers only these vectors, not arbitrary Real48
inputs. The [timer check](#timers-and-rewards) also accounts for the
other recorded bursts. Alternate routes are outside this comparison.

## Ordered walkers

The [walker check](../../tools/level6_campaign_walkers.py) predicts the
three grounded sources in slot order on the same 4,889 presentations.
The first and fourth sources are kind 1. The third is kind 4 but uses
behavior 3, not the second source's flight. All four draw before motion.
On ticks 16756 and 19410 the first source rolls the same speed (263);
the latter spawn dies immediately. Each update checks the entire actor
and visual record. The two streams also check that the next presentation
retains these records. Fourteen live steps move to earlier slots.

Of 23,942 walker steps, 8,451 are kind 4. There are 12 births, 13 landings,
266 ledge turns and 393 wall reflections. On 1,220 undamaged steps the
visible frame is not the cursor: advancing the animation precedes resetting
the walking range. At 1000:745B..747D nonpositive horizontal velocity after
reflection selects the first impact descriptor. Of 34 damaging contacts,
20 have zero horizontal speed, including 11 kind-1 hits showing frame 47
rather than 48. The kind-4 hit frame is 56 in either direction. Three of
the 11 fatal hits occur on the birth tick (19270, 19340 and 19410).

The timer pass includes 538 subsequent corpse visits, 271 decrements and
10 expiries. One corpse and one live walker remain at exit. Using the map
at presentation is significant: the later map gives seven different
retained corpse predictions. At tick 20994 friction changes velocity
from 129 to 87, carrying the fraction from 129 to 216 without moving a
pixel. The typed App retains the last AI flags during this motion. It
checks 1,077 walker corpse observations across both phases. The expiry
count does not establish reward draws or their subsequent lifetime.

## Enemy pickups

For each kind-4 walker and flyer, [the pickup check](../../tools/level6_campaign_pickups.py)
starts with the pre-motion coordinates, including the first visit by a
new spawn. The scan origin at 1000:655B is one row and one column above
the interior cell `(y // 8) * 180 + (x + 4) // 8`. At 1000:732C..737F
the two calls to 5AFD therefore probe **interior - 1**, then **interior
+ 180**. Each sees writes by earlier visits. Glyphs 67h..72h are consumed;
5B68..5B7F clears the word and glyph for unflagged words. The flagged-word
case (keep the word, write FFh) has a synthetic control but does not occur
among these ten pickups.

The original presentation and post-update snapshots give 42,254 probes,
including 305 repeat visits within an update. All ten pickups are by
flyers. The first call removes five items (17265, 17328, 17724, 17734,
17735), the second five (17469, 17643, 17758, 19786, 20920). Both map
entries are zero at each affected cell after the update. Only the first
call can seed the cell above. No first-call removal requires that branch
on this route; the checker rejects such an input. On the second call at
20920, the word above cell 10145 remains 86.

The original recording has **no intermediate map snapshot**. The App
additionally compares both planes at `after_nonplayers` against the
prediction from presentation, before player and effect updates. This is
34,560 bytes per tick, including all untouched cells. At 17265 restoring
glyph 109 and word 16505 at cell 9067 at this checkpoint alone leaves the
final hashes unchanged but must fail the comparison. Conversely, 42
non-pickup probes see a change by the end of the tick: the final map is
not an interchangeable input to the actor pass.

## Timers and rewards

The [timer check](../../tools/level6_campaign_timers.py) follows all
4,889 updates in the same physical pass as flight. It uses the two
observed DOS boundaries, not a second run or an inferred extra frame.
There are 4,430 behavior-2 steps (including the walker corpses counted
above), 2,221 decrements and 53 steps after a retirement changed the
slot. The 17 deaths leave 16 expired corpses and one at the exit.

At 1000:766D the corpse draw uses Random(100); the sound choice follows
before either of the two fragments draws its velocities. A second corpse
on that update therefore starts six words later. At tick 19066 slots 0
and 6 roll 56 and 41: both produce kind 19. At tick 21042 slots 2 and 4
roll 37 (no reward) and 58 (kind 19). The last roll on the route, at
21146, is exactly 40 and produces kind 19. In all, eleven rewards appear.
Nine expire. The two pickups are kind 19 at 20405 and kind 24 at 20421,
with 22 and 78 timer units still left. The speed draw precedes gravity;
the old hotspot still applies until the score marker takes over. The
resulting vertical speeds in 8.8 units are -136 and -236.

The 20 small bombs, two kind-16 bombs and 16 expired corpses append
40, 10 and 32 fragments respectively. Appended fragments move immediately.
There are 6,143 behavior-5 visits, 1,824 animation advances and 258
retirements. At 19340 the retirement at slot 15 moves a newly spawned
walker from slot 17 to 16. The old tail retains sprite 44; the active
copy dies on its first step and shows sprite 48. The post-update check
includes all 99,577 inactive record and visual pairs.

The App additionally checks all 30 nonplayer slots, both counts and
the RNG seed at `after_nonplayers`. DOS does **not** supply this
intermediate sample. The 160 later allocations comprise 22 throws,
31 score markers, 104 portal effects and three launch-pad markers.
The checker covers retained bytes and constructor fields, including
the pre-step position and velocity derived from the final player speed
for throws (no side reflections here). It does not predict every later
draw, the positions of all effects or the player's decisions.

## Before player movement

At `7EEA`, the [instruction replay](natural_campaign_clear.md#post-actor-instruction-replay)
independently checks the tick, all 1,612 actor bytes, RNG seed and both map
planes across 4,889 updates (176,864,464 bytes in order). Ten updates change
terrain before the player pass. The separate live damage stream includes
394,182 debris and 34,283 collapse records. Neither stream replaces the
ordered motion and allocation checks above.

The [shared scratch check](natural_campaign_clear.md#shared-scratch)
covers DS:2074 and DS:661E. Of 163 clock polls, 27 present a HUD digit
address and 136 retain an elapsed time. Only 10 of those times survive
to the player handoff. All post-update words and all three ink samples
per tick are compared against DOS or the instruction replay.

## Consecutive contact

At update ticks 19772, 19773 and 19774 the player loses one point each
time (6 to 5 to 4 to 3). The last contact at 20190 leaves 2. Across all
4,889 updates, these are the only nonzero post-update DS:79E8 counts,
all one. DS:79E9 stays zero. The [original audit](../../tools/audit_level6_storage.py)
checks those two bytes at presentation and after the update. The
[C++ replay](../../tools/natural_level6_storage.py) also checks the
intermediate hit before the player pass has charged it.

An instruction replay of 19771..19776 and 20189..20191 starts at 7A57
from each recorded pre-update state. The hit survives to the following
presentation. 7A57 and 7A5C clear both bytes before the actor pass.
On each of the four hits, 63F0 increments the first byte, 7011 leaves
the actor's energy unchanged and 7F75 subtracts one from DS:1BAC.
Both passes (with and without the write observer) agree on the actor
handoff and post-update state. The DOS recording brackets the update;
it does not itself capture each store.

REA 6.8.0 with Ghidra 12.1.4 verified 124 instructions (382 bytes) at
62C5..6350, 63BE..63F6, 645F..6497, 7A57..7A6B and 7F40..7FAF
(exclusive ends, CS=1000). The charge window's on-disk SHA-256 is
`0d2c2b0b88f0ae025c6ec3ea384e5f21bcd2bed1c7226f8b5fdee30cf347f82c`.
The [Level 2 two-player audit](level2_flyer_contacts.md) covers the two
independent increments and the behavior-2 debit exception. Neither route
establishes that all sources of damage have identical timing.

## Limits

Across the two DOS recordings all 4,316 shared **full** 64 KiB DS snapshots
differed. There were 30 distinct offsets in the union: DS:2074..2075,
78C0..78C1, 799E, 79A0, 79A2, 79A4, 79A8..79AC, 79C4 and 16 offsets
within FF36..FF5F. The first group includes [clock samples](gameplay_frame_clock.md)
and [sound service state](sound_service_precision.md). The 16 high bytes
were fixed within each run; their origin is not established by comparing
the two snapshots. No difference touched a compared gameplay bank. This
is a scripted, single-player route, not a timing, audio, physical-input,
all-memory, or whole-game fidelity claim.
