"""Exercise the unseeded C++ campaign from startup through the Level 7 results."""
import argparse
import hashlib
import json
from pathlib import Path

import natural_level5_entry as campaign
from level1_fidelity import (fnv1a64, read_ppm, read_route, require, safe_file,
                             sha256, strict_json, validate_state)

ROUTE = campaign.ROOT / 'tests/fixtures/natural_campaign_clear.route'
ROUTE_SHA = 'fff85c863be809dcb0e4973f39dcdaa24e45ec5fdb63d55020a5c4e2cb444480'
# C++ regression baseline only. No original-game pixels are inferred from this hash.
# The final HUD advance is visible under the result text at ticks 23813..23996.
RGB_SHA = '0296f882924314a32bcf002f0a743f5d80ef32bb34f6afe6fea784a1191dce4b'
FIRST, DEFEAT, CLEANUP, PICKUP, CLEAR, LAST = 22120, 23547, 23666, 23758, 23812, 24165
RESULTS = ((42, 5690), (34, 17970), (58, 46290), (42, 57640),
           (58, 80010), (66, 125210), (41, 152980))


def check_results(path):
    with path.open(encoding='ascii') as stream:
        require(strict_json(stream.readline()) == dict(kind='header', schema='lezac.level1.result-reels.v1',
                boundary='prepared-score-then-after-delayed-rng', original_fidelity_claim=False),
                'result reel header differs')
        index = 0
        for level, (size, score) in enumerate(RESULTS, 1):
            for i in range(size):
                sample = strict_json(stream.readline())
                state = sample['state']
                validate_state(state)
                player = state['players'][0]
                settled = i == size - 1
                require(sample['kind'] == 'sample' and sample['sample'] == index and sample['player'] == 1
                        and state['level'] == level and player['hud_score'][1] == (2 if settled else 1)
                        and (not settled or player['score'] == score), f'Level {level} result {i} differs')
                index += 1
        require(strict_json(stream.readline()) == dict(kind='complete', samples=index, original_fidelity_claim=False)
                and not stream.read(1), 'result reel footer differs')


def check_update(tick, state, flags):
    player = state['players'][0]
    kinds = [actor['identity'][0] for actor in state['monsters']]
    if tick < DEFEAT:
        require(kinds == [30] + [31] * 6, f'{tick}: expected the live boss and six segments')
    elif tick < CLEANUP:
        require(kinds and all(kind == 14 for kind in kinds) and (tick != DEFEAT or len(kinds) == 7),
                f'{tick}: boss conversion or cleanup differs')
    else:
        require(not kinds, f'{tick}: boss debris survived cleanup')
    require(player['health'][0] == (2 if tick < 22932 else 1), f'{tick}: player health differs')
    require(state['progress'][0] == int(tick >= PICKUP) and state['progress'][2:5] == [1, 10, 330]
            and flags == [int(tick > PICKUP), int(tick >= 22543)], f'{tick}: final objectives differ')
    require(state['flow'][0] == 0 and state['flow'][2:5] == [0, 0, int(tick >= CLEAR)],
            f'{tick}: final level flow differs')
    if tick == CLEAR:
        require(state['progress'][1] == 172 and not state['collapse'] and player['score'] == 151260,
                'final settlement differs')
    if tick == LAST:
        require(state['flow'][5] == 1 and player['score'] == RESULTS[-1][1], 'final score not settled')


def check_case(case):
    route = case / 'route.txt'
    require(sha256(route) == ROUTE_SHA, 'campaign input differs')
    settings, events = read_route(route, campaign_start=FIRST)
    run = case / 'run'
    check_results(run / 'result_reels.jsonl')
    pixels = hashlib.sha256()
    count = 0
    with (run / 'trace.jsonl').open(encoding='ascii') as stream:
        h = strict_json(stream.readline())
        require(h['kind'] == 'header' and h['source'] == 'cpp' and h['ticks'] == settings['ticks'] == LAST
                and h['capture_from_tick'] == FIRST and h['route_fnv1a64'] == fnv1a64(route.read_bytes())
                and h['actor_storage_mode'] == 'production-owned' and h['legacy_actor_seed_adapter'] is False
                and h['input_model'] == 'sdl-events-original-intro-wait-v1' and h['original_fidelity_claim'] is False,
                'campaign replay header differs')
        for tick in range(FIRST, LAST + 1):
            # Result screens continue to draw, but no longer run nonplayer updates.
            phases = (('input', 'present', 'after_nonplayers', 'post_update') if tick <= CLEAR
                      else ('input', 'present', 'post_update'))
            for phase in phases:
                row = strict_json(stream.readline())
                state = row['state']
                require(row['kind'] == 'checkpoint' and (row['tick'], row['phase']) == (tick, phase)
                        and row['events'] == events.get(tick - 1, []) and state['level'] == 7
                        and state['player_count'] == 1, f'{tick} {phase}: campaign trace differs')
                if phase == 'present':
                    require(row['frame'] == f'frame_{tick:06d}.ppm', f'{tick}: frame name differs')
                    pixels.update(read_ppm(safe_file(run, row['frame'])))
                if phase == 'post_update':
                    validate_state(state)
                    check_update(tick, state, row['hud_completion'])
                count += 1
        footer = strict_json(stream.readline())
        require(footer['kind'] == 'complete' and footer['ticks'] == LAST and footer['frames'] == LAST - FIRST + 1
                and footer['retained_checkpoints'] == count and footer['events'] == sum(map(len, events.values()))
                and footer['original_fidelity_claim'] is False and not stream.read(1), 'campaign footer differs')
    require(pixels.hexdigest() == RGB_SHA, 'C++ Level 7 rendered frames changed')
    return dict(levels=len(RESULTS), score=RESULTS[-1][1], frames=LAST - FIRST + 1,
                checkpoints=count, original_fidelity_claim=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    result = campaign.replay_checked(args.exe, args.out,
            lambda exe, case: campaign.run_pinned_route(exe, case, ROUTE, ROUTE_SHA, first=FIRST, campaign=True),
            check_case)
    print(json.dumps(result, sort_keys=True))
