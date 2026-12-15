"""Check the earned ending and restart against 1,095 original DOS drawing boundaries."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import natural_campaign_clear as clear
import natural_level5_entry as campaign
from level1_fidelity import (fnv1a64, read_ppm, read_route, require, safe_file,
                             sha256, strict_json, validate_state)

FIRST, VICTORY, INFO, SECOND = 23812, 24166, 24350, 25060
MENU, RESTART, SKIP, PLAY, LAST = 25706, 26058, 26114, 26118, 26121
ROUTE_SHA = 'fb8f10120637bb17bd593c534389bcfcbed098d2352be55c0af232718680114c'
RESTART_SHA = 'c8fd6be7dbed991ba19e379729a6634c6b2335ecfc386b78ced02e88c380e70a'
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


# Post-victory draws: count, ordered RGB and <III clock, RNG and score.
RESTART_DOS = {
    'notice1': (357,
        '407094116a020b40d236b1180cb0a81c614df6ec014460125bc00f1c0bd48e7f',
        '0aa7b243bf7d9b75645c3d4609f3f61cbc1e3e57098e0d8046b5e00a8e2967a9'),
    'notice2': (325,
        'b95bd2a788b474f457268db0074990761ecfb01be5ab776d72ce5ce68a6e9b12',
        '94cdd1cce1a024c1d14eeb9304380f8a940c678716b4a96949fa0ef594b2e55a'),
    'title': (159,
        '148f99fd3d4775661e63eae908ec1f8481ed14f9e53661bbd2ba3f803b319e5f',
        '025aa9394b1d4d32d0391cc5af97fb800ffed05eebc1bbed56faeb168b3646f2'),
    'intro': (30,
        '683a5bfbc53019a9579cb1539b063f3e61e8e51fb16822f0cd9620121249e907',
        'e0eea07cceff1adacb2d6b9ca11752489f7c728929c39eb5571719602dbc7f0b'),
    'play': (4,
        '178d143c68f1bb0e213e029270e7ae14728cb33fda1c4adee74f362ca2d54466',
        '5b2c4965744b1036b4e7697bed9967389a9a1cd5b77df06369903a4226d8739e'),
}


def run_case(exe, case):
    data = clear.ROUTE.read_bytes()
    require(hashlib.sha256(data).hexdigest() == clear.ROUTE_SHA and data.endswith(b'end\n'),
            'campaign input differs')
    restart = case / 'restart'
    restart.mkdir()
    # Both replays earn the victory. Keep three common ticks across the two
    # windows rather than raising the scout's 2048-frame limit or loading a save.
    for target, first, last, digest in ((case, FIRST, INFO + 1, ROUTE_SHA),
                                         (restart, INFO - 1, LAST, RESTART_SHA)):
        extended = target / 'ending.route'
        events = bytearray()
        for tick, key in ((VICTORY, 'return'), (INFO, 'return'), (SECOND, 'return'),
                          (MENU, 'return'), (RESTART, '1'), (SKIP, 'return'), (PLAY, 'return')):
            if tick <= last:
                events.extend(f'event {tick-1} down {key}\nevent {tick} up {key}\n'.encode('ascii'))
        prefix = data[:-4].replace(b'ticks 24165\n', f'ticks {last}\n'.encode('ascii'))
        extended.write_bytes(prefix + events + b'end\n')
        campaign.run_pinned_route(exe, target, extended, digest, first=first, campaign=True)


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


def check_window(case, first, last, route_sha, settled=None):
    route = case / 'route.txt'
    require(sha256(route) == route_sha, 'ending input differs')
    settings, events = read_route(route, campaign_start=first)
    run = case / 'run'
    overlap = []
    frames = {}
    count = 0
    with (run / 'trace.jsonl').open(encoding='ascii') as stream:
        h = strict_json(next(stream))
        require(h['kind'] == 'header' and h['source'] == 'cpp' and h['ticks'] == settings['ticks'] == last
                and h['step_us'] == settings['step_us'] == 40800 and h['seed'] == settings['seed']
                and h['route_fnv1a64'] == fnv1a64(route.read_bytes()) and h['capture_from_tick'] == first
                and h['actor_storage_mode'] == 'production-owned' and h['legacy_actor_seed_adapter'] is False
                and h['input_model'] == 'sdl-events-original-intro-wait-v1' and h['original_fidelity_claim'] is False,
                'ending trace header differs')
        for tick in range(first, last + 1):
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
                if INFO - 1 <= tick <= INFO + 1:
                    overlap.append(row)
                if tick >= PLAY and phase in ('input', 'present', 'post_update'):
                    restarted = row['state']
                    p1 = restarted['players'][0]
                    require(restarted['level'] == 1 and restarted['player_count'] == 1 and
                            restarted['random_seed'] == 2493664624 and p1['score'] == 0 and
                            (p1['x'], p1['y'], p1['health'][0]) == (104, 168, 100) and
                            hashlib.sha256(bytes.fromhex(restarted['tiles_hex'])).hexdigest() ==
                            '5a2d123f67fc05150c541770f19a035e8ceda1a36f43ce1423fa90d11374c0f2' and
                            hashlib.sha256(bytes.fromhex(restarted['words_hex'])).hexdigest() ==
                            '6712e35b68639ad85ed0ab81d6b836b71300e635eedf826f94ef62535d29ba6b',
                            f'{tick} {phase}: original restart state differs')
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
                    page = 6 if tick < INFO else (1 if tick < MENU else 0)
                    seed = 1724225686 if tick < INFO else (2005915470 if tick < SECOND else 2853834502)
                    require(flow[:2] == [1, page] and state['random_seed'] == seed and
                            player['score'] == 152980 and state['player_count'] == 1 and
                            state['level'] == 7 and state['logic_tick'] == 19929 and
                            player['health'][0] == 1 and state['progress'][1] == 172 and state['dimensions'] == [140, 52] and
                            state['tiles_hex'] == settled['tiles_hex'] and
                            state['words_hex'] == settled['words_hex'],
                            f'{tick}: victory, retained map or menu return differs')
                else:
                    require(state['level'] == 1 and state['dimensions'] == [60, 33] and
                            flow[0] == 0 and flow[3] == int(tick < PLAY) and player['score'] == 0 and
                            player['health'][:2] == [100, 2] and
                            state['logic_tick'] == (0 if tick < PLAY else tick - PLAY + 1),
                            f'{tick}: new game did not restart from Level 1')
                frames[tick] = row
        footer = strict_json(next(stream))
        require(footer['kind'] == 'complete' and footer['ticks'] == last and
                footer['frames'] == len(frames) == last - first + 1 and footer['retained_checkpoints'] == count
                and footer['events'] == sum(map(len, events.values())) and not stream.read(1),
                'ending trace footer differs')
    return frames, settled, overlap


def check_restart(run, frames):
    # The skip arrives after step 29; steps 30 and 31 have zero DOS delay.
    # Only the settled ReadKey is separately visible after that skip.
    groups = {}
    for name, start, lead, wait in (('notice1', INFO, 0, SECOND - 1),
                                    ('notice2', SECOND, 0, MENU - 1),
                                    ('title', MENU, 1408, RESTART - 1),
                                    ('intro', RESTART, 0, PLAY - 1)):
        groups[name] = [at_delay(start, lead + i * 81) for i in range(RESTART_DOS[name][0] - 1)] + [wait]
    groups['play'] = range(PLAY, LAST + 1)
    for name, ticks in groups.items():
        count, rgb_sha, state_sha = RESTART_DOS[name]
        require(len(ticks) == count, f'{name}: wrong boundary count')
        pixels = hashlib.sha256()
        states = hashlib.sha256()
        for tick in ticks:
            row = frames[tick]
            state = row['state']
            pixels.update(read_ppm(safe_file(run, row['frame'])))
            states.update(struct.pack('<III', state['logic_tick'], state['random_seed'], state['players'][0]['score']))
        require(pixels.hexdigest() == rgb_sha, f'{name}: original RGB differs')
        require(states.hexdigest() == state_sha, f'{name}: original clock, RNG or score differs')


def check_case(case):
    run = case / 'run'
    check_reels(run)
    frames, settled, overlap = check_window(case, FIRST, INFO + 1, ROUTE_SHA)
    restart = case / 'restart'
    later, _, joined = check_window(restart, INFO - 1, LAST, RESTART_SHA, settled)
    require(len(overlap) == 9 and overlap == joined, 'ending and restart checkpoints diverged')
    for tick in range(INFO - 1, INFO + 2):
        frame = frames[tick]['frame']
        require(read_ppm(safe_file(run, frame)) == read_ppm(safe_file(restart / 'run', frame)),
                f'{tick}: overlapping replay windows diverged')
    for name, start, delay in [('results-typing', FIRST, 500), ('victory-typing', VICTORY, 0)]:
        check_group(run, name, [frames[at_delay(start, delay + i * 81)] for i in range(DOS[name][0])])
    require(frames[VICTORY - 1]['state']['flow'][5] == 1, 'results not waiting for key')
    check_group(run, 'results-ready', [frames[VICTORY - 1]])
    check_group(run, 'victory-ready', [frames[INFO - 1]])
    check_restart(restart / 'run', later)
    return dict(original_boundaries=sum(row[0] for row in (*DOS.values(), *RESTART_DOS.values())),
                restart_boundaries=875, overlap_ticks=3, score=152980,
                cpp_restart=True, timing_claim=False, whole_game_claim=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(campaign.replay_checked(args.exe, args.out, run_case, check_case), sort_keys=True))
