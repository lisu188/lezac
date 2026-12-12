# Natural seven-level C++ campaign

Run the release application through all seven levels with SDL keyboard events:

```sh
ctest --test-dir build --output-on-failure -R '^natural_campaign_clear_cpp$'
```

The [route](../../tests/fixtures/natural_campaign_clear.route) starts a one-player game
from the menu. It does not load a save, seed a boss encounter, grant inventory,
select a later level or restore a captured state. The replay starts at tick 1;
22120 only limits when full frames and state records begin to be retained.
Audio and video use dummy SDL drivers. Allow about 1 GiB of temporary space.

| C++ tick | Event |
| --- | --- |
| 20421 | A pickup in the lower room grants the fourth inventory type. |
| 20993 | Level 6 destruction crosses the required 1090 cells. |
| 21003 | The HUD registers both Level 6 objectives. |
| 21389 | The last collapse retires with 1495 credits and two health. |
| 22120 | Level 7 starts with a head and six linked actors. |
| 23547 | All seven change to debris. |
| 23666 | The last boss debris retires. |
| 23758 | The player collects the required item above the eastern passage. |
| 23812 | The final results begin with one health and 172 destruction credits. |
| 24165 | The final settled score is 152980. |

The Level 6 timings above come from a separate overlapping C++ trace of this
input. The registered check requires all seven result sequences in order and
each settled score. It also checks the final level's actor transitions and
the phase and input order across 7831 checkpoints.

## Original Level 7 gameplay

The DOS observation used the supplied LEZAC.EXE in a temporary game directory
on a private 640 by 480 X display with dummy audio. The campaign observer
applied the route's gameplay events to the original key banks and handled
the six result/intro waits at their own boundaries. This is not a physical
keyboard or wall-clock timing test. No C++ state or actor seed went into DOS.
The host restored the observation hooks and confirmed child termination.

The first active Level 7 frame was 18237 (route tick 22120). Both versions
reached the final gate at frame 19929 (tick 23812): both objectives met,
no pending collapse, 172 destruction credits, one health and 151260 points.
This gameplay observation stops there. The 353 subsequent C++ frame payloads
(23813-24165) are checked separately, including the last HUD advance under
the results text. A [second DOS observation](natural_final_score.md) verifies
the final 152980 and 220 drawing and key-wait boundaries. Those events do
not correspond one-to-one with the fixed-rate C++ frames.

The [test](../../tools/natural_campaign_clear.py) hashes three DOS streams in
ascending tick order. It reads no private archives at test time.

- RGB: 1693 consecutive 320 by 200 RGB payloads, with no headers.
- Gameplay: 3386 samples, presentation then post-update. Each is the compact,
  key-sorted ASCII JSON object from the Level 7 handoff rows, without a newline.
  It includes frame, RNG, player position, velocity, fractions, health, inventory,
  score, objectives, flags, collapse count, level, dimensions, and SHA-256 of
  each of the tile and word planes. The port must report integral pixel positions.
- Storage: concatenate the same phases' 1612-byte records using
  [original_backing](../../tools/campaign_actor_backing.py), including players,
  inactive tails, visual and link rows, counts and shared result.

The Linux and native Windows releases matched these streams. This is one
ordinary single-player route, not a claim about all gameplay or audio.

## First differences

- At 22120 the first presentation has the loader's 6 in each segment's +2.
  The original kind-31 path at 1000:6362 resets it to 250. Behavior 5 at
  65A8..65B1 subtracts DS:78C2 bit zero, independently of prior state. The
  original contact paths at 63EA and 648B do not convert kind 31 to a pickup.
- At 22345-22511 the old HUD differed by 126 pixels on every frame. Sprite
  59 in PROVA.SPR matches the original 16 by 16 icon. BOMOMIMK.SPR is the
  wrong bank for this level. The previous C++ gameplay hash was not used
  to derive the new original reference.
- At 23548 the old link outputs froze. The original caller at 1000:7EBB
  checks DS:79F9, not the actor kinds. The links keep reading the rebased
  physical visual rows after conversion. The recovered 432A instruction loop
  agrees with all 1693 frames, including the last 265 after conversion.

Private capture fingerprints (SHA-256):

- Host: `9213fb131e11cb195bdff40c24513740ce497c5caf1cef1900ad1faad5c5026b`
- Metadata: `a9b29edca6795ffd43d5864f8dd6928dedcbdcd5b839f70bb24827f104bc5b82`
- Handoff rows: `3cf80f228503be9fa2cec25b847b5276a7215431b624b815e4d293f5411549d2`
- Compressed observation: `674e3c632ce30c3bbcc4d27eb1414374a5231bf7cd6ef7caf3a66784aa6810d7`
