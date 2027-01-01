# Natural fragment playback on both sides of the Level 1 handoff

Run `ctest --test-dir build -R '^natural_fragment_playback$' --output-on-failure`.
The [comparison](../../tools/natural_fragment_playback.py) starts the production
game twice with the same [two-player input](../../tests/routes/two_player_handoff.route),
once with and once without the opt-in fragment observer. Both use dummy SDL
sound and video and start at the menu. The trace is an output only. No
original state, actors or save are loaded into C++.

## What was observed

The original DOS game ran under a private display with dummy audio, one
controlled startup RNG value and normalized controls. Return acknowledges
the results and intro at their respective ReadKey waits. The 0x600-paragraph
resident loader keeps the COM interrupt stack outside the game's uninitialized
queues. The host checked the relocated 43,552-byte code body with the known
observer windows accounted for, restored the observation points, verified
the child had exited and read back a private compressed backup.

The eleven additional instruction windows give 10,792 original observations.
Three use the state **after** executing the displaced instructions: the load
through 49A3, map stamp through 4A1A and landing writes through 4B26.
The C++ comparison projects eight boundaries, preserving all 5,322 physical
slot visits. The remaining twenty observations are two auto-starts (49B0),
ten terminal selections (49FB) and eight pre-clear checks (4A29). The raw
trace includes these; the matching C++ stream does not claim their registers.

| Phase | Original point | Rows | State |
| ---: | --- | ---: | --- |
| 0 | 499D after | 5,322 | Loaded record and velocity lanes |
| 1 | 49D1 | 34 | Before the increment, including fragile starts |
| 2 | 4A0C | 34 | Chosen glyph before changing the map |
| 3 | 4A12 after | 34 | Map readback before movement or landing |
| 4 | 4A4C | 8 | Removed row and both planes cleared, before reseeding |
| 5 | 4AFA | 14 | Eligible landing, before adding frame and slot |
| 6 | 4B1E after | 12 | Landing glyph written to the record and map |
| 7 | 4B35 | 5,314 | After support, friction and landing, before movement |

The ordered stream is compact ASCII JSON, one array plus LF per observation:

```text
[tick,frame,phase,slot,bound,cell,flaggedWord,glyph,tile,below,mapWord,vx,subX,vy,subY,rng]
```

Frame is DS:78C2. The slot is the **visit's** physical slot, even after
removal, when the original loop variable at BP-2 has already decremented.
The bound is the current DS:207E. Cell, flagged word and glyph come from
BP-8, BP-12 and BP-20 (decimal offsets). The map bytes are read independently
of the record. The four signed lanes are DS:78D2..78D5. RNG is the DWORD
at DS:1AFE. Frame plus 3 gives the route tick on Level 1; frame plus 349
gives it on Level 2. Neither formula describes a real-time clock.

## What frame-end snapshots miss

- **Restart:** At tick 245, slot 201 at cell 1360 advances from 76h to 77h.
  The original writes 77h, then stamps 76h in the very same update:
  vertical speed is 88 and (242 + 201) modulo 6 is 5. There are four such
  restarts. At tick 924 slots 203 and 204 restart but 205 keeps 77h.
- **Fragile starts:** At ticks 253 and 255 a 3Bh glyph on FFC1h or FFC0h
  first becomes 76h in the record. The first map stamp is already 77h.
  On termination these two fragments use one Random(5) draw each and stamp
  6Bh and 6Dh respectively. They do not dissolve.
- **Ordinary terminals:** Eight visits stamp FFh, remove the record and
  clear both planes before the next presentation. At tick 927 two such
  visits use slot 203 in succession, with flagged words C00Ch and C00Dh.
  Deduplicating on tick and slot would discard the second record.

The older Level 2 chain remains evidence for its four samples, not a rule
that a visible glyph always changes on the next frame. That diagnostic now
uses the same `DebrisRecord::advanceShatter` as production.

## Independent cross-checks

For ticks 4-384 and 731-932, concatenate presentation then post-update.
Each boundary starts with little-endian `<IBBHIHHH`: route tick, post flag,
level, frame, RNG, flame count, debris count and collapse count. Counts
come from DS:2076, DS:207E minus 199 and DS:2080. Append the complete
object bytes followed by little-endian map words (10,949,880 map bytes
over 1,166 boundaries). RGB takes all 583 gameplay presentations plus
ticks 660 and 730 at ReadKey, in order, 320 by 200 by three bytes each.
These streams and all ordinary replay files must agree with observation
disabled. The comparison rejects missing, reordered or altered events,
even when the changed glyph is overwritten before the next screenshot.

SHA-256 identities:

- LEZAC.EXE: `7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`
- DOSBox: `9213fb131e11cb195bdff40c24513740ce497c5caf1cef1900ad1faad5c5026b`
- Original observer: `8d9306c61947923e7087516b9e9731215c838610378a66dbb57dabc9e4190e93`
- Resident loader: `d32519b4a4ee25d06002ac0598db9bd5376ee1dfa238daa290fba2e32edc2e11`
- Uncompressed original events: `667e0cc4397a34c48a52923f37de2304f1d355421c71d808c05c181852496a4d`
- Ordered eight-phase projection: `15ccfdb088639a6bca1f8f720494c963d3b0419e7aa660060b532873437a885d`
- Clock, live counts and maps: `7c2eef3834831caee35794e7675cf505320e1bb2988fbc2fafe0bfa0d59adc30`
- Private archive: `62a11d02cb5c20aea09d32ef6bc46ca13e31205b536c45b1bd7b32f4f8193fbc`

This is one natural input route. It does not establish other shatter paths,
all explosion and collapse sprites, all clock phases, wall time, physical
keyboard behavior, sound output or whole-game fidelity. The broad playback
and counter items remain open. No RAM images or screenshots are in Git.

## Campaign fragment phases on Levels 5 to 7

The [instruction audit](../../tools/audit_level7_actor_pass.py) reproduces
the same eight observation points from the private DOS campaign recordings.
Each update starts from its recorded pre-update data and planes, with a
synthetic caller stack and the relocated original code at 7A57. It runs
through 7EEA to 8283. The captured post-update maps, actor backing and
RNG are comparison targets, not replay inputs. The existing full-data
difference checks still apply; this is not interrupt timing evidence.

The after-instruction observations above use the next instruction at
49A4, 4A1B and 4B27. At 4A1B the audit requires the preceding store at
4A18: the branch at 49CF can skip it. The phases below count each route
tick once, even when two replay windows include it.

| Level | Updates | Loads | Advances / selections / stamps (each) | Removals | Landings | Restarts | Moves |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 5 | 3,500 | 186,955 | 104 | 39 | 61 | 36 | 186,916 |
| 6 | 4,889 | 395,286 | 167 | 155 | 103 | 65 | 395,131 |
| 7 | 1,693 | 39,879 | 23 | 64 | 23 | 9 | 39,815 |

All six remainders occur at the landing test on each level. In 24 cases
a restart follows a stamp at the same cell in the same update. On Level 7
this happens at ticks 22619 and 22656. A comparison of the final map or
the next visible frame cannot prove the order of those writes.

The C++ campaign damage scout writes the ordered stream alongside the
ordinary replay. The [seven SHA-256 checks](../../tools/natural_campaign_clear.py)
bind both sides of each join, the shorter Level 6 approach and the Level 7
gameplay window through tick 23812. Level 6 ticks 16501 through 18100
require a present but empty file. No sidecar is required for pickup-only
or ordinary campaign scouts.

```sh
ctest --test-dir build --output-on-failure -R '^(natural_level5_storage_original|natural_level6_storage_original|natural_campaign_clear_cpp|boss_effect_playback_guard)$'
```
