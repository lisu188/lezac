"""Two-player Level 1 to Level 2 handoff, compared to the supplied DOS game."""
import argparse
import hashlib
from pathlib import Path
import struct
import tempfile

import campaign_actor_backing as backing
import level1_fidelity as fidelity
import level1_original as original
import natural_level2
import natural_level5_entry as campaign

require = fidelity.require
ROUTE = campaign.ROOT / 'tests/routes/two_player_handoff.route'
ROUTE_SHA = '7e7da09b41929384dd5caed985819184c036e086bebccdddbb686d381d7d8f46'
FIRST, CLEAR, RESULTS, INTRO, LAST = 4, 384, 660, 730, 932
# Counter, unsplit dispatches, REP words and normal-core work (7A13..7A57).
RASTER_SHA = '5015ad343205064a6aad6adb1e4f40b595386de9de803fbab19b73572da95f95'
# Per interval: unmasked RGB, typed state, physical actor backing and live tables.
# The two native ReadKey boundaries are single samples, not fixed-rate gameplay.
EXPECTED = {
    'level1': (
        '47999f79ba1f8049d9d13ea01dd7bf4fa8373891e49a25ea8aeffc7155f0621a',
        'feb84800853b32bb74c2eeeae6714aa2f0c3f0892dee402750c58c976a750516',
        'ac1b15f1469d0d1fe5a0966dafc96937e38c61781eaca74e7b0c8c739b4cf683',
        'c46f0c0494895c2b4bfb60600de22f6e24edc666b986adecd5c2b2727dd63334',
    ),
    'results': (
        'dc7626f863c9caebf830db3ea0f9e65a2287b092b830f095107d84dabbcb226e',
        '4c3c226f3e96787b4402594a9c30bc9de498319f170be6701a1e98fa60d1c21c',
        '187d389b01fee885277eace950fea8b146ae79a8fa227288eb0ff51689938715',
        '041c28d825e861fe92bd3fdc857c1cf7c45701723631d61bd5b6db23294de08e',
    ),
    'intro': (
        '33b9e1075c19de83c37e0112f35b37b78941a539681c02be1279599ce264ce20',
        '126728540b690bc0b965f9aebe1a9d60e7be13bf1ac8f976e1071d628c0b2114',
        'efc3c25ce97d059560941cdfc2c4f509f70e25c892e9af5fd2d36a2770bb63b9',
        '8bfcf9c692c40bd3492b10611adb8134d6c7a680aba5c63877ab8eb56142ba3d',
    ),
    'level2': (
        'fe16a269ad3147ad3c8f1b522280edaa35162615107b91a4d5494ba54cf9e24a',
        '2faa34b67522333fff944d957e667a6b7ca56b8d7cade9464ad6ec97471f09e2',
        'a634216284cf3b1a4fd285c1e6d79155ca3e28c22a1c69a5a829bfb8afad20b6',
        'f1dd92c2a53fbaac6422ef3dfdb79ef763805250728f29fb937730f9c4fa80f3',
    ),
}


def check_case(route, run):
    require(fidelity.sha256(route) == ROUTE_SHA, 'two-player route changed')
    settings, events = fidelity.read_route(route, campaign_start=FIRST)
    route_hash = fidelity.fnv1a64(route.read_bytes())
    digests = {key: [hashlib.sha256() for _ in values] for key, values in EXPECTED.items()}
    frames = boundaries = checkpoints = 0
    raster = hashlib.sha256()
    draws = 0

    with (run / 'trace.jsonl').open(encoding='ascii') as main, \
            (run / 'actor_storage.jsonl').open(encoding='ascii') as storage:
        def pair():
            return fidelity.strict_json(main.readline()), fidelity.strict_json(storage.readline())

        header, actor_header = pair()
        for h in (header, actor_header):
            require(h['kind'] == 'header' and h['capture_from_tick'] == FIRST
                    and h['route_fnv1a64'] == route_hash and h['actor_storage_mode'] == 'production-owned'
                    and h['legacy_actor_seed_adapter'] is False and h['original_fidelity_claim'] is False,
                    'wrong replay source or storage mode')
        require(header['ticks'] == settings['ticks'] == LAST and header['input_model'] == 'sdl-events-original-intro-wait-v1'
                and actor_header['schema'] == 'lezac.actor-storage.scout.v1', 'wrong handoff protocol')
        for tick in range(FIRST, LAST + 1):
            playing = tick <= CLEAR or tick > INTRO
            phases = ('input', 'present', 'after_nonplayers', 'post_update') if playing else (
                'input', 'present', 'post_update')
            for phase in phases:
                row, slots = pair()
                for r in (row, slots):
                    require(r['kind'] == 'checkpoint' and (r['tick'], r['phase'], r['seq']) ==
                            (tick, phase, 10 + checkpoints), f'{tick} {phase}: phase order differs')
                checkpoints += 1
                if playing and phase == 'present':
                    work = row.get('raster_work')
                    require(isinstance(work, dict) and set(work) == {'dispatches', 'words', 'credits'}
                            and all(type(v) is int and 0 <= v <= 0xffffffff for v in work.values()),
                            f'{tick}: missing or invalid raster work')
                    draws += 1
                    raster.update(struct.pack('<IIII', draws, work['dispatches'], work['words'], work['credits']))
                else:
                    require('raster_work' not in row, f'{tick} {phase}: stale raster work')
                state = row['state']
                require(row['events'] == events.get(tick - 1, []) and state['player_count'] == 2
                        and state['level'] == (1 if tick <= RESULTS else 2), f'{tick}: controls or level differ')
                if playing:
                    if phase not in backing.PHASES:
                        continue
                    interval = 'level1' if tick <= CLEAR else 'level2'
                else:
                    if phase != 'present' or tick not in (RESULTS, INTRO):
                        continue
                    interval = 'results' if tick == RESULTS else 'intro'
                    require(state['flow'][5 if tick == RESULTS else 3] == 1, f'{tick}: missing wait')
                fidelity.validate_state(state)
                rgb, typed, physical, live = digests[interval]
                if phase == 'present':
                    require(row['frame'] == f'frame_{tick:06d}.ppm', f'{tick}: wrong frame')
                    rgb.update(fidelity.read_ppm(fidelity.safe_file(run, row['frame'])))
                    frames += 1
                projection = original.project_cpp(state, 2)
                projection['spawners'] = state['spawners']
                projection['fire'] = [p['waiting'][3] for p in state['players']]
                typed.update(original.json_bytes(projection))
                physical.update(backing.cpp_backing(slots))
                tables = natural_level2.cpp_tables(state)
                tables.update(flames=state['flames'], next_fragment=state['progress'][6],
                              damage_total=state['progress'][4])
                live.update(original.json_bytes(tables))
                require(slots['orders'] == [order for order, _ in backing.cpp_kinds(state)]
                        and slots['count'] == len(slots['orders']), f'{tick} {phase}: stale actor bindings')
                boundaries += 1
        for footer in pair():
            require(footer['kind'] == 'complete' and footer['retained_checkpoints'] == checkpoints,
                    'incomplete handoff trace')
        require(not main.read() and not storage.read(), 'unexpected trailing samples')
    require((frames, boundaries) == (585, 1168), 'wrong handoff observation counts')
    require(draws == 583 and raster.hexdigest() == RASTER_SHA, 'DOS raster work differs')
    differences = [f'{key} {field}' for key, group in digests.items()
                   for field, digest, expected in zip(('RGB', 'state', 'storage', 'live tables'),
                                                      group, EXPECTED[key], strict=True)
                   if digest.hexdigest() != expected]
    require(not differences, 'DOS handoff differs: ' + ', '.join(differences))
    return frames, boundaries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out.resolve()) as temp:
        case = Path(temp)
        campaign.run_pinned_route(args.exe, case, ROUTE, ROUTE_SHA, first=FIRST, campaign=True)
        frames, states = check_case(case / 'route.txt', case / 'run')
        print(f'two_player_handoff=ok frames={frames} states={states} waits=2 whole_game_claim=0')


if __name__ == '__main__':
    main()
