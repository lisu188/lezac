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

Run `ctest --test-dir build -R natural_level4_far_span --output-on-failure`.
The replay uses dummy audio and video, copies game assets to a temporary
directory, and retains the trace and child log only on failure.
