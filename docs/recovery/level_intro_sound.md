# Level intro sound request

The intro shares a sound with the record-name prompt, but the requests come
from different callers. In the supplied `LEZAC.EXE`, the level initializer
reloads BOMPAL at `1000:2BF9`. Before the font-bank test at `2C12`, it
executes these instructions on both the initial level and subsequent entries:

```text
2C04  C7 06 74 20 78 00   mov word ptr [2074],0078h
2C0A  C6 06 9F 79 0B      mov byte ptr [799F],0Bh
2C0F  E8 48 EA            call 165Ah
```

The existing sound owner handles signed priority comparison, shared request
storage and interrupt scheduling. The level initializer must issue one request,
not clear a previous latch, synthesize a whole sound or stop it on an early
caption acknowledgement. The font-bank condition does not guard this call.

## Original instruction measurements

Use the MZ relocation and controlled port inputs described in
[timer IRQ recovery](timer_irq_runtime_20261016.md). Executable SHA-256:
`7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`.
The supplied PROEFS.SON SHA-256 is
`b5bc702a27ac85554cc76a62fced07567921b07d5c16f2027a62fbc956df701d`.
The 14 bytes above have SHA-256
`97f4f4f31e499a3f4452f96f8eba163f81a59a9e1b816599b85fe22897ca9f6e`.

In Unicorn 2.1.4, relocate to CS 1000h, DS 1AA2h, SS:SP 8000h:FE00h.
Place the sound bank (without its count word) at 3000h:0000h and set the
far pointer at DS:79C0 accordingly. Execute 2C04 up to 2C12 including the
real call and return. For each INT1C invocation enter 0FBE with a fresh
IRET frame (IP FF00h, CS 1000h, FLAGS 0202h), retaining the preceding
sound state. Intercept all speaker I/O; no host speaker output is required.

Each observation is seven bytes: active (79C4), selector (799E), cursor
(78C0, little-endian word), accumulator, gate and period (79A0..79A2).

- Initial latch inactive, accumulator/gate/period 0/0/1: record the request
  and then each of 29 IRQ returns. After IRQ 17, request cursor EA74h at
  priority 3 via 165A. It is rejected; the same request after IRQ 29 is
  accepted. The 30 observations before that final request hash to
  `4c09a22ac498c528e274a6fec635eaaa6937c81e61a792fd89a0fd594c981857`.
- For active 0 then 1, each previous selector 0..255, initial cursor 33
  and counters 1/2/4, execute just the intro request. 395 accept and 117
  retain the previous latch. Both branches preserve counters and publish
  request 120/11. SHA-256 of those 512 observations:
  `f73231e4e96b02d3e7ba25be9b7caf67a183065353039dccab39c9e92aef4d0a`.

## Placement and collapse

At ticks 131 and 803 the original created a new object, reduced the inventory
by one and left the previous request selector at 2. C++ instead requested
EA74h at priority 3. That call belongs to the collapse routine. At 555D the
original selects a 15-byte collapse record, compares the absolute magnitude
delta with 63 at 5571 and enters the request block at 557B only for a larger
delta. The real placement block at 6BDF..6CB2 has no sound call.

The controlled replay used the two prior presentation DS snapshots with the
original relocated code. For each snapshot, select players 1 and 2, inventory
types 1 through 4, actor counts 0, 29 and 30 and item counts 0 and 3. Use
SS:BP 8000h:FF00h with SP FE00h, player at BP-1Dh, words 180 and 72 at
BP-2Eh and BP-2Ch and words 0 and 64 at BP-0Eh and BP-0Ch. Start at 6BDF
and stop at 6CB3. The 32 successes called 2F9F then 06AB, the 16 full-pool
cases called only 2F9F, and 48 empty selections called neither. No case
entered 165A or wrote 2074, 799F, 799E, 78C0 or 79C4. These are controlled
locals, not complete natural frame executions.

The `bomb_place_sound` test checks the absence of even a rejected request
and the positive direct sweep from a controlled one-cell fracture. The
debugger capture scenario for 557B is now `collapse_fracture_sound`.

## Replay scope

The native session test covers both player counts, early and late caption
acknowledgement, every IRQ through termination, replacement and next-level
entry. The SDL smoke route skips typing. Placement at ticks 24 and 25 must
leave the intro playing. A second route delays the same input until ticks
44 and 45 to verify that placement also leaves the inactive latch untouched.

In a separate private, instrumented two-player DOS run (route SHA-256
`7e7da09b41929384dd5caed985819184c036e086bebccdddbb686d381d7d8f46`,
compressed observation SHA-256
`62a11d02cb5c20aea09d32ef6bc46ca13e31205b536c45b1bd7b32f4f8193fbc`),
the inactive terminal latch (0, 11, 130) persisted across 61 sampled
phases from tick 4 through presentation at 34, the tick 730 intro wait,
and 71 phases from 731 through presentation at 766. The restored cue matched
all 133. Removing the incorrect placement call recovered another 226 matches.
Of 1,168 observations, 868 now match the original active/selector/cursor
triple, including all 509 previous matches. The 300 remaining differences
are not attributed solely to scheduling. A private observer confirmed that
the request selector (799F) matched at every sample, but the shared scratch
word (2074) matched only 679 times. The observer preserved the standard
trace and 585 sampled C++ frames. The intro frame and the 202 following
Level 2 frames matched DOS RGB without masking.

This is not a measurement of original wall-clock pacing or waveform equality.
For example, the observed BIOS counter at physical 046Ch advanced 1,258
times between presentations 4 and 384. C++ delivered 282 IRQs in that
interval. The synthetic 40,800 microsecond
route steps do not imply that interrupt schedule. No timer rate was tuned
to the instrumented run.
