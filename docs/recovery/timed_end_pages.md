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
