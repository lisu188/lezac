# Clocked CRT startup

[CRT calibration](crt_calibration.md) proved the two uses of the polling
loop under supplied BIOS transitions and DOS samples. The separate
`crt_startup_clock_original` test now predicts those inputs on the
6000 cycles/ms normal-core profile. It uses no per-read tick script, IRQ
schedule, later PIC snapshot, measured delay word or GetTime result as input.

## Clock and interrupt boundary

Start at CS+084A:0064 with the observed remaining CPU grant and BIOS tick
count. PIC_Ticks is 1, CPU_CycleLeft is 0, the IRQ mask is 60664 and the
first two deadlines are VGA setup at index 4.5 and PIT0 at the standard
65536-count period minus 1. The clock carries the same PIC queue and
BIOS memory through calibration, the 500 and 1000 delay calls, and both
GetTime samples.

- The text-mode setup timer fires before drawing is enabled. Schedule
  retrace, latch and vertical events immediately, but do not schedule
  the first four draw parts until the next vertical timer. A separate
  CPU-grant recording showed exactly that distinction. Scheduling those
  parts early lost four dispatches even though the final PIC time and
  computed calibration still matched.
- The initial 400-line text mode uses four parts of 100 lines. The VGA
  clock divides 28,322,000 Hz by nine with integer truncation. One line
  spans 100 characters. Display end, retrace start/end and total are
  400, 412, 414 and 449 lines. Only timing-relevant device state is
  modeled. The default 200-line gameplay profile remains separate.
- Before the game installs its own INT 1Ch vector the BIOS uses
  F000:1260 (callback) and 1264 (IRET). The whole IRQ0 service takes
  14 dispatches including the BIOS wrapper and port 20h EOI. The existing
  PIC owns port charges, PIT recurrence, millisecond grants and delivery.
  The clock completes each IRQ before returning a foreground grant.
- The caller gaps use separately counted work, **not** translated caller
  logic. From 008A to the settling call there are 223 dispatches; from
  each delay return to the GetTime observation there are 328, plus five
  from the first observation to the next call. The original trace verified
  one unit per dispatch throughout each gap, with no interrupts or device
  boundaries. The helper rejects a caller span that would cross the grant.
  DOS values are computed from the running BIOS counter. No general
  arbitrary-gap or whole-boot execution is claimed.

## Original comparison

Four SHA-verified silent DOSBox 0.74-3 starts using the supplied game,
isolated asset copies and the same 0600-paragraph test resident. Dir2 and
Dir5 ran the DOS directory command before the executable; Alt waited for
an alternate host clock phase before launch. No clock changes, guest
instruction patches or guest memory edits by the observer. Each capture
checked all 43,552 relocated code bytes. The sample pair is in DOS
minutes:seconds.hundredths.

| Start | Initial grant | Initial BIOS | Calibration dispatches incl. IRQ | Samples | Timing words |
| --- | ---: | ---: | ---: | --- | --- |
| G | 5387 | 1457522 | 652463 | 14:15.71 / 14:16.70 | 81,16,2 |
| Dir2 | 5382 | 1457595 | 652457 | 14:19.72 / 14:20.71 | 81,16,2 |
| Dir5 | 5382 | 1457686 | 652457 | 14:24.72 / 14:25.71 | 81,16,2 |
| Alt | 5389 | 1464204 | 652465 | 20:22.73 / 20:23.71 | 82,16,2 |

The delays accounted for 2,994,635 and 5,989,261 dispatches per start.
Each window has a separate FNV-1a 64-bit digest over the low 16 bits of
CS, IP, PIC_Ticks, CPU_Cycles, CPU_CycleLeft and the zero-extended BIOS
tick byte, in that order, little-endian, before every instruction.
This covers 38,545,426 dispatches and 116 IRQ0 deliveries (2 + 9 + 18
per start). The test additionally checks endpoint grants, BIOS counts,
calibration, DOS samples and timing words. Snapshots are restored after
grants of 3983 foreground instructions. The uninterrupted original
comparison is about clock and instruction flow, not every register,
real hardware, an audio waveform or the live App governor.

## Private evidence

Original executable SHA-256:
`7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`.
Observer binary:
`f73d10ec479bfaa1c4007982e44ebef84462f04b4129e68ecff76a31969feb9f`.
Separate grant-level trace SHA-256:
`f8cbe9ae3abdb8dcdfaba63fc1d8b1e93fc71f882be57562a797acc2d640e01e`.

| Start | Clock log SHA-256 |
| --- | --- |
| G | `079ae2c4a2558610bd507557865239cab0371a04e7128ff7c51a48b923380549` |
| Dir2 | `941de7cee39b3a50dd9ca9a710b5c62268dd519ef78ec7365ddf6919d4023f0e` |
| Dir5 | `e900e710af53d6ca91752fcf25aaa0fab8c0d521d424752311b87162af9d0bdf` |
| Alt | `455d3ebb78c414d7971a9f6938c24bf7d91103edc3af500e93717af2da75fda2` |

Only compact comparison constants and hashes are committed. Raw traces,
code images and screenshots stay private.
