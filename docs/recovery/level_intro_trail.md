# Level intro: original bilingual color trail

The [earlier settled screen](level_intro_exact_recovery_2026-07-19.md) is
still correct. Its one-white-character-per-delay description did not cover
the intermediate animation. The level intro and results text use the same
1000:146A writer.

## Original bytes and ordering

- LEZAC.EXE SHA-256:
  `7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`.
  2C40..2C49 select DS:088A + language * 0D00. With the load image at
  file offset 0770 and data at image offset AA20, the Pascal strings
  start at BA1A (25 bytes of Italian text) and C71A (19 English).
  Append the decimal level number before centering.
- 2C5F..2C6F pass inks 27..31, shadow 1, spacing 11, small font and
  the calibrated delay at DS:78CE. 146A pads both ends with five spaces.
  156A..1611 slide five cells, drawing the shadow only on the newest
  cell and repainting each letter from dark gray to white. Step one
  has no letters. The settled frame still draws the 980 Italian caption
  pixels measured previously.
- 1611..1656 delay after **every** step, including the last. Return
  during step five left all later delays at zero without changing the
  rendered sequence. 2C72 then makes another blocking ReadKey call.
  In the App a skip presents the settled image without exposing the
  individual zero-delay repaints. It does not acknowledge the intro.

## Evidence

Three private, muted DOSBox 0.74-3 normal-core captures (6000 fixed
cycles, host SHA-256
`db291e86c9d77a9a11011fbd8ab704f2f1412440d850a5034c706ecc364480c0`).
The host observed instruction entry, without guest code patches or
handshake waits. The isolated resident allocation was 0600 paragraphs.
The sole guest state control was the initial seed C1DA6AF7 at 77D2,
equivalent to route seed 305441741 after the preview draws. Key events
came from a virtual display: 2, L then 2, and 2 then Return during step
five. This is not a physical keyboard test.

Filter 1611 by the near return at SS:[BP+2] == 2C72. Check the step at
BP-10C, length at BP-114 and delay at BP+6. Each observation verified all
43,552 relocated code bytes. Expand the 320x200 indexed surface with the
simultaneous DAC, converting six-bit components by (c << 2) | (c >> 4).
The last image in each sequence was unchanged at 2C72.

| Language | Steps | Delay budget | SHA-256 of concatenated step RGB |
| --- | ---: | ---: | --- |
| Italian, normal and skipped | 31 | 2511 ms unskipped | `420ec627385d21f4e18f05ee9af5c874f6ed1bc1391d729a269a470747ac3406` |
| English | 25 | 2025 ms | `9a5e73cc812e1aa3b1162d283def2709503df71383e18c8b81d92500b770f413` |

`level_intro_trail_original` drives the real game with 81 ms replay steps.
The fixture contains only original hashes and route metadata, no guest
memory or captured images. The test checks the two typing sequences,
blocking waits, a consumed skip, gameplay start, and a wrong-ink control.
The live Italian scene recognizer still rejects captionless stripes.

## Timing limits

Delay arguments are not total CPU time. In two further uninterrupted
two-player runs, with and without video capture, the Italian interval
from 2C04 to 2C72 was about 2525 ms. The title selection and intro sound
requests were about 357 ms apart, not simultaneous. The 581 within-level
frame intervals averaged 55.68 ms, not the replay step of 40.8 ms.

In a private combination with the pending gameplay, sound and clock
changes, all 585 sampled frames and 175 request pairs still matched the
uninterrupted original. Correcting the intro delay changed ordinary
priority agreement from 146/175 to 143/175 on that recording. Using
the captured order of 918 timer calls instead matched all 175 decisions
and all 1093 post-event states. This comparison uses a different reference
from the stopped title cue recording in PR #550. Neither
independent audio timing nor whole-game fidelity is established.
