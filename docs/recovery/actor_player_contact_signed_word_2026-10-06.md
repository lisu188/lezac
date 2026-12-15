# Actor/Player Signed-Word Contact

The player-contact path compares the absolute value of a **signed 16-bit
difference** against 10. Its ordinary domain is -9 through +9 on each axis.
The original also accepts the special word `0x8000`: the absolute-value
sequence overflows to the same negative word, and signed `JL` accepts it.
Differences must first wrap to 16 bits; a wide C++ subtraction and ordinary
range test do not preserve those outcomes.

## Original Opcode Evidence

`LEZAC.EXE` SHA-256:
`7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`.
The MZ image starts at file offset `0x0770`.

| Player/Axis | Code Address | Stack Word | Reject Target |
| --- | --- | --- | --- |
| Player 1 X | `1000:63BE` | `BP-04` | `1000:645F` |
| Player 1 Y | `1000:63CE` | `BP-06` | `1000:645F` |
| Player 2 X | `1000:645F` | `BP-08` | `1000:6500` |
| Player 2 Y | `1000:646F` | `BP-0A` | `1000:6500` |

Each window is `MOV AX,[BP+disp]; CWD; XOR AX,DX; SUB AX,DX; CMP AX,10;
JL +3; JMP reject`. The accepted monster path increments the byte damage
counter at `DS:79E8` (`1000:63F0`) or `DS:79E9` (`1000:6491`). Actor Y is
already biased by actor byte `+0x14`; contact still precedes actor integration.

The input words are also pinned: player 1 X/Y subtraction at `1000:62F5`
and `1000:6301`, player 2 X/Y at `1000:6330` and `1000:633C`. Each loads a
player coordinate into AX, subtracts the actor's local coordinate and stores
AX into the corresponding stack word. This proves wrapping occurs before
the absolute-value comparison, rather than being a property of the C++ model.

## Recovery And Checks

`actorTouchesPlayer` uses the same wrapped differences and signed word
magnitudes as target selection, without depending on C++ signed overflow.

- `actor_player_contact_opcodes` pins all four word subtractions, four
  comparison windows and both
  counter increments, checks the original fingerprint, and derives the 20
  accepted word values from the original CWD/XOR/SUB/CMP/JL semantics.
- `actor_player_contact_opcode_selftest` rejects independent mutations of all
  122 pinned bytes, plus an original-file mutation outside those windows.
- `actor_player_contact_signed_word` exercises the actual production helper
  across every 16-bit difference on each axis at four origins: 524,288 axis
  checks and 225 mixed boundary corners.

These are static-original-backed arithmetic checks, not a new native runtime
capture of every boundary. The historical natural contact traces remain
separate evidence. Full actor-field equivalence, natural later-level routes,
sound, physical timing and whole-game completion are not claimed here.

## Contact During Player Death

The global state and actor behavior are separate bytes. At 62DA and 6315
only **global state 1** computes a real delta. Other states set X to 6000.
A dying player can still be in state 1 with behavior 2: 7F61 skips the
health subtraction, but 7F7D still tests the contact count for a sound request.
A waiting player (state 2) is not eligible. The two players are tested
independently, before the nearer pair is selected for steering.

`tools/audit_monster_contacts.py --api build/lezac_gameplay_api_test`
executes 4,800 controlled entries in the verified, relocated image from
6053 to 654E. Observed and unobserved executions must agree, and ordered
writes must reconstruct the endpoint. The 9,600-byte counter stream covers
720 contacts during behavior 2 on active slots, 480 byte wraps and 180
simultaneous pairs. Reward slots are already occupied in these controls;
they test exclusion from damage, not reward conversion.

The four 601-tick two-player windows in `owned_actor_scout` also pin the
counter stream independently of the physical actor and RGB digests. For each
route, verify the original observer, executable, route and compressed reference
hashes against the existing fixture. Check the SHA-256 of every decompressed
64 KiB segment against its capture receipt and the corresponding 1,612-byte
backing projection against the fixture. Hash the concatenated post-update
DS:79E8 and DS:79E9 bytes in tick order, including both endpoints. In these
recordings each first display has two zero bytes. Every subsequent display
retains the previous post-update pair (2,400 consecutive transitions).
7A57/7A5C clear both bytes after display, before spawning or reentry.

The App checks the same stream at `after_nonplayers` and `post_update`,
and its one-frame delay at `present`. Clearing at health application used
to lose 172 nonzero bytes at update and another 172 at display, even though
all 2,404 frame samples matched the recorded RGB hashes. The four windows
overlap; these are not 2,404 distinct ticks of a single run. Only isolated
diagnostic passes without a display explicitly drain their inputs.

| Route | Ticks | Single hits | Double hits |
| --- | --- | ---: | ---: |
| two_player_fire_stress | 4..604 | 37 | 16 |
| two_player_reentry | 604..1204 | 31 | 0 |
| two_player_second_reentry | 1204..1804 | 36 | 0 |
| two_player_empty_selection | 4..604 | 39 | 13 |

In the reentry run, tick 703 is fatal. The walker still overlaps Player 1
at horizontal distances 6, 7, 7, 8 and 9 on ticks 704..708. The original
records one hit each tick while keeping health at 100. At distance 10 on
tick 709, contact stops. The previous port missed all five increments even
though the 601 RGB frames and player health matched. These are input-driven
runs with a controlled initial RNG, not manual input or whole-game proof.

## Shared Reward Contacts

The same signed deltas and state-1 gates feed 63F6 and 6497. Each player
with an empty pending byte can convert the same original kind (19..25) to
a kind-11 marker. Each accepted contact draws its own random velocity; the
last accepted draw wins. The current call still runs the cached behavior-2
motion and timer. Only the next call sees behavior 5.

A dying player therefore **can trigger a marker without receiving points**.
Behavior 2 skips the grant path at 6E42. A living player touching the same
reward still receives it, after both velocity draws. On the controlled yellow
box example (initial RNG 12345678 hex), a living player starts with 20 in
the second inventory slot and ends with 27, not the 22 from a single draw.
The dying player retains 20. Waiting and absent players do not make a draw.

Run `tools/audit_reward_contacts.py --api build/lezac_gameplay_api_test`
with the pinned Unicorn environment. It checks both original sprite banks,
restores the original score-sprite table, observes 6053..777F twice and
reconstructs the memory changes from ordered writes. The C++ comparison
uses the real actor allocator, ordered pass and physical writeback.

- 8,960 cases: two banks, four states per player, seven kinds, ten signed
  position pairs and four pending-byte pairs. Each 28-byte projection
  includes both pending bytes, RNG, selected actor fields and all eight
  visual bytes. The banks have equal reward heights but different pixel
  offsets. There are 2,520 conversions, 1,344 accepted dying contacts and
  168 simultaneous pairs.
- 42 paired grants: each kind with each choice of dying player and three
  seeds. After the two marker draws, decimal seeds 13899 and 7780 hit
  the minimum and maximum of all five inventory rolls, respectively.
  Separate original calls receive the pickup bytes and RNG in order.
  Check score, health and four inventory counts per player (756 bytes).
  The C++ side also advances a second frame to check that pending rewards
  do not persist.
- On the first bank the former live-only filter differed in 651 cases,
  including 609 missing markers. The other 42 still made a marker but used
  the wrong draw. No differences occurred without a dying player.

These are controlled calls, not continuous original frames or a claim that
the four two-player routes above contain pickups. They do not compare the
lifetime of the consumed pending byte for a living player.

## Pickup Byte Lifetime

The two bytes at DS:79AE/79AF are frame latches. After display, 7A61
and 7A66 clear them **before** spawning and reentry. A contact writes
the slot at 6405 or 64A6. Neither grant clears it. Both player returns
at 7F5C, the transient pass at 804E and the next tick at 7903 still see
the latched bytes. A second overlapping item can be collected on the next
update. The first is not granted again.

Run `tools/audit_reward_frames.py --api build/lezac_gameplay_api_test`
with the pinned Linux Unicorn environment. The reference executes two
controlled post-render passes from 7A57 through the tick increment at
7903. It carries the memory and registers forward, redirecting IP to
7A57 instead of simulating clock, input and rendering. These are not two
uninterrupted full game frames. Each pass runs with and without observation;
the full endpoints and palette outputs must match, and replaying the
ordered writes must reconstruct memory.

- 224 scenarios: one or two overlapping items, four death masks, four
  contact masks and seven initial kinds. Both global slots are active.
- 448 updates: each 28-byte projection contains the prior, post-nonplayer
  and final latch pairs, final RNG, scores, energy and inventory counts.
  The C++ replay samples the first two pairs via its presentation and
  actor-pass observers. A separate C++ control checks the menu gate and
  the reset before reentry writes health.
- Clearing at grant time differed in 98 scenarios and 280 latch bytes.
  The grant values and random sequence in this corpus already matched.
  This check does not establish a natural two-player pickup route.

## Player Slot Order

The same 448 controlled updates also compare 952 ordered health writes.
7F34 chooses player one at DS:2082. Each 7F59 actor call returns to 7F5C;
the damage store at 7F75 and score work through 8044 precede the next
slot selection at 7F3C. Deferring both players' damage until after the
second actor call put 224 first-player writes under slot two. The health
values matched when filtered by player, hiding the ordering error.

`--player-write-order` exports a count byte per update, followed by the
target player byte (DS:1BAC or DS:1BD2), current slot word (little endian)
and stored health byte for every write, including unchanged values. The
original audit recovers the slot by replaying the ordered writes from the
initial image before checking the entire final image. This projection
does not check all HUD or sound writes.
