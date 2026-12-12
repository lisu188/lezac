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
each settled score. It verifies the final level's actor and objective transitions,
the phase and input order, and a single SHA-256 over 2046 consecutive 320 by 200
RGB frames including 353 result-screen frames. The baseline was reproduced by
the unmodified Linux and native Windows builds.

This is a **C++ regression**, not an original-game oracle. A passing run does
not prove matching DOS behavior, real-time pacing, physical keyboard behavior,
audio parity, or any interaction after the final score. Do not refresh the
baseline to conceal differences from an independently captured original.
