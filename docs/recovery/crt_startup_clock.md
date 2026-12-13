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
- The four isolated comparisons use separately counted work, **not** translated caller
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

## Translated startup caller

The four isolated clock comparisons above still use measured gaps as
controls. Six additional original runs now check the continuous caller at
`1000:247F..2508` via [CrtStartupMeasurement](../../src/core/crt_startup_measurement.hpp)
in the same test. The segment at runtime was 07AD, not 1000. Timing starts at
the calibration entry as before. Between its return at CRT:008A and game:247F
the original executed 208 foreground dispatches. The comparison initially
supplied that interval and its handoff. The continuous initialization
below now executes it. From 247F to 2508 there is **no** supplied
interval length, time sample, IRQ schedule, retry count or delay argument.

The Pascal stack check at CS+0920:04DF reserves 512 bytes plus the two-byte
local, compared to DS:1AFA. The good path returns to 248A. A stack
error at 04F1 stops the model; the Pascal error handler is not translated.
Startup pushes 500 and calls CRT Delay with return IP 2495. Then:

1. INT 21h/AH=2Ch reaches F000:14A0 via vector 0084. The callback at
   14A1 samples the BIOS, writes PSP:002E, and returns through a 320-step
   LOOP at 14AB. The sample is **before** the wait. The first read populates
   DS:79A8, 79A9, 79A4 (second, hundredth, minute).
2. The 1000 delay returns to 24AE for another GetTime. The following
   69 bytes at 24B3 and 791E are byte-identical in the supplied executable
   (SHA-256 `bd0d56c431388ab3e96036b3f042134a7fb072239d3827213c9add17276bfa2d`).
   Both use 16-bit arithmetic. The last three bytes differ: 89 46 FE
   stores the elapsed word at SS:BP-2; A3 74 20 stores it at DS:2074
   in gameplay. They share the C++ stepper, including live stack reads.
3. Signed JLE/JGE comparisons reject values outside 1..299. In the hour
   crossing, 59:59.59 to 00:00.58 produced 33315 (negative as int16).
   The CPU resumed at 2495 and repeated only the measurement, not the
   settling delay. The second sample pair gave 99. A minute crossing
   (00:59.61 to 01:00.60) needed no retry.

The six measurement digests stop **before** the first Real48 conversion.
The prior high-level rounding rule is applied separately and checked
against the three words observed at 2581. A separate synthetic test
expires PIT0 during the DOS loop. It is not counted as an original IRQ.
The [interactive startup](live_startup_timing.md) now uses the operation
under a separately checked direct-launch profile.

### Six uninterrupted comparisons

| Start | Initial grant | Initial BIOS | Dispatches | IRQ0 | Caller states | Elapsed | Timing |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| natural | 5386 | 1480244 | 8984605 | 27 | 712 | 99 | 81,16,2 |
| rollover | 5385 | 65525 | 14974558 | 45 | 1405 | 99 | 81,16,2 |
| minute | 5387 | 132161 | 8984605 | 27 | 712 | 99 | 81,16,2 |
| midnight | 5385 | 0 | 8984605 | 27 | 712 | 99 | 81,16,2 |
| dir2 | 5382 | 222520 | 8984605 | 27 | 712 | 99 | 81,16,2 |
| short | 5388 | 327735 | 8984605 | 27 | 712 | 98 | 82,16,2 |

Private WSL DOSBox 0.74-3, normal core at 6000, dummy SDL audio/video,
temporary verified canonical assets, 0600-paragraph resident, no guest
probe writes during startup. Launch command:
`env SDL_AUDIODRIVER=dummy SDL_VIDEODRIVER=dummy LEZAC_T843=1 dosbox -conf dosbox.conf -c 'mount c <copy>' -c 'c:' -c L1ORACLE.COM -c LEZAC.EXE`.
Only dir2 prepended
two `dir c:` commands before the game. The observer checked the first
43,552 relocated image bytes. For clock edges, only the child process's
TZ offset varied, targeting local seconds 3599, 7259, 86399, 12222,
18001 respectively. The midnight sample **started** at BIOS zero; only
rollover actually crossed an hour inside the measurement.

The 59,897,583 dispatches (including 180 IRQ0 deliveries) use the
same clock digest layout as above from 247F inclusive to 2508 exclusive.
The 4,965 state observations include each non-CRT foreground step,
the first dispatch of each Delay, and the 2508 endpoint. The second
FNV-1a digest uses these little-endian words in order (dwords noted):

- zero-based dispatch index (dword), CS, IP, PIC_Ticks, CPU_Cycles,
  CPU_CycleLeft, BIOS count (dword);
- AX, BX, CX, DX, SI, DI, BP, DS, ES, SS, SP, FLAGS masked with 7FD7;
- DS:1AFA, PSP:002E (dword), DS:79A4, 79A8, 79AA, 79AC, then the
  seven stack words SS:3FE0 through 3FEC.

Observer binary: `634a1ddac96fefab37ffb9077a45c5dedfb29df77d43ce0b3f0666b6db7dde62`.
The original executable hash is unchanged. Recordings remain private.

| Start | Clock log SHA-256 |
| --- | --- |
| natural | `7e0fb8b6d03ffe1b9c01db914a95a58df6cbb14c0f26c0919fc0d05f72a80937` |
| rollover | `233318cf636b7edcfc23938e503c295ad27cf0c78e44f8380f9dc39d5c05a9a6` |
| minute | `93bc9856b123208950820761ab36ec7fe3f4d2f9fc71816e42a5008d54edabbc` |
| midnight | `8b3eeafdcb1fe4d065fb0270d53e6c71b21e561d1636017025a55ca86a9e26b5` |
| dir2 | `c5f8815b3560b186fd166f5d13ede303279c0463b34ea7cbabbf3f1c7bf6512c` |
| short | `c7ec5d1986c44797154f1f7ccaaedc614b4d8405beb71bf69391665bcf9d5c8a` |

### Separate controlled timer experiment

A seventh capture used the same command with a process-local TZ targeting
02:00:00 and an instrumented DOSBox host. At both entries to F000:14A0
(after the INT and before STI, IF clear, no existing pending line), the
observer called PIC_ActivateIRQ(0). This is an injected hardware request,
**not** an ordinary start or a supplied BIOS counter update. No change was
made to the guest code. In both cases the next instruction was F000:FEA5
and the callback at 14A1 ran 15 dispatches after STI, not immediately.
The timer raised the BIOS count from 131097 to 131098 and from 131116 to
131117 before the respective reads. These gave 104 hundredths and timing
words 77,15,2. The normal core enables CPU_PIC_CHECK for STI.

The C++ test asserts IF and the prior PIC state, raises the same two
pending requests through foreground snapshot restoration, then compares
8,984,633 dispatches (29 timer deliveries), 712 states, and the timing
words. Synthetic checks additionally place the PIT deadline at both INT
instructions and compare restored versus uninterrupted memory, device
and caller state. Invalid active/pending pairs remain rejected.

- Observer SHA-256: `086d066d6d2ef18323381b9c216186169abef238445fb76375cc481807e72e9b`
- Clock log SHA-256: `a0440617c7224e514a8356cec0dc784cb6a87901c8b3c089d4f585780c2641f4`
- This earlier clock digest stops at 2508, before the Real48 calls.
  The log itself extends to 26FA.

## Real48 conversion and return

Five new traces extend the same clock through the return to game:26FA.
[CrtStartupConversion](../../src/core/crt_startup_conversion.hpp) continues
with the registers, memory and clock left by the measurement. Each of the
three 36-byte blocks at 2508, 252C and 2550 reloads SS:BP-2, converts it
to a Pascal Real, divides 8000, 1600 or 200 by that value and calls
Round (CS+0920:0F1B, CH=1). Frame display uses Trunc (CH=0) instead.
Both use the same [Real48 instructions](../../src/core/pascal_real48.hpp)
at 0E8D. The caller stores DS:78CE, 78D0, 78CA in order, applies the
unsigned minimum of two to the last word, then executes LEAVE and RET 2.

| Start | Grant | BIOS | Elapsed | After stores (steps from 2508) | Steps to return | Timing |
| --- | ---: | ---: | ---: | --- | ---: | --- |
| minute | 5386 | 132179 | 98 | 564,1126,1700 | 1704 | 82,16,2 |
| short | 5387 | 327735 | 98 | 564,1126,1700 | 1704 | 82,16,2 |
| retry | 5387 | 65525 | 99 | 561,1118,1687 | 1691 | 81,16,2 |
| dir2 | 5382 | 222520 | 99 | 561,1118,1687 | 1691 | 81,16,2 |
| controlled | 5385 | 131086 | 104 | 559,1130,1718 | 1722 | 77,15,2 |

The four unforced runs cover 41,935,163 dispatches from 247F to 26FA,
including 6,790 conversion steps. The controlled run repeats the two
explicit IRQ requests above and is counted separately. The dir2 and
controlled prefixes repeat earlier observations; do not sum these totals
with the previous sections. The retry conversion crosses a grant boundary
(2605:470 to 2606:4779 in ticks:cycles). No timer schedule or time sample
is supplied during the conversion. The following section closes the
208-step initialization gap before 247F.

The test restores both snapshots after every conversion instruction. It
extends the existing clock digest to 26FA exclusive. A separate FNV-1a
digest from 2508 through 26FA **inclusive** records little-endian words
CS, IP, AX, BX, CX, DX, SI, DI, BP, DS, ES, SS, SP, FLAGS & 7FD7, the
three timing words in store order and all 13 words SS:3FDA..3FF2.

In DOSBox 0.74-3, lazy get_OF() disagreed with the saved FLAGS after
SHR CH,1 at 0DA3 for CH=80h. The observer saved reg_flags and lflags,
called FillFlags(), recorded the materialized value, then restored both.
The lazy value was logged independently. Only OF differed, at 0DA5, 0F08
and 0F0A in each of the three calls per run. No flag mask was relaxed.

The same launch procedure targeted process-local seconds 7259, 18001,
3599, 12222 and 7200 respectively. The minute run reached startup one
second later than the previous minute capture. Only dir2 prepended two
directory listings. Only controlled used the IRQ-injecting observer.
The relocated code check and executable hash are unchanged.

- Ordinary observer SHA-256: `ced63bbc865608ed3c26ed7f9c63b4a04d70bca56f5d2dd945044716f48b010e`
- Controlled observer SHA-256: `9dce0d9b5fdbe90056828df9d6db1b445f0c923851843b6f241558188ed60262`

| Start | Clock log SHA-256 |
| --- | --- |
| minute | `452300634605ac482dbf1a40e5fd6850ab5e3576ab9ed978488de5d059b8cd02` |
| short | `b18efc3102baaf47d217b6169a0b28f470e9b6996cb7b575fb64c2df730c5ed8` |
| retry | `f31a293fadc04d071e29543fb0180144cd9fb9b4aa88741a59a5ce4e97ee39e5` |
| dir2 | `3720f0e8883f3aa59257df3a361a76b7c7ec975b89fe1973ce89bb865c064662` |
| controlled | `9a967d433b6b1aa5516af5781f4af4ab8593b4f2acf73911caf2a6c7197815db` |

Separately, all elapsed words 1..299 are compared against the high-level
rule checked by `startup_timing_original`. Values 134..299 take the clamp
(166 cases). Synthetic tests vary the live local between calls (128, 10,
20 gives 63, 160, 10) and stop on the Pascal divide-by-zero error at
CS+0920:00E2. These checks are not additional uninterrupted original runs.

## Continuous CRT initialization

[CrtStartupOperation](../../src/core/crt_startup_operation.hpp) runs from
CRT:0064 through the return to game:26FA using one budget, device clock
and memory bus. The caller supplies the original calibration-entry state,
including SI (not modified by the poll), PSP, pre-existing system-unit
file records and stack. It does **not** supply the duration of CRT
initialization, the register/stack image at 247F, the PSP stack update,
DOS time samples or the resulting timing words. The four isolated clock
controls above still use their measured gaps.

[CrtStartupHandoff](../../src/core/crt_startup_handoff.hpp) implements the
208 foreground instructions between calibration and measurement:

1. CRT:008A installs INT 1Bh via INT 21h/AX=251B. The F000:14A1 callback
   writes PSP:002E from SS:SP-18 and sets IVT 0000:006C to DS:DX
   (CRT:012D). Unlike GetTime, this returns directly via 14A5.
2. CRT:0331 assigns each file at DS:C49E and C59E, including a 128-byte
   buffer, a far opener and a one-byte name terminator. The Pascal
   routines at CS+0920:0567 and 056C change mode D7B0 to D7B1 or D7B2.
   Their indirect call at 0601 reads the live ES:[BX+DI] pointer.
   The CRT opener at 035C installs different read and write handlers.
3. The next unit at CS+082D:0111 and the game frames at 7797 and 26E8
   share the 04DF stack check with 247F. The game clears DS:6616..661D
   and DS:2074, then pushes the 26FA return address.

The original exposed an auxiliary-carry mismatch. After XOR DX,DX at
CRT:0083 the host materializes AF as zero. Preserving a previous AF
produced 7256 instead of 7246 at 008A and in the subsequent interrupt
frame. The model now clears the concrete bit without claiming it is
architecturally defined for logical operations or DIV.

Four fresh unforced runs used the launch recipe above, with process-local
seconds 18001, 3599, 12222 and 7259. Only dir2 prepended two directory
listings. The minute run crossed the minute inside the measurement.
It started with grant 5386, one less than the earlier 132161 case.
The first three clock logs reproduce the earlier hashes. These are
overlapping comparisons, not additional unique gameplay.

| Start | Grant | BIOS | Initialization SHA-256 | Clock log SHA-256 |
| --- | ---: | ---: | --- | --- |
| short | 5387 | 327735 | `78f87b397ab371f526068301a4d471acc1ca72b5a3aa25a3ca1a5ec72752b0cf` | `b18efc3102baaf47d217b6169a0b28f470e9b6996cb7b575fb64c2df730c5ed8` |
| retry | 5387 | 65525 | `37bd4aae4be2731aaee5169e22d12e3fa0b6b8db6a4cf08f0ac614b8e43ab872` | `f31a293fadc04d071e29543fb0180144cd9fb9b4aa88741a59a5ce4e97ee39e5` |
| dir2 | 5382 | 222520 | `7432ffa45183e7edd65c70df8b9267d9c3579e44bd6a30025812b3fd973e5a52` | `3720f0e8883f3aa59257df3a361a76b7c7ec975b89fe1973ce89bb865c064662` |
| minute | 5386 | 132161 | `a23bc146c04d84b981d7a28179456e238e51c6d6a9cbd562e02abc6690fe125d` | `393ae1aa459f92455d070171839512db15951b01c1d5fc57c57f582c768d9796` |

Observer SHA-256: `86d62b255728946df7d235bca76c2756b06e45096bb1e602af80cf432f7d72d1`.
Only compact comparisons and hashes are published. Each initialization
FNV-1a covers 210 observations: CRT:0064, the pre-instruction state of
all 208 steps beginning at 008A, and the entry to 247F. Little-endian
words are recorded in this order:

- CS, IP, AX, BX, CX, DX, SI, DI, BP, DS, ES, SS, SP, FLAGS & 7FD7,
  PIC ticks, cycles, cycleLeft, BIOS count (dword), PSP segment;
- SS:3FD8..3FFE, the first 50 bytes of each file, PSP:002E (dword),
  IVT 1Bh (dword), DS:6616, 6618, 661A, 661C, 2074, 1AFA, 7F68.

The test restores snapshots after every initialization step and compares
the existing downstream digests. Both a single grant and repeated
3,983-instruction grants reproduce the complete test memory, clock and
conversion snapshot for all four starts. Synthetic controls prefill the
cleared fields, vary SI and replace the indirect target. These controls
are separate from original observations. Earlier system-unit setup,
unobserved file errors, other machine profiles and live App scheduler
integration remain outside this comparison.
