# Two-player empty selection

The [ordinary route](../../tests/routes/two_player_empty_selection.route) starts
at the menu, selects two players, and uses the left/right chord twice to reach
Player 1's third slot. It supplies an initial RNG value and normalized key
events, not inventory edits or restored gameplay state. Run the actual App
regression with `ctest --test-dir build -R '^owned_actor_scout$'`.

## Observed order

| Tick | DOS observation |
| --- | --- |
| 119, 127, 135, 143, 151, 159 | Both inputs are set. Only Player 1 spends an item. The last use still clears both inputs. |
| 167 | Both are set again. Player 1 stays on the empty slot and Player 2 spends one item (200 to 199). |
| 175-185 | Player 1 alone holds the input. The original leaves it set through all 11 updates. |
| 186 | Player 2 presses while Player 1 is still holding. Player 2 drops to 198 and both inputs clear. |
| 203, 221 | Player 1 cycles to the first slot and wins the next simultaneous press. |

These observations agree with the previously recovered REA/Ghidra window at
`1000:6C00..6CB7`: the empty branch skips the shared clear at `6CA9..6CAE`.
A private negative-control build that cleared both on the empty branch first
failed the actor storage comparison at tick 167, post-update.

## Evidence

The original executable SHA-256 is
`7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`.
The original reference stream SHA-256 is
`caf08405fa0661df74bc771fee85dc3b383e985fd5fd1856570ff1d0618f8a7c`.
The observer verified restoration of the four hooks and child termination.
The [fixture](../../tests/fixtures/two_player_empty_selection_original.json)
uses the [lifecycle storage layout](two_player_lifecycle_20261106.md) and
contains no original screenshots or memory dumps. For ticks 4 through 604
it checks all 601 RGB images, plus the typed state and all 1,612 bytes of
player, actor, visual, link and scalar storage at each of 1,202 boundaries.
The extra `fire` pair comes from DS:1B7B and DS:1B80 at presentation and
after update, independently of the inventory projection.

This is a Level 1 comparison with dummy audio. It does not cover a full
actor pool, physical keyboard timing, audio output, or a two-player victory.
