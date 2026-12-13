# Render work at 7A13..7A57

The two-player Level 1 to Level 2 route exposes a distinction between
instruction dispatches, words moved and work charged by DOSBox 0.74-3's
normal core. This is a measurement of one render interval, not a new
gameplay frame rate. The default App scheduler is unchanged.

## Reconstruction

Observe the original before instruction decode, from game CS:7A13 up to
but not including CS:7A57. Count the caller, camera (3587..370D with
runtime segment +0920 at 04DF..04F0 and 092A..0944), and raster and view
copy (segment +08AC at 00F4..0416). Account for other execution separately.
The original REP MOVSW sites are +08AC:0153, 01EC and 0407 (F3 A5).
All observed counts are nonzero. A repeated dispatch at the same site
before the next render instruction resumes the previous transfer, even
if interrupted. Count the initial CX once, not the residual CX each time.

The normal core refunds the decode credit of a nonempty repeated copy
and charges one per transferred word. For each draw:

    dispatches = render dispatches - extra REP resumptions
    credits = dispatches - logical REP operations + transferred words

Two uninterrupted DOS runs each yielded 583 draws, 150,434,900 normalized
dispatches, 363,792 logical copies, 28,394,432 words and 178,465,540
credits (301,996..320,791 per draw). There were 7,304 extra resumptions
in A and 7,386 in B. All normalized tuples matched, not just their sums.

In B, check the change in PIC_Ticks * 6000 + PIC_TickIndexND() at each
of 150,442,286 render dispatches. Available work before the core's decode
decrement is CPU_Cycles + 1 at the observer. Expect one unit for ordinary
instructions and min(CX, available) for REP MOVSW. On exhaustion with
CPU_CycleLeft > 0, the failed loop test before the next queue grant costs
one additional unit; a fresh millisecond grant does not. No deltas differed.
Across the 583 intervals B had 17,256 such queue costs and 27,993 units of
outside execution in addition to render work. A's corresponding residual
and outside counts were 17,191 and 27,971. Neither belongs in the C++
render grant. These are emulator accounting units, not hardware clocks.

## Evidence and bounds

- Original LEZAC.EXE SHA-256:
  `7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`.
- Route: `tests/routes/two_player_handoff.route`, SHA-256
  `7e7da09b41929384dd5caed985819184c036e086bebccdddbb686d381d7d8f46`.
  Normal core, fixed 6,000 cycles/ms, audio muted. Controlled input:
  DS:1AFE seeded to C1DA6AF7 at 77D2, 40 gameplay key-state writes at
  7A13 and scripted wait keys. No guest code patch. A verified 43,552
  relocated code bytes at each of 1,170 samples. B used signatures only.
- A (VGA and state), observer host SHA-256
  `3a5a927b24e0c86f67954cc62982ecd5d889b334be0f6d509407f093da9ed23b`,
  render log `36cdde4b07c53dc0452d442308997ad755699cea0351707405b1ca6fde6c76ba`.
- B (timing), observer host SHA-256
  `384dd9a05ad8666d8055db51855d3feee327ecbe30517231d5bbbe7af4c5be5a`,
  render log `c9b2a278e9b4e6faaddad737e3012dc3d5f0cbd51afb9a6c2fe84f7148dfa620`.
  Raw recordings stay private.
- SHA-256 over four little-endian uint32 fields per draw (one-based
  original counter, normalized dispatches, words, credits):
  `5015ad343205064a6aad6adb1e4f40b595386de9de803fbab19b73572da95f95`.
  The full-grant App path has no extra resumptions. The handoff regression
  requires fresh work only at gameplay presentation, never at the two
  waits or other phases. It retains all 585 RGB and 1,168 state checks.

The original 26-case render fixture also checks the charge independently
as instruction steps minus terminal REP stops. Work grants cycle through
1, 17, 3, 73, 601 and 6,000, restoring a snapshot between slices. Compare
the endpoint, ordered writes and final memory with the original. This
does not establish zero-CX REP behavior outside the supported render paths,
device scheduling, physical input, audio timing or whole-game fidelity.
