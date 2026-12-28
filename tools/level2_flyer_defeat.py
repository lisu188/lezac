"""Level 2: one-tick alternatives for a flyer impact, fade and reward.

See docs/recovery/level2_flyer_defeat.md for the two reference boundaries.
"""
import struct

import natural_level2 as level2
from level2_flyer_switches import APPROACH
from level2_pair_replay import require, run_suite
from level2_weapon_phases import events


def tap(tick, key):
    return events((tick, 'down', key), (tick + 1, 'up', key))


THROUGH_WALL = APPROACH + tap(983, 'n')
FATAL = THROUGH_WALL + tap(1081, 'n')
ROUTES = {
    'flyer-survives': (1250, THROUGH_WALL + tap(1080, 'n')),
    'flyer-fades': (1250, FATAL + tap(1157, 'insert')),
    'flyer-reward': (1410, FATAL + tap(1156, 'insert')),
}
EXPECTED = {
    'flyer-survives': {
        'route': '84c29b5781ad9b33b51c0baf85331794d0f1c6f9a852e15a206c5027bb89315b',
        'rgb': '23347350f4b71ad36177778ab0ce2f5e531653ae953c3e56b4fbe80d8408f94f',
        'damage': '8d556713a4026d8c7b5d37877efeb3d8c8a2cfdee90ccb8419ba617d93a1c58e',
        'boundary_actors': '4330b8d8b92fbae44cf20027150473a7fdbcfe2392016eafdd4b85cdf943ca48',
        'actors': 'f1724354eeece2024de8c4bf1361b2f16d4f23af0507af10a6faee7d91606e9e',
        'terrain': 'dea062f9d0d1e6ed4e878f14606f9a79d10bb14d32304388329bb20e584d669d',
        'states': '5c55582f8095e0e251bbfab69e074dffe238e3e9aebea1ec632c058bb2c9827f',
        'live': '7a20d9e36c85a8ea9f1b0cf35f744f9f2af800bc96287f36fcacf1370dea3120',
        'weapons': 'f4875ec0ef0dba3a05e776d1f936ac5c2b308654f47c4843dfd150dba6133266',
        'flames': '63762ca5017c5578fdeb2dd97be4d1f1a69e5d5103542afe70598fe23266e902',
    },
    'flyer-fades': {
        'route': 'e2bcc9f005323e1c94bcf25e670aaeee9afa3a8094192e1a97c2c1b81b8bd006',
        'rgb': 'fd33978ba860f1d5ccac102b103a5e661c2c454718a5ecdd8f7aa48c28aea10b',
        'damage': 'eb5aadc5fda73918f7892867b19f43a03195fbe095bed881456dc8886b2e7c81',
        'boundary_actors': '1ec62fd87377906e9c66226926f15c99b1704ea5d5c1cf5948c777fadd31852c',
        'actors': '3a789566d8cab849ff303d0ee8a378f56db72a29beae9ba0c6132d116bc05385',
        'terrain': '4a942f3f84eb6f51541935b33b61a21c7fb8efc5c376d8ee6a267f9e094f274f',
        'states': '8cff40e5a57c342c78b4a176ec4139e37e857eefcab9fa5935a678d90a91e4fc',
        'live': '9dbf2ed4f74155f87645663d89162c7acb3d342bc744fbc9c48a05c763357ff9',
        'weapons': '0a3f1a2b8e0f728599f1b7775bb72c9161180b245a0a0c687beccc3cbaffcfe6',
        'flames': 'c0580bcfd1b98a36a0e1da11c71b6ab56f56c3c6cda71ed5bc7af138d8bca243',
    },
    'flyer-reward': {
        'route': '63c6b7c3882f21aeb08b51a873f9f5b9082b5733107a1d87d90a3b8970ded00c',
        'rgb': '4427f28e6138316f7c3a7f48016df125e823ec75b39c3ac4a425da6004fd816b',
        'damage': '147a42fb6f6ee6a18fd9acff3f5e3ea781beb6c18b1ed8c0e894a217ae38668c',
        'boundary_actors': '9b29ffead704c4b503c8dd3576d997ad998abcab9102bed54afee4ec3bf6d5c8',
        'actors': '1a708e158340baf3ee97585baa58df21ba8574158ed0b613abcbdb516e206164',
        'terrain': '83c668eb6f19ee548553501e1dc19a7251e6995004037791e1a3a04f685f4b40',
        'states': '0d6fdf430ce4ff8b364b3bc388972b84dc11576078de73e255dcd90f69738890',
        'live': 'c5449543135d0198ce9a26efe4e61d3802b941b6823df0371c635d1ca52e322a',
        'weapons': 'c81fb854c4d69ee2f12cf20c9f767db04783eaceda52777be4aae8a6b6d64162',
        'flames': 'ca2bc00c17fa704f4be72cf09ea130ff482647d1034f3e8bde021f58b8a488c4',
    },
}


def tables(state):
    # native_tables selects only live kinds 1..8. Check kind 12 separately
    # against the physical record at every phase, including its creation.
    live = [m for m in state['monsters'] if m['identity'][0] != 12]
    return {**level2.cpp_tables(dict(state, monsters=live)), 'spawners': state['spawners']}


def check_corpse(monster, actor, xy, remaining, where, *, frame=40):
    require(monster['identity'] == [12, 2, 0, 0] and monster['order'] == 14
            and monster['health'] == [0, 1, remaining, 7, 1, 1, 42], where + ': corpse identity or timer')
    require(actor[2] == (remaining + 1) // 2 and actor[21] == 2 and actor[36:] == bytes([1, 1]),
            where + ': physical countdown, retained health or spawn source')
    require(monster['position'] == [*xy, 0] and monster['motion'] == list(struct.unpack_from('<hhHH', actor, 6))
            and monster['ai'][:3] == list(struct.unpack_from('<HHH', actor, 14))
            and monster['animation'] == [frame, 42, 39, 41, 2, 0, 1, 254], where + ': corpse playback')


def check_reward(reward, actor, xy, remaining, where):
    require(type(reward['x']) is float and type(reward['y']) is float, where + ': reward coordinate types')
    require(reward['order'] == 14 and (reward['x'], reward['y']) == xy and actor[21] == 2
            and actor[2] == (remaining + 1) // 2, where + ': reward identity, position or timer')
    require(reward['state'] == [0, *struct.unpack_from('<hhHH', actor, 6), actor[20], actor[2], 0]
            and reward['animation'] == list(struct.unpack_from('<6Bb', actor, 22)),
            where + ': reward motion, animation or timer')


def observe(name, tick, phase, state, raw):
    where = f'{name} {tick} {phase}'
    # Presentation precedes this tick's actor pass; the other two phases follow it.
    updated = tick - int(phase == 'present')
    hit = name != 'flyer-survives'
    dying = hit and 1148 <= updated < 1198
    reward = name == 'flyer-reward' and 1198 <= updated < 1398
    corpses = [m for m in state['monsters'] if m['identity'][0] == 12]
    require(len(corpses) == int(dying) and len(state['rewards']) == int(reward),
            where + ': premature, missing or extra conversion')
    if updated < 1147:
        return

    # Actor 14 occupies the first non-player row throughout both conversions.
    # After the short fade its removal compacts the next walker into this row.
    retired = name == 'flyer-fades' and updated >= 1234
    actor = raw[76:114]
    require(actor[1] == 2, where + ': visual slot differs')
    xy = struct.unpack_from('<hh', raw, 1216 + 8 * actor[1])
    if not hit or updated == 1147:
        flyer = next((m for m in state['monsters'] if m['order'] == 14), None)
        require(flyer is not None and flyer['identity'] == [2, 4, 0, 1]
                and flyer['health'][0] == (2 if hit else 4) and state['spawners'][0][1] == 0,
                where + ': first impact or surviving flyer differs')
        return
    require(state['spawners'][0][1] == 1, where + ': missing spawner release')
    if dying:
        require(actor[0] == 12, where + ': missing physical corpse')
        check_corpse(corpses[0], actor, xy, 1198 - updated, where)
    elif reward:
        require(actor[0] == 19, where + ': missing physical present')
        check_reward(state['rewards'][0], actor, xy, 1398 - updated, where)
    elif retired:
        require(actor[0] == 1 and not any(x['order'] == 14 for x in state['transients']),
                where + ': short fade not retired')
    else:
        effect = next((x for x in state['transients'] if x['order'] == 14), None)
        require(actor[0] == 0 and effect is not None and effect['state'][6] == 0,
                where + ': fade not bound to the same actor')
        if updated in (1198, 1398):
            require(effect['state'][7:] == [18, 0, 68 if updated == 1198 else 73],
                    where + ': wrong initial fade sprite')


if __name__ == '__main__':
    require(all('damage' in expected for expected in EXPECTED.values()), 'missing original damage recording')
    run_suite(__doc__, 'level2_flyer_defeat', EXPECTED, ROUTES, observe, tables=tables)
