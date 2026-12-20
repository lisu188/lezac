"""Level 2: two death countdowns and ordered consumption of the fire keys.

Reference boundaries and original addresses: docs/recovery/level2_reentry.md.
"""
import struct

import natural_level2 as level2
from level2_flyer_defeat import THROUGH_WALL, tap
from level2_pair_replay import require, run_suite
from level2_weapon_phases import events

PAIR = THROUGH_WALL + events((1055, 'down', 'z'), (1061, 'up', 'z')) + tap(1075, 'n')
ROUTES = {
    'twin-tap': (1390, PAIR + events((1325, 'down', 'insert'), (1325, 'down', 'n'),
                                     (1326, 'up', 'insert'), (1326, 'up', 'n')) + tap(1331, 'insert')),
    'twin-stagger': (1390, PAIR + tap(1325, 'insert') + tap(1326, 'n')),
    'twin-hold': (1390, PAIR + events((1317, 'down', 'insert'), (1321, 'down', 'n'),
                                      (1329, 'up', 'insert'), (1330, 'up', 'n'))),
    'pillar-fall': (1350, THROUGH_WALL + tap(1080, 'n') + events((1170, 'down', 'z'),
                                                                (1176, 'up', 'z')) + tap(1180, 'n')),
}
# Post-update deaths; first prepass with active behavior, in P1/P2 order.
DIED = (1264, 1260)
RESUMED = {'twin-tap': (1326, 1332), 'twin-stagger': (1327, 1326), 'twin-hold': (1324, 1320)}

EXPECTED = {
    'twin-tap': {
        'route': '4cc82b32b3917023b79ba3d60edc5df18581fd31fc8297b2e6c05439ea6e1113',
        'rgb': '69430281d7ce8f72a6bc366634cc77308571305af86dc846736e8f1d2d4bc6a9',
        'damage': '90fe748fbc235d047ae0e5548ba6ba07180bb339c04208c0a3fbb32f9c9d8361',
        'boundary_actors': 'b5430338215fadadd375b4b404de6a047d06a5ef8d2a933f23a2eba7b4e98ded',
        'actors': 'a6745dbab04c0f1b4adca23939b3e95d88ad69f24afb7320177eb9df28bd3dd9',
        'terrain': '352dfaba09a15d5742d648b18cbceaea94ff0091e3e935f9d11380aa991fe66b',
        'states': '51262bcf94d82e0b0682891b854475f5a9baebc3432d56d638ec839f5d8524f2',
        'live': '8017f70afcf541587a64b5be79c5606e3be9d4c2c1759e2954f8779c33d77564',
        'weapons': 'c416556f59097cfb7a89b9228bc5e4841d24156f33edbd15f6160e8b1f922fa1',
        'flames': '131d9df9b00cf42a5b6a4c2c4f7e80c37a938cdd0ddb3a68a508861c3e09c03b',
    },
    'twin-stagger': {
        'route': '80011b98f05bbbcac0944ef6812b52f740585d4a1cbd4598c5952b3f4ca166ca',
        'rgb': 'd724a2f70a42d9f5645b792b4fa7d3fe170f4d1d6e6a078bc142f3ef56e3e545',
        'damage': '90fe748fbc235d047ae0e5548ba6ba07180bb339c04208c0a3fbb32f9c9d8361',
        'boundary_actors': 'a054b86450f786adbbcd4f817478bf6cc320200144e9eba81f6c6ae53d4d12e3',
        'actors': '728dcde0d16d32538b2d99e2a8a6bc89ababaed105d4cfdd8519220f20dff6b2',
        'terrain': '352dfaba09a15d5742d648b18cbceaea94ff0091e3e935f9d11380aa991fe66b',
        'states': '51262bcf94d82e0b0682891b854475f5a9baebc3432d56d638ec839f5d8524f2',
        'live': '001b46913dc00ebc6ceaf05e8f68e32a663b271ea554041736771c50e80632a3',
        'weapons': 'd4349cc93ba66adc1d6036756892a2ce9e048ee7984caea123f1b0fce814fa54',
        'flames': '131d9df9b00cf42a5b6a4c2c4f7e80c37a938cdd0ddb3a68a508861c3e09c03b',
    },
    'twin-hold': {
        'route': 'de6c5a168aa4c1a81ead60098cb4cbe7e49a327a052d0cc03ad3277c2c571786',
        'rgb': '6700782a9726dc7d7fcc48e8d68a7bcbdfe2a0850a2abf1a1ecc8df1d38e0f7e',
        'damage': '90fe748fbc235d047ae0e5548ba6ba07180bb339c04208c0a3fbb32f9c9d8361',
        'boundary_actors': '17abc635fa8e838e83b4f987b9ce0e97e57327b6256192bec9120807473a0e11',
        'actors': 'eb2e01da0bf6c61228621a291fa511e01d6b817d0b7091e5b6c8beb6c2571c66',
        'terrain': '352dfaba09a15d5742d648b18cbceaea94ff0091e3e935f9d11380aa991fe66b',
        'states': '51262bcf94d82e0b0682891b854475f5a9baebc3432d56d638ec839f5d8524f2',
        'live': '792a1c74656584fec25b919125dd0c6f2b12f11ae08268bf7f7b3c58549f87c6',
        'weapons': '3a1b9a1d895ec68c5952a6f1c3c22d5baaf10d3c906c8383a48bb4b7515b9d17',
        'flames': '131d9df9b00cf42a5b6a4c2c4f7e80c37a938cdd0ddb3a68a508861c3e09c03b',
    },
    'pillar-fall': {
        'route': '7a14e1316349c6c7bf67d1c445a148fa5c9d413aac5f036be411d5b8754cf02a',
        'rgb': 'db7992186237bb681b71b14842675580ee8f5f38b6a04de8dccaa3d4f23f506a',
        'damage': '005489bd51d1343cdd431c46b2a44991573d33e1edc19d432ae0eb02684b1548',
        'boundary_actors': 'c81ae1670606573f60522a701fd15d0a2a562f3b7611813d6e5d5bbc9cef2038',
        'actors': '981532755daefb1b5f68452e8beeab22658a113dd228bf4508cef4c022019cb5',
        'terrain': '24fc880be3ffab7300109cf83699338ae800c4924d54dd912e0bbde3f9ea24eb',
        'states': '9c684e84049786be1550788a68c43735999a226048dddc8768f598669b53c956',
        'live': '474891308a714b1a4fbf70b27d0dde7574b3de8dab3fceeb8ffaa04d74dd3544',
        'weapons': '3794bdb0ea1110bebdf3b62fdb75038505858b5ea74cd44e821c01d6be6a78ab',
        'flames': '877e2c15b87e4dde4e32977acd59ffdfbdfc59ffb7613282181819f1aea9b3e2',
    },
}


def player_row(player):
    x, y = player['x'], player['y']
    require((x, y) == (int(x), int(y)), 'non-integral player position')
    return [int(x), int(y), player['vx8'], player['vy8'], player['frac_x'], player['frac_y'],
            *player['health'][:3], *player['waiting']]


def tables(state):
    return {**level2.cpp_tables(state), 'reentry': state['reentry'][:2],
            'players': [player_row(p) for p in state['players']]}


def check_countdowns(state, raw, pre, post, returns, where):
    # No pair means no deaths; a missing return tick means still waiting.
    for index, player in enumerate(state['players']):
        slot = raw[38 * index:38 * (index + 1)]
        hit = DIED[index]
        died = returns is not None and post >= hit
        reserve, dead, timer, pending = 2, False, 0, 0
        if died:
            due = hit + 60
            returned = returns[index]
            reserve -= int(pre >= due)
            dead = returned is None or pre < returned
            # The physical word wraps while waiting and freezes on return.
            timer = (due - (pre if dead else returned)) & 0xffff
            pending = max(0, due - pre)
        require(player['health'][1:3] == [reserve, int(dead)] and slot[21] == (2 if dead else index),
                where + f': P{index + 1} reserve or behavior')
        require(player['waiting'][:3] == [timer, pending, int(pending > 0)]
                and struct.unpack_from('<H', slot, 16)[0] == timer,
                where + f': P{index + 1} countdown')
        if died:
            require(player['health'][0] == slot[36] == 100, where + ': restart health')


def observe(name, tick, phase, state, raw):
    where = f'{name} {tick} {phase}'
    # The countdown and fire checks precede 7EEA. Death and the shared
    # fallback counter are committed after that boundary.
    pre = tick - (phase == 'present')
    post = tick - (phase != 'post_update')
    waiting = {1324: 1, 1325: 2}.get(post, 0) if name in ('twin-tap', 'twin-stagger') else 0
    require(state['reentry'][:2] == [1, waiting], where + ': gate or shared fallback changed')
    check_countdowns(state, raw, pre, post, RESUMED.get(name), where)
    if name == 'twin-tap' and tick == 1326:
        require([p['waiting'][3] for p in state['players']] == ([1, 1] if phase == 'present' else [0, 0]),
                where + ': first reentry must consume both keys')


if __name__ == '__main__':
    require(all('damage' in expected for expected in EXPECTED.values()), 'missing original damage recording')
    run_suite(__doc__, 'level2_reentry', EXPECTED, ROUTES, observe, tables=tables)
