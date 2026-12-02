# Level 4 far span

From ordinary campaign input tick 18,700 through 19,285, both Windows and Linux
C++ rendered the same 586 frames as the original DOS executable. At tick 19,125
the 21-cell span (word 14) is active. Its cells remain in row 45, columns
73 through 93. The original post-update record is present from ticks 19,124
through 19,218 inclusive, with stored magnitude 1 and rest timer 0 through 94.
It retires without fracturing. Destruction stays at 286; the level needs 305.

The expected data is from the original, not either port. The observer replayed
the fixed-seed campaign with normalized control inputs and no injected gameplay
state. It retained RGB at display and the tile plane, little-endian word plane,
destruction word and live 15-byte collapse records at display and post-update.
The regression compares their SHA-256 digests or scalar values, checks the
level and logic tick, and uses the ordinary four-phase trace checker to verify
event order, time and coverage. It does not cover every actor byte, physical
keyboard timing, audio output, the rest of the campaign or a Level 4 clear.

The observed executable is the 52,384-byte canonical LEZAC.EXE (SHA-256
`7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`).
WSL REA 6.7.0 / Ghidra 12.1.4 confirmed the unsigned magnitude-delta branch
at `1000:5576` (greater than 63) and rest-timer comparison at `1000:5659`
(95). These are static instruction observations, not a live instruction trace.

The original single-ZIP backup acknowledged through tick 19,275. Its final
backup exceeded its member limit **after both observations for tick 19,285
had been recorded**. Its original status remains incomplete. After the guest
stopped and hooks were restored, 4,140 files were independently read back in
eight bounded private archives and their overlap checked against the last
acknowledged backup. The digest file identifies the private receipt and the
REA archive by hash. No original DS snapshots, PNGs or map buffers are in
this fixture.

## Original capture

The historical Windows coordinator ran `python -B run-private-far-span-t771.py
--capture`. It launched the following argv in Ubuntu WSL, with working directory
`/dev/shm`. Here `$PRIVATE` denotes the local directory of the retained private
producer, **not** a directory to download or create for the reproduction below:

```sh
env -u SDL_VIDEODRIVER SDL_AUDIODRIVER=dummy PYTHONDONTWRITEBYTECODE=1 \
  xvfb-run -a -s '-screen 0 640x480x24' python3 -B "$PRIVATE/original-far-span-t771.py"
```

The wrapper set `TMP`, `TEMP`, and `TMPDIR` to `/dev/shm/lezac-far-span-t771`.
DOSBox was Ubuntu's `/usr/bin/dosbox`, package `0.74-3-5build2`, SHA-256
`9213fb131e11cb195bdff40c24513740ce497c5caf1cef1900ad1faad5c5026b`.
The observed 320x200 surface was at (0,40), screen 0, on private display
`:104` (the number is allocated by Xvfb). The launched child was:

```sh
dosbox -conf /dev/shm/lezac-far-span-t771/dosbox.conf \
  -c 'mount c /dev/shm/lezac-far-span-t771/runtime' -c 'c:' \
  -c 'L1ORACLE.COM' -c 'LEZAC.EXE'
```

The mounted directory contained temporary copies of the canonical assets,
excluding SETUP.LOG. The generated config used windowed surface output, 16 MB,
no frameskip, no aspect correction, no scaler, normal CPU, and fixed 6,000
cycles. Its SHA-256 was `2cccf1599309e199146203434f90a7660064f44cfa145a285bbcf06c44ed541f`;
the resident observation loader was `3266289aa2e088088a5ff3be48a415321f527265a0de1c1a810cd978ca1ff400`.
The historical observer SHA-256 was `70d40d0b42100fb06f51ea6342834bcd551b72c1f2118d6789b0a9985598d80c`.
The final backup exceeded its 4,096-member limit: one 586-frame window alone
produced 4,102 files (two states, two DS snapshots, two map bundles and one
PNG per tick), before prefix and configuration files.

## Independent reproduction

From the checkout in Ubuntu WSL, use Python 3, Pillow with X11 capture,
`dosbox` as pinned above, `xvfb-run`, `xauth`, `xdpyinfo` and `xdotool`.
The ordinary CTest does not launch DOSBox. The following **manual** command
launches its own silent emulator and uses runtime observation hooks and
`/proc` access only to that child. Set `PRIVATE_OUT` to a **new** directory
under an existing private local backup directory outside the checkout (for
example on the Windows drive). Do not use a public or synchronized folder.

```sh
REPO="$(pwd -P)"
: "${PRIVATE_OUT:?set PRIVATE_OUT to a new absolute private output path}"
(cd /dev/shm && env -u SDL_VIDEODRIVER SDL_AUDIODRIVER=dummy PYTHONDONTWRITEBYTECODE=1 \
  xvfb-run -a -s '-screen 0 640x480x24' python3 -B "$REPO/tools/recapture_level4_far_span.py" \
  --approve-owned-dosbox-observer --private-out "$PRIVATE_OUT")
```

This command needs no historical private files and no C++ executable. It uses
the committed `far-span.route`, the shared Level 1 completion-gate prefix,
the byte-pinned `capture-level4-continuation-t298.py.gz` campaign handoffs in
`docs/recovery/evidence/natural_level4_bridge_escape_20261103`, and the loader
and screenshot routines in `tools/level1_original.py`. It replays the
1-to-2, 2-to-3 and 3-to-4 transitions. The Level 4 logic tick equals the
route tick minus 1,623. Only after independent acquisition does it compare
the observed rows with the frozen digest fixture. Inspect `observed-rows.json`
and `capture.json` in the private output; require status `match`, restored
hooks and a terminal child. Its private DS ZIPs cover at most 100 frames each;
it does not attempt to reproduce the historical single-ZIP failure.

Run `ctest --test-dir build -R natural_level4_far_span --output-on-failure`.
The replay uses dummy audio and video, copies game assets to a temporary
directory, and retains the trace and child log only on failure.
