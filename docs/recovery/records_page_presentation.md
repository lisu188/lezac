# Original Records Page

## Recovered Contract

`LEZAC.EXE` SHA-256 is
`7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`.
Addresses are CS offsets; add `0x770` for file offsets.

The records routine at `20AC` calls the procedural background at `01FC`,
then draws `punteggi migliori` (literal `2095`) at y=10. Seven record lines
start at y=72 with pitch 11. Each line is one centered Pascal name followed
by four spaces and a signed 32-bit decimal score. All text uses 9-pixel cells,
the small font, color 10 and shadow 6. These indices retain the title-screen
palette, not BOMPAL's gameplay colors. No rank, level, extra branding, overlay,
or back hint is present. The title is unconditional in this routine.

The original contiguous font mapping displays stored `:` padding as dots.
The Pascal length, not the full eight-byte storage capacity, controls the
visible name. `2160` performs a blocking ReadKey and returns to the menu;
the acknowledgement must not dispatch a new-game or another menu command.

## Original Observations

Two isolated, silent DOSBox runs entered records from the settled main menu.
One used the shipped record file unchanged; the other used a declared file
fixture with lengths `8,1,0,2,3,4,7` and nonblank hidden tails. Neither run
wrote process memory or seeded gameplay, code, RNG, clock, or heap state.
Eight retained 1-MiB RAM snapshots independently preserve all 43,552 relocated
code bytes. All 80 typing PNGs and eight boundary PNGs are hash-verified.
After Return, both full frames exactly equal their initial settled main menu.
Canonical original files remain unchanged. RAM reads were not atomic.

`tests/fixtures/records_page_original.json` pins both producers/reports,
record inputs and complete 320x200 RGB oracles. Background h/v inputs and
seven colors are inferred from unoccluded background pixels, not injected
into the original. The regression compares every final pixel, including all
text, without masks, cropping, resampling, or tolerated differences.

## Port Integration

`Record::nameLength` occupies existing padding on the tested GCC and MSVC
layouts; compile-time checks preserve size, alignment and every prior field
offset. Current repository consumers do not use positional Record aggregate
initializers. This is not a cross-toolchain ABI guarantee.

Raw decoding uses only the declared length for decoded metadata, preserves
eight opaque storage bytes, and sets unknown port-only level metadata to 0.
JSON gains optional `name_length` (legacy default 8), while existing `level`
values remain supported. Raw and JSON saves retain the explicit length and
all eight storage bytes. Lengths above 8 fail closed; matching unsafe original
behavior for malformed records is not claimed.

Every port records-page entry prepares one frozen background through the
existing eight-draw pattern generator. Redrawing does not consume RNG. The
full-App menu regression checks eight entry draws and zero redraw draws.
The component test covers both port language settings, 40 domain keys,
short/zero names, exact raw/JSON round trips, and existing field layout.
Original Game Over and record-save component regressions remain required.

## Interactive Records and Return

A separate silent DOSBox run (normal core, 6000 fixed cycles, no scaler)
used the shipped RECS.DAT (SHA-256
`27197ebb56fb339e4d41baf6ad5282cd79bb66b642c81ae406e607a263c80eb8`).
It observed the random state `691142948` after startup, without setting it,
and a calibrated character delay of 81 ms. The main-menu capture session
observed the typing and fade delay calls at `1611` and `0480`, followed by
settled waits. These were instrumented samples, not real-time video.

- From the Italian menu, R then Return at the wait left RNG `3949224476`.
- After L, R then Escape at the English wait left RNG `3156472852`.
- A third R in English left RNG `864065292`. Escape during heading step 5
  and Return during step 6 of the second score each suppressed 17 later
  delays of that line only. The final 1 acknowledged the page without
  starting a game. No redraw or returning title advanced the RNG.

The calls to `146A` at `20DC` and `2153` each poll after a delay. A skip
does not interrupt the current delay or escape the whole page. After the
extra read at `2160`, the menu caller at `244B` goes back through `23A8`:
64 fade steps (22 ms each), then title text and the next choice wait.
The earlier settled frames alone did not establish this transition.

`records_typing_original` drives all three visits in one GameSession across
clock wrap. It compares nine ordered RGB streams against DOS SHA-256 values
in `tools/check_information.py`: 518 records samples, 192 fade steps and 471
title samples, including the waits. The skip case excludes the 34 zero-delay
writes as separate display intervals. A supplementary comparison checked
those writes against the corresponding unskipped renders at the same seed.
The private capture manifest and compressed DS/RGB archive have SHA-256
`f5ea90e2e54d185c30cd1c8b47927499dd36ec473232558ce701427d18be6df2`
and `1a839826f767a2ff38945afd7bd3dd55ed25b4f353019ca64993a6576647c93d`.

## Settled Controller Regression

The noninteractive controller keeps its immediate settled return. It does
not drive LevelFlow or model the timed R path used by the interactive game.

`records_return_unit` covers 1,920 controller cases across two languages, forty
acknowledgement keys, four clock boundaries, three prior title states and both
immediate player choices. The acknowledgement must not execute a menu command;
the following choice must start a game immediately. Language changes must still
restart their existing title presentation. This is controller coverage, not an
original capture of every key or clock combination.

Both records and name-entry pixel regressions allocate exclusive per-run output
directories. Their permanent repeat checks compare complete RGB payloads and
retain saved records plus losslessly compressed PPMs. A successful retry must
leave first-run evidence unchanged. No original fixture is regenerated, replaced,
cropped or masked by these checks.

## Evidence Boundaries

The seeded comparison exercises the menu reached with R and the shipped
scores. It does not show that an unseeded run will choose the same background.
The shorter names and signed scores have separate model and settled-image
coverage. Other skip timings, physical keyboard behavior, post-name-entry
transitions, end-of-run record ordering, audio and whole-game parity do not
follow from these menu observations.
