# Natural Level 4 Support Column

## Scope

The ordinary one-player route extends the original-backed third-objective and
return-portal route from tick 11420 through tick 11740. A stationary Medium bomb
is created on the post-update boundary at tick 11466. Movement, the bomb,
support-column motion and settled rubble are observed without state injection.
The endpoint retains all three objectives, 244 destroyed structures, 22 health,
zero reserves and four Medium bombs. Level 4 requires 305 destroyed structures
and is not complete. Levels 1-3 remain the only completed campaign levels on
this route: 3/7 is campaign coverage, not a whole-game recovery percentage.

## Original Evidence

The fixture was exported from closed original-only atomic observations. It
contains 2380 presentations and 4700 mapped boundaries, including 2319 playable
Level 4 frames. The inherited first 4060 boundaries are byte-for-byte equal to
the trusted third-objective reference; 640 boundaries extend that reference.
All 7018 raw DS boundaries passed independent coherence checking, with no
normalization or substituted C++ expectation bytes.

The original raw archive has 15124 members and SHA-256
`4b480ad5e4a04cef08dad1449fd99e0b46827af23617e6b72be6e02a043b42bc`.
Independent remote readback checked member sizes/hashes, complete archive bytes
and the notes-tree anchors. The checked-in evidence manifest pins the original
producer chain, preparation receipt, coherence audit, closure identities and
retention receipts. Tests require no access to the historical scratch paths.

## Regression Contract

`natural_level4_support_column_original` executes the production ordinary-input
replay from Level 1, retaining the Level 3 completion gate, results/handoff and
the Level 4 route. It compares 2380 full RGB frames (152320000 pixels), 4700
mapped boundaries and the separately projected lifecycle, monster, marker and
terrain fields where present in the original fixture. Covered state is checked
at both present and post-update boundaries. Result-loop observations retain
their existing independently scoped checks. This is not a new full-prefix
comparison or a comparison of every actor byte.

`natural_level4_support_column_guard` rejects 27 reference/byte corruptions,
29 producer corruptions and 291 typed-state field mutations. The C++ endpoint
in `guard-input.json` is only a negative-control stimulus; all expected state
and RGB fingerprints come from the original capture. Production replay checks
also retain the shared comparator's 43 C++ projection mutations.

The fixture and evidence directories have explicit `-text` attributes. The
checkout regression checks all Level 4 evidence under `core.autocrlf=true` and
independently removes just the support-column rules to prove that only its
three pinned text files are transformed. The existing health-reward and older
evidence negative controls remain intact.

All replay children use dummy video and audio. Whole-game completeness,
original fidelity, Level 4 completion, full-prefix comparison and complete
actor/clock/sound byte parity remain false. Later campaign levels, the natural
final-boss route, two-player completeness and physical timing remain open.

## Derived Contact Checks

The support-column comparison now also checks 4,638 C++ spawner states
(before and after each of 2,319 updates). These are derived expectations,
not more DOS captures. The two 30-byte records in `LIVELS.SCH` start at
`0x3B1F` and `0x3B3D`. Their budget, free slots and countdown come from
bytes 9, 10 and 27. The countdown decrements modulo 256 even with no
budget. The observed births at tick 9677 (both), 9747 and 9817 (first
source) reload byte 28. No allocation failure occurs here. The first
source regains a slot on each fatal hit, not when the corpse disappears.

For 2,004 flyer and 2,064 walker updates, `level4_actor_contacts.py`
reconstructs the four flags from the **pre-motion** position and the
100 by 58 object plane. The replay supplies the plane bytes only after
checking their SHA-256 against the original presentation sample. Births
use the resource coordinates and observed sprite offset. At tick 9738
the flyer crosses a tile row. Using its new position would miss both
side contacts and the two damaging tiles.

The flyer motion counter is the AI period less the original clock modulo
that period. The walker has no such counter. On conversion the C++ cached
flags and motion counter freeze while timed movement scans separately.
Source and AI words distinguish the two overlapping corpses. The C++
expiry clock is still checked separately against the DOS half-rate timer.
These checks do not claim new observations of transient DOS locals.

`level4_actor_contacts` tests the counter wrap, contact thresholds,
overlapping conversions, malformed inputs and mutations of the fields
that previously escaped comparison. Run the full
`natural_level4_support_column_original` test for all frames and states.

## Flyer Motion

`level4_flyer_motion.py` predicts 2,004 kind-3 updates from the original
presentation samples, the first source record and the hash-checked object
plane. The prediction checks the entire projected result of each update,
including the two transitions to kind 12. It does not use C++ actor values
or look for a velocity in later random draws.

| Spawn tick | Period | Speed | Radius | Initial HP | First movement |
|---:|---:|---:|---:|---:|---:|
| 9677 | 18 | 445 | 54 | 4 | 9687 |
| 9747 | 14 | 357 | 53 | 3 | 9757 |
| 9817 | 11 | 511 | 54 | 3 | 9818 |

The three little-endian pairs at source offset 12 and the byte pair at
24 give the bases and spans for the first four draws. The DOS health byte
is one below the projected HP. The first update advances the animation
immediately, even while the velocity remains zero. The clock at both
boundaries is the route tick less 1623. At all 179 retargets the player
is outside the pursuit radius. The first two words from the frame seed
select X then Y. At ticks 10368 and 10379 the top edge changes the new
vertical velocity to 1 before the fractional carry.

Ticks 9738, 9739, 9762 and 9763 each hit two solid cells. The delay
counter becomes `(2 - 4) & 255`. The two fatal updates preserve velocity
and fractions, stop animation, and start the raw countdown at 25. This
follows `1000:70D7..7152`, `738F..7517`, `56B6..5715` and `7A6B..7C3D`.
The kind-3 impact pair at `DS:007E` is 53, 53 (one-based), hence sprite
index 52. The 4,199 C++ samples check the displayed sprite and the death
sprite latch, including overlapping corpses. The live latch of 47 and
the consumed facing request are C++ diagnostic conventions, not new DOS
measurements.

Run `level4_flyer_motion` for focused examples and rejection tests.
There is no floor response, near-player pursuit or simultaneous birth
and retarget here. The test makes no claim about those branches, the
remainder of each RNG interval or all physical actor and visual bytes.
