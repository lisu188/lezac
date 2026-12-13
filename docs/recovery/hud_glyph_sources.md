# HUD digit sources in the shared cursor

The screen destination (DS:2072) and the word also used by sound requests
(DS:2074) are separate. Updating only the destination yields the right pixels
but leaves the wrong source for the next operation. These writes belong to
simulation and presentation updates, never a repeated draw.

## Resource layout and original code

- CARO.CAR (SHA-256 `949cce4db6071d6675a291c978d725c6e4ee1730b2c7a428bc1c8a8185cbd8d8`)
  contains a big-endian count of 132 and 132 consecutive 8 x 8 indexed tiles.
  In 1,168 sampled data segments, DS:C208 points to the payload at 7F74.
  All 8,448 bytes match the file after the count. The companion bank at
  payload + 2136h is FF for zero indices and 00 otherwise.
- DS:2070 points to tile 121 at 9DB4. The ten stationary digits occupy
  tiles 121 through 130. The rolling offset advances in rows of eight
  bytes; a 64-byte read at offset 632 reaches into tile 131.
- For a dirty objective, 313D writes the units then tens glyph to DS:2074
  at 3163, moving DS:2072 left nine pixels after each digit.
- The active score path writes the player's record offset to DS:2072.
  Before a roll, 8033 stores the initial screen destination in DS:2074.
  Routine 1239 copies that destination to DS:2072 and advances it nine
  times, but writes DS:2074 at 1269 only for drawn digits, most significant
  first. Units always draw. Each player's health and score finish before
  the next player reuses the same words. The results reel shares the painter.

## Evidence and limits

Original LEZAC.EXE SHA-256:
`7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`.
Checked the mapped offsets by disassembly and isolated 16-bit execution
of the original routines with an observed data segment. All 528 objective
cases (264 values at each destination) and 1,440 score cases (two players,
nine slots, 80 row offsets) matched the expected DS:2074 write sequence,
final DS:2072 and drawn VGA glyph bytes. These are routine probes, not
1,968 complete game frames. The C++ hud_scratch test checks both write
streams, leading zeroes, skipped updates, rolling offsets and settled reels.

A private integration including PRs #538 through #547 was compared to the
same two-player DOS recording before and after the glyph change. The input
archive SHA-256 was
`62a11d02cb5c20aea09d32ef6bc46ca13e31205b536c45b1bd7b32f4f8193fbc`.
An observation-only build exposed the request selector and shared cursor;
removing the extra field left the same trace and all sampled frame bytes
as the uninstrumented build.

- All 585 selected RGB frames matched DOS, including the results and
  Level 2 handoff. This is not a continuous whole-campaign comparison.
- DS:2074 matches increased from 1,128 to 1,153 of 1,168 rendered and
  post-update observations, with 25 gains and no losses. The request selector
  matched all 1,168 times. The separate active/selector/latch triple still
  matched only 868 times.
- The 15 remaining differences are rendered samples with DS:78C2 divisible
  by 30. Each original word equals the elapsed centiseconds stored at 7963
  after DOS INT 21h/AH=2Ch: subtract the preceding post-update minute,
  second and hundredth (79A4, 79A8, 79A9) from the current values
  (79AA..79AC), scale by 6000, 100 and 1, and sum modulo 65536.
  Use the previous sample because 79CD..79DC advance the baseline.
  No captured timestamps are injected into the port. Clock and playback
  parity remain open.
