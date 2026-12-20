# Two-player Level 2: paired deaths and reentry

Run `ctest -R '^(level2_reentry|natural_explosion_guard)$' --output-on-failure`
in a test build. The test starts the C++ App at the menu, not at a saved
state. It uses the two-player Level 1 handoff and original assets.

## What changes with one tick

The first three routes share the [flyer approach](level2_flyer_defeat.md)
through the shot at 983. P1 holds Z from 1055 to 1061 while moving right
and fires at 1075. The resulting terrain and damage sequence places P2
into behavior 2 after tick 1260 and P1 after 1264. Both are at (540, 360).
A fire event at tick N is seen by gameplay at tick N+1.

| Route | Fire events | P1 active again | P2 active again |
| --- | --- | ---: | ---: |
| twin-tap | Both at 1325; P2 again at 1331 | 1326 | 1332 |
| twin-stagger | P2 at 1325, P1 at 1326 | 1327 | 1326 |
| twin-hold | P2 down 1317, up 1329; P1 down 1321, up 1330 | 1324 | 1320 |
| pillar-fall | P1 fires at 1080 and 1180 on a separate route | No death | No death |

Both dying players regain 100 health on entry to behavior 2, **not**
when they become playable again. Their global state remains 1 until
the countdown reaches zero. Sixty updates later, at 1320 for P2 and
1324 for P1, the reserve byte changes from 2 to 1. The start positions
are (96, 368) and (64, 368) respectively. A player with no pending fire
key waits in global state 2. The physical countdown word wraps from
zero to 65535 on the next waiting pass, and freezes when reentry
succeeds. The logical death timer stays at zero.

At 1326 on twin-tap, both key bytes are 1 at presentation. The P1
prepass consumes both, so P2 sees a zero despite Insert having arrived
first in the route. At 7EEA P1 is active and P2 is waiting. The shared
fallback counter is still 2 and resets to 0 later in that update. The
staggered route instead has P2 active first. On twin-hold, both players
return on their respective countdown boundaries without a shared wait.

## Evidence

Four separate silent DOSBox runs from startup used the
[controlled recording procedure](level2_weapon_phases.md#two-player-blast-recordings).
The 2,600 retained 320x200 frames cover overlapping paths, not 2,600
distinct campaign ticks. The captures supply 5,200 presentation and
post-update samples. For each, the comparison includes the complete
physical actor records and the retained damage storage. The original-only
auditor `tools/audit_level2_blast_capture.py` accepts the pinned private
archives and needs no C++ output.

A [calibrated 16-bit continuation](level2_flyer_switches.md#observation-boundary)
adds the intermediate sample at 7EEA. Across these 7,800 samples the
reference includes player motion, fractional carries, health, reserve
lives, behavior, pending life loss, countdowns, keys, gate, fallback,
terrain, RNG, scores, inventory, monsters and blast effects. CTest
uses the retained digests, not a new DOSBox launch. The normalized keys
do not validate a physical keyboard, sound IRQ timing, or other levels.
In particular, these routes do not exhaust reserve lives, reach the
230-tick fallback or prove arbitrary simultaneous input.

## Original code

REA 6.8 and Ghidra 12.1.4 in WSL decoded 194 instructions from the
supplied 52,384-byte EXE
(`7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`).
CS is 1000 and end offsets are exclusive. All listed bytes matched the
original file; none are relocation sites. The entire input round-tripped
through the 468 MZ relocations. This verifies the loader and the code
windows, not an identical C++ executable.

| Path | IP | Instructions | File SHA-256 |
| --- | --- | ---: | --- |
| countdown | 7C77..7CBA | 19 | `58ea0be48e9dac3deef76b31fd103e449c6ace42db89b48aeaff1e494c6b49c4` |
| underflow | 7CBA..7D11 | 27 | `e6a7acf11ee1e07a50d8cace2b9e0fc4bacd6e0d482320927941fd481265fffe` |
| start | 7D11..7D78 | 30 | `32976f7ef6d7db7a2b2e92145c1af6bbc271b621ea83831259b441891500e6e7` |
| sprite | 7D78..7DB5 | 18 | `2d75e07391611066cbc2b4822bf1dd20e1427318e56ffea9f14adde779abea10` |
| keys | 7DB5..7DE9 | 15 | `a309244f063649919ae38ed2eddabc344be909ca51899a6528c5585534972031` |
| placement | 7DE9..7E74 | 47 | `cf87afd54677c26b7d657da394913167167198bd213614836c9f8bc929735141` |
| reentry | 7E74..7EBB | 18 | `e38f12e4b4679269fa85b7f3836a23238e6f2403f41da19a879134e34cc5131a` |
| fallback | 7EEA..7F34 | 20 | `b271c6275c9bcf3cf194e4a52ca8dcbb340340ea70a05b0d8f6449ac705c6fe1` |

7DBC reads DS:1B7B and 7DC4 reads DS:1B80. The selected key passes
through DS:79A3. A successful return clears DS:1B7B at 7E9D and DS:1B80
at 7EA2, before 7EB8 advances to the next player. The fallback uses
DS:79B9 at 7EF8 and 7F2F. Static coverage of the underflow branch does
not imply it ran during the four routes.
