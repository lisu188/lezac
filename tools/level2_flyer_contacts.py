"""Two-player Level 2 contact, defeat and shared pickup, from the title menu.

See docs/recovery/level2_flyer_contacts.md for the two original reference sources.
"""
import struct

from level2_flyer_defeat import APPROACH, check_corpse, tap
from level2_pair_replay import require, run_suite
import level2_reentry as reentry
from level2_weapon_phases import events


def volley(start, stop):
    return APPROACH + tap(start, 'n') + b''.join(tap(tick, 'insert') for tick in range(1005, stop, 27))


# Release exactly one movement key before the encounter to isolate the other player.
ROUTES = {
    'flyer-threshold': (1320, volley(966, 1320)),
    'flyer-pair': (1320, volley(958, 1320)),
    'flyer-first': (1320, volley(966, 1108) + events((1108, 'up', 'right'))),
    'flyer-second': (1320, volley(966, 1108) + events((1108, 'up', 'x'))),
}
EXPECTED = {
    'flyer-threshold': {
        'route': '8b863e6fb764dc5ec1139c616483f769bfb2e907aeba1d2dfe5f66f5d205a61f',
        'rgb': '654ce476a2c8984061002d37cf3883c8c993f9c6b57dda49ec0718ea7b492c8a',
        'actors': '29fe480457076f5146b2ed36c3a93dd0d53becb3917b4568f99cc13e39ffa745',
        'terrain': '1f0d32e52e51015958e365d37c9310d9ccd52dcc12e1413344b66bf17251c690',
        'states': '4925bcb64468827480ed4833e3c0d37d7b4e601cf21df4cfab9a4571eab1a903',
        'live': 'dce157394b198a4dfa1fd0ebcc744899c4c15ad6446880d99325e18be0569a04',
        'weapons': '5bede6e78875532d5b15d7521bf7b4cdbc36917c92691ab006d0cecdc49881ca',
        'flames': 'be45265372d6a5fab754cca2a75dad4093bf4257ab87702c107f702cbaaaed20',
        'contacts': '2a88fdc3fcd982374fa44020eb72e257b43a1cf157a0226354ed88ac13931ace',
        'boundary_actors': '2379b942b8a3c3b257bd659a246cce46ad613b47f13f4a8e507419e72e0d00b7',
        'damage': 'a7c4a4f246e727564dbb2e2224cba8eaf9871e2f8edf74071322ef3c8d74be31',
        'boundary_contacts': '5e1ef48f970bc70de0bf7fece44012c097278462ca877eef97b09eaa8e122e06',
    },
    'flyer-pair': {
        'route': 'e390610a9920946e31ac9aede88fc4d6a23e87661d0ff56632a6581abde5b65f',
        'rgb': 'ccd2e18dfb4b6168bde9b25e52823751b1cc3cbe2d415cb7539c7a8d7a33103a',
        'actors': '2171412987edd47141a8750ef07c8301ab7cb3cf89f86aef9c6087735501e29d',
        'terrain': 'f2db523fbde8feb9e2804d2ec16e98e246bda7302720a656a35e317b90743e6d',
        'states': 'a45467eaa3fe9984197e2aef5c53d0e491d2fc8c8765dc8b39f5267e8674bd67',
        'live': 'aee1fc714f267be19c4db6418d5c9f8a25845bab5c8004ad6401bee224a2eb3d',
        'weapons': '5c2f9630c6f42d7b2ae1942d7ae8b61c2b15291aec69770af91725776fd4273f',
        'flames': '8ae061e7530ac37b1394d8f07ece93881790ef0478d08692b8fb5d7af235c1f5',
        'contacts': '4db7ef94eac93d8644a473861e970c1e81c871f82fdbc8af0b4f1675b3d9a2a3',
        'boundary_actors': '74b67a15edfea3a43ccfb072d4b1fb73f0b14950c00d859a69aa7f6335d609b1',
        'damage': '0c2d2ffb7a805dd60fbd15879b75762c735f8f7f1aa3941c9a8855d17593a663',
        'boundary_contacts': '537f09911a41c6372ce2286e0c5a31fc8192914d092c4a2902d9e9e910926b75',
    },
    'flyer-first': {
        'route': '5de2e716f18c1a35619e9bff9762d9e95a2708bee3c640b9e1e4daeaf20de7fc',
        'rgb': '64a81253e366e5501fdd636bb463c757c6fec9b13750a96876ae018bed8e914f',
        'actors': 'eaef947c9c508fde8becce0281a44b07314fc2d304004e5cba833fc91163025d',
        'terrain': '39bf002e21ac20d6a69d954711f403a2979d45597c4aa72f736823f3a9c02f68',
        'states': '640d1a01462942f33652aae246e4fdb1120308066737a42a0ce20cd5f50fdd94',
        'live': 'b0a88067090c4b6d46450ebd5ab840ead4df2bf232d244ffca9527fb211f001f',
        'weapons': '2fe7362395f15a6d2951e42c07c865b459697ee9b711efdb90cdf7d2a551a38a',
        'flames': 'edfff07939d850c517eac9c76d262aaf10ba2abfaa4e8ea6a1de8a22e264cd65',
        'contacts': 'afad4a14a4d3aa533b77f4c14bfc521b44f665be930d8cba8e6327172975731a',
        'boundary_actors': 'fe3b4a9936ef27204d26cdde9f19501373ca57f2317cf3f471d1b6641f9bff7d',
        'damage': 'e77c7b2f9b9252e0175dfb89f0f9b138bf1a8f2bdb8cf043f2bfe6c211ed3292',
        'boundary_contacts': 'aa8a84fcdb685dd2f632a42b6e9b3bf8e6559dcb088f12ca5894e1661be4fd6e',
    },
    'flyer-second': {
        'route': '8014077d6482bce5a95fc16a935d781dbe0e779b8cafbadab636a1ec516297aa',
        'rgb': '6283205e73da20b320ee7e1abab73fab9f873f7a10fe4307e1e06f689f14b0ea',
        'actors': '5947c68897af205406ac02928fc495acf91feed8e5e69d34e1c2df94f3446c33',
        'terrain': 'c8949d8aa2e3360330ea410450ef0935a82bde88309637d12e1d49613b233844',
        'states': 'ae0cd5c4e96b5ae50ebb9665dbf1ab8e061ea72c557b6acd0abe5e3d557fbd23',
        'live': 'e4d34dc5aa2aafa87a7c6f5b5b32463f241e4affc85b045ea2002fb75df9da49',
        'weapons': '2fe7362395f15a6d2951e42c07c865b459697ee9b711efdb90cdf7d2a551a38a',
        'flames': 'edfff07939d850c517eac9c76d262aaf10ba2abfaa4e8ea6a1de8a22e264cd65',
        'contacts': '9fa79edcfeff36a6a9e1d6ba85496387e0131dd56d56ac9138b436969e1a0a04',
        'boundary_actors': 'da0d571af5ddab531bd2e5ac4c43592bf87a776264ad0d0afaecb3dc142d6b42',
        'damage': '2a57047a287236dc6e2b8539edd443a0f4f628f839256535e81cc219653b8f81',
        'boundary_contacts': '516705defb40f400d022d4cefae188feab4c9b1105a213f0a8bea1a7d2b1089a',
    },
}

# Inclusive writes at 63F0 and 6491. These can outlast the health debit at 7F75.
FIRST = ((1136, 1140), (1166, 1266))
SECOND = ((1137, 1141), (1157, 1165), (1168, 1239))
HITS = {
    'flyer-threshold': (FIRST, SECOND),
    'flyer-pair': (((1118, 1120), (1148, 1187)), ((1118, 1120), (1146, 1187))),
    'flyer-first': (FIRST, ()),
    'flyer-second': ((), SECOND),
}


def tables(state):
    # The source live table excludes kind 12. Check its physical and decoded state separately.
    live = [m for m in state['monsters'] if m['identity'][0] != 12]
    return reentry.tables(dict(state, monsters=live))


def check_hits(name, updated, players, where):
    expected = [int(any(a <= updated <= b for a, b in spans)) for spans in HITS[name]]
    require([p['health'][4] for p in players] == expected, where + ': wrong player contact')


def check_conversion(state, raw, updated, where):
    actor = raw[76:114]
    require(actor[1] == 2, where + ': wrong visual slot')
    xy = struct.unpack_from('<hh', raw, 1216 + 8 * actor[1])
    if updated <= 1235:
        corpse = next(m for m in state['monsters'] if m['identity'][0] == 12)
        require(actor[0] == 12, where + ': missing physical corpse')
        check_corpse(corpse, actor, xy, 1236 - updated, where, frame=41)
        return
    if updated == 1236:
        reward = state['rewards'][0]
        require(actor[0] == 22 and reward['order'] == 14 and xy == (reward['x'], reward['y']) == (584, 368)
                and reward['state'] == [3, 0, -200, 175, 184, 6, 100, 0]
                and reward['animation'] == [42, 40, 42, 254, 2, 0, 1], where + ': wrong one-tick reward')
    else:
        effect = next((x for x in state['transients'] if x['order'] == 14), None)
        require(actor[0] == 11 and xy == (584, 372) and effect is not None
                and effect['state'] == [584, 372, 0, -136, 175, 48, 11, 26, 10, 87],
                where + ': wrong pickup marker')
    players = state['players']
    require([p['health'][:3] for p in players] == [[100, 2, 1], [100, 2, 1]]
            and [p['inventory'] for p in players] == [[200, 18, 5, 0, 1], [193, 19, 6, 0, 0]]
            and [p['score'] for p in players] == [8290, 6690], where + ': reward granted during death')


def observe(name, tick, phase, state, raw):
    where = f'{name} {tick} {phase}'
    updated = tick - int(phase == 'present')
    players = state['players']
    check_hits(name, updated, players, where)
    pair = name == 'flyer-pair'
    dying = pair and 1187 <= updated <= 1235
    require(sum(m['identity'][0] == 12 for m in state['monsters']) == int(dying)
            and len(state['rewards']) == int(pair and updated == 1236), where + ': conversion timing differs')
    if pair and 1187 <= updated <= 1237:
        check_conversion(state, raw, updated, where)
    if pair and tick == 1187:
        require([p['health'][0] for p in players] == [5 if phase == 'post_update' else 8, 100],
                where + ': last live hit or fallen player debit')
    if name == 'flyer-threshold' and phase == 'present' and tick in (1136, 1157, 1166):
        fly = next(m for m in state['monsters'] if m['order'] == 14)
        x, y = fly['position'][:2]
        slot, delta = {1136: (1, -10), 1157: (1, 9), 1166: (0, 9)}[tick]
        require(players[slot]['x'] - x == delta and players[slot]['y'] == y, where + ': pre-motion hit edge')


if __name__ == '__main__':
    require(all({'contacts', 'boundary_contacts'} <= x.keys() for x in EXPECTED.values()),
            'missing contact recording')
    run_suite(__doc__, 'level2_flyer_contacts', EXPECTED, ROUTES, observe, tables=tables)
