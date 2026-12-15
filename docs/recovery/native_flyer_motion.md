# Native behavior-4 movement

The [pre-terrain API](nonplayer-motion-app-20261019.md) now uses C++23 for
the behavior-4 floor, clock, distance and random decisions. The other
[dispatch paths](nonplayer-motion-app-20261019.md#native-ground-motion)
are also native. Only the test target retains the prefix interpreter.
The caller still selects a target and owns the common
terrain response, integration and writeback after the jump to 1000:732C.

## Boundary checks

- The floor test short-circuits across the two center tiles. Only 01..4C
  count, not the 4D..52 platforms. A simultaneous floor and ceiling stop
  vertical movement. Otherwise a positive vertical velocity reflects at half
  speed, truncating toward zero. Steering can replace that result.
- The period, threshold and speed reach DS:C1E8, DS:2072 and DS:2074 even
  when a zero period faults at 1000:70DC. A nonzero remainder skips steering.
- Sign-extend the wrapped 16-bit Manhattan distance and compare strictly
  against the unsigned threshold. The near path still executes the Pascal
  Real48 caller from 710D to 714F. Preserve both destination words on entry
  so partial writes survive a runtime fault. The far path draws X then Y,
  advancing the seed twice even when the doubled speed wraps to zero.

Of 6569 original prefix cases, 1660 take behavior 4: 1257 near, 288 far,
85 not due and 30 divide faults. Both implementations must match the original
records, including stop address, velocity, shared words, seed and 5826116
dispatched instructions for those 1660 cases. This count does not establish
interrupt timing. Additional differential tests cover all 65536 floor pairs
with and without a ceiling and 900 combinations of signed deltas, speeds
and thresholds. These generated inputs are not additional DOS observations.

## Level 6 observation

Run `python3 -B tools/audit_level6_effects.py PATH_TO_PRIVATE_ZIP` with
the [pinned DOS recording](natural_level6_flash.md#natural-kind-4-starts).
No App output is an input to this audit. Across ticks 19952..21389, the
3467 paired updates plus five first updates give 3472 endpoints: 3236 not
due, 13 homing and 223 random. Retirements have no endpoint. The AI triples
identify profiles in this recording only. New profiles start at the second
spawner. The integer norm cross-check is specific to the 13 observed vectors,
not a replacement for Pascal arithmetic.

The audit reconstructs 12200 generator advances across all systems between
each pair of snapshots, summed over the run. Each random turn must have one
unique adjacent pair consistent with its final position, velocity and both
fraction bytes. Pairs cannot overlap or move backwards in actor order. Six
pairs require contact response. At tick 21063 two side contacts suppress the
horizontal 177, leaving (0,315); at 21094 the ceiling and left contact change
(-132,-354) to (66,1). This is inference from endpoints, not a trace of the
instruction consuming each draw.

The DOS audit and `natural_level6_flash_original` independently hash 2876
records, presentation then post-update: little-endian seed (DS:1AFE), player
X and Y (DS:C21E), 11520 tile bytes and 23040 word-plane bytes. SHA-256:
`bc3784eba4d6f86e7304f10cb6959a3b05515f3a4785a7a538c0474707d286c6`.
The existing actor and full RGB checks stay separate. This does not resolve
the inactive slot 828 difference, two-player targeting or all-level motion.
