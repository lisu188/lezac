# Original Record Entry

## Original Evidence

The original executable is SHA-256
`7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`.
CS addresses below become file offsets by adding `0x770`.

A silent DOSBox run used an isolated copy of all 14 shipped assets. Only its
record file was replaced: seven signed scores of -1, length eight, and
`below:::`. Normal level-one startup and gameplay produced score zero, followed
by Escape, Game Over, and Return. No process memory writes, instruction patches,
gameplay state seeds, clock/RNG/heap seeds or process pauses were used.

Player one entered `a`, Space, `b`, Backspace, `c`, Return. Player two's prompt
then appeared despite one-player mode; `z`, Return returned to the initial
main-menu pixels. Saved tables are committed as complete 92-byte fixtures.
The saved names are `a c:::::` and `z:::::::`: entered spaces are not colons.
Backspace restored the complete prior `a ` frame.

The producer initially expected `a:c:::::` and therefore reported failure.
Its report and diagnostics remain unchanged. The independent regrade checks
all 13 complete 1 MiB RAM snapshots, their relocated 43,552 code bytes per
sample, screenshots, 40 cursor-burst PNGs, canonical asset pins, and three
complete record tables. `record_entry_original.json` records the original
failure, report hash, independent result and fixture hashes. All 40 cursor
frames have identical pixels. RAM and image reads were not atomic.

## Recovered Presentation

`1845..1AD6` generates a new procedural background and requests sound
`0078/p11`. It scans records backward, passing only scores strictly below the
new signed score; equal scores retain their earlier position.

The four Italian strings are unconditional, including when English is selected.
They use the small font with eleven-pixel cells, color 31, shadow 25, and
Y positions 10, 21, 32 and 43. They show the player, insertion rank, record
congratulation and name prompt, not a level or final-score label.

`1962` frames a fixed field at (122,58), size 76x13, border color 7 and fill 8.
`197E` draws eight padded characters at (124,60), nine-pixel cells, foreground
77 and shadow 55 at offset (+1,+1). Raw `:` padding uses the period glyph.
There is no separately painted active-slot highlight. Text edits clear the
affected cell before repainting. Each entry background consumes eight shared
RNG calls; redraws and edits consume none.

The input loop uppercases a key for the letter/space check, then lowercases
accepted input. It accepts at most eight characters. Backspace resets the
previous slot to `:`. Only Return leaves the loop; Escape, digits and other
keys are ignored. Accepted characters additionally request `0000` at priority
`new cursor position` through the sound priority latch.

## Regression Scope

The production renderer is compared against eight complete original 320x200
RGB frames, in both language settings: 1,024,000 pixels, no masks, no tolerated
differences. Background parameters are inferred from unobscured original
pixels; this is not naturally aligned RNG replay. Input tests exercise the
production UI controller's ignored keys, space, cap, backspace, Escape,
Return and one background preparation. Codec reconstruction compares both
complete saved tables, 184 bytes, and preserves literal spaces through JSON.
It deliberately does not claim the original zero-score queue was replayed.

The new font-face override is internal presentation state. Default behavior
for previously recovered Game Over and records pages is retained and checked
against their existing complete RGB fixtures. CI runs the actual App's existing
name-entry, cursor and repeat diagnostics early on both platforms, in addition
to the new component pixel test, and retains frames on failure.

## Interactive Prompt Timing

Two additional silent DOSBox 0.74-3 runs (normal core, fixed 6000 cycles,
no frameskip) used private copies with the same seven -1 records. Select
one player, Return at the introduction, Escape after at least five gameplay
updates and Return at the Game Over wait. The English case selected L before
1 and typed X during step 5 of Player 1's first line. Neither run patched
guest code or injected scores, RNG, clock or game state. Both players
qualified with score zero. At each field wait (`1998`), send one key:
Escape, 1, a, Space, b, Backspace, c, Return; then z, Return for Player 2.
Both saves in both runs match the earlier 92-byte originals.

The host recorded the pre-delay VGA indices and six-bit DAC at `1611`,
the end of the last line at `195C` and every input wait at `1998`.
At all 388 observations, the 43,552 bytes at the relocated code segment
matched the executable after applying its MZ relocations. The two
pre-field observations per run duplicate the last typing frames. Exclude
those and zero-delay instructions from the ordered RGB comparison.
Expand each channel using `(v << 2) | (v >> 4)`; compare 320x200 RGB24
in row-major order. Full guest snapshots remain private.

- Italian, 82 ms: RNG 1822206929 -> 3207468329 -> 4008960897.
  Event log SHA-256 `70ca266e9152bf8c6b86701720858d35290fdf0255b999ae162cce8ac2ec254d`.
  Capture stream SHA-256 `8a3e6204e7979cc746cc78bf71250805cd2c648a1fd5fd0fc8fca889a82d6c00`.
  192 ordered RGB images: SHA-256 `daef49b936f6e8d11c82ec7b9cdab3cb5c02692e4462d7640094539579b61cb3`.
- English with skip, 81 ms: RNG 1376245914 -> 1669885650 -> 264441354.
  Event log SHA-256 `c36b7aaec97f12e901b5283abdcad1395fbaf6714f6c4543841be43a9e31ec1e`.
  Capture stream SHA-256 `cb9e93c9f0a1e74e381a92a7d80333f135778cf4b3faf8c6e3c1432ff338d0be`.
  181 ordered RGB images: SHA-256 `756a5d83e734c609187b8368070921eb3a2f127fd84c157d7d1ea610eab41856`.

Calls returning to `18E9`, `1924`, `1940`, `195C` take 16, 28, 20
and 27 steps. The early key at `1622` zeroed only steps 6..16 of the
first call. Only after the last delay is the name field visible. At
`165A`, each run requested the following cursor/selector pairs, in order:
`0078/11, 0000/2, 0000/3, 0000/4, 0000/4, 0008/11, 0078/11, 0000/2, 0008/11`.
These are requests, not guaranteed accepted or audible sounds.

`record_prompt_original` drives the production C++ session from Escape,
supplying the observed RNG only at the first prompt and the observed
character delay. Both prompts, edits and saves run in sequence without
reseeding. The test checks ordered RGB, RNG, request counts and last pair
per key, and both files. `buffered_menu_repeat_dummy` separately exercises
SDL modifiers, repeats across all four lines, and the eight-character
limit. These are event-boundary comparisons, not continuous VGA scanout,
physical input, or proof of host timing equivalence.

## Remaining Fidelity Work

The acknowledgement, both-score-slot processing, signed cutoff/insertion,
zero-score pending ownership and direct Main return are now exercised through
the production controller and record store; see `end_run_record_flow.md`.
Arbitrary key queues, exact host cadence and speaker playback remain open.
The old zero-cutoff equality observation reached unsafe rank eight and wrote
beyond the seven-entry original table; that failure is retained and is not
reproduced as unsafe host memory access. Full application CI, external review,
dependency delivery, sound/runtime fidelity and whole-game completion remain
separate gates. Broad completion and fidelity flags remain false.
