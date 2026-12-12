# Gameplay clock and skyline aliases

The [frame pacing arithmetic](frame_pacing_20261016.md) now runs in the
gameplay session. This recovers the clock state and the elapsed-word write,
not the duration of a CRT delay or the interrupt schedule of a DOS machine.

## Original write order

- Startup copies DS:78D0 into the mutable delay at DS:78CC. The
  [interactive calibration](live_startup_timing.md) supplies the delay,
  step and previous sample. Isolated replays keep the default delay 16
  and step 2 unless explicitly initialized. This is not a hardware test.
- The skyline loop at 77F4..7903 writes each building's left column to
  DS:79A8 and top row to DS:79A4. These alias the previous seconds and
  minutes, not normalized time fields. The tenth building wins; DS:79A9
  keeps its previous hundredths. A new level does not reset the delay.
- 7903 increments the low word of the frame counter. At multiples of 30,
  including wrapped zero, INT 21h/AH=2Ch supplies the new time. 7963 writes
  the unsigned wrapping centisecond difference into DS:2074. 799A..79DF
  adjusts the delay and carries the sample forward. The HUD can replace the
  same word before presentation. Player elimination adds six to the delay
  at 7CC7 independently of the calibrated step.
- The live App reads local time. Replays use their presentation timeline,
  not a captured answer table. Both enter the same gameplay operation.

## Checks and boundaries

Original LEZAC.EXE SHA-256:
`7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`.
Private two-player recording SHA-256:
`62a11d02cb5c20aea09d32ef6bc46ca13e31205b536c45b1bd7b32f4f8193fbc`.

In isolated 16-bit execution of the original skyline loop, the starting RNG
seeds FACE338F and 0A5EFFBA reproduced the captured final seeds B6E3EEC9
and 653E314C. The respective (top, left, previous hundredth) triples were
(106, 31, 46) and (128, 66, 79). Executing 7903..7966 and 799A..79DF with
the preceding post-update data and the recorded three-byte GetTime inputs
reproduced 19 elapsed writes and all resulting delay values. The intervening
software-real display calculation was outside this probe. The add at 7CC7
also passed 13 isolated cases including overflow.

The registered gameplay_owned_fixture_api test drives GameSession with
these inputs and a clean HUD to expose all 19 writes. It also checks pause,
counter wrap, an off-cycle tick and player elimination. This is a focused
state test, not a continuous replay of the captured route.

For a separate private integration with PRs #538 through #548, a passive
observer checked the trace and RGB bytes against the uninstrumented build.
A second run supplied only the initial hundredth and 19 DOS time triples
to the clock reader, never delay, cursor, or gameplay outputs.

| Two-player comparison | Replay timeline | Same DOS time inputs |
| --- | ---: | ---: |
| Selected RGB frames | 585/585 | 585/585 |
| Previous time triple, delay and step together | 0/1168 | 1168/1168 |
| DS:2074 shared word | 1153/1168 | 1168/1168 |
| Sound request selector | 1168/1168 | 1168/1168 |
| Playback active, selector and latched offset together | 868/1168 | 868/1168 |

On the captured route four elapsed writes were superseded by HUD glyph
sources before observation. The other 15 explain the shared-word difference.
The clock-input comparison is conditional evidence; it does not synchronize
the clocks. Host scheduling, sound interrupts and whole-game parity remain
separate open problems. The private observer and recordings are not shipped.
