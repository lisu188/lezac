# Original Nonplayer Pre-Terrain Motion in the App

## Boundary

The C++23 implementation of 1000:7018..732C covers [ground
motion](#native-ground-motion), [behavior 4](native_flyer_motion.md)
and pass-through selectors. It returns before terrain consumption,
common collision response, coordinate/fraction integration and actor writeback.
The existing App owners still perform those operations exactly once.
Boss behavior 5/6 retains its dispatch. The player behavior-0 path before this
boundary is not recovered by this change.

The adapter borrows the existing original-initialized animation bytes at
DS:0058..0257. It preserves selector zero and the full byte-selector domain,
rather than substituting kind-based frame ranges. Typed and physical actor
animation update without changing the visible-frame latch. Existing owners of
DS:C1E8, DS:2072, DS:2074, RNG and the shared tick supply input and output.
Actor velocity words remain under the later writeback owner.

Production monster motion and behavior-2 timed motion now use this adapter.
The approximate gravity, floor response, random steering, speed normalization
and facing sequence is no longer the live monster path. Historical isolated
helper diagnostics remain, but are not proof of production execution.

## Independent Original Evidence

Two independent executions of the unchanged pinned MZ produced identical
compact projections:

- Executable SHA-256:
  7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec.
- Projection: 6,569 rows, 4,296,170 bytes, SHA-256
  bde513f8fcd3ea59200697887afa9630ac90e099d93a6b91e633c8a3d63150e6.
- Frozen manifest SHA-256:
  18fb95a966c604317f347f9b0dbccab83d9534662b8e6b9a96a6b2a38c369590.
- Gzip: 192,433 bytes, SHA-256
  8e0c439726fbc436c2d6a6967b255a97b1a4d6260799970d9113ff3af9a84a05.

After the parent checkout switched to XZ, regenerating the prefix from
that checkout reproduced the entire original gzip and decoded projection.
The source catalog now binds both the actor motion checker and its shared
projection reader. Neither compression format changes the motion cases.

The producer authenticates the full parent corpus and entry/exit registers,
then independently observes the original prefix. Direct cases use controlled
initial memory. The 54 continuous actor cases and 54 real caller cases execute
from 6053/7EBB without later state injection. Complete memory and endpoint
registers match observed versus unobserved execution; ordered writes reconstruct
memory and original code bytes are unchanged.

The typed API matches all 6,569 rows and 6,120,333 dispatched instructions,
including RNG, animation, locals, shared scratch and 30 zero-period divide
faults. Strict GCC, native MSVC /W4 /WX and ASan/UBSan replay the same corpus.
The first test rejected nine compiled faults. Fixture authentication and
tamper/retention controls run on Linux and native Windows. Cold Git checkouts
preserve bytes and reproduce CRLF corruption when the protection rule is removed.

## Native ground motion

The production dispatch now has no fallback to
`interpretActorMotionPrefix`. That function and its 4 KiB scratch stack
live in the C++ test target. The unchanged interpreter and the native
implementation independently match the original prefix projection:

| Behavior | Cases | Instructions |
| --- | ---: | ---: |
| 2, timed objects | 2,085 | 42,803 |
| 3, walkers | 2,570 | 249,382 |
| 4, flyers | 1,660 | 5,826,116 |
| All other selectors (pass through here) | 254 | 2,032 |

The reported counts describe the selected instructions, not IRQ delivery
or a native performance measurement. The test marker `owned_stack=1`
refers to the instruction reference, not to the native implementation.

- 701C/716E: add 64 in a signed word before capping at 2047. Only a
  positive grounded velocity snaps Y. A timed object also calls the shared
  5B86 friction rule whenever the bottom flag is set, even while rising.
- 71B3: a zero velocity copies the unsigned speed at actor +14. Otherwise
  compare sign-extended word ABS with that unsigned speed. At -32768,
  word ABS stays negative, so dividing by the original velocity gives +1.
  A normalization requests facing even when the low word is unchanged.
- 7203: use the **outer** floor bytes at DS:2054 and 2057. Tiles 01..52
  support a walker, unlike the center check for flyers. Any gap requests
  facing. When both sides are gaps, keep the adjusted X. Otherwise restore
  the original X and reverse only toward a gap. Facing reads the final
  velocity and selectors at +3/+4 and writes only +22..24.

`nonplayer_motion_unit` runs six 65,536-case differential sweeps: airborne
and grounded timed velocities, signed walking velocity, unsigned speed,
and every outer tile pair in each direction. These are generated checks,
not original runs. `nonplayer_motion_mutations` now rejects 28 compiled
faults, including replacing the saved X with the current X.

The earlier projection does not distinguish the two X locals on a restore.
To reproduce the additional original comparison with the pinned Unicorn
2.1.4 runtime in Linux/WSL:

```sh
SDL_AUDIODRIVER=dummy python3 -B tools/audit_walker_ledges.py --api build/lezac_actor_motion_prefix_test
```

This executes the relocated, unmodified game from 1000:7018 to 1000:732C
with original X 80 and adjusted X 87. Seven velocities, six speeds, five
tiles per side and selectors 0/255 give 1,050 controlled cases. Each run
with hooks must match its unobserved counterpart in registers and memory.
The observed writes must reconstruct all memory. X returns to 80 in 882
cases and remains 87 in 168. The audit directly compares all 12,600 bytes
(X, velocity X, animation triple, facing request and instruction count)
to the compiled test. Original SHA-256:
`9770b000e98114dad1c5f25ce86b8b8c475148c646d43b323910a6f2a39b9339`.
No natural-route, audio or complete-frame claim follows from these probes.

## Shared contact and position integration

After the caller-specific work at 732C, the player, timed objects and
non-boss monsters use the same contact response at 1000:738F..741E. Boss
heads use a different division order in 5CB0; their links also skip this
response. The native `integrateActorContact` follows the shared sequence:

- A top hit turns negative VY into 1. Both walls cancel VX before any push.
- A single blocking side negates VX **as a word**, then divides by two
  toward zero. A negative result pushes left; even zero pushes right.
- Add the low velocity byte into the fraction, then add the signed high
  byte with carry into each coordinate, Y first. Keep signed word positions
  in the typed actor as well as the raw visual record.

On the parent build the player alone negated a widened value. At X=100
with VX=-32768, zero fraction and a left wall, this gave VX=16384 and X=165.
The original leaves the negated word at -32768 and ends at VX=-16384, X=35.
At VX=-32767 the original ends at VX=16383, X=164. The player also retained
a wide typed position on signed word overflow after writing a wrapped
visual position. The regression detects each discrepancy.

`actor_contact_step_original` calls the production player integrator on
both owned slots. Each repeats the same 66,832 inputs: all 65,536 velocity
words directed at a wall, then 16 edge masks crossed with nine values per
axis, varying fractions and coordinate boundaries. It checks the signed
positions, raw actor and visual stores, mirrors and the matching endpoint
streams. Reproduce the original comparison on Linux with the same pinned
Unicorn as the walker audit:

```sh
SDL_AUDIODRIVER=dummy python3 -B tools/audit_actor_contact_step.py --api build/lezac_gameplay_api_test
```

The two MZ executions per input agree with and without a write observer.
The original stream is 668,320 bytes (little-endian X, Y, VX, VY and two
fraction bytes), SHA-256
`327e2334a03e34bdc70b7ff4b963b482fb5d7c608b019b5a739fc63b447b0461`.
The audit compares it directly with the compiled projection. The original
window stops before the physical stores; their consistency with the
computed values is a separate C++ assertion. This does not claim that a
natural player reaches the extreme states, or model interrupts here.
## Timed objects and dying players

The companion `--debug-timed-motion-original` command runs the 2,085
behavior-2 rows excluded by the monster command. Together they exercise
6,315 distinct rows; the other 254 are pass-through selectors covered
by the core. The timed command observes X, Y, VX, VY and both fractional
bytes after the common integration. Dying players now use the same timed
step as other objects, followed by their own record and mirror updates.

| Projection | Cases | Bytes | SHA-256 |
| --- | ---: | ---: | --- |
| Original inputs | 2,085 | 20,850 | `e8ad0a50ef57797452a4978e4570b4bf4a4edd71577535932d47d16a942d3ad5` |
| Offset controls | 2,049 | 20,490 | `0dd50c67bed3813b37db0c1b5b687f74f31c8c912fbc0d683064ab96c6a29d55` |

```sh
SDL_AUDIODRIVER=dummy python3 -B tools/audit_timed_motion.py --app build/lezac_cpp
```

The audit reconstructs the original parent inputs and runs through 741E
from 7018 (2,049), 6053 (18) or the real caller 7EBB (18). It checks
the 7018 and 732C boundaries and verifies that the six locals and edge
bytes survive the intervening tile work to 738F. It compares all memory
and registers between runs with and without observation and replays
the recorded writes. A second sweep changes only the direct entries,
from Y=80 to 87 with nonzero fractional bytes. This keeps the same tile
row but exposes a missed snap or dropped carry. The caller runs have
no mid-execution injection.

`timed_motion_app_original` compares the two pinned streams from the
production timed step. For each input it also builds a synthetic edge
window and runs each dying player against the same six results, checking
the typed state, physical records, grounded flag and shared state. These
are C++ owner checks, not original player death traces. No claim is made
about the kind-4 tile side effects, IRQ timing, or full frames.

The separate `reserve_life_lifecycle` test uses injected damage. Its old
two consecutive Enter events inspected the intro background instead of
the HUD. It now waits on the replay clock for the current caption poll
and the post-Game-Over title before selecting players. All 15 marker
checks remain in place, including the zero-reserve and out-player states.


## Actual App Comparison

The --debug-nonplayer-motion-original command invokes updateMonsterMotion,
the same method used by updateMonsters. It admits 4,230 behavior-3/4 rows,
including 36 real caller cases, and explicitly excludes 2,339 other behaviors.
The core test covers every row.

The preserved baseline App disagreed on 3,807 admitted rows. Its executable
SHA-256 was 40ab4506aa16335c2b16ac2582c507fd6e512c5e6a4a60220d92499ba9605cd6
and source SHA-256 was
5c91a6c37939bb344479e1eea571aace8e5011f1a08cac6d2e38ce8f0162a192.
The new path matches all admitted rows, including physical animation, visible
latch, RNG, shared scratch and 30 divide faults.

The steering diagnostic invokes the production prefix, including off-gate and
zero-period controls. A zero period no longer silently skips division:
already-produced changes are applied and the unrecovered runtime fault is
reported. The original error handler is not simulated.

Five older diagnostics omitted animation selectors while expecting a kind
fallback. Their seeds now retain shipped constructor selectors or copy bytes
3/4 from the original fixture. Original expected outputs, selector-zero
behavior and comparison assertions remain unchanged.

## Full-Suite Follow-Up

The hosted full suites at 9bff45ba73497cd95e6b231c6fa217b25bb49ee3
identified two additional incomplete seeds: monster_bomb_kill_live and
walker_ledge_original. The unchanged App reproduced both failures locally.
The bomb case now uses the existing shipped constructor-selector helper;
the ledge case copies the original actor's bytes 3/4 before its 32 continuous
updates. No production method, original fixture, comparison, expected output
or CTest command changed.

Both tests pass after those five initialization lines. Twenty focused CTests
also pass, including the all-selector original motion replay, actual-App
replay, compiled mutations, animation, steering, timed writeback, physical boss
ownership and the bomb route. Fresh silent boss and two-player target frames
were inspected. These are controlled regressions, not new natural-route or
whole-frame fidelity proof. Full hosted Linux/Windows reruns and review of
the corrected head remain required before merging.

## Remaining Limits

This is controlled boundary replay, not natural campaign or full-frame proof.
The existing target owner still selects by wide Manhattan distance. Original
extreme-word target selection, inactive-player stack locals and the full
pre-prefix player path remain separate work. The instruction reference uses a
normalized private stack and fixed floor word 0x0200; 14 other stack/floor profiles
are explicitly excluded.

No IRQ schedule is delivered and instruction counts are not charged through
the production work clock yet. Common terrain/integration, natural routes,
physical input, long runs and aligned frame/pixel timing need independent
acceptance. Soundless frame-harness captures are regression evidence, not owner
visual approval or pixel parity.
