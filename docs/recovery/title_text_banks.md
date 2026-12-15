# Title information and instructions

Both title choices use the same DOS reader. At 1000:241B, I passes slots
1 through 3 to 2226. At 2436, Z passes slots 4 through 7 with the same
parameters for typing and page waits. The reader indexes 256-byte Pascal
records starting at DS:008A. DS:79CC selects a language bank with a stride
of 0xD00. Only these seven records per language are extracted at configure
time. The completed-game path still selects I.

The delimiter parser at 216C yields a line at a time. A single asterisk
causes a ReadKey at 22CD, a new pattern at 22D5 and a reset to y=20. In
the information bank the break is inside slot 2. In the instructions bank
it is at the start of slot 6. The final wait at 233F is after the last
slot has been incremented. At the two waits DS:2082 was 2 then 4 for I,
6 then 8 for Z, in both languages.

## Original observation

The private capture used the supplied LEZAC.EXE (SHA-256
`7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`),
DOSBox normal core at 6000 fixed cycles, surface output, no scaling,
a private 640x480x24 Xvfb display and dummy SDL audio.
A temporary copy used the [title observer](../../tools/capture_original_main_menu.py)
with the startup clock gate and the 0480 / 1611 presentation gates.
The observed startup clock seed was 102236426. No seed or menu state was forced.
The capture let each title and text page finish before the next key:

```text
I Return Return   Z Return Return   L   I Return Return   Z Return Return
```

At each 1611 wait, two stable RGB reads were checked, together with the
source slot, RNG, text position, character iteration and calibrated 81 ms
delay. Each page includes one more sample at its settled wait. The 14
length-prefixed payloads matched the live data segment on every page.
The three observer patches were restored before the owned process exited.
Private capture manifest SHA-256:
`cb01b5f3642d01b774b34c9080be78552d561eed6846bcdb7b0427c795c9a85e`.
Raw captures are not required to run the regression.

| Language | Key | Steps before the first wait | Steps before the second wait |
| --- | --- | ---: | ---: |
| Italian | I | 356 | 324 |
| Italian | Z | 498 | 566 |
| English | I | 348 | 276 |
| English | Z | 485 | 507 |

The [regression](../../tools/check_information.py) drives the production
game session from one menu seed. It compares all 3,368 320x200 RGB
observations as eight ordered SHA-256 streams, and tests for exactly one
eight-draw pattern per page. It includes a host clock rollover. It does
not measure real-time cadence, transitions between title frames, sound,
physical keyboard behavior or other input schedules.
