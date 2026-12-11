# Natural Level 5 clear and Level 6 entry

Ordinary inputs from Level 1 collect all eight Level 5 pickups and break the
eastern supports before the western ones. No save, level selection, objective
counter write, or seeded boss state is used. Both registered inputs have the
same gameplay prefix. Only the longer input acknowledges the results and the
Level 6 intro.

| Route tick / boundary | Original DOS observation |
| --- | --- |
| 14853 | Last shared frame with the eastern-eighth recording |
| 15572 post-update | Destruction changes from 640 to 657; target 643, eight pickups, 6 HP |
| 15593 presentation | Both HUD completion flags are on; the collapse queue is not empty |
| 15770 post-update | The last collapse retires; Level 5 is eligible for results |
| Level 5 score reels | 58 samples; score 80010 at settlement |
| 16501 through 16515 | First 15 playable frames of Level 6, 180 by 64 cells, player at (1344,432) |

Two independent DOSBox replays overlap at tick 15573. Their RGB hash and
mapped states agree, including the live HUD flags and occupied-record digest.
Both original sessions restored their observers and exited. The hashes of the
two capture reports, row streams and private DS archives are recorded in
`source_hashes` inside the compact reference. No RAM dumps or screenshots are
needed for the registered tests.

WSL REA with Ghidra 12.1.4 matched the shipped instruction bytes for the
two flags and empty-queue predicate at 1000:8283..8297, the level increment
at 1000:2051..2054, and the final-level check at 1000:829B..82A1 (inclusive).
That static evidence identifies the branches; the timing above comes from DOS.

Run the two original comparisons and the fixture controls with:

```sh
ctest --test-dir build --output-on-failure -R '^natural_(level5_combined_gate_original|level6_entry_(original|fixture))$'
```

The two gameplay windows compare all 933 presented RGB frames (320 by 200)
and both observation boundaries: frame, RNG, player motion and health,
inventory, score, counters, HUD, tile and word planes, occupied debris and
collapse records, and the nine declared flame fields. The fifth reel is
compared sample by sample for player, index, phase, score and RNG, not for
every transition pixel or elapsed millisecond. DOS acknowledges prompts at
their own waits; the port route uses Return at ticks 16370 and 16500.
Inactive slots, remaining Level 6 play, Level 7 and whole-game parity are
outside these observations.
