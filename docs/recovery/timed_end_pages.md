# Timed end pages

The original uses the same text routine for Game Over (1B83), the two
victory lines (1BA5, 1BC1), the localized heading (1BF1) and each positive
score (1CE8). Each call receives DS:78CE from [startup](live_startup_timing.md).
Drawing happens before the delay at 1611. A key checked at 1619 zeroes
only the current call's remaining delays at 1622. The next line is timed
again. A separate ReadKey at 1CF8 owns entry to the [record queue](end_run_record_flow.md).

The interactive session now starts the same timed page on Escape, loss
of the final reserve or victory. Escape still keeps the level map. The
first returning key during a delay takes effect at its end. Repeated renders
do not spend additional random draws. Non-interactive settled frame probes
can still render the complete page without a live clock.

## Direct Game Over observations

Three silent direct launches of the supplied LEZAC.EXE in DOSBox 0.74-3
(normal core, 6000 cycles, no resident) used the original assets in a
private directory. A host observer recorded the pre-pattern seed at 1B23
and the state after the eight random draws. It did not write guest memory.
At the settled menu select one player, acknowledge the fully typed intro,
then press Escape after five visits to 7903. For English, toggle language
first. In the skip run send Return during title step five. In all runs
acknowledge separately after 1CF8. The observer verified 43,552 relocated
code bytes at each of 103 recorded screens. The captured delay was 81 ms.

| Run | Before | After | Title delays | Heading delays | Wait |
| --- | ---: | ---: | ---: | ---: | ---: |
| Italian | 2875940510 | 1920830550 | 14 | 21 | 1 |
| English | 4013598320 | 3127305704 | 14 | 16 | 1 |
| Italian, skip | 1626702471 | 3972315423 | 5 | 21 | 1 |

In the skip trace step five started at PIC tick 22255. The next nine
writes at 22336..22342 had zero delay, then the heading began at 22342.
The regression compares the **94 timed or waiting images**, not the
intermediate writes without delays. Each image expands the captured VGA
indices through the captured six-bit DAC using (v << 2) | (v >> 4).
The checker hashes concatenated 320x200 RGB bytes, in order, without headers,
masks or cropping. The ending RNG states are asserted separately.

Run `ctest --test-dir build -R '^(end_text_original|gameplay_owned_fixture_api|end_screen_original|natural_final_score_original)$' --output-on-failure`
with dummy SDL audio and video. The GameSession test supplies the original
pre-pattern seed, language and calibrated word; it is not a continuous
original campaign. The final millisecond at 82 ms, timer wrap, record
qualification and both end reasons have separate constructed tests.
See [earned victory](natural_final_score.md) for the independent Level 7
campaign comparison. These tests do not establish cycle-exact timing,
rapid multi-key delivery, record-prompt animation or whole-game parity.

## Interactive return through 77C2

Escape calls `1B14` at `82BB`; `82BE` jumps to `77C2` after the end
page and any record prompts return. The menu call goes through `2361`.
Without the victory flag at `2393`, `23A8` starts the full title sequence:
64 fade steps, then the localized caption and the next choice wait.
The final acknowledgement does not double as a title skip or a new game.
This is distinct from the settled [controller fixtures](end_run_record_flow.md).

A separate instrumented session used the original assets including the
shipped RECS.DAT, silent DOSBox (normal core, 6000 fixed cycles, no scaler)
and the menu observer at `1611` and `0480`. It read the natural startup
seed `992018743` and 81 ms character delay. No score, clock or seed was set.
Select a game, wait for the full Level 1 caption, press Return, then Escape
after the first gameplay updates. The three visits in order were:

| Language / players | After intro pattern | Before Escape | After end pattern | End acknowledgement |
| --- | ---: | ---: | ---: | --- |
| Italian / 1 | 3372974543 | 4256001801 | 2790343009 | Return |
| English / 2 after L | 2858571961 | 3061158723 | 466934363 | Escape |
| English / 1 | 2396737139 | 3036544205 | 3093098149 | 1 |

The last visit used Escape on Game Over step 5 and Return on score heading
step 6. Nine and ten subsequent writes had zero delay. The extra 1 at the
wait returned to the title. No original save changed. The capture gates were
restored and the owned process exited. Private manifest and compressed
DS/RGB archive SHA-256:
`348eb0f7f328c3c2affd7c74b323e5a327df86e3b9ac0396c7e4a0049a4eceb3`,
`c077ca218c759085373851c27e842f432537ac076ebb9772b3bfd2e74c8c3a9d`.

`game_over_return_original` compares 12 ordered full RGB streams across one
GameSession and clock wrap: 84 Level 1 caption samples, 79 Game Over samples,
192 fade steps and 471 title samples, including the blocking waits. It starts
from one observed seed, checks the 8 + 390 + 8 draws on each visit and
does not reset the RNG between visits. A separate unskipped render comparison
checked the 19 instantaneous writes. The replay omits the intervening live
gameplay ticks; the original states at the sampled boundaries match without
them. This is presentation evidence, not proof of gameplay or wall-clock
alignment. Record saves and the victory information pages have separate tests.

## Return after the last prompt

A supplementary silent DOSBox session used the same route in Italian with
one player and the isolated `record_entry_negative-cutoff-fixture.dat`
(SHA-256 `514b9b0d2e2472a4e6988c1921e55a3ccf9d021d94f4ac078224654e5ce3fa4b`)
instead of the shipped record table. Both zero scores qualify. At the
first field enter Escape, 1, A, Space, B, Backspace, C, Return. At the
second enter Z, Return. The original resumed at fade factor 0 after the
second commit, not between prompts. The executable and original RECS.DAT
in the checkout did not change.

An independent GameSession replay from the observed startup seed `238813702`
matched the 483 sampled frames (32 intro, 36 ending, 192 prompts and edits,
64 fade and 159 title) and both 92-byte saves. It uses the same presentation
boundaries and gameplay limitation as above. The existing `record_prompt_original`
regression additionally checks the title clock after its second save; the
483-image run was a private cross-check, not an extra permanent fixture.
Private manifest and compressed DS/RGB archive SHA-256:
`247987be3937021bbc424562012bdee153639517684b0910f32a1135837c2054`,
`9718a2c613d67fa6cb271ac8aa16b2f00d35c47a75bd51d2d50cd70b22ff26c7`.

## SHA-256 identities

- Original: `7579255148c2cb540b26f70dc8181c50b218b6808d8fa5208c832391bafa53ec`
- Private observer: `1696af1722d20ab4a929c4b51c4ca54e037bdff29e8c43709992fe4d3bd425a3`
- Capture driver: `e00c9f5a87b81498a8dd7988e552796bfa1f43b20448dc3d3f125e2ab1a97866`

Private event log and raw capture stream pairs in table order:

```text
6da248fd13d16ce418bc1521142c01790b2c1b4de0318639b39f1873bb5d691d 19696b665beb9f6c66f48ddf424ba3370dfcabd4cb0eb3114c8ec263b8243d2a
2ecd774228acd03bcb17dee12ac252145a280e187d7f36f43355a1709b79708e d720eaae97aeafa484cf0df7f95078a440613d5782080cf41a6d34329917e779
b1d7f9959a5aba40233624ca89bf03d830bd77a669b7f09fdbc8cbb6917e46e3 41a05a90e35a73427a3f9fc78a25a19c27ba3a4304eb3d325e9eb8d85a63ea49
```
