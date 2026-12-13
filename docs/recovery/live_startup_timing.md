# Live startup calibration

The interactive App runs the [CRT startup operation](crt_startup_clock.md)
before loading the game. It uses a private address space initialized at the
pre-calibration entry for a direct launch (PSP 0192, game 01A2, CRT 09EC,
DS 0C44, SS 18B3). It needs neither a trace nor a guest executable at runtime.
The later random seed at 25B1 remains a separate clock read.

DOSBox 0.74-3 initializes the BIOS count from whole local seconds using
single precision before truncation (src/dos/dos.cpp, DOS_Init). The normal
core profile uses 6000 cycles per millisecond and an initial grant of 5386.
This fixes the starting phase, not the results. The C++ operation runs
without sleeping. Its dispatch bound allows a second measurement after
the signed elapsed test rejects an hour crossing.

## Direct observations

Five silent direct launches of LEZAC.EXE, without a resident, compared
43,552 relocated code bytes. Only the host clock origin was selected.
Timing words are DS:78CE/78D0/78CA. Previous is the **first** GetTime of
the accepted pair (minute:second.hundredth), not the final clock read.

| Local time | Observed grant | BIOS | Words | Previous | Retry |
| --- | ---: | ---: | --- | --- | --- |
| 05:00:01 | 5386 | 327735 | 82,16,2 | 00:01.61 | no |
| 02:00:59 | 5386 | 132161 | 81,16,2 | 00:59.61 | no |
| 00:59:59 | 5388 | 65525 | 81,16,2 | 00:00.58 | yes |
| 18:03:30 | 5385 | 1183605 | 81,16,2 | 03:30.69 | no |
| 23:59:59 | 5389 | 1573024 | 81,16,2 | 00:00.71 | yes |

The directStartup regression in tests/core/crt_startup_clock_test.cpp
compares BIOS ticks, all three words and the previous sample. All five
outputs match at the fixed grant. Only the first two also started with that
grant; this is not a claim of identical dispatches for the other three.

## Consumers and checks

- The [gameplay clock](gameplay_frame_clock.md) inherits the previous
  sample, mutable delay and step. Skyline construction replaces minute
  and second but leaves hundredths intact.
- Menu, level intro and results typing use the calibrated character word.
  Isolated uncalibrated fixtures retain their own prior defaults.
  The gameplay API test separately supplies 82,17,3 and checks wraparound,
  both languages, last-delay key consumption and result callbacks.
- With dummy SDL video and audio, run the compiled game twice using
  `--debug-startup-rng <new-directory> 3358 4631 <boot-seconds>`.
  Use 7259 and 18001 in separate directories. The seed stays fixed.
  The two C++ sweeps agree at 809 and 820 ms, differing by 116 pixels at
  810 and 819 ms. The final intro and first gameplay image each match
  the corresponding 320x200 original fixture under both profiles.
  The intermediate comparisons are between C++ profiles, not timed DOS
  screen captures. See tools/test_startup_rng.py.

This does not replace the live frame governor with DOS instruction timing,
model every machine profile or establish whole-game fidelity.

## Capture identities

Original SHA-256: `7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`.
Observer SHA-256: `86d62b255728946df7d235bca76c2756b06e45096bb1e602af80cf432f7d72d1`.
Private clock log and initialization snapshot SHA-256 pairs, in table order:

```text
1e789dbd532a7fab4cdf8c6084bd2570483cd42239a50cba8a61f6ebd94e373e 229bd41e6f862f3652cd78e088c1132546f2b87ad98f00eb0b77d74d451ee7de
e5dbff6326685326688975c078d1f337db1656837cc6f2fbfdccde8274bcd359 fa46ce5eb577a8a0251f847a07fad8a635f703996b0a3eb790ceb0a16fb8dd9c
0e6d3f4672f8d584a83d288d403bf8057de7d9e5cf20459dfec038a081af3046 ec687c8d793348bc12850d63355989370f12b99947b953b0c1a4a424736918fb
bae443f65707c449b4ddfb999c4c2ffe2c0b6e5a8085da2fb51a150e76e06932 a51914f7933af1eb5d14be5351a599824ae6fcd7b0030c630b329b1a7437c8d6
c85023ee9e52661d26d8b090b935395ad710fe075b58024e79a8ba07b4285964 021d384f4ca9a52b3785d96b08a6e67154efe52aa7867d9bc3b60f81263353df
```
