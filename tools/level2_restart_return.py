"""Verify the Level 2 shared restart through ReadKey and 170 more gameplay frames."""
import argparse
import hashlib
from pathlib import Path
import tempfile

import campaign_actor_backing as backing
from level2_flyer_defeat import tap
from level2_pair_replay import FIRST, checkpoints, encoded, make_route, require
from level2_reentry import PAIR
from natural_explosion_playback import damage_projection
from natural_level5_entry import run_pinned_route

NAME = 'timeout-return'
LAST = 1800
# C++ presentation ticks only. DOS is stopped at 2C72 until the BIOS Return.
RESTART = 1553
ACK = 1630
CAPTION = range(RESTART + 1, ACK + 1)
INTRO_RGB = 'a76753ff607e80e9b4b68c965e26837e5b3b23a85a5d3752c57aa85e76080e5c'
FIRST_POST_ACTORS = '441e48451eb6168e6bb01b74c5b8068b212e718b09d20b18a769f8ba1cb2ad34'
ROUTES = {NAME: (LAST, PAIR + tap(ACK, 'return'))}
EXPECTED = {
    NAME: {
        'route': 'e6873272228fd93c7675671266be0fc083658a9846865d576c1e4ffeca08e8d9',
        'rgb': 'da9d7d68327fc5582b693c39a762dda8f0d0bd79ac4cddbdf76e5243031734e6',
        'boundary_actors': 'e107ee7b98817d8e4b22664badc17ec033bf6bd6d589c2be9de8895c6c7d29ea',
        'damage': '82a7304b16a2c717c9e14242b41f6b730c288080adbf41a6f566bf82457f66aa',
        'terrain': '0b12a20f5fee26cf0dd1117d1f8409a7a71d1ca957860c159c2b7544d3c12daa',
        'decisions': '5472b2bad2dc67b2f36ee8b0a2c1f82fd3fc3ac3d4b551f3d6862f69f9c70802',
    },
}


def check_restart(tick, phase, state):
    where = f'{NAME} {tick} {phase}'
    waiting = tick <= ACK
    counter = 230 if waiting or (tick == ACK + 1 and phase != 'post_update') else 0
    require(state['reentry'] == [1, counter, 1204], where + ': restart counter')
    require(state['flow'] == [0, 0, 0, int(waiting), 0, 0, 3 if waiting else 4, int(waiting)],
            where + ': caption transition')
    require(state['logic_tick'] == 1204 + max(0, tick - ACK)
            and state['random_seed'] == (311237040 if waiting else 624534770), where + ': clock or RNG')
    players = state['players']
    require([(p['x'], p['y']) for p in players] == [(64, 368), (96, 368)], where + ': held direction')
    require([p['score'] for p in players] == [6790, 6440], where + ': extra pickup')
    require([p['waiting'][0] for p in players] == [65307, 65303], where + ': countdown retention')
    require(all(p['health'][:3] == [100, 1, int(waiting)] and not p['waiting'][3] for p in players),
            where + ': player not restored or fire still latched')


def check_case(case):
    expected = EXPECTED[NAME]
    hashes = {key: hashlib.sha256() for key in expected if key != 'route'}
    frames = boundaries = 0
    for row, raw, _, rgb in checkpoints(case, NAME, LAST, expected, caption=CAPTION):
        tick, phase, state = row['tick'], row['phase'], row['state']
        if tick > RESTART or (tick == RESTART and phase == 'post_update'):
            check_restart(tick, phase, state)
        if tick in CAPTION:
            if tick == ACK and phase == 'present':
                require(hashlib.sha256(rgb).hexdigest() == INTRO_RGB, 'completed restart caption differs')
            continue
        if rgb is not None:
            frames += 1
            hashes['rgb'].update(rgb)
        if phase not in backing.PHASES:
            continue
        boundaries += 1
        damage_projection(state, row['damage_storage_hex'], hashes['damage'])
        if tick == ACK + 1 and phase == 'post_update':
            require(hashlib.sha256(raw).hexdigest() == FIRST_POST_ACTORS,
                    f'{NAME} {tick}: first resumed actor bytes differ')
        hashes['boundary_actors'].update(raw)
        hashes['terrain'].update(bytes.fromhex(state['tiles_hex']))
        hashes['terrain'].update(bytes.fromhex(state['words_hex']))
        hashes['decisions'].update(encoded([state['logic_tick'], state['random_seed'], *state['reentry'][:2],
                                            *(p['score'] for p in state['players'])]))
    require(frames == 993 and boundaries == 2 * frames, 'wrong gameplay boundary count')
    for key, digest in hashes.items():
        require(digest.hexdigest() == expected[key], f'{NAME}: {key} differs from original')
    return frames, boundaries


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out.resolve()) as tmp:
        folder = Path(tmp)
        source = folder / 'controls.route'
        source.write_bytes(make_route(*ROUTES[NAME]))
        run_pinned_route(args.exe, folder, source, EXPECTED[NAME]['route'], first=FIRST,
                         campaign=True, damage_storage=True)
        frames, boundaries = check_case(folder)
    print(f'level2_restart_return=ok frames={frames} boundaries={boundaries} caption=1 '
          f'resumed={LAST - ACK} fresh_dosbox=0 wall_clock_claim=0 manual_input=0 whole_game_claim=0')
