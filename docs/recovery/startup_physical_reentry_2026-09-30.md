# Startup clock and continuous physical reentry

Base: main `9879b70699170b8b48805bd36db9d89ae6489eed` (PR #248).
Scope: natural original level-1 clock/input observation, not campaign parity.

## Combined recorder

`tools/capture_original_startup_held_fire.py` composes the existing startup
session with the v4 physical held-fire recorder. A temporary executable waits
before the original Randomize call while a guarded clock recorder is installed.
The original DOS clock function then runs unchanged. No clock value, RNG seed,
objective, control byte or player state is supplied by the host.

Clock-only startup mode does not install RNG draw hooks or menu/intro/gameplay
phase gates. Two separate verified 4096-byte DOS allocations hold the startup
and gameplay recorders. This is 8192 resident bytes, not the old single-arena
4096-byte configuration. Dynamic original CS/DS addresses are derived from the
owned process, and the existing v4 ring, record fields and stub bytes do not
change. Physical menu/intro input starts only after the gameplay recorder is
installed, so the first retained gameplay sample is frame 1.

The combined sidecar binds the natural clock, packed seed and unchanged menu
RNG to the same CS/DS pair and DOSBox binary as the v4 trace. It checks the first
gameplay RNG against the recovered 398-draw initialization, an unchanged clock
record and one clock call after the route. Completion additionally requires
the strict v4 lifecycle, three restored gameplay hooks, one restored clock hook
and owned DOSBox exit 0. The legacy startup session still defaults to all six
phase/draw hooks; the legacy held-fire CLI still uses its original allocation
and startup path.

On failure the clock context and raw trace stay incomplete. Cleanup attempts
each owned hook and waits for the owned child; failed observations are not
repaired into completion. Every launched child uses dummy audio on a private
Xvfb display. No system volume setting changes.

## Natural original run A

RAM output: `/dev/shm/lezac-startup-physical-held-a-20260930`.
The unchanged clock metadata and compressed v4 trace are pinned under
`tests/fixtures/startup_held_fire_original/`.

- DOS CX=5143, DX=1309; packed initial/menu RNG `85791767`.
- Frame 1 RNG `1932475625`, exactly 398 generator steps from that seed.
- 290 continuous samples; dying sequence 206, resumed sequence 266.
- 267 make IRQs, one break, no waiting interval and 60 countdown updates.
- Exact death hook: frame 205, RNG `1384092689`, collected=0, remaining=1,
  required=1 and gate=1. Later sampled RNG is not substituted for this boundary.
- Clock record unchanged through the route, four verified hook restorations,
  owned DOSBox exit 0 and nonblank menu/intro/post-reentry screenshots.
- Canonical trace SHA-256
  `3df12c8484fc780c0d4c90f9506915d38be00c2ad6cb92f7dbe159010a0452a0`.

The raw capture predates later validator/cleanup hardening. Its original source
hashes remain unchanged, not re-signed. The current stronger validator accepts
the exact retained bytes with both LF and CRLF input. Synthetic unit-test joins
are explicitly not original observations.

## Separate checks and limits

The extracted Linux and native Windows `f39d444` packages both reproduce the
initial/menu RNG `85791767`, intro RNG `3618928815` and gameplay/first-present
RNG `1932475625` using the observed original clock. These are controlled C++
startup diagnostics, not natural C++ clocks or a physical route replay.

The default phase-gated startup recorder also completes a fresh regression:
one clock call, no pre-game draws, 398 initialization draws, two game starts,
all six hooks restored. Its old source/fixture pins are not changed.

The separate natural release/repress run B remains incomplete, with its raw
trace and startup context retained at
`/dev/shm/lezac-startup-physical-release-b-20260930`. Its strict lifecycle guard
rejects departure from the accepted gate/level/player conditions. Its recorded
clock seed is `874779676`, not run A's seed; no cross-run alignment is claimed.
The first rejected primary gate is at sequence/frame 205: collected=0,
remaining=0, required=1, gate=0. The exact death hook is frame 204 with RNG
`3586226925`. All three gameplay hooks and the clock hook are restored, the
clock record is unchanged and the owned child exits 0, but the lifecycle
remains incomplete.

Menu screenshots were inspected and shown from the original natural run and
the C++ controlled-clock diagnostic. They show different menu presentation
moments and are not a pixel-parity result. Startup RNG equality does not settle
menu cycling, physical typematic timing, actor/collision behavior, objective
destruction or rendering during the route. Natural full-campaign fidelity
and reconstruction completion remain unproven.

## Controlled replay of run A

`startup_held_replay_original` takes the startup seed and per-update differences
of the cumulative make/break counters from the hash-pinned natural run above.
The gameplay-only route starts after the menu and intro. It contains one N
down, 266 repeats and one up, including 17 updates with two makes. The
session receives no recorded latches, map, player, actor, RNG checkpoints
or death decisions. It uses interactive initialization without a preview,
fixed calibration and a nominal 40,800 us step, not the original wall clock.
It calls the normal UI key and release handlers and renders at presentation.
The test records cumulative dispatch counts and rejects fixture copies and
legacy actor seeding.

At all 290 presentations (1000:7A57, natural CS:DS 03B8:0E5A), compare
frame, RNG, level, objective identity and counts, gate, fallback, live actor
count, both player states, reserves, HUD energy caches, fire latches,
inventories and selections, P1's 38 bytes at DS:1B88 and the eight visual
bytes at DS:C21E. IRQ counts are not inferred from the consumable fire byte
at DS:1B7B. Check the distinct 1000:30F6 callback between presentations
205 and 206, including its own RNG, objective counts, player and gate.
The first visible countdown is 60 at 206, the last is 1 at 265.
Reentry at 266 retains 119 small bombs and one reserve; frame 267 has 118.
This is event replay, not SDL keyboard delivery or a new natural run B.

## Separate original RGB reference

A second DOSBox capture used `tools/level1_original.py capture` in a temporary
copy with private Xvfb, dummy audio, normal core, 6000 cycles, and default
10 s startup / 3 s intro waits. This observer sets one RNG seed before level
initialization and writes the normalized control bank on events. It pauses
the main routine at hooks, not interrupts. The four restored hooks were
1000:77D2/7A13/7A57/8283 (runtime CS=02AD, DS=0D4F, SS=19BE; ES=A000
at presentation). It did **not** capture pixels during the natural IRQ run.

To reconstruct the controlled input from `gameplay_route`, use seed
`861090797`, ticks 293, the same step, and the standard single-player
prefix: 0 down 1, 1 up 1, 3 down return, 4 up return. Append each gameplay
event at its tick plus three. The existing diagnostic replay advances 390
preview draws, so `level1_original.initial_seed(861090797) == 85791767`.
The original observer applies that exact latter seed at DS:1AFE. Do not
apply the preview adjustment to the direct game session.

- Controlled route SHA-256: `18342112c3167cad30ff431b11858108aed4cc8bcc6d3835cea7ec5ada28e879`.
- Canonical original fingerprint: `1613a33727be6c70e1f6b670cc0da545d4f95d0b3ff110117dcaa20f9c62fd34`.
- DOSBox SHA-256: `9213fb131e11cb195bdff40c24513740ce497c5caf1cef1900ad1faad5c5026b`.
- Capture script SHA-256: `f1797c57fe6363f9e189fb2ab0b9c76d32b5d2f46305458e2ba513b1d7d18758`.
- Ordered 290 x 320 x 200 RGB24 SHA-256: `91c1f08fdc0048de190bbfa62b51c74906bda567a4a34e467032fa3c28e8aad8`.

`level1_fidelity.py record --original-intro-wait` and
`level1_original.py compare` matched both projected phases (580 states)
and all 18,560,000 pixels. The direct game session also matched the same
RGB stream byte for byte. CTest pins that stream digest and the original
IRQ files; the separate raw reference and initial DS stay private. This
does not compare the entire actor pool, audio waveform or physical timing.
