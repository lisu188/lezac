# CRT startup calibration from BIOS reads

The [original delay](crt_delay_20261016.md) reads DS:7F68 each outer
iteration. That word is not a fixed platform constant. Before the
[game's timing calculation](startup_timing_20261016.md), the Pascal runtime
measures how many polls fit into a BIOS tick.

## Original control flow

At CS+084A:0064 the CRT loads ES:DI = 0040:006C. It waits until the low
BIOS tick byte changes, then reads it again at 0074. With CX = FFFF it
calls the same 02BD..02C8 loop used by Delay. Each iteration decrements
BX four times, compares the live byte and executes LOOPE. That final
instruction decrements CX even when the comparison differs. At 007D..0087
the CRT complements the remaining count, divides the unsigned result by
55 and stores the quotient at DS:7F68. Stop before 008A, not at a far return.
The delay routine instead polls 0040:0000 (COM1); conflating the two gives
a different instruction history and a different calibration.

The C++23 implementation in `src/core/crt_delay.hpp` shares the actual
poll loop and near-call stack traffic. Calibration and delay have distinct
snapshot types. A stationary clock keeps the synchronization wait runnable
under finite grants; there is no invented timeout or calibrated default.

## Direct observations

Five independent silent runs booted the supplied executable in DOSBox
0.74-3, normal core, fixed cycles/ms as below. The host mounted isolated
canonical assets (omitting SETUP.LOG) with the 0600-paragraph test resident.
No game input, guest writes by the observer, time seeding, instruction
patches or service stubs. The observer checked the loaded image by comparing
all 43,552 code bytes, including relocated words, with the original file.
The compact CTest cases are in `tests/core/crt_calibration_test.cpp`.

| Run | Cycles/ms | Polls counted | DS:7F68 | Calibration dispatches | Both delay dispatches | DOS elapsed (cs) | DS:78CE / 78D0 / 78CA |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| F | 6000 | 29955 | 544 | 652435 | 8983518 | 99 | 81 / 16 / 2 |
| G | 3000 | 14975 | 272 | 326943 | 4495518 | 99 | 81 / 16 / 2 |
| H | 9000 | 44934 | 816 | 978988 | 13471518 | 99 | 81 / 16 / 2 |
| I | 16000 | 65535 | 1191 | 1583063 | 19659018 | 83 | 96 / 19 / 2 |
| J | 6000 | 29955 | 544 | 652435 | 8983518 | 99 | 81 / 16 / 2 |

Run I exhausted CX **before** the second tick transition. It must not be
extrapolated from the slower runs. The resulting 1000-argument call took
only 83 DOS hundredths between clock samples. The test replays the two
observed GetTime results and the tick byte transitions indexed by the
number of prior BIOS reads. It never uses the observed calibration word
as an input to Delay.

The host recorded the pre-instruction IP, AX, BX, CX, DX, DI, ES and SP
as a streaming FNV-1a 64-bit digest over little-endian words, excluding
interrupt service outside the CRT. The test restores a snapshot at every
dispatch and checks this digest, the read count, both writes, final
registers and dispatch count. It then calls the existing startup calculation
with the computed word backing the two delays (500 and 1000). The delay
observations at 029C..02BA include the far return, per-iteration reads of
DS:7F68 and all COM1 reads (248 throughout). DOS samples came from 249A
and 24B3 and timing words from 2581, before LEAVE.

A separate controlled Unicorn 2.1.4 check held the byte at FF for 2,048
dispatches and supplied 00, 01 and 02 at the next three reads. The original
executed 23 further instructions ending at 008A with AX = 0, DX = 1.
That is an artificial wrap test, not a sixth natural recording.

## Provenance and limits

SHA-256 of LEZAC.EXE: `7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`.
Private observer host: `946b12107a844c313bad7b3501e614dc7774c08c7242d172bbf37fb64438a40d`.
Observer include: `1edfe51457e3589dad0b21e333ae21c6782022944e2ff22a36240fe77a615611`.

| Run | Calibration log SHA-256 | Delay and GetTime log SHA-256 |
| --- | --- | --- |
| F | `231b4f01a761edfbe9a2e8a69913c54d18eaedf4cde7089bc24c0b03757e53fa` | `6a92964d8f97445a90dc03011949dddfea40195fa45325e9b246470233b06da9` |
| G | `34b60f31e5b8950a6e15431992ce38395e5937e9d297c5260625a6588cc7624e` | `926057496ae3083a0714618041766c8f838e452037528daf03d57dbb97c5418e` |
| H | `9da9443c30b0f9f9749d418d1df7ae8661b766af3d5f78a5a8c1fdf433dba109` | `9155f217f7d1f8ef6a3beabcaf99311883ec17366b7fd139f06415d19314ac4c` |
| I | `f9bb15b85dfd8879d607502ef1f98dab3d3312946dd74bd885d6436a7f7b832b` | `755315ac44490f827d3fe0a8e69e741ee742f327b4db461dc15fc9f1cefae30e` |
| J | `01ea9a6c99bea1ad7a148d76c3b3844b4ccc92e4942336b5765d3124c234baea` | `37c58c0225c02f6622f5ad95efa2e8284c74a5bf68a339af44858cfc9c021c86` |

The recordings are private. These checks do not predict BIOS interrupts
from an autonomous scheduler, reproduce wall time on real hardware, or
change App cadence. They connect the calibration producer to its delay
consumers under measured input conditions; no whole-game claim changes.
