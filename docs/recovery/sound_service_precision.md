# Sound service at submillisecond request boundaries

[Clocked sound](clocked_sound_2026-10-08.md) originally discarded the
fractional millisecond before converting elapsed time to PCM samples.
At 22,050 Hz the first BIOS transition is serviced at sample 1,212:
54,965 us is too early and 54,966 us is sufficient. Both used to appear
as 54 ms. The timer rate, PCM renderer and bounded 200 ms tail are unchanged.

The live sound clock now uses steady_clock; replay retains the route's
microseconds and adds the presentation offset for intro waits. UI and trace
milliseconds are still truncated as before. PlaybackTimeline keeps a sample
remainder in millionths and handles a wrapping 32-bit millisecond source.
Each GameSession owns its timeline, including across diagnostic snapshots.

## Original observations

Two silent, uninterrupted two-player runs through frame 583 of the level
counter (Level 2). DOSBox 0.74-3, normal core, 6,000 cycles/ms. The host
set DS:1AFE once to C1DA6AF7 at 77D2 and applied 40 key-state writes at
7A13; this is a controlled route, not a physical-input test. No timer,
sound latch or guest code edits. The video run also recorded private
memory and indexed frames; the second run logged events only.

| SHA-256 | Value |
| --- | --- |
| LEZAC.EXE | `7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec` |
| DOSBox observer | `b85900da9ef4d8818304d9d3676c60d6a7deffdd6f0c218c23cd21afb09f92b8` |
| Video run events | `bb30e781f3f44ef6f776cc0588babf4a47f5cc7a710d26c6fcfcb45ccc1e20d0` |
| Timing run events | `7a87097a9272343b1eb9d36ab4539b8adf02048817b343982e8cf25c105b8ed4` |

There were 1,213 and 1,214 entries at 0FBE respectively. Both mean
intervals were 54.925400 ms, consistent with the modeled 1,193,182 Hz
PIT and divisor 65,536 on this profile. Use the DOSBox virtual time
origin, not the first menu request. The first observed handler entered at
1,867.464667 ms, corresponding to tick 34. Normalize the BIOS tick at
0040:006C by subtracting its value at that entry and adding 34.
This phase alignment is explicit; it is not read from a C++ run.

## Regression

Run the gameplay_owned_fixture_api CTest. The two
[fixtures](../../tests/fixtures/sound_timeline) are decimal rows:

```text
time_us cursor selector irq_count accepted active priority offset accumulator gate period
```

Only time, cursor and selector are inputs. Time is the floor of
(PIC_Ticks * 6000 + PIC_TickIndexND()) / 6. At 165A read DS:2074 and
DS:799F, detect acceptance by a visit to 166C, then take the six sound
fields at 167D (DS:79C4, 799E, 78C0, 79A0, 79A1, 79A2). No IRQ fell
inside those requests. All 175 requests per run have nonzero selectors;
zero marks a clock-only observation. Besides the requests, the fixtures
keep the 14 and 21 non-request edges where rounding to milliseconds
changed the interrupt count.

The private comparison covered all 2,537 service points per run, including
four boundaries per gameplay frame, not just the committed subset. Both
runs accepted 84 requests each. The same GameSession with its supplied
times truncated to milliseconds is the negative control.

| Input timestamps | IRQ count mismatches | Six-field mismatches | Wrong priority decisions |
| --- | ---: | ---: | ---: |
| Video, whole ms | 15 | 5 | 0 |
| Timing, whole ms | 25 | 18 | 2 |
| Video, us | 0 | 0 | 0 |
| Timing, us | 0 | 0 | 0 |

## Frame timing experiment

In a separate interrupt-transition replay, keep the 24 menu, intro and
results requests at their captured times, but move the other 151 to the
recorded frame exit at 8283. Drive the timer from elapsed time as above.
This matches 175/175 priority decisions in each recording, but only
175/175 and 172/175 post-request states respectively. In the timing run,
two requests returning to 4C5F in frame 558 and one returning to 53A9 in
frame 583 preceded frame exit by 1.1603, 0.9262 and 0.3455 ms.
The next timing recovery needs to preserve work *within* a frame too.
These are conditional measurements, not a change to the live scheduler.

## Limits

No captured clock is supplied to ordinary gameplay. In a private
combination including the pending frame clock, intro trail and menu cues,
the regular 40,800 us replay still matched 585 sampled frames and all
175 cursor/selector pairs. Compared with the same combination before this
change, 144 requests moved to different PCM sample counts, two crossed an
IRQ and no priority decision changed. Against the uninterrupted video
recording, ordinary priority agreement stayed 143/175 and exact
pre-request state agreement went from 88 to 86. The independent timeline
still differs, including the menu-to-intro transition and time spent
working between gameplay frames. This does not prove a live startup
phase, sub-sample IRQ placement, waveform or whole-game fidelity.
