# Inventory of Unevidenced Port Values

This is the list of values the port uses that the **original has not
established** — no byte citation, no capture, or an inference from a single
observation. It exists because this project's recurring failure mode has not
been missing functionality; it has been a green test suite that verifies the
port agrees with *itself*.

Two examples show why both measurements and their interpretation need review:

- A "measured" 41-tick small-bomb fuse, read from `DS:0x74A8` record offset
  `0x1B`. That table is the level-file monster **spawner** table and the byte is
  its cooldown; tick 437 was the level-1 spawner's third cooldown-zero. The
  `bomb_fuse` ctest pinned `fuse=41` — the port's own constant echoed back — and
  passed throughout. The actual actor countdown and all four constructors
  are now covered by the [bomb fuse capture](bomb_fuse_runtime_2026-09-05.md).
- Debris **saturation** at 100 was inferred from raw table bytes without
  checking whether those slots were live. The original does retire the
  record, clearing the map flag but leaving stale tail bytes at rest=100.
  The previous `debris_motion_live` assertion that such records must survive
  was therefore wrong. The bounded
  [rest-counter capture](debris_rest_runtime_2026-09-05.md) now checks the
  original live bound, map flags, compaction and counter edge cases.

Both were found by testing the assumptions behind the accepted evidence.
So the point of this file is not documentation — it is to make the set of
unproven values **machine-checked**, so nothing can quietly join it or slip out
of it. `tools/check_unevidenced_constants.py` (ctest `unevidenced_constants`)
requires every `UNEVIDENCED` / `UNRECOVERED` / `INFERRED` marker in
`src/app/app.cpp` to carry an `@unevidenced:<tag>` and to appear here, and
every entry here to still have its marker in the source. Recovering a value
means deleting the marker and the entry together, in the same change that adds
the evidence.

**A pin that echoes one of these values pins a mechanism, not a duration.**
That distinction should be stated wherever such a pin is registered.

## Entries

- `damage_cooldown_ticks` — `kDamageCooldownTicks = 18`. The invulnerability
  window after taking damage. No byte citation and no capture fixes it. Its
  wall-clock duration changed from ~0.30 s to ~0.73 s when the live loop was
  governed, because it is a tick count that was chosen under the old 60 fps
  pacing. Echoed by the `player_state2_death_fields` and
  `player_state2_return_active` pins.

- `bomb_direct_monster_damage` - legacy diagnostics still use weapon-sized
  damage from `monsterDamageForBomb`. Live `explode` no longer calls it:
  `flame_lifecycle_original` now verifies 520 continuous original states for
  all four weapons, with flame records, terrain, monster/player damage and
  RNG comparison. The remaining `monster_blast_damage` unit diagnostic
  exercises the obsolete helper, not production explosion damage. The live
  bomb/reward routes now use delayed flames, and a second 520-state original
  replay covers fatal conversion through corpse expiry and rewards. See
  `flame_lifecycle_runtime_2026-09-06.md` for scope and remaining gaps.

- `debris_shatter_dice_phase` — the port's `logicTick_` standing in for the
  original's `DS:78C2` in the landing-shatter dice `uint16_t(frame + slot) % 6 > 2`.
  The mechanism is byte-cited. The counters' broad phase equivalence across
  all game flows remains unproved, so an unobserved path may still shatter
  on a different tick. The [natural Level-2 phase witnesses](natural_debris_phase_20261103.md)
  now establish matching clocks throughout 500 retained native frames and
  four actual landings that distinguish current from previous counter phase.
  The [WORD-sum rollover fix](debris_shatter_wrap_20261103.md) establishes the
  arithmetic width independently; it does not close this counter-phase item.
  The [controlled live-frame phase regression](debris_frame_phase_20261103.md)
  now checks the App's real counter-before-debris ordering, including rollover.
  Its separate original counter/updater calls do not execute the intervening
  original frame work. A [two-player route](natural_fragment_playback.md)
  directly observes 14 eligible landings across Levels 1 and 2, including
  four restarts and two failed phase tests. The same [campaign phase
  audit](natural_fragment_playback.md#campaign-fragment-phases-on-levels-5-to-7)
  compares 187 landing tests and 110 restarts on Levels 5 to 7 by replaying
  original instructions from recorded inputs. This does not cover every
  game flow, so the entry remains open.

## Deliberately not listed

The former `corpse_sprite_non_kind1` entry is now covered by the
[full tile-damage capture](monster_tile_damage_runtime_2026-10-04.md): two
independent original runs include 96 actual fatal conversions across kinds
1..8, both velocity signs and zero velocity, with the complete actor and
visual descriptor bytes retained. The production replay matches every
conversion and sprite assignment. This establishes the table's runtime
consumption, not natural spawning or the subsequent corpse lifecycle.
The other inventory entries and the four broad OPEN recovery items remain.

Values that are byte-cited or capture-backed do not belong here even when they
look arbitrary — for example the `+0x40` gravity step, the `0x7b` debris
gravity gate, the 14-tick behaviour-4 retarget period, the `ai1 = 271` velocity
range, the phase-dependent 49/50-update normal corpse lifetime and retirement
at debris rest count 100 are all
established, and each has a diagnostic that would fail if it changed.

Initial bomb pixels equaling the player's cached pixels are also established
by the constructor call and all 16
[bomb motion traces](bomb_motion_runtime_2026-09-05.md). The former
`bomb_pixel_equals_player_pixel` entry was removed with that evidence.

The player's terminal velocity `0x07FF` is explicitly present in the
player-specific gravity branch at `1000:6743..6753`, independently of monster
gravity. The former `player_terminal_velocity` entry was removed with the
[player movement recovery](player_walk_runtime_2026-09-05.md). The value is
instruction-backed; the five movement traces do not reach terminal velocity.
