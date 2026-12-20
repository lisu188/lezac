"""Two-player Level 2: replay from the menu against an original x86 continuation.

The reference starts at the archived DOSBox 7A57 checkpoint at tick 731.
Only the C++ App starts at the menu. See docs/recovery/level2_flyer_switches.md.
"""
from level2_pair_replay import require, run_suite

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
        'weapons': '36b1495542dc4d95a00bb60d4d34014b94333de58e4dc26f99d8c067f372bbb4',
        'flames': '312d91da226d462db1df863fbe5c37e1b03d9abc1e5fb1f3db1049bec6353d02',
    },
    'p2-p1-p2': {
        'route': '76f2f7ca1aca8009c14b2ae4ebfb6c41e6a6be7d566cf5546fdc210b4cecc6e3',
        'rgb': '9e9bb8764ddb82dd41c32532c3f9fa57cb1bdab3b7b364aa68452a17bbc1a6a8',
        'actors': 'bcd9d6753736ae06411e5ba0c705626199dd853e4b04174f9c5059125f2ae14c',
        'terrain': '1cd3a33603e362994698b691849ab6f7f5e1888a6b71a8c79139b42bf927b348',
        'states': 'aae42f3edee7ace5640bbeb6eac228c31eb00d8b189bc939408a92bff06ececf',
        'live': '6ecaf789f7f32147e2bc8de754da5f56e6332b9db8c82c5ca07bf427a3aabf89',
        'weapons': '36b1495542dc4d95a00bb60d4d34014b94333de58e4dc26f99d8c067f372bbb4',
        'flames': '312d91da226d462db1df863fbe5c37e1b03d9abc1e5fb1f3db1049bec6353d02',
    },
    'at-radius': {
        'route': 'b9aad21188557f80034fadd9db7cf17dcd6a7a06e56a5bc1adaf46f8eb2d24dd',
        'rgb': '791661381dac6b1c7b394ac904c2461a1bed14323bdb22383fb1e715edc0affe',
        'actors': 'da6792d7337671ec79143b00e62649267b298601d63b6a670046c9b3245337e1',
        'terrain': '5e702a850f6fbe13c1607fe8645064cd710196df4c6d829ab6c26bc252da80e9',
        'states': '871566f2aecfdc5c756b85b2ea156a0143add61c24854e57cba0f01d806e0f90',
        'live': 'e2542b79f6d420b0d7a3e829248396c65790e673cca085a700b82f3294ddd4a0',
        'weapons': '36b1495542dc4d95a00bb60d4d34014b94333de58e4dc26f99d8c067f372bbb4',
        'flames': '312d91da226d462db1df863fbe5c37e1b03d9abc1e5fb1f3db1049bec6353d02',
    },
    'tie': {
        'route': '97e9124a332627fe900a3744d1c9382c1ef0c97f6066687a5d5fe0d436de79c4',
        'rgb': '3bb071cab9a9caa51293b8fc6d8f7df97ad70081529ed47aed8d56707787e1fb',
        'actors': 'b631bca2da4553faee1463640788063428e4519fc9ead5f66c338c3294c152ef',
        'terrain': '1cd3a33603e362994698b691849ab6f7f5e1888a6b71a8c79139b42bf927b348',
        'states': 'aae42f3edee7ace5640bbeb6eac228c31eb00d8b189bc939408a92bff06ececf',
        'live': 'aa08bec3834b1f2fd243201e93629a64a8e74b971ec2634277ed80a5cc93c60c',
        'weapons': '36b1495542dc4d95a00bb60d4d34014b94333de58e4dc26f99d8c067f372bbb4',
        'flames': '312d91da226d462db1df863fbe5c37e1b03d9abc1e5fb1f3db1049bec6353d02',
    },
}


def route(jumps):
    events = b''.join(f'event {tick} down {key}\nevent {tick+1} up {key}\n'.encode('ascii')
                      for tick, key in jumps)
    return 1040, APPROACH + events


def observe(name, tick, phase, state, raw):
    if phase != 'after_nonplayers':
        return
    where = f'{name} {tick} {phase}'
    if tick in AMMO_CURSORS:
        require(int.from_bytes(raw[-2:], 'little') == AMMO_CURSORS[tick], where + ': ammo cursor differs')
    if tick in TURNS:
        flyers = [m for m in state['monsters'] if m['identity'][:2] == [2, 4]]
        require(len(flyers) == 1 and flyers[0]['ai'][:3] == [13, 270, 61]
                and tuple(flyers[0]['motion'][:2]) == MOTION[name][TURNS.index(tick)],
                where + ': flyer steering differs')


if __name__ == '__main__':
    run_suite(__doc__, 'level2_flyer_switches', EXPECTED,
              {name: route(jumps) for name, jumps in JUMPS.items()}, observe)
