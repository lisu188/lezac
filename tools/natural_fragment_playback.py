"""Natural two-player fragment playback against the original DOS observations."""
import argparse
from collections import Counter
import filecmp
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile

import level1_fidelity as fidelity
import natural_level5_entry as campaign

require = fidelity.require
ROUTE = campaign.ROOT / 'tests/routes/two_player_handoff.route'
ROUTE_SHA = '7e7da09b41929384dd5caed985819184c036e086bebccdddbb686d381d7d8f46'
EVENTS_SHA = '15ccfdb088639a6bca1f8f720494c963d3b0419e7aa660060b532873437a885d'
MAP_SHA = '7c2eef3834831caee35794e7675cf505320e1bb2988fbc2fafe0bfa0d59adc30'
RGB_SHA = 'b1c8e0a35b38ca30bc987998d3e7fd08c2af5e286b1a0247887205da5ce561e5'
EVENTS = 'fragment_playback.jsonl'
PLAY = (*range(4, 385), *range(731, 933))
LOAD, ADVANCE, SELECTED, STAMPED, REMOVED, LANDING, RESTART, MOVE = range(8)


def check_events(raw):
    counts = Counter()
    ticks = set()
    restarts = fragile = 0
    active = None
    stamped = False
    for line in raw.splitlines():
        row = json.loads(line)
        require(isinstance(row, list) and len(row) == 16 and all(type(x) is int for x in row),
                'invalid fragment event')
        tick, frame, phase, slot, bound, cell, word, glyph, tile, below, map_word, _, _, vy, _, _ = row
        key = tick, slot, cell, word
        if phase == LOAD:
            require(active is None and 200 <= slot <= bound <= 1600, f'{key}: invalid live slot')
            active, stamped = key, False
            ticks.add(tick)
        require(active == key, f'{key}: missing load or mismatched record')
        if phase == STAMPED:
            require(tile == glyph, f'{key}: map stamp differs')
            stamped = True
            fragile += word > 0xffbc and 0x6b <= glyph < 0x70
        elif phase == REMOVED:
            require(tile == map_word == 0, f'{key}: both map planes must clear')
        elif phase == LANDING:
            require(below != 0 and vy > 60 and glyph > 0x66, f'{key}: invalid landing')
        elif phase == RESTART:
            require(((frame + slot) & 0xffff) % 6 > 2 and tile == glyph == 0x76,
                    f'{key}: landing did not stamp the initial glyph')
            restarts += stamped
        if phase in (REMOVED, MOVE):
            active = None
        counts[phase] += 1
    require(active is None and len(ticks) == 234 and (restarts, fragile) == (4, 2),
            'fragment playback witnesses differ')
    require(counts == {LOAD: 5322, ADVANCE: 34, SELECTED: 34, STAMPED: 34,
                       REMOVED: 8, LANDING: 14, RESTART: 12, MOVE: 5314},
            'fragment playback phase totals differ')
    require(hashlib.sha256(raw).hexdigest() == EVENTS_SHA, 'ordered DOS fragment events differ')


def check_maps(path):
    digest = hashlib.sha256()
    expected = iter((tick, phase) for tick in PLAY for phase in ('present', 'post_update'))
    size = 0
    with path.open(encoding='ascii') as stream:
        header = fidelity.strict_json(next(stream))
        require(header['kind'] == 'header' and header['actor_storage_mode'] == 'production-owned'
                and header['legacy_actor_seed_adapter'] is False and header['capture_from_tick'] == 4
                and header['route_fnv1a64'] == fidelity.fnv1a64(ROUTE.read_bytes())
                and header['original_fidelity_claim'] is False, 'unexpected playback source')
        for line in stream:
            row = fidelity.strict_json(line)
            if row['kind'] == 'complete':
                require(row['ticks'] == 932 and row['frames'] == 929 and row['retained_checkpoints'] == 3370
                        and not stream.read(1), 'incomplete replay or trailing checkpoints')
                break
            tick, phase = row['tick'], row['phase']
            if 384 < tick < 731 or phase not in ('present', 'post_update'):
                continue
            require(next(expected, None) == (tick, phase), f'{tick} {phase}: unexpected map boundary')
            state = row['state']
            tiles, words = bytes.fromhex(state['tiles_hex']), bytes.fromhex(state['words_hex'])
            cells = 1980 if tick <= 384 else 5300
            require(len(tiles) == cells and len(words) == cells * 2, f'{tick}: map sizes differ')
            digest.update(struct.pack('<IBBHIHHH', tick, phase == 'post_update', state['level'],
                                      state['logic_tick'], state['random_seed'], len(state['flames']),
                                      len(state['debris']), len(state['collapse'])))
            digest.update(tiles)
            digest.update(words)
            size += len(tiles) + len(words)
        else:
            raise fidelity.EvidenceError('missing completion record')
    require(next(expected, None) is None and size == 10949880 and digest.hexdigest() == MAP_SHA,
            'DOS map, live queue counts, gameplay clock or RNG differ')


def compare(control, observed):
    names = {path.name for path in control.iterdir()}
    require(EVENTS not in names and {path.name for path in observed.iterdir()} == names | {EVENTS},
            'unexpected fragment trace files')
    check_events((observed / EVENTS).read_bytes())
    for name in sorted(names):
        require(filecmp.cmp(control / name, observed / name, shallow=False),
                f'observing fragment playback changed {name}')
    check_maps(control / 'trace.jsonl')
    # Only the two ReadKey presentations align during the results and intro waits.
    frames = hashlib.sha256()
    for tick in (*range(4, 385), 660, 730, *range(731, 933)):
        frames.update(fidelity.read_ppm(control / f'frame_{tick:06d}.ppm'))
    require(frames.hexdigest() == RGB_SHA, 'DOS two-player frames differ')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out.resolve()) as temp:
        case = Path(temp)
        campaign.run_pinned_route(args.exe, case, ROUTE, ROUTE_SHA, first=4, campaign=True)
        require(fidelity.sha256(case / 'route.txt') == ROUTE_SHA, 'two-player route changed')
        observed = case / 'observed'
        subprocess.run([str(args.exe.resolve(strict=True)), '--replay-fragment-scout',
                        str(case / 'route.txt'), str(observed), '4'],
                       cwd=case / 'assets', check=True, timeout=180,
                       env=dict(os.environ, SDL_AUDIODRIVER='dummy', SDL_VIDEODRIVER='dummy',
                                LEZAC_LOAD_JSON_ASSETS='0', LEZAC_LOAD_ORIGINAL_ASSETS='1'))
        compare(case / 'run', observed)
    print('natural_fragment_playback=ok visits=5322 events=10772 stamps=34 landing_writes=12 '
          'restarts=4 fragile_terminals=2 removals=8 map_bytes=10949880 frames=585 observer_neutral=1 '
          'whole_game_claim=0')


if __name__ == '__main__':
    main()
