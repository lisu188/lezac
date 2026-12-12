# Two-player handoff from Level 1 to Level 2

Run `ctest --test-dir build --output-on-failure -R '^two_player_handoff_original$'`.
The [route](../../tests/routes/two_player_handoff.route) starts at the menu with
two players and a fixed startup RNG (305441741). It uses neither a saved
game nor a restored actor state. The original observation used the supplied
DOS game with a private display and dummy sound. Gameplay inputs went to
the original control banks; Return acknowledged the waits. The C++ replay
uses SDL events, dummy video and dummy audio.

| C++ tick | DOS boundary | RGB frames | State samples |
| --- | --- | ---: | ---: |
| 4-384 | Level 1 gameplay through the clear | 381 | 762 |
| 660 | Settled results, ReadKey at 2049 | 1 | 1 |
| 730 | Level 2 intro, ReadKey at 2C72 | 1 | 1 |
| 731-932 | First 202 gameplay frames of Level 2 | 202 | 404 |

The waits align by event, not elapsed time. The comparison does not cover
every intermediate text/reel frame, the physical keyboard, audio timing,
a complete two-player campaign or arbitrary inputs.

## Why the picture was not enough

At the results wait both scores (5690 and 5240) already looked correct.
The old build nevertheless kept bank 2 and a zero scratch word; DOS had
bank 1 and DD05. At 1D8F the game switches the bank tag at DS:79F8. At
1FC8-1FD4 the results painter reads the player's HUD offset at DS:79F4/79F6.
The call at 2017 uses the same score routine as gameplay: 124B writes the
cursor at DS:2072 and 1271 advances it by nine for each of nine digits.
Player 2 leaves 0xDC00 + 180 + 81 = 0xDD05.

Before the intro wait, 2B85 resets the HUD offsets and 2BA4/2BD7 clear
the active actor and link counts. The two old actors are no longer live;
the physical rows and visual count of four survive until 2D5A. The new
spawner rows are already visible. At first gameplay the visual count is
two. Both players retain health (100 and 88) and their four inventory
counts (200/20/5/0 and 200/19/6/0), with both selections reset to zero.
Both act in the new level. The previous replay fails the results storage,
intro state and intro storage checks despite matching RGB.

## Live queues during the wait

The earlier actor fix still left 21 live Level 1 fragments in the C++ intro.
At the results wait DOS has DS:207E = 220 (slots 200-220). At the next wait
it has 199 (empty), with all 21 physical rows unchanged. The original writes
199 at 2BA9, then zeroes the collapse count at 2BB1 and the flame count at
2BB6. These instructions were rechecked against the archived REA 6.7.0 /
Ghidra 12.1.4 level-setup window and the supplied executable. The C++ queues
therefore reset their live bounds, not their backing storage.

The two little-endian words after both compressed planes in LIVELS.SCH start
at file offset 1191 for Level 1 and 4842 for Level 2. At the second intro,
DS:78C4 (next fragment word) and DS:78C6 (initial damage total) already hold
the Level 2 pair, 0x401E and 393. The Level 1 next word was 0x4005 on entry
and 0x4027 at results. Independently restoring either that stale counter
or the retired fragments fails the intro comparison without changing RGB.

## Reference construction

The [test](../../tools/two_player_handoff.py) pins the route and four
SHA-256 streams per interval. They were derived from the DOS observation,
not the C++ trace. Within each interval concatenate in ascending tick order:

- RGB: headerless 320 by 200 RGB payloads, once per presentation.
- State: presentation then post-update for gameplay, presentation only for
  waits. Serialize `level1_original.project_original(sample, 2, atlas)` with
  `json_bytes`, adding `spawners` (bytes 9, 10, 27 of each 30-byte record
  at DS:74C6, count DS:79A6) and `fire` (DS:1B7B, DS:1B80).
- Storage: same phases, 1612 bytes per sample via
  `campaign_actor_backing.original_backing` (1,882,816 bytes in total).
- Live tables: serialize `natural_level2.native_tables(ds)` with
  `level1_original.json_bytes` after adding `next_fragment` and `damage_total`
  from DS:78C4/78C6 and `flames` from the first DS:2076 rows at DS:209E.
  Each flame is the unsigned cell word, four signed bytes at +4..7, three
  unsigned bytes at +8..10, then the mass byte at DS:78D6 + zero-based index.
  Across 1,168 samples this covers 10,691 live debris records, 2,083 collapse
  records, 768 flame projections and 324 monster projections. It excludes
  the flame word at +2 and inactive queue tails; it does not observe the
  intermediate operands of the 3D2D velocity write.

The observer restored its six hooks, confirmed emulator exit and checked the
source assets. The compressed snapshots and screenshots stay private.
The following SHA-256 values identify the inputs and capture:

- LEZAC.EXE (52,384 bytes): `7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`
- DOSBox: `9213fb131e11cb195bdff40c24513740ce497c5caf1cef1900ad1faad5c5026b`
- Reference: `71eb528b6bcb03bb4996c29a3d226a6fd6bfed29aa33f66ea407a9ecdc451928`
- Handoff: `fa67eaab6588f2f195191917770af8dc30ed575cd4260f809ebd0243f1734730`
- Private archive: `0ed5bdb44db7c6444c78be8846d40a54e3db9bc04921285bd6697276065acb37`
