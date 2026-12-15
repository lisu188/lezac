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
DS:79E8 and DS:79E9 bytes in tick order, including both endpoints. DOS clears
these at 7A57/7A5C next frame. The App drains its counters during the player
pass; compare its `after_nonplayers` phase, not its cleared post-update values.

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
