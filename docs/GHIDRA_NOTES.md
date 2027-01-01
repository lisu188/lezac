# Ghidra Notes for LEZAC.EXE

Ghidra 12.0.4 imports `LEZAC.EXE` as:

- Loader: `Old-style DOS Executable (MZ)`
- Language: `x86:LE:16:Real Mode`
- Entry: `1000:7783`
- Header size: `0x770`

`--debug-shipped-file-manifest` pins the oracle file set used by these notes:
14 shipped files, aggregate size `193537`, `LEZAC.EXE` size `52384`, MZ header
paragraphs `119`, image base `0x0770`, and image size `50480`. This keeps
Ghidra offset-to-file-offset assumptions tied to the exact binary currently in
the repository. It also scans lowercase runtime filename anchors in the
executable image: ten unique names and 15 references, including `proefs.son` at
`1000:0626`, `gran.mst` at `1000:2AD4`, and `livels.sch` at `1000:2EF3`.

The executable is a Borland/Turbo Pascal DOS program. The original on-disk far
segment references are relocated by the MZ loader. For example, the on-disk call
bytes targeting `082d:0000` are relocated by Ghidra into memory at
`182d:0000`.

## Confirmed Routines

| Address | Name | Notes |
| --- | --- | --- |
| `1000:06ab` | animation state initializer | Writes the seven-byte animation cursor used at `actor + 0x16`: current/start/end/counter/delay/mode/step. |
| `1000:0c33` | level loader | Opens/seeks in `LIVELS.SCH`, reads the level header, allocates level buffers, reads compressed layers and entity blocks. |
| `1000:0630` | load PROEFS.SON | Opens `PROEFS.SON`, reads step count `0x0082`, allocates and reads `0x82 * 6` payload bytes. |
| `1000:0faa` | level loader wrapper | Sets up stack frame and calls `1000:0c33`. |
| `1000:0fbe` | sound tick / INT 1Ch playback | Uses `DS:79c4`, `DS:78c0`, `DS:79a0..79a2`, and the `DS:79c0` sound-bank far pointer to drive PC speaker output. |
| `1000:165a` | queue sound if priority allows | Latches pending sound cursor/priority from `DS:2074`/`DS:799f` into `DS:78c0`/`DS:799e` when no sound is active or the new priority can preempt. |
| `182d:0000` | `rle3_decode` | Decodes the two `LIVELS.SCH` compressed layers from 3-byte run commands. |
| `1000:2efd` | new game state | Opens `LIVELS.SCH`, initializes player state, lives/energy flags, and level globals. |
| `1000:3358` | remove actor slot | Compacts 0x26-byte actor records and adjusts ordering in other active lists. |
| `1000:3587` | update camera | Computes tile-aligned scroll offsets from player coordinates and level dimensions. |
| `1000:370e` | tile fragmentation/collapse | Marks damaged tiles and queues 0x0b-byte falling/debris records. |
| `1000:1091` | keyboard IRQ handler | Reads port `0x60` and tracks scancodes for both players. |
| `1000:26e8` | startup/input setup | Sends keyboard typematic commands, saves `INT 09h`/`INT 1Ch`, installs handlers, and allocates runtime buffers. |
| `1000:6053` | entity update candidate | Updates object animation, positions, controls, and collision/object behavior. |
| `18ac:00f4` | transparent blit/object draw | Copies sprite pixels with zero treated as transparent. Palette index `0xff` is visible. |

`--debug-sprite-blit-contract` exercises that blit rule through the C++ renderer:
source index `0` preserves the destination framebuffer, while every nonzero
source index is copied through the active palette, including visible `0xff`.

## Recovered Input and Sound Paths

- `1000:6813..68C4` implements weapon switching as a per-player byte counter:
  hold both horizontal controls for at least five updates, then release. The
  accepted path at `1000:6844` requests cursor `0x0024` at priority 2 before
  selecting the next populated bomb slot. The natural runtime capture recorded
  `runtime_hold_counter=0x14`; the C++ diagnostic reports
  `weapon_switch_sound=ok`.
- `1000:68C5..6967` cancels simultaneous Up+Down, gates portal and launch-pad
  activation on Down, and recognizes tile `0x27` as the launch center. The
  launch request at `1000:6924` uses cursor `0x0035`, priority 5, velocity
  `-2000`, and a short-lived visible frame-`0x5B` mode-5 marker. The older
  invisible/sentinel interpretation is superseded by actual level-6/7
  launch captures (see `recovery/launch_marker_runtime_2026-09-06.md`). The C++
  `launch_pad_route` covers the recovered route and rendered checkpoints.
- The scanner request at `1000:5E81` is reachable only from actor mode 6.
  Shipped constructor immediates, direct actor-mode stores, and all 15 level
  spawners exclude that value, so its natural-capture blocker is
  `shipped_actor_modes_exclude_6`. It remains a runtime-seeded evidence target,
  not a natural shipped-gameplay claim.

Ghidra decompilation is not very useful for the Pascal code because of 16-bit
segmented pointers and runtime helper calls, but disassembly was useful enough
to confirm the file and RLE formats used by this port.

## Level RLE

The routine at `182d:0000` takes source and destination far pointers plus a
target output length. It does not use the compressed byte count directly; the
record length is used by the caller to advance in the level file.

Each command is:

```text
u8 command
u8 first_value
u8 second_value
```

The high nibble of `command`, plus one, is the first run length. The low nibble,
plus one, is the second run length. The Pascal routine writes each run with an
inclusive loop and then advances by the nominal run length, so adjacent runs
overwrite one byte at the boundary. The C++ port preserves this compatibility
quirk.

## Confirmed Data Files

- `BOMPAL.PAL` is exactly 768 bytes: 256 VGA RGB values using 6-bit channels.
- `SFONLEF.ZBG` is the 320x200 mode-13h title screen (the "LARAX & ZACO"
  logo art), recovered from the original display routine at Ghidra
  `1000:030b` (the main-menu handler) and its decoder at `1000:82d0`. The
  layout is: a 768-byte VGA palette, a 2-byte little-endian RLE-payload
  length (`0x82f2` = 33522), then a nibble-paired RLE where each 3-byte group
  `(b0, b1, b2)` emits `(b0>>4)+1` copies of `b1` followed by `(b0&0x0f)+1`
  copies of `b2`. The caller at `1000:0478` requests `0xfa00` bytes. The last
  group (`3f 01 01`) advances the cursor from 63,995 to 64,015. The inclusive
  stores at `1000:836c` and `1000:83bd` also write the endpoint, so offsets
  64,000 through 64,015 are outside the visible 320x200 image. The menu
  routine loads it via `call 1000:030b` then overlays art with `call
  1000:2226` and handles keys `1/2/i/z/r`, so the original main menu *is*
  this title image (not a text menu). The earlier "PCX-style 321x388"
  reading was wrong: that stride produced horizontal-shear noise. Levels do
  not use `SFONLEF.ZBG`; the gameplay sky is a vertical gradient
  (top `RGB(16,8,52)` to horizon `RGB(113,60,28)`) sampled from original
  frames.
- `CARO.CAR` starts with a big-endian 16-bit tile count, followed by raw 8x8
  indexed tiles.
  `--debug-core-resource-raw-roundtrip` verifies all three raw files against
  the converted JSON resources: `BOMPAL.PAL` size `768`, `SFONLEF.ZBG` size
  `34292`, visible background pixels `64000`, `CARO.CAR` size `8450`, tile
  count `132`, tile payload `8448`, and checksum-style sums/XORs pinned in
  CTest.
- `FONTS.SPR`, `PROVA.SPR`, and `BOMOMIMK.SPR` start with an 8-bit sprite
  count. Each sprite then has 8-bit width, 8-bit height, and raw indexed pixels.
  `FONTS.SPR` stores large `A-Z`, compact `A-Z`, compact `0-9`, then period,
  colon, semicolon, comma, exclamation, and apostrophe/accent glyphs.
  `--debug-sprite-raw-roundtrip` verifies the converted JSON for all three
  sprite banks matches the shipped raw layout byte-for-byte: 250 sprites,
  46,843 raw bytes, 46,340 pixel bytes, 21,396 zero pixels, 24,944 nonzero
  pixels, and 369 visible `0xff` pixels. `--debug-sprite-layout-static-model`
  independently walks the original `.SPR` count/header/payload streams and
  pins per-bank sizes, first/last sprite dimensions, max dimensions, and
  zero-trailing-byte consumption for `BOMOMIMK.SPR`, `PROVA.SPR`, and
  `FONTS.SPR`.
- `RECS.DAT` starts with an 8-bit record count. Each record is a little-endian
  32-bit score, an 8-bit reached level, and an 8-byte name padded with `:`.
  `--debug-records-raw-roundtrip` verifies the shipped 92-byte file against
  `src/RECS.DAT.json`: seven 13-byte records, all level `8`, all encoded names
  `aga:::::`, score sum `3508890`, top `541200`, cutoff `474930`, byte sum
  `6047`, weighted byte sum `278918`, and XOR `0xdd`.
- `PROEFS.SON` starts with little-endian word `0x0082`. Disassembly of
  `1000:0630..06aa` treats this as a count of 130 six-byte sound steps and
  reads `0x82 * 6 = 780` payload bytes into the sound bank. The converted JSON
  still preserves the same payload as six 130-byte chunks for compatibility
  with the earlier approximate renderer; `--debug-son-raw-roundtrip` verifies
  that no payload bytes are lost. `--debug-sound-loader-static-model` pins the
  shipped loader bytes that copy `proefs.son`, read the two-byte count into
  `[BP-0x82]`, multiply that count by six, and read the resulting 780 payload
  bytes through the `DS:79c0` sound-bank pointer.
- `GRAN.MST` is the level-7 boss actor file. The shipped executable references
  the length-prefixed `gran.mst` literal at `1000:2AD3` from exactly one
  callsite, `1000:2E78..2E8A`: `cmp byte [DS:79B7], 7` gates the load on the
  current-level byte equal to 7, then pushes the far filename pointer plus two
  `0x64` anchor words and calls the generic actor-file reader at
  `1000:08A5..0C32`. The reader walks the file as
  `[count N:1][N x 38-byte actor records][N x sprite byte]
  [N x (dx:int16, dy:int16)][count M:1][M x 16-byte entries]`, which consumes
  the shipped 399 bytes exactly with `N=7`, `M=6` (the earlier `7 * 57`
  guess described the byte total only, not the field layout). The records are
  appended to the actor table at `DS:0x1BAE` with stride `0x26`; each record's
  sprite byte (shipped `46,46,45,45,40,42,43`, inside the recovered
  `BOMOMIMK` monster frame range `39..55`) is passed to overlay routine
  `08AC:0517`, and each `(dx,dy)` pair positions a visual entry at
  `DS:0xC21E` (stride 8) offset from the caller's `(100,100)` anchor. Records
  2..N carry serial numbers in `+0x0e` that the reader rebases by the
  `DS:0x79F9` count, get byte `+0x25` linked to the head record index, and the
  16-byte entries are appended to the `DS:0x79EA` table with their first two
  bytes rebased as visual-entry indexes; `DS:0x208D` grows by `N`.
  Live level-7 snapshots from `tools/seed_original_level.py` resolve the
  remaining indexing ambiguity: actor slot 0 and motion-link slot 0 are
  reserved, so both populated tables are one-based. `DS:C496` is 2 before
  GRAN and 9 after it, making the visual rebase `+2`, not `+4`. The resulting
  visual slots are head 6 at `(100,100)` and segments 7 `(92,118)`, 8
  `(139,117)`, 5 `(88,116)`, 4 `(93,110)`, 3 `(142,104)`, and 2
  `(138,110)`; all six populated link records target head visual 6.
  `tests/fixtures/boss_runtime_original_level7.txt` preserves the raw eight
  actor and eight link slots. `--debug-boss-runtime-evidence` parses only live
  slots `1..7`/`1..6`, reads behavior at actor `+0x15`, and checks the complete
  mapping against the C++ boss model. It also compares each link's static
  `gain`, `mode`, `radiusX`, `radiusY`, `offX`, `offY`, and `biasY` fields
  against `bossLinks_`, confirming all six records and the two-spring /
  four-orbit split. Runtime-advanced `phase`, `outX`, and `outY` remain outside
  that claim.
  `--debug-gran-static-consumer-model` pins the 12 instruction/literal byte
  windows and reparses the shipped file with this layout. Its
  `original_runtime_claim=0` is intentionally scoped to that static-only
  diagnostic; the live model separately reports
  `original_runtime_placement_claim=1` and
  `original_runtime_timing_claim=0`. Runtime JSON loading still preserves the
  historical
  `7 * 57` storage split for byte preservation, and `--debug-gran-raw-roundtrip`
  independently loads both `GRAN.MST` and `GRAN.MST.json`, flattens their
  seven opaque records, and reports `raw_json_match=1` only when the converted
  JSON bytes exactly match the shipped 399-byte file. The
  roundtrip also pins an opaque byte profile for comparison work only:
  aggregate `byte_sum=12560`, `weighted_sum=337318`, `nonzero_bytes=249`,
  `zero_bytes=150`, `xor=0x0c`, and record sums
  `631,2230,1389,1242,1780,2720,2568`.
- The boss runtime semantics were then recovered statically from the actor
  engine: actor field `+0x00` is the kind (head `0x1E`, segments `0x1F`),
  `+0x15` is the behavior/state byte that dispatches the update (head `6`
  runs the head brain at `1000:5CB0`; segments `5` ride the static-decay
  state but are kept alive by the kind-`0x1F` refresh at `1000:6350` that
  pins `+0x02` to `0xFA`), and `+0x03`/`+0x04` are facing anim-set indexes
  into the byte-pair table at `DS:0x58/0x59` (boss rows: `0x0e` frames
  `41..42`, `0x0f` frames `43..44`, `0x10` frames `40..40`). On level 7 the
  sprite selector at `1000:2C90` loads `PROVA.SPR` instead of
  `BOMOMIMK.SPR`, so boss sprite indexes address that bank. The head brain
  recomputes terrain flags over its `+0x0e` lo/hi tile box (5x4), charges
  toward the nearest player every 29 ticks with a grounded jump, bounces at
  half speed, and takes per-frame damage from flame tiles `0x75` sampled in
  every second box column (doubled when the owning bomb's power byte exceeds
  1); overkill beyond the HP byte `+0x24` decrements the lives byte `+0x02`
  with byte-wrap HP refill, and a lives underflow calls the death chain at
  `1000:5BCC`, which converts every segment whose `+0x25` matches the head's
  `+0x12` index (plus the head) into kind-`0x0E` timed bombs and calls
  tile-trigger key 1000 through `1000:5740`. The earlier interpretation as
  a 1000-point award was wrong: the routine rewrites the six gate tiles.
  [Continuous defeat evidence](recovery/boss_defeat_runtime_2026-09-06.md)
  now covers conversion, physics, half-rate fuses, explosions and cleanup.
  Segment motion runs entirely through the 16-byte
  `DS:0x79EA` link entries (count `DS:0x79F9`), recomputed each frame by
  `1000:432A` before the actor loop and applied by `1000:5872` per serial
  byte in `+0x0e` lo/hi and `+0x10` lo (bit `0x80` mirrors the spring
  contribution): mode byte `0xFF` orbits the anchor visual through a
  128-step `Sin(i*6.28/128)` table at `DS:0x7BDA`, other modes act as
  springs `(target - self + offset) * gain` with a per-axis velocity
  pull-back. `--debug-gran-boss-model` pins the selector and anim-table
  bytes and prints the decoded boss table; the C++ port now consumes this
  model in `spawnLevel7Boss()` (level index 6), spawning head visual 6 at the
  `(100,100)` anchor with segment visuals 2, 3, 4, 5, 7, and 8 at the live
  original offsets. `--capture-frame-sequence boss_level7` records the
  natural level start and later motion checkpoints with boss metadata; the
  boss is offscreen at the natural initial camera position in both the
  original and the port.
  `tools/check_gran_usage_guardrail.py` still restricts `gran_` access: the
  named live consumer `spawnLevel7Boss` plus debug/roundtrip paths only, so
  no additional live gameplay path may consume `GRAN.MST` without extending
  the recovered-consumer evidence.
- The C++ loader now defaults to the shipped files themselves, while
  `LEZAC_LOAD_JSON_ASSETS=1` keeps the converted JSON path available for
  diagnostics. `--debug-original-asset-load` verifies that the original-asset
  path produces the same runtime palettes, background, tiles, sprites, records,
  sound payload, GRAN bytes, and level structures as the JSON path.

## Level Entity Blocks

After the two compressed `LIVELS.SCH` layers and two extra words, the level
loader reads three counted fixed-size blocks:

- 30-byte records are monster spawners. The runtime loop around
  `1000:7a6b-7c2c` checks enabled/budget/live-count/cooldown fields and creates
  active 0x26-byte actor records. Observed monster kinds are `1`, `2`, `3`, `4`,
  `6`, and `9`. Spawned actors retain a source-spawner id so actor removal can
  return the live slot to the spawner. The fatal damage branch at
  `1000:74a6..7513` sets state `2`, kind `0x0c`, timer `0x19`, and, when
  `actor+0x25 > 0`, immediately returns the source live slot around
  `1000:74e6..74f9`; the later death-timer removal must not return it a second
  time.
  The last two bytes are split in runtime use: byte `0x1c` reloads the spawner
  cooldown and byte `0x1d` is passed to the actor animation initializer as a
  delay value.
- In the shipped level records, the normal monster kinds observed are `1`, `2`,
  `3`, and `4`. The executable uses lookup tables rather than the monster kind
  as a direct sprite index. The currently confirmed zero-based `BOMOMIMK.SPR`
  normal animation ranges are: player 1 `0..18`, player 2 `19..37`, kind 1
  left `43..44`, kind 1 right `45..46`, kind 2 `39..41`, kind 3 `49..51`, and
  kind 4 `53..55`. The adjacent frames `42`, `47`, `48`, `52`, and `56` are
  impact/extra frames from related tables, not ordinary looping frames.
- `LIVELS.SCH` contains 15 enabled monster spawner records across levels 1..6;
  level 7 has none. Their shipped monster-kind counts are kind 1: seven, kind
  2: two, kind 3: three, and kind 4: three. Behavior values are behavior 3:
  nine records and behavior 4: six records.
- `1000:0f07..0f29` loads count times 30 bytes at `DS:74c6`. The words at
  +0/+2 are pixel x/y; +4 is a separately stored cell and +6 equals
  `wordLayer[storedCell]` in all 15 shipped rows. Only the first Level 4
  record (file `0x3b1f`, cell 2149) stores a nonzero word, `0x002d`.
  Thirteen cells equal `(y / 8) * width + x / 8`. Both Level 2 rows
  (`0x12ef`, `0x130d`) store cells four rows lower: 4971 and 3250, **not**
  4571 and 2850. Keep the original JSON names `tileIndex` and
  `savedWordOrLink` and preserve both words when repacking. Only the
  shipped-bank diagnostic checks this relationship.
- At `1000:7b02` and `7b08` the spawn loop pushes +0 and +2. In controlled
  [spawn passes](../tools/frame_spawner_oracle.py) from `7a57` up to
  `7c3d`, use one shipped row at a time with seeds 0, `12345678h` and
  `ffffffffh`. Compare the initial cooldown, ready (1), disabled, no
  budget, no live allowance and full actor table. Complementing +4..+7
  in each pair left registers and all other memory identical (270 pairs).
  Changing each coordinate byte separately in the ready cases moved the
  new visual (180 controls). This does not establish a use for the stored
  words elsewhere or make them safe to discard.
- Monster reward sprites follow `BOMOMIMK.SPR` indices `61..67`, matching the
  score table sequence found at executable file offset `0xb1c6`, which maps
  through the pinned MZ image base `0x0770` to Ghidra offset `1000:aa56`:
  present `61`/2000, first aid `62`/1000, hot dog `63`/1500, jolly cloud
  `64`/2000, yellow bomb box `65`/3000, green bomb box `66`/1000, and big
  diamond `67`/5000. `--debug-bonus-reward-static-model` validates those seven
  score words directly from `LEZAC.EXE` and separately verifies that the C++
  sprite mapping `61..67` is in-bounds in the loaded `BOMOMIMK.SPR` bank.
  `--debug-monster-sprite-table-model` pins the broader sprite table, while
  `tests/fixtures/monster_sprite_consumption_original_level1.txt` now proves
  one concrete original runtime sequence. Its frame-257 pre-impact checkpoint
  is sprite `44`, while the authoritative run is
  `pre_sprite_runs=44x4,43x2`: sprite `44` at frames 257..260, then sprite
  `43` at frames 261..262 (`last_pre_fatal_sprite=43`). Fatal frame 263
  changes that actor directly to kind `0x0c`, state `2`, raw timer byte
  `0x19` (decimal 25), and sprite `47`; the impact and corpse are the same
  observed frame (`impact_equals_death=1`). The timer decrements to 1 on the
  original governed cadence while sprite `47` persists for 49 sampled
  original ticks through frame 311. The port represents that governed-time
  interval as 120 engine frames at 60 Hz.

  Corpse expiry at frame 312 creates a Present actor on sprite `61`, delayed
  rather than spawned on the fatal tick. It remains visible for 54 observed
  original ticks before the driven route collects it at frame 366 and score
  changes `50 -> 2050`. This runtime reward evidence is scoped to that
  Present/sprite `61` path; sprites `62..67` retain static table evidence only.
  Its original actor row has timer byte `+2 = 100`, initial vertical velocity
  `-200`, and subsequent observed movement. The port's `BonusDrop` is still
  static, so the promoted consumption claim covers sprite identity, observed
  visibility, and collection, not exact reward physics or presentation.
  The route's input and player coordinates are explicitly exogenous; raw
  actor/visual rows, sprite words, timers, RNG, and score transitions are
  authoritative. Starting from `RandSeed=0x90e25b93`,
  expiry makes exactly six draws through the Turbo-Pascal generator:
  `0x003b95e0 / Random(100)=59`,
  `0x69716d61 / Random(20)=13`,
  `0xfea526e6 / Random(600)=389`, `0x88785a7f / 136`,
  `0x84fb407c / 443`, and `0x0a08326d / 168`. These select the Present,
  direct-sweep cursor `0xea81`, and two kind-`0x0b` transition effects with
  velocity pairs `(89,-164)` and `(143,-132)`.

  `--debug-monster-sprite-consumption-evidence` replays the production damage,
  corpse timer, renderer, delayed Present reward, and collection paths and
  reports `original_runtime_claim=1`. The port currently consumes the four
  transition-effect RNG draws without instantiating or drawing those two
  effect actors; it also does not reproduce the Present actor's timer/motion.
  The checkpoint screenshots are not a promoted paired pixel comparison.
  Therefore the focused runtime mapping is confirmed while `visual_claim=0`
  and the repository-wide `original_fidelity_claim=0` remain.

## Actor Movement Behaviors

The shipped spawners use actor behavior values `3` and `4`.

- Behavior `3` is a ground walker. The C++ reconstruction uses randomized actor
  parameter `ai0` as an 8.8 fixed-point horizontal speed magnitude, applies
  gravity, and flips direction/profile on wall or ledge collision.
- Behavior `4` is shared-clock retarget/random movement. Steering runs when
  the 16-bit `DS:78C2` frame counter is divisible by `ai0`, not on a private
  actor countdown. `ai1` is the signed 8.8 movement magnitude; a strict
  Manhattan distance below `ai2` selects normalized homing with truncation
  toward zero, otherwise X then Y draw `Random(2*ai1)-ai1`. A new actor waits
  with zero velocity until the shared gate. Two original level-3 traces pin
  318 production motion transitions; see
  `docs/recovery/behavior4_runtime_2026-08-10.md` for the bounded claim.

The behavior-4 arm is `1000:7062..714F`, with the modulo gate at `70D7`.
`1000:728C..731B` belongs to behavior-3 facing reselection, not behavior 4.

Active monsters now use the original-style signed 8.8 velocity fields and
fractional accumulator bytes. The integration helper mirrors the byte-carry
logic at `1000:73e5..741b`: add the low velocity byte to the fractional byte,
then add the signed high velocity byte plus carry to the integer position. This
preserves the original floor-style behavior for negative fractional velocities.
`--debug-monster-motion-model` now locks that 8.8 carry behavior and the current
behavior `3`/`4` branch hypotheses in a synthetic fixture, including kind-1
directional frame selection and behavior-4 shared-clock retargeting. This is a
regression oracle for the current reconstruction model, not proof that the
remaining AI/collision rules are exact.
The following older capture tooling retains its historical target names. Its
`728C..731B` target was misattributed; use the new lockstep sampler for actual
behavior-4 motion. The old fixtures remain parser/static regressions only.
`--debug-behavior4-runtime-oracle` is the normalized evidence parser for future
DOSBox-debug behavior-4 captures. It requires runtime `CS`/`DS`, semantic
spawner and actor before/after records, target/player-dead state, and
breakpoints covering the spawner loop `1000:7a6b..7c2c`, behavior-4 branch
`1000:728c..731b`, and 8.8 integration `1000:73e5..741b`; optional `DS:` dumps
are segment-checked and byte-counted. Current checked-in fixtures are synthetic
or malformed parser coverage only and carry `visual_claim=0`.
`--debug-behavior4-static-model` pins the shipped `LEZAC.EXE` byte windows for
those same six anchors and keeps the capture target map tied to original code
before any live behavior-4 fixture is promoted. It intentionally remains a
static model with `visual_claim=0`.
`tools/capture_original_behavior4_procmem.sh` exposes guarded process-memory
freeze targets for the same anchor set, including `behavior4_motion_start`
at `1000:728C` plus `1000:7A6B`, `1000:7C2C`, `1000:731B`, `1000:73E5`, and
`1000:741B`, when debugger command submission is unreliable. Live runs require
`LEZAC_BEHAVIOR4_APPROVE_PROCMEM=1` and
`LEZAC_BEHAVIOR4_APPROVE_RUNTIME_INSTRUMENTATION=1`, emit
`behavior4_procmem`, and generate a non-promoted candidate fixture until the
semantic spawner/actor/player rows are filled. The live status line now carries
`freeze_runtime_patch_applied=` beside `freeze_observed=`, so route-sweep
manifests preserve patch-loaded no-freeze evidence without reopening the child
capture manifest.
`tools/sweep_original_behavior4_procmem_routes.py` batches that fallback across
route/timing hypotheses and can escalate from the default branch/integration
pair to all six anchors with `--all-targets`; `--route-preset branch-x2`
replays only the focused `x:2.00` branch smoke route for scenario/target
combinations that need a small retest. The sweep still emits only
`behavior4_procmem` capture manifests and non-promoted candidates.
`tools/summarize_behavior4_procmem_route_sweep.py` triages those manifests into
completed capture counts, observed freeze counts, `observed_targets=`,
patch-loaded no-freeze counts, `patched_no_freeze_targets=`, total
`runtime_patches_applied=`, candidate readiness, and per-capture
`--debug-behavior4-runtime-oracle` commands before any fixture is considered
for promotion. Use `--require-runtime-patch` to reject sweeps that never armed
the runtime patch, and `--require-target-freeze <target>` when a generic
spawner/integration freeze is not enough evidence for the behavior-4 branch.
With `--write-ready-manifest`, ready sweep candidates are emitted as
`debug_capture_ready_candidates` manifests for
`tools/run_debug_capture_ready_manifest.py`, reusing the existing behavior-4
runtime-oracle execution path. Three 2026-06-17 WSL smoke runs reached runtime
metadata and loaded the `01ED:728C` branch-start patch on before-bomb routes
`x:2.00` and `x:5.00,m:0.50,x:2.00`, plus before-route route `x:2.00`, but
each summarized as a patch-loaded no-freeze candidate with no ready fixture
rows.
The same day, an all-anchor before-route `x:2.00` pass at
`/tmp/lezac-behavior4-all-anchor-before-route-x2` loaded all six target patches.
It froze `spawner_loop_start`, `integration_8_8_start`, and
`integration_8_8_end`, while `spawner_loop_end`, `behavior4_motion_start`, and
`behavior4_motion_end` remained patch-loaded no-freeze targets. The new
target-freeze gate rejects `behavior4_motion_start` on that manifest, preserving
the result as level-1 route-pruning evidence rather than behavior-4 branch
semantics.
A focused level-3 spawner branch smoke at
`/tmp/lezac-behavior4-spawner-level3-branch-x2` then used scenario
`monster_spawner_behavior4_level3`, targets `behavior4_motion_start` and
`behavior4_motion_end`, timing `before_route`, and route `x:2.00`. Both
captures loaded runtime patches with `runtime_cs=01ED` and `runtime_ds=0C8F`,
but the summary recorded `observed_freezes=0`, `runtime_patches_applied=2`,
`patched_no_freeze_candidates=2`, and
`patched_no_freeze_targets=behavior4_motion_start,behavior4_motion_end`.
Inspected route and tail frames stayed in live gameplay with bomb effects, so
this is additional route-pruning evidence and not a behavior-4 branch fixture.
`tools/check_behavior4_runtime_oracle_fixtures.py` keeps that fixed synthetic
baseline while allowing future `behavior4_runtime_oracle_original*.txt`
fixtures only when they parse as valid runtime evidence and have matching CTest
coverage.
`tools/check_optional_original_oracle_fixtures.py` keeps the behavior-4,
actor-update, and contact-scanner optional-original fixture gates aligned.
`tools/check_visual_claim_guardrail.py` requires every checked-in DOSBox oracle
fixture to carry an explicit `visual_claim=0` or `visual_claim=1` line; claims
remain `0` unless original frame/presentation evidence has been promoted.
Promoted fixture entries must be recorded in
`docs/recovery/visual_claim_promotions.md` with original, C++, comparison frame
artifacts, and a checked-in frame-compare bundle whose summary reports
`promotion_ready=1`. The CTest self-test for
`tools/check_visual_claim_guardrail.py` exercises a synthetic promoted fixture
and rejects missing checked-in artifacts or unready bundles.
Original-runtime fixtures that came from DOSBox/debugger captures are tracked
separately in `docs/recovery/runtime_evidence_ledger.md`.
`tools/check_runtime_evidence_guardrail.py` requires every checked-in original
runtime fixture to remain `temp_copy=1`, include runtime `CS`/`DS`, and keep
`visual_claim=0` until there is separate rendered-frame evidence. The fixture
ledger points to `docs/recovery/original_runtime_fixture_notes.md`, and the
checker requires that supporting note to name each fixture it backs.

The C++ collision/passability model currently treats destruction-progress tiles
as solid except passable object cells. A cell is passable when its tile is the
portal tile `0x45`, a bomb-object tile `0x67..0x72`, or when its decoded
word-layer value is a nonzero low physical-object word (`word < 0x4000` and not
flagged damaged). The low-word rule is a gameplay-model fix for level 1 object
columns and panels that visually belong to pass-through object groups; high
word-layer floor/link markers remain solid unless their tile id is already a
known passable object. Player collision samples a 12x16 footprint; monster
collision samples a 14x16 footprint. `--debug-passable-objects` verifies the
decoded levels contain portal, bomb-object, low-word object, high-word solid,
and solid examples, then checks full actor footprints, consumed bomb-object
tiles, and a level 1 start-route movement probe against the passability helper.
The 2026-04-24 live collision pass keeps those cells pass-through while allowing
bomb-object and low-word object cells to act as jump support when sampled under
the player's feet. `--debug-object-collision-jump-live` locks that behavior on
a level-1 object cell and verifies the level-1 bomb route still passes through
the object columns.
`--debug-autoplayer level1_bomb_route` drives that route through the update
helpers and frame-inspects the route, bomb, and explosion checkpoints.
`--debug-collision-pushout` locks the current model by forcing horizontal and
vertical player/monster collisions into a synthetic solid tile, then asserting
the actors finish clear. It covers behavior-3 full horizontal reversal/vertical
stop and behavior-4 half reversal with retarget timer reset. Exact original
clearance rules inside
`1000:6053..777f` still need more disassembly or DOSBox-debug runtime evidence.
`--debug-actor-update-runtime-oracle <fixture> [--expect-error]` is now the
normalization target for that evidence. Its checked-in fixtures are synthetic
parser coverage for runtime `CS`/`DS`, contact scanner anchors
`1000:5cb0..604f`, actor-update anchors `1000:6053..777f`, actor before/after
state, contact flags, tile probes, and raw `DS:` dump rows; they do not claim
exact original collision geometry. `tools/capture_original_actor_update_debug.sh`
records the matching debugger command plan and labels current captures
`debugger_seeded` until full gameplay-route evidence is available. Its
`candidate_fixture.txt` is a fill-in normalization skeleton, not evidence until
runtime fields and dump rows are captured. Short WSL/Xvfb live launch probes now
reach the DOSBox-debug prompt and let the helper preserve runtime `CS`/`DS`
metadata plus a runtime-translated `debugger_commands_runtime.txt`, but semantic
breakpoint submission is still pending.
`--debug-contact-scanner-runtime-oracle <fixture> [--expect-error]` narrows that
contract to the scanner window only: subject/other actor boxes, overlap size,
contact flags, pending damage, runtime `CS`/`DS`, and breakpoints at
`1000:5cb0` and `1000:604f`. `tools/capture_original_contact_scanner_debug.sh`
records the scanner-only debugger command plan and keeps those captures labeled
`debugger_seeded` until a full gameplay route proves the same state naturally.
Its `candidate_fixture.txt` is a skeleton for transcript normalization, not
evidence until runtime fields and dump rows are filled; live launch attempts
also preserve prompt `runtime_cs`/`runtime_ds` metadata and a concrete runtime
command plan for later address translation.
The actor/contact fixture expectation checkers deliberately keep the
synthetic/malformed parser fixtures fixed while permitting future
`actor_update_runtime_oracle_original*.txt` and
`contact_scanner_runtime_oracle_original*.txt` fixtures only when they parse as
valid runtime evidence and have matching CTest coverage. Any checked-in
original fixture still remains `visual_claim=0` until the separate visual
promotion ledger is satisfied. The sound-callsite fixture checker follows the
same valid-oracle and CTest-coverage rule for future
`sound_callsite_oracle_original*.txt` captures.
Because command submission to this DOSBox-debug prompt remains unreliable, the
guarded `tools/capture_original_actor_contact_procmem.sh` wrapper can prove
reachability by writing a temporary `EB FE` freeze loop into the child
DOSBox-debug process after the known route starts. A 2026-05-11 probe froze
`1000:6053` at runtime `01ED:6053` with original bytes `55 89` and runtime
`DS=0C8F`; this is instrumentation evidence only, not a promoted semantic
actor/contact fixture. A first `1000:5CB0` contact-scanner-start probe loaded
the same `EB FE` runtime patch at `01ED:5CB0` but did not freeze on the default
level-1 route, so the scanner path still needs a tuned contact/collision route.
The process-memory route dumps now preserve `DS:7900`, `DS:79E0`, and `DS:7A00`
for actor/contact candidate scaffolds. A longer `x:5.0,m:0.5,x:2.0` scanner
route reached active level-1 state but still did not freeze `1000:5CB0`; the
matching pre-route patch run also did not freeze, so the next scanner probe
should use a different live contact route or revalidate the entry anchor. The
actor/contact route sweep added after that result also missed `1000:5CB0` on
`x:8.00` and `x:5.00,m:0.50,x:4.00`; a `1000:604F` probe on the latter route
loaded runtime bytes `c9 c2` and did not freeze, consistent with a return-tail
anchor rather than a useful entry breakpoint. Static near-call scanning of the
loaded code image found the scanner entry's only direct call at `1000:6555`
inside actor update (`e8 58 f7` -> `1000:5CB0`); the C++ static diagnostic now
reports this as `scanner_call_count=1` with `scanner_call_context=gate6`, so
`contact_scanner_callsite` is the cross-referenced probe target. The first live
callsite probe on `x:5.00,m:0.50,x:4.00` loaded `01ED:6555` but also did not
freeze, indicating that route still does not reach the scanner callsite.
`tools/check_actor_contact_callsite_context.py` further pins the local branch:
`1000:654E` compares `[bp-31h]` with `06`, `1000:6552` skips to `1000:655B`
when the value differs, the matching path executes `push bp; call 1000:5CB0`,
and `1000:6558` jumps into the shared `1000:73E5` integration path. The next
runtime probe should therefore target a route or seeded state that makes the
`06` case live before spending more effort on entry-only breakpoints.
The same static checker now also locks the neighboring `05` gate at
`1000:65A2`: its integration path enters through `1000:65D7`, while the
alternate end path jumps to `1000:777F`. Within `1000:6053..777F`, the only
direct near jumps to the shared integration entry are now checked as
`1000:6558` and `1000:65D7`. These are exposed as
`capture_original_actor_contact_procmem.sh` targets `actor_update_gate5`,
`actor_update_gate5_integration`, and `actor_update_gate6` for the next live
route sweep. `tools/check_actor_update_dispatch_gates.py` additionally scans
the actor-update window for every `cmp [bp-31h], imm` gate and currently locks
`1000:654E = 06`, `1000:65A2 = 05`, and the later `1000:7595 = 05` exit gate
to `1000:777F`; that late gate is exposed as `actor_update_gate5_exit`.
The guarded `tools/capture_original_sound_callsite_procmem.sh` wrapper applies
the same process-memory freeze strategy to the actor/contact sound queue:
`contact_scanner_runtime_sound` at `1000:5E81`,
`actor_update_runtime_cursor_0024_sound` at `1000:6844`,
`actor_update_runtime_cursor_0035_sound` at `1000:6924`, and
`actor_update_runtime_cursor_0021_sound` at `1000:7386`. Live runs require
`LEZAC_SOUND_CALLSITE_APPROVE_PROCMEM=1` and
`LEZAC_SOUND_CALLSITE_APPROVE_RUNTIME_INSTRUMENTATION=1`, report
`sound_callsite_procmem`, and write a fill-in `sound_callsite` candidate
fixture with `visual_claim=0`; this is reachability/runtime scaffolding only
until the latch bytes are captured in a valid original oracle fixture. New
status lines include `freeze_runtime_patch_applied=`, `freeze_observed=`,
`promotion_status=`, and `promotion_blocker=` so patched/no-freeze routes are
classified as negative route evidence instead of promotion candidates.
`tools/sweep_original_sound_callsite_routes.py` wraps that helper across
route-step and before-route/before-bomb freeze-timing hypotheses and records a
`sound_callsite_route_sweep` manifest for later evidence review. The default
target remains `contact_scanner_runtime_sound`; `--all-targets` expands the
same route/timing matrix across the four actor/contact sound targets and writes
target-prefixed capture labels.
`tools/summarize_sound_callsite_route_sweep.py` classifies those manifests into
ready/incomplete/missing sound-callsite candidates, reports observed freezes,
`runtime_patches_applied=`, patched/no-freeze blockers, prints per-capture
`--debug-sound-callsite-oracle` commands, and can emit a
`debug_capture_ready_candidates` manifest for
`tools/run_debug_capture_ready_manifest.py`.
`--debug-actor-contact-static-model` pins the same scanner entry/return,
actor-update entry/return, `[bp-31h]` gates, scanner callsite, and integration
jump set from the C++ binary against the shipped executable bytes.
`tools/sweep_original_actor_dispatch_gates.py` plans or runs the mapped gate
set as one matrix so the next DOSBox pass can test all gate reachability with
the same route and timing inputs. The lower-level
`tools/sweep_original_actor_contact_routes.py` also accepts `--all-targets`
for a single guarded route/timing matrix across all nine mapped actor/contact
process-memory targets; those manifests use `target=all`, `target_names=...`,
and target-prefixed capture labels so the dispatch-gate summary can still
recover the real observed/missing target set.
`--debug-actor-update-runtime-oracle` now reports optional `dispatch_gates=`
names from these breakpoints when they are present in a normalized fixture.
`tools/summarize_actor_dispatch_gate_sweep.py`
follows a completed dispatch-sweep manifest and reports capture counts, observed
freeze targets, mapped `dispatch_gate_freezes=` freeze-event counts, unique
`observed_dispatch_gates=` names, missing targets, candidate readiness counts,
and candidate fixtures ready for oracle normalization; each freeze line also
labels `dispatch_gate_candidate=`, candidate readiness, the expected runtime
oracle flag, and an `oracle_command=` using the configured C++ binary path.
Placeholder detection scans the whole candidate file, including commented
skeleton hints, while required-record checks only use active fixture lines.
`--require-ready` turns the summary into a promotion gate by returning nonzero
whenever an observed freeze has a missing, incomplete, or absent candidate
fixture. `--require-dispatch-gate-freeze` separately rejects sweeps that did not
freeze any mapped dispatch-gate target. `--require-dispatch-gate-target
<target>` tightens that gate for a specific mapped anchor, so an
`actor_update_gate6` freeze does not satisfy a `contact_scanner_callsite`
reachability check. `--write-ready-manifest` writes a small follow-up manifest
containing only ready fixtures and their oracle commands.
Contact-scanner candidates additionally require the actor dimensions `w`/`h`
and contact overlap fields `overlap_x`/`overlap_y`, so summary readiness matches
the C++ oracle's field parser rather than only checking record names.
`tools/run_actor_dispatch_ready_manifest.py` can then dry-run or execute that
handoff without copying shell lines out of the summary output; it rejects
missing fixture paths and mismatched oracle/flag pairs before execution, and
can write a result manifest for the planned or executed oracle commands. Result
manifests and logs are expected to stay outside the repository by default.
`tools/summarize_actor_dispatch_ready_results.py` summarizes that result
manifest and can gate promotion on successful executed oracle runs.

Live WSL/DOSBox evidence on 2026-06-17 pruned the current actor/contact route
set without promoting a scanner fixture. The all-target route sweep at
`/tmp/lezac-actor-contact-all-target-before-route-x2` used
`--all-targets --timing before_route --route x:2.00` and recorded
`freezes=6`, `dispatch_gate_freezes=4`,
`observed_dispatch_gates=actor_update_gate5,actor_update_gate5_integration,actor_update_gate5_exit,actor_update_gate6`,
`missing_targets=contact_scanner_callsite,contact_scanner_start,contact_scanner_end`,
and `ready_candidates=0`; inspected `020_route_position.png` and
`091_tail_freeze_check.png` for `actor_update_gate6_before_route_x2p00` showed
live level-1 gameplay. The focused `contact_scanner_callsite` sweep at
`/tmp/lezac-contact-callsite-nonredundant-20260617` tried
`x:3.00,z:0.50,x:2.00` and `x:1.50,Left:0.50,x:2.00`, recorded
`captures=2`, `freezes=0`, and `observed_dispatch_gates=none`, and its
inspected route/tail frames stayed in live level-1 playback with bomb effects.
These runs are anchor reachability and route-pruning evidence only.

The generic behavior-4/actor-update/contact-scanner debug-capture handoff now
has the same final review step:
`tools/summarize_debug_capture_ready_results.py` summarizes result manifests
from `tools/run_debug_capture_ready_manifest.py` and can require successful
executed candidates with verified per-candidate environment preflights before
promotion. `tools/check_debug_capture_ready_pipeline.py` covers the full
synthetic handoff so future capture tooling changes cannot break the promotion
path silently.

## Bomb Inventory

The original tracks four bomb counts rather than a single radius. New-game setup
initializes the single-player inventory to `200, 20, 6, 0`; the fourth, strongest
bomb type starts unavailable. Left+right together cycles to the next nonempty
weapon. Fire consumes one count from the selected weapon and then places a bomb
actor. Yellow bomb boxes replenish the normal set, while green bomb boxes
replenish/unlock the super set.

The reconstruction now models that inventory and switching. Bomb placement uses
the actor kind mapping `0x0d..0x10` and fuse values `20, 30, 40, 200` from
`1000:6bdf..6c59`; those values are countdown ticks, not blast radius.
Expiration processes the original-style 2x2 tile footprint:
`(x,y)`, `(x+1,y)`, `(x+1,y+1)`, `(x,y+1)`.

Only object tiles `0x67..0x72` are consumed directly by the bomb helper at
`1000:5afd`. When that helper enables physical damage, the reconstruction now
routes the tile above the footprint cell through a `1000:370e`-style word-layer
path: bit `0x8000` means already damaged, words `>0x3fff` enqueue one deferred
debris record, and lower words flood-fill a matching connected group and enqueue
a collapse record. The high-word 11-byte debris payload is represented with its
known fields; the lower-word collapse payload remains provisional until its
playback routines are fully mapped.

Bomb actor expiration at `1000:75f1..75fb` calls the dispatcher at `1000:414a`
with a selector derived from the actor kind. The selector branches are `1..4`;
the dispatcher then sets state/sound selectors `4..7` and record offsets
`0xea74`, `0xea7e`, `0xea88`, and `0xeace`. The visible parameter packs
reference sprite/effect ids `0x84..0x89` and seed per-variant bytes
`8/5`, `9/5`, `9/3`, and `0x3a/0x0a` alongside a fixed detail byte `0x75`.
The C++ reconstruction carries these selector/state/offset fields in a typed
explosion effect and renders a simplified local effect until the exact playback
routines are fully mapped.

The live C++ update pass now resolves expired bombs before monster movement for
the current frame. This preserves the original-style blast overlap expectation
for actors that are already inside the footprint when the fuse expires, while
leaving exact explosion sprite playback blocked on `1000:3a56..4d3b`.
`--debug-monster-bomb-kill-live` locks same-frame blast damage, fatal monster
state entry, reward presence, and death actor removal.

Static disassembly of `1000:370e` with the MZ image base at file offset `0x770`
confirms it is a tile damage queue helper, not a late renderer. It reads the
word layer through the far pointer at `DS:6612`, skips words already carrying
bit `0x8000`, and splits the remaining work at threshold `0x4000`.

The high-word debris branch in `1000:370e` increments `DS:207e` before writing
an 11-byte record at `0x2093 + 0x0b * DS:207e`, so the first original-written
record is `DS:209e`: word tile index, word `word | 0x8000`, byte argument pair,
three zero bytes, one lookup byte from the far-pointer source stored at
`DS:c1e0`, and a final zero byte. Any reconstruction-only lifetime is separate
from that payload.

The low-word collapse branch increments `DS:2080` before writing a 15-byte
record at `0x6611 + 0x0f * DS:2080`, so the first original-written record is
`DS:6620`. The payload is start byte offset, end byte offset, stored flagged
word, lane/input bytes at `+6/+7`, a word `abs(arg0) + abs(arg1)` at `+0a`,
and affected-byte count at `+0e`. A fresh original level-1 route capture
matched the C++ bomb object route for the first collapse rectangle
(`0x0a06..0x0a08`, word `0x0009`, flagged `0x8009`, affected bytes `4`);
broader low-word grouping remains a model until more original rectangles are
compared.

The playback helpers at `1000:3a7e` and `1000:3b18` are forward/reverse lookup
passes. They split damaged words on bit `0x8000` and threshold `0x4000`, then
load the forward byte from collapse/debris record offsets `+6`/`+4` and the
reverse byte from offsets `+7`/`+5`. The collapse passes at `1000:3bb2` and
`1000:3d46` write those lanes back through `0x6617`/`0x2097` and
`0x6618`/`0x2098`, using `0x4e20` as the high-half spill marker. Static
disassembly now ties that lane model to the live effect/debris consumer:
`1000:45fa..4d3b` iterates the 11-byte queue records, calls the forward pass at
`1000:4c96` with `DS:78d2`, then calls the reverse pass at `1000:4ca9` with
`DS:78d4` after ORing the current word with `0x8000`. The same routine removes
expired queue slots through `1000:452a`/`1000:458d`, so the queue lane bytes are
confirmed as mutable playback state rather than write-only creation metadata.
`--debug-damage-queues` now locks these original consumer offsets, the
one-based collapse/debris slot tags, the first-slot lane write addresses
(`DS:6626`/`DS:6627` and `DS:20a2`/`DS:20a3`), and the collapse span weight
from record offset `+0e`.

Static disassembly of `1000:3bb2` and `1000:3d46` shows both lane blenders
take a far pointer at `[BP+4]` and a byte weight at `[BP+8]`, loop over the
one-based staging count in `DS:2078`, read staging words from `DS:655c + 2*i`
and target offsets from `DS:6598 + 2*i`, and record selected output tags in
`DS:65d4 + 2*i`. Tags below `0x4e20` select collapse records; tags at or above
`0x4e20` select debris records after subtracting the marker. The forward helper
calls lookup routine `1000:3a7e` and writes the blended byte to
`DS:6617 + 0x0f*slot` or `DS:2097 + 0x0b*slot`; the reverse helper calls
`1000:3b18` and writes to `DS:6618 + 0x0f*slot` or
`DS:2098 + 0x0b*slot`. Both helpers also write the result back through the
input far pointer. They call far routine `0920:0945` after accumulating signed
input/weight terms. That far routine is a signed 32-bit division helper:
callers pass the accumulated numerator in `DX:AX`, pass the positive weight
sum in `BX:CX`, and consume quotient byte `AL` as the blended lane result.
The quotient rounds toward zero and the remainder keeps the dividend sign; a
zero divisor branches through `0920:09ac` with `AX=0x00c8` before entering the
runtime error path. The lookup helpers store the neighbor lane byte in
`DS:661e`, and the lane blenders multiply that signed byte by the unsigned
record weight before adding it to the numerator. `--debug-lane-helper-model`
locks the data flow and `--debug-lane-blend-arithmetic` locks the division
contract before any live playback behavior is changed.
`--debug-lane-write-static-model` pins the executable bytes for the four lane
writeback stores directly: `1000:3d1b` writes forward collapse
`AL -> [DI+0x6617]`, `1000:3d2d` writes forward debris
`DL -> [DI+0x2097]`, `1000:3eaf` writes reverse collapse
`AL -> [DI+0x6618]`, and `1000:3ec1` writes reverse debris
`DL -> [DI+0x2098]`. It also verifies the collapse skip jumps, the debris
marker arithmetic `(tag - 0x4e20) * 0x0b`, and the shared far-result tail.
`--debug-lane-write-tag-model` separately pins the tag-to-`DI` arithmetic and
final write addresses for representative cases without mutating live playback:
collapse `0x0002 -> DI=0x001e -> 0x6635/0x6636`, collapse
`0x0005 -> DI=0x004b -> 0x6662/0x6663`, debris
`0x4e21 -> DI=0x000b -> 0x20a2/0x20a3`, and debris
`0x4ee8 -> DI=0x0898 -> 0x292f/0x2930`. This diagnostic intentionally reports
`original_capture_claim=0`; it does not replace a natural forward-debris
`1000:3d2d` runtime capture.

A 2026-04-28 original runtime-child-memory capture now freezes the forward
lane blender at `1000:3cd4`, just before it loads the far division helper
registers. The promoted
`explosion_playback_oracle_original_3cd4_lane_div_scratch_runtime.txt` fixture
records scratch `CS:3d24` with would-be `DX:AX=0xffff:0xfff8`,
`BX:CX=0x0000:0x0005`, active staging count/index `1`, and the matching
locals `[BP-8]=0x0005`, `[BP-4]=0xfff8`, `[BP-2]=0xffff`. It also captures live
lane globals `DS:2074=1`, `DS:655e=0x8009`, and `DS:659a=0x0a7a` in the same
held playback frame. This is still instrumented evidence with `visual_claim=0`,
but it directly ties the static signed-divide model to one original
mid-helper execution. Temp-copy lane-div instrumentation is intentionally
blocked because the larger scratch body can overlap DOS relocation words near
the far-call operand; use runtime child-memory patching for these stops.
A follow-up 2026-04-29 runtime capture freezes the actual forward divide call
at `1000:3ce3`. The promoted
`explosion_playback_oracle_original_3ce3_lane_div_scratch_runtime.txt` fixture
records the already-loaded registers `DX:AX=0x0000:0x001c` and
`BX:CX=0x0000:0x0010`, with matching numerator/weight locals. Immediate
runtime probes at reverse setup/call sites `1000:3e68` and `1000:3e77` loaded
their patches but did not freeze on the same route, so no reverse-helper
scratch fixture is promoted yet.
A later 2026-04-29 runtime capture freezes the forward collapse writeback at
`1000:3d1b`, before the original `mov [di+0x6617],al` executes. The promoted
`explosion_playback_oracle_original_3d1b_lane_write_scratch_runtime.txt`
fixture records output byte `0x01`, selected tag `0x0003`, loop index/count
`1/1`, and `DI=0x002d`, matching `tag * 0x0f`. This directly proves one
original helper lane byte about to be written to collapse offset
`DS:6617 + 0x002d = DS:6644`.
A same-day safer lane-write probe replaces only the target instruction with a
three-byte near jump and parks the runtime scratch/freezing body at `CS:f000`
with scratch at `CS:f080`. That removes the earlier risk of overwriting the
shared writeback loop join. The promoted trampoline fixtures show a forward
collapse stop at `1000:3d1b` with output `0x04`, tag `0x0004`, and
`DI=0x003c`, plus a reverse collapse stop at `1000:3eaf` with output `0x00`,
the same tag, and the same `DI`. The tag relation remains `tag * 0x0f`, so the
route now proves both collapse writeback bases:
`DS:6617 + 0x003c` and `DS:6618 + 0x003c`. Safe trampoline probes at
`1000:3d2d` and `1000:3ec1` loaded but did not freeze on this route; debris
writeback still needs a different route or debugger-seeded setup.
Labeled runtime-seeded fixtures then patch the original `4c96`/`4ca9` helper
call sites to seed `DS:655e=0xc004` before calling the original helper bodies.
Those fixtures are not full gameplay-route evidence, but they prove the debris
writeback branch arithmetic: both forward `1000:3d2d` and reverse `1000:3ec1`
resolve selected tag `0x4ee8` to `DI=0x0898`, matching
`(0x4ee8 - 0x4e20) * 0x0b`. The forward seeded result byte is `0x35`; the
reverse seeded result byte is `0x00`.
`tools/capture_original_lane_write_runtime.py` and
`tools/sweep_original_lane_write_routes.py` now provide the guarded natural-route
capture path for those debris-side writeback offsets. Their safe preflight pins
the shipped target bytes (`1000:3d2d` = `88 95 97`, `1000:3ec1` = `88 95 98`),
scratch block `CS:f080`, scratch length 12, and trampoline body length 45
before any DOSBox/process-memory capture is attempted.
`tools/summarize_lane_write_route_sweep.py` classifies completed manifests as
ready/no-freeze/incomplete/missing and intentionally rejects runtime-seeded
fixtures as natural-route promotion candidates. The matching
`tools/run_lane_write_ready_manifest.py` and
`tools/summarize_lane_write_ready_results.py` wrappers share the lane-result
ready-candidate runner while preserving lane-write manifest labels.
The capture helper and explosion playback oracle now also support
`lane-result-cs-scratch` for the final helper far-pointer result writes at
`1000:3d3f` and `1000:3ed3` (`mov es:[di],al`). The runtime scratch body is
parked at `CS:f200`, stores fields at `CS:f280`, and captures the result byte,
`ES:DI`, `[BP+4]`/`[BP+6]`, `[BP-0d]`, active count/index, and the destination
byte before the write. The oracle validates that `ES:DI` equals the passed far
pointer, the stored result byte equals `[BP-0d]`, and the loop count/index are
in bounds. The process-memory helper also refuses to install this trampoline
unless the target bytes are exactly `26 88 05` (`mov es:[di],al`).
`--describe-freeze-patch` can preflight these bytes without launching DOSBox:
`explosion_playback_oracle_lane_result_scratch_synthetic.txt` for forward
`3d3f`, `explosion_playback_oracle_lane_result_reverse_scratch_synthetic.txt`
for reverse `3ed3`, plus malformed coverage for missing fields, wrong observed
kind, bad far pointers, bad output/local values, bad target-byte width, bad
loop bounds, and fields emitted without a scratch-present flag. The oracle also
checks that fixture `freeze_old_bytes` begin with `freeze_expected_old_bytes`,
with malformed coverage for mismatched or missing old-byte evidence. The
original-runtime fixture
`explosion_playback_oracle_original_3ed3_lane_result_runtime.txt` now promotes
one reverse result-write capture: runtime `CS:IP=01ed:3ed3`, `DS=0c8f`,
scratch `01ed:f280`, result byte `0x00ef`, far destination
`18b3:3fe6`, caller far pointer `18b3:3fe6`, result local `0x00ef`, active
count/index `1/1`, and target-before byte `0xde`. The labeled runtime-seeded
fixture `explosion_playback_oracle_original_3d3f_lane_result_runtime_seeded.txt`
promotes one forward result-write capture: runtime `CS:IP=01ed:3d3f`,
`DS=0c8f`, seed call site `01ed:4c96`, helper body `01ed:3bb2`, scratch
`01ed:f280`, result byte `0x00fa`, far destination `0c44:78d2`, caller far
pointer `0c44:78d2`, result local `0x00fa`, active count/index `1/1`, and
target-before byte `0xf3`. The natural route-step fixture
`explosion_playback_oracle_original_3d3f_lane_result_route_step_no_freeze.txt`
records route `x:2.00,c:0.50` loading the forward `3d3f` patch without a
freeze or scratch record; its chosen sample still has
`lane_update_flag=0x05`, `lane_word=0x0004`, `lane_target_offset=0x072c`, and
reverse input `0xfb`. The default/timing-variant/route-step 2026-05-06 routes
loaded the forward `3d3f` patch but did not hit the freeze. A 2026-06-15 WSL
route sweep then promoted
`explosion_playback_oracle_original_3d3f_lane_result_runtime_natural.txt`:
natural route `x:2.00`, runtime `CS:IP=01ed:3d3f`, `DS=0c8f`, scratch
`01ed:f280`, result byte `0x0002`, far destination `0c44:78d2`, active
count/index `1/1`, target-before byte `0x21`, and `runtime_seeded=0`. The same
pass promoted
`explosion_playback_oracle_original_3ec1_lane_write_runtime_natural.txt`:
natural route `x:2.00,m:0.35`, runtime `CS:IP=01ed:3ec1`, `DS=0c8f`, reverse
debris lane-write output `0x00fb`, `DI=0x0898`, tag `0x4ee8`, active
count/index `5/2`, and `runtime_seeded=0`. Natural forward debris writeback at
`1000:3d2d` remains pending. The 2026-06-16 focused
`x:2.00,c:0.50` retry for selected bases `209e/6620/c22e` and target byte
`0x00` did not apply the runtime patch because the observed word-layer value
was `0x0000` rather than the requested `0x0005`; the route-sweep summary
classifies it as `no_patch`, not promotion evidence. Follow-up retries then
proved the early target-byte/word-layer state is not enough: after lowering the
debris threshold to the observed seven nonzero bytes, the runtime patch applied
immediately after the bomb with selected debris base `0x2093`, but the
candidate still stayed `no_freeze` with no natural `3d2d` lane write. The
capture helper and lane-write sweep now expose later lane-global gates for
`lane_update_flag=1`, `lane_word_global_value=0x8002`, and target offset
`0x07be`. The first live lane-global pass kept the queue-score gate at `0x80`,
so the matching score-`0x78` rows did not patch. A corrected pass patched at
`2.854s` with selected bases `209e/663e/c22e` and lane globals
`0x01/0x8002/0x07be`, but the native oracle still classified it as
`no_freeze` with no natural `3d2d` lane write. A nearby route/timing sweep then
tried `x:1.85,c:0.50`, `x:2.15,c:0.50`, `x:2.00,c:0.35`, `x:2.00,c:0.65`,
and `x:2.00,z:0.35`: three routes stayed `no_patch`, while the two `c` timing
variants patched at `3.614s` and `2.970s` with the same `209e/663e/c22e` bases
and `0x01/0x8002/0x07be` globals, but both remained `no_freeze`. Direct
q78 lane-global probes then armed `1000:4C96` at `2.769s`/`3.607s` and
`1000:4C75` at `2.680s`/`2.708s` for those same two timings; the native oracle
still saw no freeze, no forward-helper call, no high-word gate, and no bp4
local after patch installation. The next pass should arm earlier or inspect an
upstream branch to explain why these states have already missed the helper,
rather than repeating the early target-byte/word-layer or nearby lane-global
timing gates.
Follow-up earlier probes show the two `c` timings are poor natural `3D2D`
route candidates, not just late-gate misses. For `x:2.00,c:0.35`, selected-base
patching armed `1000:4C75` at `2.002s` and `1000:4B3F` at `2.045s`, but neither
froze. `4C75` timed patches at `after_bomb=1.0`, `after_bomb=0.0`, and
`before_bomb` also loaded without a high-word-gate hit, and before-bomb `4B3F`
patches for both `x:2.00,c:0.35` and `x:2.00,c:0.65` loaded without freezing.
Future `3D2D` attempts should require branch-anchor evidence for the route
family before relying on sampled lane globals; use
`tools/sweep_original_branch_anchor_routes.py` for that route classifier.
`tools/summarize_branch_anchor_route_sweep.py` classifies each branch-anchor
candidate as `ready`, `no_patch`, `no_freeze`, `incomplete`, or `missing`,
reports `observed_targets=`, `observed_routes=`, route-level `route_hits=`,
and supports
`--require-route-with-targets high_debris_word_gate,effect_forward_pass_call`
as the pre-`3D2D` route-reachability gate. With `--write-route-manifest`, the
matching route steps are emitted as `branch_anchor_route_candidates`; feed that
manifest to `tools/sweep_original_lane_write_routes.py --route-manifest` before
probing the forward debris writeback. The lane-write sweep defaults
branch-anchor manifests to `1000:3D2D` unless `--offset` is supplied.
The first live classifier pass found that `x:2.00,m:0.35`, unlike the two `c`
timings, reaches the high-debris branch path. The default bundle
`C:\Users\andrz\AppData\Local\Temp\lezac-branch-anchor-default-1781615578`
froze `1000:4C75` with `bp4_local_value=0x8002` and `1000:4C96`; the focused
all-anchor bundle
`C:\Users\andrz\AppData\Local\Temp\lezac-branch-anchor-m-all-1781616282`
also froze `1000:492F`, `1000:4B3F`, `1000:4B61`, and `1000:4B6A`, but not
`1000:4C20` or `1000:4CA9`. The follow-up natural `1000:3D2D` retry at
`C:\Users\andrz\AppData\Local\Temp\lezac-lane-write-forward-m-route-1781616090`
armed the runtime patch at `2.781s` after the bomb with selected bases
`2941/665c/c22e`, target byte `0xde`, and lane globals `0x00/0x0004/0x072c`,
but the lane-write summary still classifies it as `no_freeze` with
`missing_offsets=3d2d`. The remaining forward-debris question is now between
the proven `4C96` call and the missing `3D2D` writeback, not route reachability.
Helper-path probes on that same route resolve the local reason for the miss:
`C:\Users\andrz\AppData\Local\Temp\lezac-helper-path-4c99-m-route-1781617322`
froze `1000:4C99`, proving the `4C96 -> 3BB2` call returned;
`C:\Users\andrz\AppData\Local\Temp\lezac-helper-path-3ce3-m-route-1781617440`
froze the forward divide with active count/index `1/1`, numerator
`0xffff:0xfff3`, and weight `0x0021`; and
`C:\Users\andrz\AppData\Local\Temp\lezac-helper-path-3d1b-m-route-1781617379`
froze the forward collapse write with output `0x0000`, `DI=0x001e`, and tag
`0x0002`. Since that active tag is below the debris marker base `0x4e20`, this
route naturally writes at `3D1B` and skips the debris write at `3D2D`. The next
natural `3D2D` search needs a route or seeded setup that reaches the forward
helper with a debris marker tag, not another replay of this collapse-tag state.
`tools/sweep_original_lane_div_routes.py` and
`tools/summarize_lane_div_route_sweep.py` now provide the helper-interior
classifier for that search. The sweep targets `lane-div-cs-scratch` anchors
such as `1000:3CE3`, the summary reports
`forward_divide_candidates=`, and `--write-forward-route-manifest` emits
`lane_div_forward_route_candidates` with exact route steps for follow-up
`tools/sweep_original_lane_write_routes.py --route-manifest` probes. That
plain forward-divide handoff defaults to `1000:3D1B` and `1000:3D2D`. This is
only route triage; `1000:3D2D` still needs the later forward debris writeback
gate before promotion.
The lane-div summary also has a stricter route-state handoff for new route
families: `--require-route-state-debris-marker` reads candidate
`route_state_samples.tsv` files and requires a sampled
damaged debris word (`0xc000..0xffff`). Original `1000:3A7E` first tests bit
`0x8000`, then compares the masked word with `0x4000`; flagged collapse words
such as `0x8009` are not debris. The `0x4e20` base belongs to selected-record
tags, not this raw staging word. With `--write-forward-debris-route-manifest`
it emits `lane_div_forward_debris_route_candidates`, which
`tools/sweep_original_lane_write_routes.py --route-manifest` accepts for
focused forward `3D2D` probes by default. This still proves only
forward-divide reachability plus route-state debris-marker sampling; natural
`3D2D` execution remains a separate lane-write fixture gate.
A follow-up helper-tag sweep at
`C:\Users\andrz\AppData\Local\Temp\lezac-forward-helper-tag-search-1781617957`
tested `x:1.50,m:0.35`, `x:2.50,m:0.35`, `x:2.00,m:0.15`, and
`x:2.00,m:0.65` against `1000:3D1B` and `1000:3D2D`. It produced two ready
`3D1B` captures and six valid no-freeze captures; `3D2D` stayed missing. The
positive `m:0.15` and `m:0.65` routes both wrote forward collapse tag
`0x0005` at `DI=0x004b` with output `0x0000`, active count/index `1/1`, and
`observed_lane_debris_write=0`. The paired `3D2D` captures patched cleanly but
did not freeze. The inspected tail frames stayed in level-1 playback, so this
is additional collapse-tag route evidence, not a debris-marker writeback.

A broader expanded-route subset at
`C:\Users\andrz\AppData\Local\Temp\lezac-forward-helper-expanded-tag-subset-1781622932`
tested `x:1.75`, `x:2.25`, `x:2.00,c:0.25`, `x:2.00,c:0.75`, and
`x:5.00,m:0.50,x:2.00` against both `3D1B` and `3D2D`. All ten candidates
patched and parsed as valid no-freeze fixtures, with no observed write at
either offset. Representative tail frames stayed in level-1 playback, so these
routes prune the current level-1 timing family rather than support a helper
debris-marker state.

The final helper-tag-open preset run at
`C:\Users\andrz\AppData\Local\Temp\lezac-forward-helper-tag-open-nosamples-1781623828`
tested `x:3.00,z:0.50,x:2.00` and `x:1.50,left:0.50,x:2.00` against both
`3D1B` and `3D2D` with route-state sampling disabled after a sampled attempt
hit a `/proc/<pid>/mem` permission error. All four candidates patched and
parsed as valid no-freeze fixtures, with `missing_offsets=3d1b,3d2d`; route
and tail frames stayed in level-1 playback. The reviewed level-1 timing family
is now pruned for natural forward-helper debris-tag evidence under before-bomb
patching.

The 2026-06-17 broadened lane-div route pass at
`/tmp/lezac-lane-div-broadened-route` tested `x:8.00` and
`x:5.00,m:0.50,x:4.00` against the forward divide offset `1000:3CE3`. Both
captures loaded the runtime patch and stayed in live level-1 playback in the
inspected route/sampling frames, but neither froze at `3CE3` and neither
sampled a debris-marker lane word: `observed_freezes=0`,
`no_freeze_candidates=2`, `route_state_samples=75`,
`route_state_debris_marker_candidates=0`, and
`max_route_state_lane_word_global=0x0000`. The pair is now encoded as
`tools/sweep_original_lane_div_routes.py --route-preset forward-helper-broadened`
so it remains reproducible negative route evidence instead of an open
hypothesis.
The delayed-bomb lane-div route family is likewise encoded as
`--route-preset forward-helper-delayed-bomb`: `x:4.00,m:0.50,x:3.00`,
`x:6.00,m:0.50,x:3.00`, and `x:4.00,z:0.50,m:0.50,x:3.00`. The live pass at
`/tmp/lezac-lane-div-delayed-bomb` loaded the `3CE3` runtime patch for all
three routes with `runtime_cs=01ED` and `runtime_ds=0C8F`, but recorded
`observed_freezes=0`, `no_freeze_candidates=3`, `forward_divide_candidates=0`,
`route_state_samples=113`, `route_state_debris_marker_candidates=0`,
`route_state_debris_marker_samples=0`, and
`max_route_state_lane_word_global=0x0000`. Inspected route/tail frames stayed
in live level-1 gameplay with bomb/enemy/effect frames, so this is another
pruned route family and not a forward debris writeback handoff.
The backtrack lane-div route family is encoded as
`--route-preset forward-helper-backtrack`: `x:4.00,Left:1.00,m:0.50,x:4.00`,
`x:6.00,Left:1.00,m:0.50,x:4.00`, and
`x:4.00,z:0.50,Left:1.00,m:0.50,x:4.00`. The live pass at
`/tmp/lezac-lane-div-backtrack` loaded the `3CE3` runtime patch for all three
routes with `runtime_cs=01ED` and `runtime_ds=0C8F`, but recorded
`observed_freezes=0`, `no_freeze_candidates=3`, `forward_divide_candidates=0`,
`route_state_samples=122`, `route_state_debris_marker_candidates=0`,
`route_state_debris_marker_samples=0`, and
`max_route_state_lane_word_global=0x0000`. Inspected route/tail frames stayed
in live level-1 gameplay with bomb/enemy/effect frames, so this is additional
route-pruning evidence and not a forward debris writeback handoff.

`tools/summarize_lane_result_route_sweep.py`
now classifies completed route-sweep candidates as `ready`, `no_freeze`,
`incomplete`, or `missing`; `tools/run_lane_result_ready_manifest.py` and
`tools/summarize_lane_result_ready_results.py` then execute and gate only
promotable `--debug-explosion-playback-oracle` fixtures. The matching
lane-write handoff uses `tools/run_lane_write_ready_manifest.py` and
`tools/summarize_lane_write_ready_results.py`, preserving the recovered
lane-write kind/target metadata while applying the same runtime segment,
fixture provenance, run/dry-run status, and oracle-log gates.
`tools/summarize_lane_write_route_sweep.py` also reports each ready
lane-write scratch tag, classifies it as `collapse` or `debris` against the
`0x4e20` marker base, accepts the broad `--require-debris-tag` gate, and now
also accepts `--require-forward-debris-tag` for the still-open natural
`1000:3D2D` writeback. The forward-specific gate prevents the already-solved
reverse debris write at `3EC1` from satisfying the remaining forward-write
promotion path. When it passes, `--write-forward-debris-route-manifest` emits
`lane_write_forward_debris_route_candidates` so the exact route steps can feed
`tools/sweep_original_lane_write_routes.py --route-manifest`; that handoff also
defaults to `1000:3D2D`.
On the prior helper-tag search, the broad debris gate still fails with
`debris_tag_candidates=0`, `collapse_tag_candidates=2`, and
`max_lane_write_tag=0x0005`.
The route-state TSV path now carries the same threshold forward for no-freeze
searches: new `route_state_samples.tsv` files include
`lane_update_flag_value`, `lane_word_global_value`,
`lane_target_offset_global_value`, and effect input globals, and
`tools/summarize_lane_write_route_sweep.py` reports
`route_state_debris_marker_candidates=` plus
`max_route_state_lane_word_global=`. Use
`--require-route-state-debris-marker` only as route-state triage before a
future writeback probe; it proves that a route sampled a damaged debris word
(`0xc000..0xffff`), not that natural `1000:3D2D` executed. The original-byte-bound
`tools/check_lane_word_classification.py` covers all 65,536 raw words in both
summarizers and positive/negative CLI handoffs without promoting capture evidence.
`tools/check_explosion_evidence_map.py` keeps this explosion/playback handoff
traceable across these address notes, lane-result capture helpers, fixture
coverage, source output fields, and CTest wiring.

The effect constructor at `1000:3fa6` writes 11-byte effect records at
`0x2093 + 0x0b * DS:2076` and stores the effect type byte in
`0x78d5 + DS:2076`. `1000:414a` is the dispatcher profile selector: types
`1..4` call `1000:3fa6` with different argument triples, latch sound cursors
`0xea74`, `0xea7e`, `0xea88`, and `0xeace`, and write sound selectors
`DS:799f=4..7` before calling the sound helper at `1000:165a`. This confirms
the C++ explosion profile diagnostics as static metadata only; exact rendered
sprite timing still needs runtime/frame evidence.

Diagnostic coverage now asserts metadata only for this area: dispatcher states
`4..7`, direct-sweep offsets `0xea74`/`0xea7e`/`0xea88`/`0xeace`, debris stride
`0x0b`, collapse stride `0x0f`, damaged bit `0x8000`, threshold `0x4000`,
forward/reverse phase lookup sources and consumers, and real-asset bomb-object
explosion cases that leave consumed object tiles passable while routing the tile
above the footprint into collapse or debris queues. The live C++ path reads the
recovered sound values through `kExplosionDirectSweepSoundOffsets` and
`kExplosionSoundSelectors`, keeping the `1000:414a` mapping centralized. This is
not evidence for
exact rendered sprites or original frame timing; keep those claims blocked on a
full mapping or runtime capture of `1000:3a56..4d3b`.

### Explosion Runtime Capture Target

Use `dosbox-debug` from a temporary copy when runtime bytes are needed for
explosion/debris/collapse playback. Start with:

```text
dosbox-debug -c "mount c /tmp/lezac-dosbox-explosion" -c "c:" -c "DEBUG LEZAC.EXE"
```

The `DEBUG LEZAC.EXE` wrapper stops at program entry; a current capture attempt
recorded `CS=01ed`, `DS=01dd`, `IP=7783` there. In this environment the
debugger's curses input accepted printable characters through raw PTY, piped
stdin, tmux, and an Xvfb `zutty` terminal captured with `script`, but Enter,
keypad Enter, CR, LF, Ctrl-J, and Ctrl-M were not delivered as debugger command
submissions. The xterm F5 sequence (`\x1b[15~`) did continue into the game. No
explosion breakpoint was reached automatically; treat this as an environment
limitation, not original-game evidence.

When a controllable debugger session is available, translate Ghidra anchors by
keeping the offset and using the runtime `CS`. Useful breakpoints are
`1000:75f1`, `1000:414a`, `1000:370e`, `1000:3a7e`, `1000:3b18`,
`1000:3bb2`, `1000:3d46`, `1000:3fa6`, and `1000:432a`. For the immediate
level-1 collapse route, start a one-player game, move to bomb tile `(24,22)`,
and place a player-1 bomb with `N`; the target tile above is `(24,21)` with
word `0x0009`, expected to flag as `0x8009` and enqueue a two-cell collapse
group.

Record `R`, `U CS:IP`, `D SS:SP`, `D DS:2070`, `D DS:7990`, `D DS:2090`,
`D DS:6610`, `D DS:c1e0`, `D DS:c21e`, and `D DS:c320` after relevant stops.
Normalize the transcript into
`tests/fixtures/dosbox/explosion_playback_oracle_original.txt` only after live
bytes are captured. The checked-in `--debug-explosion-playback-oracle` fixtures
are synthetic parser coverage and keep `visual_claim=0`; they must not be used
as evidence for exact sprite playback. The oracle now decodes the first raw
debris, collapse, and effect records into named fields such as
`debris0_tile_index`, `debris0_flagged`, `collapse0_start`,
`collapse0_word`, `collapse0_flagged`, `effect0_xy`, `effect0_sprite`,
`effect0_timer`, and `effect0_variant`, while still printing the raw byte
lists. `explosion_playback_oracle_missing_effect_byte` verifies incomplete
effect-entry dumps fail instead of producing partial visual claims.
Fixtures may optionally include `selected_debris_base`,
`selected_collapse_base`, or `selected_effect_base` when original runtime
queues contain useful data in a later slot. When `DS:207e` or `DS:2080` are
present, the parser first derives the current debris/collapse bases from the
original one-based counter formulas. Without counters or explicit keys, it
keeps the slot-zero parser defaults `DS:2093`, `DS:6611`, and `DS:c21e`.
`explosion_playback_oracle_sparse_count` verifies that sparse dumps can cover a
high counter-derived debris slot such as `DS:292b` without requiring every
intermediate zero row in the fixture.

An approved process-memory attempt on 2026-04-24 proved a fallback way to find
the LEZAC image/data bytes in a child DOSBox process (`CS=01ED`, gameplay
`DS=0C8F`, data string at `DS:008B`) and added
`tools/capture_original_explosion_procmem.py`. Later route hardening made the
helper reach level 1, place a visible bomb, and capture visible explosion/smoke
playback with selected queue-slot bytes, but that still did not promote an
original fixture because process-memory sampling has not proven a stop inside
`1000:3a56..4d3b`. The helper can now patch only the temporary executable copy
with an `EB FE` freeze loop at a requested Ghidra offset. Instrumented attempts
showed `1000:3fa6` is reached before visible explosion playback and `1000:3a7e`
may be route/timing sensitive, while `1000:3bb2` and `1000:432a` were not
reached by the current level-1 timed route. It also emits
`route_state_samples.tsv` and `route_state_dumps.txt` with timestamped raw
bytes for known route/control ranges (`DS:1b70`, `DS:78c0`, `DS:7990`,
`DS:79e0`) plus explosion/effect ranges (`DS:2090`, `DS:6610`, `DS:c1e0`,
`DS:c21e`, `DS:c320`), so later debugger/freeze attempts can be aligned to
runtime state rather than fixed sleeps alone. The `DS:2090` dump is widened to
the `DS:6610` boundary so high debris counters can be selected from original
bytes instead of score-picked early slots. A follow-up child-memory
instrumentation mode can defer the `EB FE` write until after a route-state
condition; gated probes applied runtime patches at `1000:3a7e` and
`1000:3fa6` after bomb input. `3a7e` did not freeze in that window, while
`3fa6` froze before visible explosion playback. Stronger queue-growth gates
later patched `1000:432a` after selected collapse base `DS:6620` became active;
the patch loaded but did not freeze while visible playback continued. The same
late-collapse gate, with a route-tuned effect threshold, also patched
`1000:3bb2` and `1000:3d46`; both loaded successfully and neither froze while
visible playback continued. Tail-confirmed early-gated probes then froze at
`1000:75f1` and `1000:414a` on armed-bomb frames, while `1000:370e` froze on a
visible explosion frame. A later process-memory run patched `1000:4c96` after
queue growth and confirmed the bytes loaded, but the route continued; patching
the enclosing `1000:45fa` entry with the tuned late-collapse gate froze on a
visible explosion/playback frame with selected bases `DS:209e`, `DS:6620`, and
`DS:c22e`. Patching `1000:492f` also froze on a visible playback frame; that
candidate had `DS:207e=0x00c7`, and static code immediately exits the
high-debris interior unless `DS:207e >= 0x00c8`, explaining why `4c96` and
nearby interior branch probes did not freeze on the current route. This is
still instrumentation evidence with `visual_claim=0`, not a promoted pristine
fixture. See
`docs/recovery/dosbox_explosion_process_memory_attempt_2026-04-24.md`.

Replaying the earlier high-counter route timing with
`--runtime-freeze-require-debris-base 0x292b` let the helper patch
`1000:4c96` while the selected debris slot was counter-derived:
`DS:207e=0x00c8`, selected debris base `DS:292b`, and record bytes
`41 05 04 c0 26 00 1c 00 00 67 80`. The patch loaded at runtime but visible
playback advanced through the tail screenshots, so this run proves the
high-counter queue state and loaded `4c96` patch, not execution of the
lane-call instruction after the patch point.
The next static fork is `1000:4b3f`: after `1000:4b35` confirms nonzero
`DS:2090`, `4b3f..4b5e` samples the target byte that chooses `4b6a`
(zero-target branch) or `4c20` (nonzero-target branch), and `4c75` later gates
the `4c96`/`4ca9` calls on a positive word-layer value. A route-tuned
temp-copy patch at `1000:4b3f` froze on the visible explosion frame with
`DS:207e=0x00c8` and selected debris base `DS:292b`, proving the high-debris
interior reaches the target-byte sample before the unresolved lane-call branch.
The helper now decodes the target fields directly: `DS:2090` delta, target
offset, lookup segment at `DS:c1fe`, word-layer pointer at `DS:6612`,
`DS:c204`, target byte, and target word. A follow-up `1000:4b61` freeze stopped
at the byte gate with target offset `0x0541`, target byte `0x00`, word-layer
value `0x0000`, and `DS:c204=0x003c`; by the static `cmpb $0x0,-0x11(%bp)` /
`je 4b6a` pair, that frozen state chooses the zero-target branch at `4b6a`.
The capture helper can now gate runtime child-memory patching on that decoded
target byte, but two `1000:4b6a` runtime-patch attempts selected the same
counter-derived debris slot later in the route with target byte `0x33`, so no
patch was applied. That makes the target-byte sample a time-sensitive playback
state. A faster process-memory run using `--sample-interval 0.005` and
`--route-state-interval 0` caught the zero-target window and patched
`1000:4b6a` at runtime after `1.436s`: `DS:207e=0x00c8`, selected debris base
`DS:292b`, target byte `0x00`, and word-layer value `0x0000`. The frozen tail
screenshots matched the visible blast frame, so the zero-target branch is now
runtime-observed, though still as instrumentation evidence with
`visual_claim=0`.
Static code at `1000:4c64..4ca9` loads a word through the `DS:6612` far pointer
into `[bp-4]`, checks it at `1000:4c75`, skips to `4cae` when the word is
zero-or-negative, and otherwise calls the forward lane helper from `4c96` and
the reverse lane helper from `4ca9` after OR-ing the word with `0x8000`.
The `damage_queues` diagnostic now locks the surrounding static anchors as
named metadata: the `4b3f` target sample, `4b61` byte gate, `4b6a`/`4c20`
branch targets, `4c64` word load, `4c75` word gate, `4cae` skip target, and
the `DS:659a`/`DS:655e`/`DS:2078` staging globals used before the lane calls.
See `docs/recovery/high_debris_lane_branch_model_2026-04-25.md` for the exact
local byte dump and static interpretation.
Follow-up fast gated probes now freeze `1000:4c75`, `1000:4c96`, and
`1000:4ca9` in the captured high-debris route. A strict `4c96` rerun that also
required collapse base `DS:6611` missed the arming window; relaxing it to the
durable selected-debris base `DS:292b` plus target byte `0x00` froze the
forward lane-call site at `01ED:4c96`. The promoted fixture summaries still
show sampled target bytes and word-layer values from queue state, not the live
`[bp-4]` local at the frozen instruction; by static control flow, the `4c96`
and `4ca9` freezes mean some live iteration took the positive side of the
`4c75` gate. The oracle/capture helper now also names the post-call return
anchors `1000:4c99` and `1000:4cac`. Runtime child-memory attempts at `4c99`
were sensitive to the route window, but temp-copy instrumentation froze both
post-call returns in the high-counter state with selected debris base
`DS:292b`, selected collapse base `DS:663e`, target byte `0x00`, first selected
debris bytes `41 05 04 c0 26 00 1c 00 00 67 80`, and first selected collapse
bytes `06 0a 08 0a 09 80 00 04 00 00 04 00 00 01 04`. These fixtures prove
helper-return reachability and preserve helper-written lane bytes for that
sampled state. A refreshed capture also dumps `DS:78c0`: both return stops show
`DS:78d2=0xf7` and `DS:78d4=0xfc`. The sampled staging globals are zero at the
freezes (`DS:2078=0x00`, `DS:655e=0x0000`, `DS:659a=0x0000`), so the exact
lifetime of the static pre-call staging fields and the live `[bp-4]` local
cannot be inferred from the post-call fixtures alone. A narrower runtime-child
instrumentation mode now patches `1000:4c75` to copy `[bp-4]` into
`CS:4c7e` before freezing. The promoted `4c75` scratch fixture records
`instrumented_bp4_local_value=0x0003` while the sampled selected word-layer
summary is still `0x0000`, proving a positive gate local directly and marking
the queue-summary fields as sampled context rather than the exact loop-local
source.
The later `3cd4` lane-div scratch fixture goes one step deeper into the helper:
it freezes the forward lane blender while `DS:2078=1`, `DS:655e=0x8009`, and
`DS:659a=0x0a7a`, and records the pre-division numerator/weight registers as
`DX:AX=0xffff:0xfff8` over divisor `BX:CX=0x0000:0x0005`. This confirms one
live helper iteration where signed weighted lane accumulation is about to be
divided by the positive weight sum.
The `3ce3` call-site fixture confirms the same register contract after setup
has completed for a later forward-helper iteration: `DX:AX=0x0000:0x001c` and
`BX:CX=0x0000:0x0010` at the far divide call.
The `3d1b` writeback fixture then catches a later forward-helper writeback
iteration: `AL=0x01`, selected tag `0x0003`, `DI=0x002d`, and result local
`[BP-0d]=0x01`, proving the original is about to write the quotient byte to
the collapse lane table via `DS:6617 + DI`.

## Sound Playback Evidence

The original sound loader at `1000:0630..06aa` opens `PROEFS.SON`, reads first
word `0x0082`, multiplies it by six, and reads 780 payload bytes into the
sound-bank far pointer at `DS:79c0`. This means the shipped file is better
understood as 130 six-byte entries than as six original records; the current
JSON chunking is a compatibility container for those bytes.
`--debug-sound-loader-static-model` validates that byte window against
`LEZAC.EXE`, including the Pascal filename anchor at `1000:0625`, the
`step_count = 0x0082` constant, the two-byte count read, the `count * 6`
instruction sequence, and the second block read through `DS:79c0`.

The tick routine at `1000:0fbe..1088` uses:

- `DS:79c4`: active/request-present flag.
- `DS:78c0`: current sound cursor or direct sweep value.
- `DS:79a0`: tick accumulator.
- `DS:79a1`: gate/off tick.
- `DS:79a2`: step period.
- `DS:79c0`: far pointer to the loaded `PROEFS.SON` payload.

When `DS:78c0 > 0xea60`, the tick routine follows a direct speaker-sweep branch:
it calls the speaker helper with `DS:78c0 - 0xea42`, subtracts four from
`DS:78c0`, and stops when the cursor falls to `<= 0xea60`. The bomb explosion
values `0xea74`, `0xea7e`, `0xea88`, and `0xeace` are therefore direct sweep
cursors, not offsets into `PROEFS.SON`.

The priority latch at `1000:165a..167d` implements:

```text
if DS:79c4 != 0 and signed8(byte(DS:799e - 1)) >= signed8(DS:799f):
    return
DS:799e = DS:799f
DS:78c0 = DS:2074
DS:79c4 = 1
```

So an inactive latch accepts every request. The original reject branch is
signed `JGE` (`7d 11`), after a byte-width `DEC`. For positive priorities 1..127,
same-or-higher positive priority refreshes/replaces the cursor, but boundary
bytes must follow the signed comparison. In particular, active priority zero
accepts positive requests, and current `0x80` rejects every pending byte after
its decrement becomes signed 127. The C++ port maps this to `latchSoundRequest`, `requestSoundOffset`,
and `pumpSoundLatch`; explosion sounds now enter through this path.
`--debug-sound-latch-static-model` validates the shipped bytes at
`1000:165a..167d`, including the inactive jump to `1000:166c`, the active
`(DS:799e - 1) >= DS:799f` reject jump to the `1000:167d` return, and the
accepted-request copies from `DS:799f`/`DS:2074` into `DS:799e`/`DS:78c0`
before setting `DS:79c4 = 1`.

Further disassembly of `1000:0fbe..1088` confirms the non-direct `PROEFS.SON`
step shape. On each step advance the routine increments `DS:78c0`, computes
`sound_bank + (DS:78c0 * 6) - 6`, and reads a six-byte entry:

- bytes `+0..+1`: speaker period word. `0x7530` is the stop sentinel; when
  seen, the routine silences the speaker, clears `DS:79c4`, resets `DS:79a0`,
  and sets `DS:79a2 = 1`.
- byte `+2`: copied to `DS:79a1`, the tick value that calls the silence helper
  while the current step is active.
- byte `+3`: copied to `DS:79a2`, the tick value that advances to the next
  six-byte step.
- bytes `+4..+5`: not referenced in this recovered tick window; they are
  preserved as playback-unused tail fields.

`--debug-sound-tick-static-model` now validates that instruction window against
the shipped executable bytes. It pins the direct-sweep threshold/subtract
(`0xea60`/`0xea42`), the `DS:78c0` increment at `1000:1014`, the `cursor * 6`
address calculation, the `0x7530` stop sentinel, two word reads at entry
offset `+0`, byte reads at `+2` and `+3`, and no checked tail-read pattern for
offsets `+4..+5`.

The historical "speaker period word" terminology above describes the stored
word, not its units. The far Sound helper at `084a:02c9` (file
`0x8ed9..0x8f05`) treats it as a frequency, ignores values at most 18, and
computes the PIT reload with unsigned `0x1234dd / frequency`. The
[2026-10-08 pitch correction](recovery/sound_pitch_2026-10-08.md) restores that
conversion for bank and direct-sweep synthesis; interrupt timing and latch
lifetime remain open.

The current stop-cursor map from the shipped `PROEFS.SON` payload is:
`0x0005, 0x0008, 0x0012, 0x001a, 0x0021, 0x0024, 0x0027, 0x002d,
0x0031, 0x0035, 0x003d, 0x0056, 0x0069, 0x0078, 0x0082`.
`--debug-sound-cursor-segments` validates these boundaries and renders the
known non-direct cursor starts through `synthesizeSoundCursor`.
`--debug-son-step-fields` is a field-only diagnostic for the same raw bank:
it keeps the JSON schema byte-preserving and prints each sampled six-byte step
as `step_index`, `period_word`, `gate_tick`, `period_ticks`, `tail4`, and
`tail5`. In the shipped bank, the first step is cursor `0x0001` with
`period_word=0x00f7`, `gate_tick=1`, `period_ticks=1`, `tail4=0x01`, and
`tail5=0x02`; the first stop sentinel is cursor `0x0005`, and the final
stop sentinel is cursor `0x0082`. 118 of 130 steps have a nonzero
`tail4`/`tail5` pair, but the tick routine window above still does not
interpret those bytes. `--debug-son-tail-field-mutation` mutates bytes `+4..+5`
for every shipped step and confirms the recovered C++ synthesizer renders the
same samples for all known non-direct cursor starts, keeping those tail bytes
preserved but playback-unused.

Eight non-explosion gameplay cues are now mapped to original queued requests:

`tools/check_sound_callsite_map.py` verifies this handoff stays consistent
across these address notes, the C++ request sites, and the CTest scenario names.

- The bomb-object destruction scan around `1000:6cb3..6e3f` clears the
  `DS:2074` score accumulator and `DS:79ab` high-object marker, walks the four
  bomb footprint offsets, sets `DS:79ab = 1` when a consumed object tile id is
  above `0x6c`, and after the scan queues priority `3`. The default request
  leaves `DS:2074 = 0x0000`; high object tiles write `DS:2074 = 0x0012`
  before the `1000:165a` call. The C++ `explode` path mirrors this with
  `requestBombObjectScoreSound`.
- The level initializer at `1000:2c04..2c11` requests cursor `0x0078` at
  priority 11 before the font check. The request at `1000:557b..5586`
  (cursor `0xea74`, priority 3) follows a magnitude comparison against the
  15-byte collapse record, not a successful bomb placement. The placement
  block at `1000:6bdf..6cb2` does not call the sound latch. See the
  [original instruction comparisons](recovery/level_intro_sound.md).
- The portal record helper at `1000:5999..5a72` scans the 7-byte portal records
  at `0x7717 + 7 * n` for a matching word-layer key, copies the destination
  coordinates into the actor frame, writes `DS:2074 = 0x001a`,
  `DS:799f = 4`, and calls `1000:165a`. The C++ tile `0x45` transfer path
  mirrors successful portal lookup with `requestPortalTeleportSound`.
- The tile-trigger rewrite helper at `1000:5740..586e` masks its trigger-key
  argument with `0x7fff`, saves the previous `DS:2074`, writes
  `DS:2074 = 0x0027`, `DS:799f = 6`, calls `1000:165a`, restores `DS:2074`,
  and then scans the 14-byte trigger rewrite records. The C++ tile `0x72`
  path mirrors successful trigger activation with `requestTileTriggerSound`.
- The pickup/effect branch around `1000:6e4b..6f8d` applies reward effects and
  then writes `DS:2074 = 0x0008`, `DS:799f = 5`, and calls `1000:165a`.
  The C++ `collectBonusDrop` path mirrors that with
  `requestSoundCursor(kBonusPickupSoundCursor, kBonusPickupSoundPriority)`.
- The boss-death chain starting at `1000:5bcc` writes death-state
  actor fields, pushes score value `0x03e8`, then writes
  `DS:2074 = 0x003d`, `DS:799f = 12`, and calls `1000:165a` at
  `1000:5c9e..5ca9`. The C++ `bossDeathChain` path mirrors this with
  `requestMonsterDeathSound`. This cue belongs to boss death only.
- The generic tile-damage corpse conversion at `1000:74bb..7517` is silent.
  The C++ `enterMonsterDeath` path does not request sound. Independent seeded
  original-instruction executions and the generic/boss production regressions
  are documented in `docs/recovery/generic_corpse_sound_20261009.md`; they do
  not establish natural-route or rendered-audio parity.
- The per-player damage pass around `1000:7f34..804e` calls the actor update
  routine at `1000:6053`, subtracts accumulated damage from the live player
  energy byte, and when the damage counter is nonzero writes
  `DS:2074 = 0x002d`, `DS:799f = 4`, then calls `1000:165a`
  (`1000:7f84..7f8f`, file offset `0x86f4`). The C++ live path queues damage
  through per-player counters and drains them with `drainPlayerDamageCounters`,
  while direct debug helpers use the same byte-subtraction routine.
- The following life-loss helper at `1000:30a3` is separate from the hurt cue:
  it writes `DS:2074 = 0x0056`, `DS:799f = 5`, calls `1000:165a`, then moves
  the actor into the death/reentry state. The mapped field writes are
  actor byte `+0x15 = 2`, word `+0x10 = 0x003c`, and energy byte
  `+0x24 = 0x64` at `1000:3123..3134`. The C++ `beginPlayerDeath` path now
  mirrors the sound request and energy reset, so fatal damage first queues the
  priority-`4` hurt cue and then replaces it with the priority-`5`
  death/life-loss cue through the original latch rule. The `+0x10` countdown
  remains a visual/state-timing mapping target rather than being treated as the
  C++ reentry timer.

`--debug-sound-callsite-oracle <fixture> [--expect-error]` is the normalized
runtime-evidence gate for these callsites. Fixtures record runtime `CS`/`DS`,
the original request callsite, the `1000:165a` latch breakpoint, the pending
cursor/priority pair (`DS:2074`, `DS:799f`), the latched current cursor/priority
(`DS:78c0`, `DS:799e`), and `DS:79c4` active state. The synthetic fixture covers
the player hurt request and remains `visual_claim=0`; original fixtures should
only be promoted after a real DOSBox-debug stop supplies those bytes.
`tools/capture_original_sound_callsite_debug.sh <out_dir> [asset_dir]
<scenario>` stages that original debugger pass for `bomb_object_sound`,
`collapse_fracture_sound`, `monster_death_sound`, `portal_teleport_sound`,
`tile_trigger_sound`, `bonus_pickup_sound`, `player_damage_sound`, and
`player_death_sound`. It also stages record/menu UI captures for
`record_name_prompt_sound`, `record_name_commit_sound`,
`post_end_flow_record_sound`, and `records_page_sound`, writing a manifest, raw
dump, debugger command plan, runtime command plan, and fill-in `sound_callsite`
candidate fixture. The same helper now stages the actor/contact runtime queue
as non-promoted captures:
`contact_scanner_runtime_sound`, `actor_update_runtime_cursor_0024_sound`,
`actor_update_runtime_cursor_0035_sound`, and
`actor_update_runtime_cursor_0021_sound`; their generated manifests are marked
`capture_class=actor_contact_runtime` with `static_region=contact_scanner` or
`static_region=actor_update`.
Timeouts at the debugger prompt stay non-promotable, but the helper now reports
them as `reason=dosbox_debug_timeout` and preserves any runtime segment metadata
observed before the timeout. A 2026-06-16 WSL run for `records_page_sound`
reached `runtime_cs=01ED` and `runtime_ds=01DD`, then generated the translated
plan `BP 01ED:2083`, `BP 01ED:165A`, `D 01DD:2070`, `D 01DD:78C0`,
`D 01DD:7990`, and `D 01DD:79C0` for the next debugger-input pass.
`--debug-static-sound-requests` separately
pins all 27 static `DS:2074` immediate writes found in the shipped
`LEZAC.EXE`; the mapped set now includes the four explosion direct sweeps,
level intro, collapse fracture, weapon switch, launch pad, monster death/reward, the bomb-object high-cursor branch,
portal, trigger, bonus, player hurt, player death, name-entry prompt/commit,
and records-page callsites. The command prints a mapped-label ledger and keeps
the remaining unresolved offsets explicit:
`0x1d9c,0x202d,0x49bd,0x4b2c,0x4d3c,0x4dd3,0x5e81,0x7386,0x789c`.
Those unresolved writes are also pinned by factual labels:
`post_end_flow_record_region`, `record_table_cursor_only`,
`cursor_0027_priority5`,
`collapse_playback_rejected`, two `cursor_2710` entries,
`cursor_0069_priority4`, `cursor_0021_priority1`, and
`cursor_0001_no_latch`. The
bomb-object default cue is covered by the surrounding scan that leaves
`DS:2074 = 0x0000`; 9 immediate-write candidates remain unpromoted static
recovery targets.
`--debug-static-sound-unresolved-contexts` narrows that queue further by
checking each unpromoted write's exact shipped byte window and local request
shape. It currently pins six local `1000:165a` calls, three inline priority
writes, two preceding priority writes, four no-local-priority cases, three
no-latch cases, and the two `0x2710` cursor writes. The diagnostic also buckets
the unresolved writes by static region: `record_ui:2`,
`explosion_playback:2`, `effect_extent_scan:2`,
`contact_scanner:1`, `actor_update:1`, and
`post_actor_update_no_latch:1`. It also separates the two unresolved actor/contact
runtime-capture candidates as
`actor_contact_capture_candidates=0x5e81:contact_scanner,0x7386:actor_update`.
These are byte-context facts only; they are not promoted as live gameplay cues
without same-location runtime evidence. `--debug-sound-runtime-capture-queue`
retains four sound-callsite capture scenarios, including the two recovered
routes, and reports `first_target=actor_update_runtime_cursor_0024_sound`,
`route_classes=natural:3,runtime_seeded:1`, and
`state6_capture_blocker=shipped_actor_modes_exclude_6`. It reports
`sound_runtime_capture_queue=ok` with
`original_cursor_priority_claim=0` until a valid
`sound_callsite_oracle_original*.txt` fixture exists. It now prints the same
handoff used below: `tools/capture_original_sound_callsite_procmem.sh` as the
helper, `tools/sweep_original_sound_callsite_routes.py` as the route planner,
and the live approval flags `LEZAC_SOUND_CALLSITE_APPROVE_PROCMEM` and
`LEZAC_SOUND_CALLSITE_APPROVE_RUNTIME_INSTRUMENTATION`.
`tools/capture_original_sound_callsite_procmem.sh` provides the process-memory
fallback for all four actor/contact runtime sound targets, emitting
`sound_callsite_procmem` output and a non-promoted candidate fixture behind
`LEZAC_SOUND_CALLSITE_APPROVE_PROCMEM=1` plus
`LEZAC_SOUND_CALLSITE_APPROVE_RUNTIME_INSTRUMENTATION=1`.
`tools/sweep_original_sound_callsite_routes.py` is the preferred dry-run/live
planner when testing contact routes and actor-update sound targets; use
`--all-targets` once the route is ready to sweep the full actor/contact sound
queue in one manifest.
`tools/summarize_sound_callsite_route_sweep.py` triages those sweep manifests,
adds `--require-ready`, `--require-observed-freeze`,
`--require-runtime-patch`, and `--require-environment-preflight` gates, and can
hand ready fixtures to the generic `debug_capture_ready_candidates` runner with
the `sound_callsite` oracle. A capture with
`promotion_blocker=no_observed_freeze` only proves the route/timing family did
not reach the patched sound callsite.
The diagnostic also prints
`remaining_compat_hooks=objective_pickup,level_complete` and records rejected
objective-sound candidates as
`0x4b2c:collapse_playback,0x6d75:bomb_object_high_gate,0x6924:non_objective_tile_gate`.
Those labels prevent the known collapse playback branch, the bomb-object high
gate around the `0x6c` threshold, and the non-objective tile gate near
`1000:6924` from being reused as objective-pickup evidence.
`--debug-remaining-sound-compat-hooks` drives the live C++ objective-pickup and
level-complete paths and reports
`capture_blockers=objective_pickup:rejected_static_candidates,level_complete:no_static_candidate`
with `latch_accepted=1`, `high_seed_rejected=1`,
`latch_route_claim=inferred_accepted_pair_only` and
`original_cursor_priority_claim=0`; it is a regression guard for the remaining
`playCompatibilitySound` routes, which submit their captured cursor and
priority through the recovered priority latch (accepted over a seeded
records-page request, rejected behind a louder pending one). The captured pair
comes from the original's accepted words `DS:0x78C0`/`DS:0x799E`, whose only
writer is the latch at `1000:165a`; the originating callsite is still
unattributed, so this remains a behavioural guard rather than original
cursor/priority callsite evidence. The blockers keep the rejected objective
candidates and absent level-complete static candidate out of the DOSBox
sound-callsite capture helper until new original evidence changes that status.
`--debug-static-sound-contexts` pins the currently rejected level-complete
static candidates by byte context: the post-game dispatcher returns at
`1000:1d42`, while the immediate writes at `1000:1857`, `1000:1a44`,
`1000:1d9c`, `1000:202d`, and `1000:2083` sit in name-entry, post-end-flow
record, or record-table UI regions with nearby strings `inserisci il tuo nome`,
`bomba bonus`, and `punteggi migliori`. The diagnostic reports
`level_complete_static_candidate=none`, keeping the live level-complete
compatibility hook unresolved until a same-location original request is
confirmed.
The first two name-entry writes are now live: opening the high-score name prompt
queues cursor `0x0078` at priority `11` from `1000:1857`, and pressing Enter
queues cursor `0x0008` at priority `11` from `1000:1a44` before the record is
stored. `--debug-record-name-sound` pins both requests and pumps them through
the recovered `1000:165a` latch.
The records-page wrapper at `1000:2079..2094` queues cursor `0x0024` at
priority `2` immediately before the `punteggi migliori` record-table text at
`1000:2095`; the C++ main-menu records-page transition now maps that to
`requestRecordsPageSound`, and `--debug-records-page-sound` pins the request.
`--debug-menu-frame-flow` also drives the current menu transition through SDL
events, pumps that recovered records-page sound request, and frame-inspects the
main/info/instructions/records pages, visible gameplay background toggle, game
start, return to menu, and main-menu exit path.
`--debug-autoplayer pause_flow` covers the current C++ pause overlay, frozen
logic/bomb/input state while paused, resume, and Escape-to-menu behavior with
`original_pause_claim=0`; no original pause routine has been identified yet.
The general `control_smoke` diagnostic now also reports the current port's
shipped-manual performance controls explicitly: `s` toggles background
rendering with frame inspection, the current `r/e` mapping shrinks and restores
one-player view width `320->288->320`, and the same width keys are ignored
during two-player play.
The earlier `1000:202d` cursor-only record-table-region write remains staged
until its priority and exact flow are proven.

Other non-explosion cues are still being mapped; direct `playSound(index)`
callers remain compatibility hooks until their original cursor/priority writes
are confirmed.

Player damage counter evidence: `1000:7f68..7f75` subtracts the full accumulated
per-player damage byte (`DS:79e8` for player 1, `DS:79e9` for player 2) before
the `0x002d` hurt request. `1000:63f0` and `1000:6491` increment those counters
on harmful actor overlap, and the clear sites at `1000:7a57..7a5c` reset them
once per outer actor pass. `--debug-original-damage-counters` preserves this
byte-subtraction model and also verifies the live C++ path. Monster contact,
active debris/collapse hazard areas, and bomb blasts now increment the
per-player pending bytes; the update pass drains those bytes once, requests the
priority-`4` hurt cue once when nonzero, skips energy subtraction for state-2
players while preserving the hurt request, and dispatches death when unsigned
byte subtraction wraps above `0x00c8`.
`--debug-player-damage-death-live` exercises that live path with a rendered
hazard fixture, verifies a visible HP decrement, advances into state 2 with the
life count still unchanged, waits through the 60-tick countdown until the
pending life is consumed, and then reenters.
`--debug-monster-contact-damage-live` extends the same model through active
monster overlap: multiple same-pass contacts accumulate in pending bytes before
drain, the hurt cue is latched once, state-2 players preserve energy while still
requesting the hurt cue, and fatal contact underflow is promoted to the
life-loss helper. This is a damage-counter cadence regression, not proof of the
exact original collision-clearance geometry inside `1000:6053..777f`.

State-2 life/reentry evidence: `1000:30a3` only queues the death/life-loss cue
and writes the actor death/reentry fields (`+0x15 = 2`, `+0x10 = 0x003c`,
`+0x24 = 0x64`). The later state-2 handler around `1000:7c89..7db5` owns the
next transition. It decrements actor word `+0x10` at `1000:7c93`, waits for
zero, decrements the Pascal-style life/reentry counter at `DS:79e9 + player`
(`DS:79ea` for player 1, `DS:79eb` for player 2), marks
`DS:79e5 + player = 0` on wrap to `0xff`, and decrements active-player count
`DS:79b8`. When lives remain it later sets `DS:79e5 + player = 2`, initializes
a visual/effect entry, and the normal return-to-active path at `1000:7ddf..7ea7`
requires the reentry gate before restoring player state `1` and energy `0x64`.
The C++ port now mirrors the recovered `+0x10` countdown as a separate
`deathStateTimer` field. Live manual reentry and unwinnable-level restart are
now blocked until that countdown reaches zero, matching the proven state-2
delay while keeping the longer C++ compatibility reentry timeout separate.
The shipped English/Italian manuals describe the post-death choice as fire to
reenter or waiting to restart the level. `--debug-autoplayer death_reentry`
now frame-inspects both C++ paths and the unwinnable-level early-fire block;
this pins the manual-level behavior without claiming additional original
control-flow evidence beyond the state-2 countdown above.

Return-to-active evidence: `1000:7db5..7dc7` copies the current player's action
gate into `DS:79a3` from `DS:1b7b` for player 1 or `DS:1b80` for player 2.
Manual byte inspection maps those source bytes to keyboard IRQ state:
`DS:1b7b` is set/cleared by scan codes `0x31`/`0xb1`, and `DS:1b80` by
`0x52`/`0xd2`. The C++ SDL key path maps those recovered fire gates to `N` for
player 1 and keypad `0`/Insert for player 2. `--debug-input-fire-key-model`
pins the shipped handler byte windows at `1000:10bd`, `1000:110f`,
`1000:10dd`, and `1000:112f`, with the MZ image base fixed at `0x0770`;
`--smoke-controls`,
`--debug-autoplayer two_player_route`, and `--debug-autoplayer
two_player_progression` exercise those event paths. `1000:7ddf` only processes
players whose `DS:79e5 + player` state byte is `2`. The path reads an 8-byte
effect entry at
`DS:c21e + 8 * actor[+0x01]`, computes map occupancy from effect words `+0` and
`+2`, and may decrement effect `+2` while placement descends. `1000:7e74`
requires `DS:79a3 == 1`; on success, `1000:7e85..7e8c` restores actor state
`+0x15` to `0` for player 1 or `1` for player 2, `1000:7e97` writes
`DS:79e5 + player = 1`, `1000:7e9d..7ea2` clears both gate bytes, and
`1000:7ea7` restores actor energy `+0x24 = 0x64`. The C++ port mirrors the
countdown/action-gate ordering by rejecting manual reentry while
`deathStateTimer > 0`; effect-entry descent and exact actor-state byte mapping
remain documented model behavior until the renderer-facing state is recovered.
The fallback block at `1000:7ef8..7f2a` is now represented in
`--debug-original-state2-return-model`: it only runs when `DS:79b8` reports no
active players, increments `DS:79b9`, and promotes any player status byte
`DS:79e5 + player == 2` to `1` at `0xe6` without performing the normal actor
state or energy restore. The live C++ respawn path does not use this as a
normal return-to-active shortcut. `--debug-player-state2-return-active` now
pins that boundary with `p2_out_stays_dead=1`, `p2_reenter_blocked=1`,
`both_out_gameover=1`, `live_fallback_shortcut=0`, and
`original_reachability=0`; those fields are C++ regression evidence, not
original runtime reachability for `1000:7ef8..7f2a`.

State-2 animation/effect evidence: `1000:06ab` / file `0x0e1b` initializes a
seven-byte animation cursor at the far pointer passed by callers. Manual
inspection of the writes gives this layout:

```text
anim+0 = arg_0a   current frame
anim+1 = arg_0a   first/min frame
anim+2 = arg_08   last/max frame
anim+3 = arg_06   tick counter
anim+4 = arg_06   tick threshold / frame delay
anim+5 = arg_04   playback mode
anim+6 = 1        signed frame step
```

The player death/life-loss helper at `1000:3108..311d` passes `actor + 0x16`
to that initializer with `DS:006c`, `DS:006d`, delay `3`, and mode `1`, after
which the helper writes actor state `+0x15 = 2`, countdown `+0x10 = 0x003c`,
and energy `+0x24 = 0x64`. The actor update routine around
`1000:6053..6156` consumes `actor + 0x16` as this cursor: when mode is nonzero
it increments the counter, advances the current frame by signed step when the
incremented counter is greater than the delay byte, wraps to the minimum after
the maximum for non-ping-pong modes, negates the step at either bound for mode
`2`, and copies the wrapped cursor into the secondary animation slot for mode
`3`. It then uses the current frame to select sprite metadata from
`DS:c322..c324` before writing the visual/effect entry at
`DS:c21e`/`DS:c224`. The C++ debug commands
`--debug-original-state2-animation-init` and
`--debug-original-state2-animation-advance` lock the initializer byte order and
cursor advancement rules.

The `DS:c21e + 8 * n` entry is renderer/effect state rather than the animation
cursor. The mapped state-2 return path at `1000:7df9..7e70` reads entry words
`+0` and `+2`, computes `x_tile = word0 >> 3` and
`y_tile = ((word2 + 7) >> 3) + 1`, and blocks placement when either the base
tile or the right tile is `0x01` or `0x4c`. If placement is not blocked and
entry word `+2 > 0x18`, the routine decrements word `+2` before the
`DS:79a3` action-gate check. The C++ debug command
`--debug-original-state2-effect-placement` locks that placement/descent model.
One real `dosbox-debug` capture now stops the original game at runtime
`01ED:7C89` after a one-player bomb death. At that stop `DS=0C8F`,
`DS:006a = 0x45`, `DS:006c = 0x4a`, `DS:006d = 0x4f`, and the first effect
entry at `DS:c21e` is `x = 0x0068`, `y = 0x00a8`. The current oracle formula
`DS:c322 + 4 * frame` yields `first_entry_addr = 0xc44a`, six rows, first row
`10,10,7d,43`, last row `10,10,7d,48`, row-byte-0 sequence
`10,10,10,10,10,10`, row-byte-1 sequence `10,10,10,10,10,10`,
row-byte-2 sequence `7d,7d,7d,7d,7d,7d`, and row-byte-3 sequence
`43,44,45,46,47,48`. This is original runtime evidence for the countdown
state, but the live renderer still needs the remaining frame-table field
interpretation and visual consumption path confirmed before it can claim
faithful death/reentry art.

Current C++ mapping: `State2VisualCursor` in `src/main.cpp` mirrors the
recovered initializer and mode-1 advancement with start frame `0x4a`, end frame
`0x4f`, delay `3`, initial counter `3`, and step `+1`. `beginPlayerDeath`
seeds that cursor, the update loop advances it while a player is in state 2,
and `drawState2PlayerVisual` now renders from an explicit DS:C21E-style
effect-entry x/y base before applying the recovered row-byte-3 `BOMOMIMK`
sprite sequence `67..72` with the row-byte-0/1 draw offsets `16,16` for live
death playback. This remains a `visual_claim=0` implementation until paired
original-frame evidence promotes the full presentation. The debug command
`--debug-original-state2-visual-row-model` mirrors the original row range as a
C++ model with rows `4a:10,10,7d,43` through `4f:10,10,7d,48`,
row-byte-0/1 draw-offset candidates `0x10,0x10` / `16,16`, stable row-byte-2
constant `0x7d`, row-byte-3 sprite candidates `67..72`, and `visual_claim=0`.
`--debug-original-state2-visual-row-assets` then confirms
those row-byte-3 candidates are in-bounds `BOMOMIMK` sprites, all `16x16`, and
contrasts them with the old cursor-index sequence `74..79`.
`--capture-state2-visual-row-preview <out_dir>` renders both sequences as
isolated C++ PPM artifacts with a manifest for later original-frame comparison.
`--capture-state2-visual-row-game-preview <out_dir>` writes full gameplay
frames for the current effect-entry row-byte-3 renderer beside a debug-only
legacy cursor renderer.
`tools/compare_state2_visual_row_game_previews.py` converts those paired C++
previews and an original-frame directory into a standard frame-compare bundle
with labels such as `state2_current_4a` and `state2_cursor_4a`.
The live `death_visuals` autoplayer exercises frames `0x4a..0x4c`, pinning
the effect-entry base `104,168`, live sprites `67,68,69`, and draw offset
`16,16` against old cursor sprites `74,75,76` while preserving
`visual_claim=0`.

The C++ debug command `--debug-state2-runtime-frame-oracle <dump.txt>` parses a
normalized saved DOSBox debugger transcript. It expects runtime `CS`/`DS`,
translated breakpoints, a `D DS:0060` dump for `DS:006a`, `DS:006c`, and
`DS:006d`, frame-table bytes at `DS:c322 + 4 * frame`, and `DS:c21e` effect
entry bytes. The synthetic fixture proves parser mechanics, address math,
complete raw row reporting, and malformed-input rejection. The original fixture
captures a temp-copy `dosbox-debug` stop at `01ED:7C89` with runtime `CS=01ED`
and `DS=0C8F`; it keeps `visual_claim=0`.

`--debug-visual-table-oracle <fixture> [--expect-error]` is the follow-up
normalizer for renderer-facing visual evidence. It requires runtime `CS`/`DS`,
translated breakpoints for the selected scenario, actor animation cursor state,
an explicit frame-table row at `DS:c322 + 4 * frame`, sprite bank/index
candidates, draw offsets, and effect-entry before/after bytes. Fixtures include
synthetic/malformed parser coverage plus
`visual_table_oracle_original_state2_runtime.txt`, which normalizes the
existing original state-2 stop for actor frames `0x4a..0x4f`, row addresses
`DS:c44a..DS:c45e`, row bytes `10,10,7d,43` through `10,10,7d,48`, runtime
`CS=01ED` / `DS=0C8F`, row byte 3 as the `BOMOMIMK` sprite-index candidate
range `0x43..0x48`, and effect placement `0x0068,0x00a8` for the stopped
`0x4a` frame. The oracle now validates `sprite_source=row_byte3` for this
fixture, while row bytes 0..2 still need final field names. Fixtures
intentionally keep `visual_claim=0` and do not promote the provisional
dead-player renderer.
`tools/capture_original_visual_table_debug.sh <out_dir> [asset_dir]
state2_death_table_consumption` now stages the matching DOSBox-debug capture
plan, including the `1000:3108`, `1000:6053`, `1000:6148`, `1000:7C89`, and
`1000:7DDF` breakpoints, broad `DS:c322`/`DS:c21e` dumps, an
`environment_preflight=` manifest entry, and a `debugger_seeded` candidate
fixture for later normalization with `--debug-visual-table-oracle`.
`tools/capture_original_state2_visual_frames.sh <out_dir> [asset_dir]
state2_death_table_consumption` stages the companion original-frame capture
contract for `tools/compare_state2_visual_row_game_previews.py`: six planned
`state2_game_4a..4f` screenshots, a manifest, a frame plan, route
`debugger_seeded`, and `visual_claim=0` until the DOSBox/debugger-seeded frames
exist.
Promoted original visual-table fixtures should be named
`visual_table_oracle_original*.txt`; the fixture expectation checker treats
that prefix as optional original evidence while keeping `visual_claim=0` until
separate frame comparison promotes presentation.

State-2 fallback caveat: the `1000:7ef8..7f2a` model above is static
disassembly behavior only. Runtime circumstances that reach it, active-player
count edge cases, and any visible result still need DOSBox/debugger evidence.

Two-player panel caveat: the current C++ split-screen renderer now has
frame-inspected coverage for both world views, both player HUD bands, and the
central objective/progress line through `--debug-two-player-hud-panel`.
`--debug-autoplayer two_player_death_visuals` additionally frame-inspects
independent state-2 effect-entry bases for both split-screen players. This is
current-port evidence only; exact original panel artwork and layout still need
original frame comparison before they can be promoted.

## Level Embedded Records

- The two words after the compressed planes initialize `Level::firstFreeFragmentWord`
  (DS:78C4) and `Level::destructionDenominator` (DS:78C6). JSON and diagnostics
  retain the keys `fieldA` and `fieldB`, respectively. The shipped pairs are:
  level 1 `0x4005`/`0x0042`, level 2 `0x401e`/`0x0189`, level 3
  `0x4036`/`0x02e3`, level 4 `0x403c`/`0x01b3`, level 5 `0x4066`/`0x03dc`,
  level 6 `0x409f`/`0x0aa4`, and level 7 `0x4041`/`0x014a`.
  The second word exactly matches the count of nonzero low word-layer cells
  (`word < 0x4000`) in each shipped level, so the C++ port now treats it as the
  original physical-damage progress denominator. Destruction completion advances
  when low-word collapse groups are damaged, not when visible tile ids or
  trigger rewrites change.
  The first word initializes DS:78C4, the next ordinary fragment word.
  On each shipped map ordinary IDs start at `0x4000` and advance in map
  order (5, 30, 54, 60, 102, 159, 65). Fragile IDs start separately at
  `0x7fbd` (5, 2, 4, 4, 4, 0, 7) and are contiguous but not necessarily
  in map order. Only level 6 has no fragile IDs. See the
  [EXE stores and Level 2 replay](recovery/level2_weapon_phases.md#fragment-allocation).
  `--debug-level-raw-roundtrip` pins these raw words and their low-14-bit
  payloads against the shipped `LIVELS.SCH`, while `--debug-word-layer`
  checks both sequences and retains the older comparisons: `fieldB` matches
  the low physical-word count seven times, but `fieldA & 0x3fff` matches the
  high-word/high-unique/high-same-word-component counts only once and the
  high-component count zero times.
  `--debug-level-completion-denominator` now pins the live completion gate to
  that `fieldB` denominator: with required objectives forced complete, each
  shipped level remains incomplete one physical-damage count before
  `ceil(requiredDestruction * fieldB / 100)` and completes exactly at that
  threshold.
- 7-byte records are start and teleport destinations: `u16 key`, `u16 x`,
  `u16 y`, `u8 marker`. Key `0` records with marker `1` and `2` are player
  starts. Tile `0x45` uses the word-layer key to select a nonzero destination.
- 14-byte records are tile-trigger rewrite rules: `u16 range_first`,
  `u16 range_last`, `u16 trigger_key`, four source tile ids, and four
  replacement tile ids. Tile `0x72` passes its word-layer key to the trigger
  matcher. The scan masks level word-layer values with `0x7fff` before applying
  the word range.

## Raw Level Roundtrip

`--debug-level-raw-roundtrip` parses original `LIVELS.SCH` directly and compares
the result with `src/LIVELS.SCH.json`. This locks the current file-format
understanding to the shipped binary asset: seven levels, 47,700 decoded cells,
15 spawners, 21 portals, and three trigger rules. Confirmed level file offsets
are `0`, `1242`, `4923`, `10984`, `15225`, `21546`, and `36128`.

## Record Entry Evidence

Manual byte/disassembly inspection of `1000:1845..1ad4` shows the high-score
name-entry path accepts `A..Z` plus space, stores typed letters by applying
`or 0x20`, handles Backspace as `0x08`, commits on Enter `0x0d`, and stores the
eight-byte name with colon padding. The byte window immediately before the
routine contains the name prompt and the initial template at `CS:183c`: length
`0x08` followed by eight colons. The routine copies that template into its local
name buffer before reading keys, so pressing Enter on an untouched prompt stores
raw `::::::::` rather than a default name. The C++ port follows those input
rules while retaining `Esc` as a reconstruction-only cancel path so failed or
accidental entries can be abandoned from the SDL menu.
`--debug-record-name-entry` now locks cancel, ignored non-letter keys,
Backspace, lowercase storage, eight-character truncation, space-to-colon
encoding, short-name colon padding, empty-name `::::::::` storage decoded as
`nessuno`, and preservation of a typed `nessuno:` record as distinct raw bytes
against a temporary binary `RECS.DAT`-format file.
`--debug-record-name-entry-repeat` now drives SDL repeated keydown events
through `processEvents`: repeated letters/space and Backspace are accepted only
while the name-entry prompt is active, while repeated Enter/Escape stay ignored
so commit and cancel remain edge-triggered.
`--debug-record-entry-static-model` pins the executable bytes behind the same
layout: the `CS:183c` `0x08` plus eight-colon template, three `* 13` record
stride calculations, the 13-byte table shift copy, the 8-byte name copy to
record offset `+4`, dword score writes at record offset `+0`, Backspace/Enter
key checks, and the prompt/commit sound requests.
`--debug-record-update` writes both temporary `.dat` and `.json` tables: the
default `.dat` path is pinned to the original 92-byte binary layout, while the
`.json` path remains a diagnostics-only compatibility serializer.

## Game Over and Completed-Game Evidence

Manual byte/disassembly inspection of `1000:1b14..1d42` maps the post-game
dispatcher. MZ header math confirms its file window as `0x2284..0x24b2` using
`file_offset = 0x770 + CS_offset`.

- `1000:1b63` reads a byte mode parameter. Mode `1` draws the Pascal string at
  `CS:1ae1`, `game over`.
- Mode `2` draws `CS:1aeb`, `eccellente>>>`, and `CS:1af9`,
  `hai completato il gioco`, then sets `DS:208c = 1`, likely the completed-game
  flag.
- `1000:1bf8` starts a loop over player indices `1..2`. Player 1 uses score
  pointer `DS:785a` and display marker `'1'`; player 2 uses `DS:7888` and
  display marker `'2'`.
- `1000:1c4b..1c5e` skips a player display if that player's score dword is
  zero.
- `1000:1cf8` waits for one key through the keyboard helper before checking
  records.
- `1000:1d18..1d24` compares each player score against the current seventh
  record score at `DS:1af7 + 7 * 0x0d`.
- `1000:1d38` calls `1000:1845` with the score dword and player index for each
  qualifying player. Because the record threshold is read again after a prompt,
  player 2 is re-evaluated against the table that may already include player 1.

`--debug-end-flow-static-model` validates those dispatcher bytes directly:
mode string branches, the `DS:208c` completed-game flag write, player score
pointers `DS:785a`/`DS:7888`, display markers `'1'`/`'2'`, the key latch at
`DS:2058`, the strict seventh-record cutoff compare against
`DS:1b52`/`DS:1b54`, and the near call back to `1000:1845`.

The C++ port maps this to `beginEndRun`, `startNextPendingRecord`, and
`finalizePendingRecord`. It keeps the original player-check order and re-checks
queued player scores against the current record table immediately before
opening name entry. `--debug-end-flow-records` now includes a threshold case
where player 2 would qualify against the old seventh record but is skipped after
player 1 is inserted and the table cutoff rises. It also locks the strict
cutoff comparison: a score equal to the current seventh record does not open
name entry.
`--debug-end-flow-frame-flow` covers the current renderer side of that mapping:
it frame-inspects below-cutoff game-over scores, drives natural final-level
completion into the completed-game page, and verifies both end-page
confirmations redraw the main menu and clear retained score state.
`--debug-record-save-failure` verifies that a failed write leaves the pending
entry on the name-entry page and that retrying with a writable record path
commits the same pending score/name instead of discarding it.
`tools/check_record_flow_evidence_map.py` guards this handoff by checking the
`RECS.DAT` converted resource shape, record/name/end-flow debug commands, CTest
output contracts, and the `1000:1845..1ad4` / `1000:1b14..1d42` docs anchors.

## Continuous Level-7 Boss Evidence

The new `7EBB`/`6813`/`7A57` captures run all seven boss actors and six links
continuously for two sets of 600 updates. The old `boss_lockstep_evidence`
diagnostic restored actor/RNG/timer state before each transition, masking a
private-clock error. `1000:5E59` reads shared `DS:78C2`, not an actor age;
the production head now follows that 16-bit clock through rollover.

GRAN.MST sprite/animation values are one-based descriptors. The constructor
now converts them to zero-based decoded indexes and preserves static versus
animated segments. Boss actor order `6,7,8,5,4,3,2` is not visual draw order:
the driver draws increasing slots. Separate stable boss visual-order keys
remove 3,941 near-encounter pixel differences without changing update order.
All 60 controlled views now match 2,845,440 normalized pixels; player contact
damage and naturally spawned pickup effects also match. Defeat, death/reentry
and wider combat remain open. See
[continuous boss evidence](recovery/boss_continuous_runtime_2026-09-06.md).

### Nonfatal Boss Link Coordinates (2026-09-08)

The link helper at `1000:432A` reads visual-table Y, including signed actor
hotspots. Spring reads at `1000:43E8` use `DS:C220+8*self` and target
`ES:[DI+2]`; the orbit branch uses target visual Y at `1000:4503`.
A nonfatal hit sets hotspot -4 through `1000:5A75`. The previous C++ link
calculation omitted that offset and first diverged by `4*15=60` in spring
0 at sample 3. Corrected production updates match 720 original passes,
4,320 link states and 60 normalized views. Repeated HP damage, one life loss
per case and continued head animation also match. See
[the capture contract and limits](recovery/boss_impact_runtime_2026-09-08.md).

### Largest Bomb And Player Death (2026-09-08)

`1000:5F5F` doubles the entire sampled boss-flame count when the last cell's
highest matching slot has mass >1; `3A56` searches slots in reverse. Two
kind-16 bomb traces verify 29 doubled damage updates and 5,928 flame states.
The near capture also verifies player death: `30A3` preserves the visible
descriptor until animation advances, and `7D11` places the waiting player at
the start marker when its 60-update countdown expires. `7D78` sets global
state 2, `7D94` takes the waiting descriptor from `DS:C3C0`, and `7F40` skips
the waiting player's actor pass. Production fixes match all 720 updates and
60 normalized views. Actual reentry input, long-wait behavior and whole-game
fidelity remain open. See [the evidence](recovery/boss_mass_runtime_2026-09-08.md).

## Code Mapping

- Level JSON loading: `loadLevels`; raw binary validation: `loadRawLevels`.
- Pascal-compatible level RLE: `decodeLevelRle3`.
- Actor 8.8 integration: `integrateAxis8_8`.
- Bomb expiration and physical damage: `explode`, `queueTileDamage`,
  `damageMonstersInExplosion`.
- Player damage counters: `queuePlayerDamage` mirrors the `DS:79e8`/`DS:79e9`
  increment sites; `drainPlayerDamageCounters` maps the `1000:7f68..7f8f`
  byte-subtract and hurt-request pass.
- Sound bank loading and latch: `loadSon` maps `1000:0630..06aa`;
  `latchSoundRequest`, `requestSoundCursor`, `requestSoundOffset`, and
  `pumpSoundLatch` map `1000:165a..167d`; `synthesizeDirectSweep` maps the
  `DS:78c0 > 0xea60` branch; `synthesizeSoundCursor` maps the non-direct
  six-byte step advance at `1000:0fbe..1088`.
- High-score load/save/name entry: `loadRecords`, `saveRecords`,
  `handleNameEntryKey`, `finalizePendingRecord`.
- End-of-run dispatch and per-player record queue:
  `updateLevelCompletion`, `beginEndRun`, `startNextPendingRecord`,
  `cancelPendingRecord`.
- Debug surface: command dispatch in `main`.
