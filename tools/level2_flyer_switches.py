"""Two-player Level 2: replay from the menu against an original x86 continuation.

The reference starts at the archived DOSBox 7A57 checkpoint at tick 731.
Only the C++ App starts at the menu. See docs/recovery/level2_flyer_switches.md.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import campaign_actor_backing as backing
import level1_fidelity as fidelity
import natural_level2 as level2
import natural_level5_entry as campaign
import two_player_handoff as handoff

require = fidelity.require
FIRST, LAST = handoff.INTRO + 1, 1040
PHASES = ('input', 'present', 'after_nonplayers', 'post_update')
# 10 initial records, four per playing tick, three during results and intro.
FIRST_SEQ = 10 + 4 * (handoff.CLEAR - handoff.FIRST + 1) + 3 * (handoff.INTRO - handoff.CLEAR)
AMMO_CURSORS = {731: 0xe4a3, 857: 0xe3ef, 874: 0xe3ef}
# Press both horizontal keys to select a medium bomb. Release it before
# retreating; after the wall falls the two players run towards the flyer.
APPROACH = b"""event 742 down x
event 744 down right
event 812 up right
event 840 up x
event 849 down x
event 849 down z
event 855 up x
event 855 up z
event 872 down n
event 873 up n
event 873 down z
event 895 up z
event 926 down x
event 938 down right
"""
JUMPS = {
    'p1-p2-p1': ((983, 'm'), (992, 'up')),
    'p2-p1-p2': ((983, 'up'), (995, 'm')),
    'at-radius': ((984, 'm'), (995, 'up')),
    'tie': ((983, 'm'), (988, 'up')),
}
# Signed 8.8 velocities after the non-player pass, including terrain response.
TURNS = (986, 999, 1012)
MOTION = {
    'p1-p2-p1': ((-269, 4), (-263, 1), (-270, 0)),
    'p2-p1-p2': ((-269, 4), (-269, 1), (-270, 0)),
    'at-radius': ((38, -254), (-269, -15), (-269, -4)),
    'tie': ((-269, 4), (-248, 1), (-270, 0)),
}
EXPECTED = {
    'p1-p2-p1': {
        'route': 'c97f62302a14bee67aeaf6d6a53455bfd86b12e01309848eea17e6c78e58cecc',
        'rgb': '8314a86783055032396d0b6e14fec822d2e0327f2db2d21a9bc86d1836a3a58f',
        'actors': 'f05d5bf55653057e63a944ce9100bfade0d58777ffd171abe8a19e4cb4e087a0',
        'terrain': '1cd3a33603e362994698b691849ab6f7f5e1888a6b71a8c79139b42bf927b348',
        'states': 'aae42f3edee7ace5640bbeb6eac228c31eb00d8b189bc939408a92bff06ececf',
        'live': '4278380e6589d37ce4aad99e20e5463834ff4400bbd0acc5995749f29950018f',
    },
    'p2-p1-p2': {
        'route': '76f2f7ca1aca8009c14b2ae4ebfb6c41e6a6be7d566cf5546fdc210b4cecc6e3',
        'rgb': '9e9bb8764ddb82dd41c32532c3f9fa57cb1bdab3b7b364aa68452a17bbc1a6a8',
        'actors': 'bcd9d6753736ae06411e5ba0c705626199dd853e4b04174f9c5059125f2ae14c',
        'terrain': '1cd3a33603e362994698b691849ab6f7f5e1888a6b71a8c79139b42bf927b348',
        'states': 'aae42f3edee7ace5640bbeb6eac228c31eb00d8b189bc939408a92bff06ececf',
        'live': '6ecaf789f7f32147e2bc8de754da5f56e6332b9db8c82c5ca07bf427a3aabf89',
    },
    'at-radius': {
        'route': 'b9aad21188557f80034fadd9db7cf17dcd6a7a06e56a5bc1adaf46f8eb2d24dd',
        'rgb': '791661381dac6b1c7b394ac904c2461a1bed14323bdb22383fb1e715edc0affe',
        'actors': 'da6792d7337671ec79143b00e62649267b298601d63b6a670046c9b3245337e1',
        'terrain': '5e702a850f6fbe13c1607fe8645064cd710196df4c6d829ab6c26bc252da80e9',
        'states': '871566f2aecfdc5c756b85b2ea156a0143add61c24854e57cba0f01d806e0f90',
        'live': 'e2542b79f6d420b0d7a3e829248396c65790e673cca085a700b82f3294ddd4a0',
    },
    'tie': {
        'route': '97e9124a332627fe900a3744d1c9382c1ef0c97f6066687a5d5fe0d436de79c4',
        'rgb': '3bb071cab9a9caa51293b8fc6d8f7df97ad70081529ed47aed8d56707787e1fb',
        'actors': 'b631bca2da4553faee1463640788063428e4519fc9ead5f66c338c3294c152ef',
        'terrain': '1cd3a33603e362994698b691849ab6f7f5e1888a6b71a8c79139b42bf927b348',
        'states': 'aae42f3edee7ace5640bbeb6eac228c31eb00d8b189bc939408a92bff06ececf',
        'live': 'aa08bec3834b1f2fd243201e93629a64a8e74b971ec2634277ed80a5cc93c60c',
    },
}


def make_route(name):
    require(fidelity.sha256(handoff.ROUTE) == handoff.ROUTE_SHA, 'two-player handoff changed')
    prefix, _, _ = handoff.ROUTE.read_bytes().partition(b'event 742 down x')
    require(prefix.endswith(b'event 731 up return\n'), 'wrong Level 2 input boundary')
    jumps = b''.join(f'event {tick} down {key}\nevent {tick+1} up {key}\n'.encode('ascii')
                     for tick, key in JUMPS[name])
    return prefix.replace(b'ticks 932\n', b'ticks 1040\n', 1) + APPROACH + jumps + b'end\n'


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode('ascii')


def check_case(case, name):
    route, run = case / 'route.txt', case / 'run'
    expected = EXPECTED[name]
    require(fidelity.sha256(route) == expected['route'], 'wrong input route')
    settings, events = fidelity.read_route(route, campaign_start=FIRST)
    count = (LAST - FIRST + 1) * len(PHASES)
    hashes = {key: hashlib.sha256() for key in ('rgb', 'actors', 'terrain', 'states', 'live')}
    with (run / 'trace.jsonl').open(encoding='ascii') as stream, backing.open_storage(case, FIRST, count) as physical:
        header = fidelity.strict_json(stream.readline())
        require(header['kind'] == 'header' and header['schema'] == 'lezac.level1.scout.v1'
                and header['route_fnv1a64'] == fidelity.fnv1a64(route.read_bytes())
                and header['ticks'] == settings['ticks'] == LAST and header['capture_from_tick'] == FIRST
                and header['actor_storage_mode'] == 'production-owned' and header['legacy_actor_seed_adapter'] is False
                and header['input_model'] == 'sdl-events-original-intro-wait-v1'
                and header['original_fidelity_claim'] is False, 'unexpected App replay protocol')
        seq = FIRST_SEQ
        for tick in range(FIRST, LAST + 1):
            for phase in PHASES:
                row = fidelity.strict_json(stream.readline())
                where = f'{name} {tick} {phase}'
                require(row['kind'] == 'checkpoint' and (row['tick'], row['phase'], row['seq']) == (tick, phase, seq)
                        and row['events'] == events.get(tick-1, []), where + ': wrong checkpoint or input')
                seq += 1
                raw, _ = physical(row)
                if phase == 'input':
                    continue
                state = row['state']
                fidelity.validate_state(state)
                require(state['level'] == 2 and state['dimensions'] == [100, 53] and state['player_count'] == 2,
                        where + ': wrong level or player count')
                if phase == 'present':
                    require(row['frame'] == f'frame_{tick:06d}.ppm', where + ': wrong frame')
                    hashes['rgb'].update(fidelity.read_ppm(fidelity.safe_file(run, row['frame'])))
                if phase == 'after_nonplayers' and tick in AMMO_CURSORS:
                    require(int.from_bytes(raw[-2:], 'little') == AMMO_CURSORS[tick], where + ': ammo cursor differs')
                if phase == 'after_nonplayers' and tick in TURNS:
                    flyers = [m for m in state['monsters'] if m['identity'][:2] == [2, 4]]
                    require(len(flyers) == 1 and flyers[0]['ai'][:3] == [13, 270, 61]
                            and tuple(flyers[0]['motion'][:2]) == MOTION[name][TURNS.index(tick)],
                            where + ': flyer steering differs')
                hashes['actors'].update(raw)
                hashes['terrain'].update(bytes.fromhex(state['tiles_hex']))
                hashes['terrain'].update(bytes.fromhex(state['words_hex']))
                hashes['states'].update(encoded([state['logic_tick'], state['random_seed'],
                                                 *(player['score'] for player in state['players'])]))
                hashes['live'].update(encoded(level2.cpp_tables(state)))
        footer = fidelity.strict_json(stream.readline())
        require(footer['kind'] == 'complete' and footer['retained_checkpoints'] == count and not stream.read(1),
                'incomplete or trailing App replay')
    for key, digest in hashes.items():
        require(digest.hexdigest() == expected[key], f'{name}: {key} differs from original')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for name in JUMPS:
        with tempfile.TemporaryDirectory(dir=args.out.resolve()) as tmp:
            case = Path(tmp)
            source = case / 'controls.route'
            source.write_bytes(make_route(name))
            campaign.run_pinned_route(args.exe, case, source, EXPECTED[name]['route'], first=FIRST, campaign=True)
            check_case(case, name)
    frames = len(JUMPS) * (LAST - FIRST + 1)
    print(f'level2_flyer_switches=ok routes={len(JUMPS)} frames={frames} states={3 * frames} '
          'checkpoint_continuation=1 fresh_dosbox=0 whole_game_claim=0')


if __name__ == '__main__':
    main()
