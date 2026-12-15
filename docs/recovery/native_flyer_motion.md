# Native behavior-4 movement

The [pre-terrain API](nonplayer-motion-app-20261019.md) now uses C++23 for
the behavior-4 floor, clock, distance, random and homing decisions. The other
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
  against the unsigned threshold. The near path follows the Pascal
  Real48 caller from 710D to 714F with integer operations and explicit
  rounding. The far path draws X then Y,
  advancing the seed twice even when the doubled speed wraps to zero.

Of 6569 original prefix cases, 1660 take behavior 4: 1257 near, 288 far,
85 not due and 30 divide faults. Both implementations must match the original
records, including stop address, velocity, shared words, seed and 5826116
dispatched instructions for those 1660 cases. This count does not establish
interrupt timing. Additional differential tests cover all 65536 floor pairs
with and without a ceiling and 900 combinations of signed deltas, speeds
and thresholds. These generated inputs are not additional DOS observations.

## Steering arithmetic

The [native caller](../../src/core/actor_steering_vector.cpp) uses the
bounded domain of two signed word deltas, an unsigned speed and disjoint
outputs. Convert the magnitudes exactly, compute the sum of squares and
apply the original 0FC2 Newton iteration. Each quotient and addition rounds
to 40 significant bits before the next operation. Halving changes only
the exponent. Stop when the magnitude of the difference has exponent
strictly below the **initial** estimate's exponent minus 20.

A zero vector skips division. Otherwise divide speed by length and
multiply each component by that rounded scale. The component has at most
16 significant bits. On this path 0CDF..0CFB multiplies only the high
byte of the normalized 16-bit factor by the low byte of the 40-bit scale.
The omitted low-byte product can change the final truncation: (-257, 0)
at speed 494 gives (-493, 0), not (-494, 0). Preserve the low word after
applying the sign. This is not a general Real48 library.

Run `ctest --test-dir build -R '^(actor_steering_|nonplayer_motion_)' --output-on-failure`.
The [exporter](../../tools/export_actor_steering_vectors.py) derives 2136
ordered records from the original traces: little-endian case number,
two signed velocity words and a 32-bit instruction count. Exclude the stop
state. Only the 2072 direct helper calls add 17 instructions for the
710D..7129 caller; the 64 caller traces already include them. The 25632
bytes hash to SHA-256
`b3356117baa6031db960eaf3eba145b07358e44c52164d0d95565e1a319a570a`.
The C++ test checks every velocity, the ordered fingerprint, 9086116
instructions in total and 231200 in the 64 caller traces. The separate
instruction tests still cover aliases, stack faults, arbitrary square
root inputs and interrupt delivery. None are inputs to this typed call.

Three additional original calls distinguish changing the stop offset from
20 to 19. Start at 1000:710D with the [caller seeds](../../tools/actor_steering_oracle.py)
(mode 1, BP 3FDC, stack floor 0200, flags 0202, speed 494). Stop before
714F and read the words at BP-12 and BP-14. For (84, 35) the result is
(456, 190) after 4714 instructions, not (455, 189) after 3803. For (23, 0)
X is 494 rather than 493. For (5, 3) the words agree but work is 4729
rather than 3842. These are controlled inputs, not three natural encounters.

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
