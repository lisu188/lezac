# Natural Level 4 clear and Level 5 entry

The route starts at the Level 1 menu and clears the first four levels in
sequence. In Level 4 it takes the tower portal, collects three objectives,
crosses to the west side, and places a Medium charge at the foot of the
remaining structure before retreating. It reaches 305 destruction credits at
tick 11295 and settles at 345. At the results boundary (11470) both original
completion flags are set and the collapse queue is empty. The player has
16 health, zero reserves and five Medium charges.

The original enters Level 5 at native frame 9847 with RNG 2963948926. The first
playable update is native frame 9848 (port route tick 12271); the player is at
(312, 264), has 57640 points, and still has the same health and Medium charges.
Level 5 itself is not cleared.

## What is compared

- The permanent test replays the full input prefix from the menu. It checks
  42, 34, 58 and 42 ordered score-reel samples for Levels 1-4 respectively
  (score, phase and RNG; not result-screen pixels).
- At ticks 12271-12278 it compares all eight 320x200 RGB presentations, both
  mapped states per frame and all 32 ordered C++ checkpoints. Mapped state
  includes the native counter, RNG, player motion and fractional carry, health,
  inventory, score, objective and destruction counters, and both map planes.
- Separately, the private Linux and Windows replays matched DOS across the
  181-frame Level 4 gate window, ticks 11290-11470. This window is **not**
  rechecked by the new CTest. Independent DOS runs produced identical gate
  observation rows (SHA-256
  `f5b3b038d0b936923e9849cf9563a30846cc6858a93d636cfcae8ab91220abd4`).
- The earlier capture stopped on its Level-4-only map guard at the Level 5
  intro. Its failure was retained. A fresh capture permitted the original
  110x62 Level 5 map, recorded eight playable frames, restored all observer
  hooks and confirmed child termination. The natural campaign does not load
  a gameplay save state; the original harness uses the existing seeded start,
  normalized control banks and menu/results acknowledgements. These results
  do not prove physical input, wall-clock timing, audio waveform parity or
  whole-game fidelity.

The public fixture contains an ordinary input route and a digest/field
projection, not RAM, original screenshots or game assets. The exporter
reconstructs the reference from the two pinned private original capture
artifacts, without reading any C++ observations. The first eight original DS
pairs are retained privately (compressed archive SHA-256
`289e23029fc4df492dc253eee93828c04d5848387023a1bdedf856c1739f8cc6`).

```sh
ctest --test-dir build --output-on-failure -R '^natural_level5_entry_(original|fixture)$'
```
