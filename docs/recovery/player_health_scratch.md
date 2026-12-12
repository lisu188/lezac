# Gameplay health and the shared sound word

The [player post-return CPU recovery](player-post-20261020.md) and
[damage and life-loss call sites](../GHIDRA_NOTES.md) distinguish the scratch
word at DS:2074 from the playback cursor at DS:78C0. This change carries
that distinction into GameplayOperations, without running a CPU interpreter
in the game.

| Original IP (CS 1000) | Active player, before the score reel |
| --- | --- |
| 7F61..7F8F | Behavior 2 retains its health. Nonzero pending damage still requests cursor 45, priority 4. |
| 7F92..7FA6 | Store the zero-extended actor health at 2074, even if the cached HUD byte matches. Values above 200 enter the death helper. |
| 30B1..30D9 | Request cursor 86, priority 5, then overwrite 2074 with the objective tile count. |
| 30DD..3134 | Use the count for the reentry decision before refilling actor health to 100. |
| 7FAF..7FD8 | Compare the full word with the cached byte; store its low byte on a change. The bar at 568A skips values above 100. |

The stores at 7F9D and 30D9 do not send a sound request. Only an accepted
request copies its cursor into 78C0 (1672..1675). A rejected request does
not prevent the subsequent scratch write.

## Checks

- `player_health_ownership_app` checks both slots, all 256 health bytes and
  damage 0, 1 and 255 (1,536 combinations, 330 deaths). It checks the death
  request and count at the gate, retained health on active dying players,
  inactive HUD skips without damage, and a 257-tile death scan: word 257,
  cached byte 1, actor health 100.
- An independent local 16-bit run used relocated LEZAC.EXE SHA-256
  `7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`.
  Unicorn 2.1.4 executed 7F5C up to (excluding) 7FDB, including the actual
  latch, scan and health-bar routines. The same 1,536 combinations used 19
  objectives in 300 cells; 2,400 additional controls varied behavior, cache,
  count (0..300) and prior sound priority. The ordered 2074 stores, request
  selector, playback triple, actor health and cached byte matched the
  expected values in all 3,936 runs. These are controlled CPU inputs, not
  natural play or a new timer measurement.

## Two-player comparison

A private integration check combined the pending recovery changes through
PR #546 with this fix. The comparison used the same recorded inputs, with
no state injection from the reference. The private DOS archive SHA-256 was
`62a11d02cb5c20aea09d32ef6bc46ca13e31205b536c45b1bd7b32f4f8193fbc`.
The observer and uninstrumented builds agreed after removing the extra trace
fields. Of 1,168 presentation and post-update observations, 1,128 matched
2074, up from 679 on the intro-sound build. All 679 previous matches were
retained. All 585 sampled 320x200 RGB frames matched DOS.

This is not whole-game or sound parity. Forty scratch observations remain
different, including score glyph addresses. Playback (active, priority,
cursor) still matches 868 of 1,168 observations. The synthetic replay clock
is not the instrumented DOS interrupt schedule. The gameplay routine does
not claim general CPU-state behavior for unsupported map sizes, direction
flags, arbitrary inactive-player inputs or interleaved interrupts.
