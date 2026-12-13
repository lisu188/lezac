"""Replay the earned Level 7 ending and check 220 original DOS presentation boundaries."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import natural_campaign_clear as clear
import natural_level5_entry as campaign
from level1_fidelity import (fnv1a64, read_ppm, read_route, require, safe_file,
                             sha256, strict_json, validate_state)

FIRST, VICTORY, MENU, RESTART, PLAY, LAST = 23812, 24166, 24350, 24353, 24413, 24416
ROUTE_SHA = '3d8b838c4edf4a6e1ca110f1f4e6c6bc16883df536126ec8810c40173924c2c6'
# Counts, concatenated 320x200 RGB, then tick/RNG/score/phase/18 digit offsets.
# See docs/recovery/natural_final_score.md for the independent DOS projection.
DOS = {
    'results-typing': (87,
        '066115c1a594c7ca10c556329c3b5e5f89dafe88a4352dd31e989fe26fb869fc',
        '808ac8e41bbda02c2ad2916b60bc72ad3e8c53ccf8bbabb79ae07ca9692c3007'),
    'reels': (41,
        'cb047f88aa20e3d292b3e746f615f598c6662b9d578e6d98c8fb30723cd427ee',
        '3679958e83f54e0dc83ce29aa6ed1482997f73450359fbbae8f3bb1c3b0ffdd1'),
    'results-ready': (1,
        'b30363a58d2505473ff9e869a8fc59b5870cf7dbeb96ea9c684b965eecc4f847',
        '4ad2a52890ec7b42a140fc4c55a3a04e8eb0c3cd032f68a7001737c7c47db05b'),
    'victory-typing': (90,
        '0da71ff11e19ed99906da50712e3f504b37708518c84ceff19042ae0d5ecb57f',
        '2c3e9d7990850b069873c96c7e54cb72a9b849d52f4fa17fc0f6381ca21c728e'),
    'victory-ready': (1,
        '8aa518c374219560219294e3ebd771d19031e0eb7d2da7432dfba7e3ce31ce6a',
        '71d71a5ccc301ca7546dcfbdc157e08b91b4b3f4e581cdecc5e27fd75c529cd7'),
}


def run_case(exe, case):
    data = clear.ROUTE.read_bytes()
    require(hashlib.sha256(data).hexdigest() == clear.ROUTE_SHA and data.endswith(b'end\n'),
            'campaign input differs')
    extended = case / 'ending.route'
    extended.write_bytes(data[:-4].replace(b'ticks 24165\n', b'ticks 24416\n') +
                         b'event 24165 down return\nevent 24166 up return\n'
                         b'event 24349 down return\nevent 24350 up return\n'
                         b'event 24352 down 1\nevent 24353 up 1\n'
                         # 24410 is inside the 31-step Italian trail. It skips typing;
                         # the separate ReadKey at 2C72 still needs a second Return.
                         b'event 24410 down return\nevent 24411 up return\n'
                         b'event 24412 down return\nevent 24413 up return\nend\n')
    campaign.run_pinned_route(exe, case, extended, ROUTE_SHA, first=FIRST, campaign=True)


def check_group(run, name, rows):
    count, rgb_sha, state_sha = DOS[name]
    require(len(rows) == count, f'{name}: observation count differs')
    pixels = hashlib.sha256()
    states = hashlib.sha256()
    for row in rows:
        state = row['state']
        score = state['players'][0]['hud_score']
        require(state['level'] == 7 and state['player_count'] == 1 and
                state['players'][0]['score'] == score[0], f'{name}: score owner differs')
        states.update(struct.pack('<IIIB18H', state['logic_tick'], state['random_seed'], *score))
        pixels.update(read_ppm(safe_file(run, row['frame'])))
    require(pixels.hexdigest() == rgb_sha, f'{name}: original RGB differs')
    require(states.hexdigest() == state_sha, f'{name}: original clock, RNG or score reels differ')


def check_reels(run):
    path = run / 'result_reels.jsonl'
    clear.check_results(path)
    first = sum(count for count, _ in clear.RESULTS[:-1])
    rows = []
    with path.open(encoding='ascii') as stream:
        next(stream)
        for index in range(first + DOS['reels'][0]):
            line = next(stream)
            if index < first:
                continue
            row = strict_json(line)
            require(row['frame'] == f'result_frame_{index:06d}.ppm', 'wrong score frame identity')
            rows.append(row)
    check_group(run, 'reels', rows)


def at_delay(start, milliseconds):
    # First presentation on or after the boundary, with the same integer clock
    # truncation as App::debugLevel1Replay. Do not select frames by similarity.
    target = (start - 1) * 40800 // 1000 + milliseconds
    return (target * 1000 + 40799) // 40800 + 1


def check_case(case):
    route = case / 'route.txt'
    require(sha256(route) == ROUTE_SHA, 'ending input differs')
    settings, events = read_route(route, campaign_start=FIRST)
    run = case / 'run'
    check_reels(run)
    frames = {}
    count = 0
    with (run / 'trace.jsonl').open(encoding='ascii') as stream:
        h = strict_json(next(stream))
        require(h['kind'] == 'header' and h['source'] == 'cpp' and h['ticks'] == settings['ticks'] == LAST
                and h['step_us'] == settings['step_us'] == 40800 and h['seed'] == settings['seed']
                and h['route_fnv1a64'] == fnv1a64(route.read_bytes()) and h['capture_from_tick'] == FIRST
                and h['actor_storage_mode'] == 'production-owned' and h['legacy_actor_seed_adapter'] is False
                and h['input_model'] == 'sdl-events-original-intro-wait-v1' and h['original_fidelity_claim'] is False,
                'ending trace header differs')
        for tick in range(FIRST, LAST + 1):
            gameplay = tick == FIRST or tick >= PLAY
            phases = ('input', 'present', 'after_nonplayers', 'post_update') if gameplay else (
                'input', 'present', 'post_update')
            for phase in phases:
                row = strict_json(next(stream))
                require(row['kind'] == 'checkpoint' and (row['tick'], row['phase']) == (tick, phase)
                        and row['events'] == events.get(tick - 1, []), f'{tick} {phase}: wrong boundary')
                count += 1
                if tick == FIRST and phase == 'post_update':
                    settled = row['state']
                    require(hashlib.sha256(bytes.fromhex(settled['tiles_hex'])).hexdigest() ==
                            '82df217cfd90c2a97d5ee036241ada35945b0e816e439ddbeff9ebee5915fc5d' and
                            hashlib.sha256(bytes.fromhex(settled['words_hex'])).hexdigest() ==
                            '6ee2ef91b08282375d0c54e961ad4eeffd6c695d29b9d2274c9df252237848c4',
                            'final Level 7 update differs from DOS')
                if phase != 'present':
                    continue
                require(row['frame'] == f'frame_{tick:06d}.ppm', f'{tick}: wrong frame identity')
                state = row['state']
                validate_state(state)
                player = state['players'][0]
                flow = state['flow']
                if tick < VICTORY:
                    require(state['level'] == 7 and flow[0] == 0 and flow[4] == int(tick > FIRST),
                            f'{tick}: expected Level 7 or results')
                elif tick < RESTART:
                    require(flow[:2] == [1, 6 if tick < MENU else 0] and
                            player['score'] == (152980 if tick < MENU else 0) and
                            state['level'] == 7 and state['logic_tick'] == 19929 and
                            player['health'][0] == 1 and state['progress'][1] == 172 and state['dimensions'] == [140, 52] and
                            state['tiles_hex'] == settled['tiles_hex'] and
                            state['words_hex'] == settled['words_hex'],
                            f'{tick}: victory, retained map or menu return differs')
                else:
                    require(state['level'] == 1 and state['dimensions'] == [60, 33] and
                            flow[0] == 0 and flow[3] == int(tick < PLAY) and player['score'] == 0 and
                            player['health'][:2] == [100, 2] and
                            (tick < PLAY or state['logic_tick'] == tick - PLAY + 1),
                            f'{tick}: new game did not restart from Level 1')
                frames[tick] = row
        footer = strict_json(next(stream))
        require(footer['kind'] == 'complete' and footer['ticks'] == LAST and
                footer['frames'] == len(frames) == LAST - FIRST + 1 and footer['retained_checkpoints'] == count
                and footer['events'] == sum(map(len, events.values())) and not stream.read(1),
                'ending trace footer differs')
    for name, start, delay in [('results-typing', FIRST, 500), ('victory-typing', VICTORY, 0)]:
        check_group(run, name, [frames[at_delay(start, delay + i * 81)] for i in range(DOS[name][0])])
    require(frames[VICTORY - 1]['state']['flow'][5] == 1, 'results not waiting for key')
    check_group(run, 'results-ready', [frames[VICTORY - 1]])
    check_group(run, 'victory-ready', [frames[MENU - 1]])
    return dict(original_boundaries=sum(row[0] for row in DOS.values()), score=152980,
                cpp_restart=True, timing_claim=False, whole_game_claim=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(campaign.replay_checked(args.exe, args.out, run_case, check_case), sort_keys=True))
