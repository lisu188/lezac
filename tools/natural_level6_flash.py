"""Check Level 6 from the western retreat through the original exit frame."""
import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import struct

import campaign_actor_backing as backing
from campaign_effect_playback import CampaignEffects
import natural_level6_entry as entry
from level1_fidelity import read_ppm, require, safe_file, sha256
from natural_campaign_clear import ROUTE, ROUTE_SHA, campaign_rows


@dataclass(frozen=True)
class Window:
    first: int
    last: int
    clock: int
    inactive: int
    route: str
    rgb: str
    actors: str
    motion: str
    typed: str
    inventory: str
    damage: str
    counts: dict[str, int]


# Each replay starts at the menu. Both windows include the same tick at the join.
APPROACH = Window(
    first=19232, last=19952, clock=16079, inactive=1442,
    route='8c075b9a05ae490042ec5116fc456a74901617b70713e77041bc01bdf0b05ef1',
    rgb='d02c18ab537139008360428e07bfa3ed4b96e014b3c843bdebb4b9c25d4d2ce3',
    actors='62b34d51bf3c33cd0148acb857b6e80639dc0b2c15e242b52a621085096b6f85',
    motion='8691ebffffcb1d6af81e6df8e392e5e5d0e75222d65393178e6170350ed0b80e',
    typed='b4cc9f2c1828d0f47b1409c53b858926285086651a123ea84ff05a20d092e64f',
    inventory='8837d49b43ae663933f2619c3b5c30ce71743513dcc54e9fccf1262c173dd39a',
    damage='5c5c22062b4846aaad3a7dff9082f04791c71df008511d3099a580d65aa0d4c1',
    counts=dict(placements=5, boundaries=1442, bombs=398, markers=0,
                transients=2856, flames=560, debris=128986, collapse=19098))
EXIT = Window(
    first=19952, last=21389, clock=16799, inactive=2107,
    route='f8b0f9bae22618c0fe0127264a3308981651820f214aef656700d341abad0437',
    rgb='c38c8659dabd291aafae27a13bb304ee8183d52f71b1e94e61be4fc74c1bf0fd',
    actors='eefbb5274c7744c6d2d52d75c25f6c0a3c5b73fcb1023c77b450a2a48f625779',
    motion='bc3784eba4d6f86e7304f10cb6959a3b05515f3a4785a7a538c0474707d286c6',
    typed='5fff55347985ea96fe27c6c36692fd9bd21594d8e264c2223d5ef47e0692b2ab',
    inventory='15ecde64968e4678442d0e9b6a8f3a9018f0bcd6ebd3ab43eea87c3713b3a136',
    damage='86ebdd3e08ffbad232ef7b5bb00ac75a89a51691df0a6561b821a2eb6e58d106',
    counts=dict(placements=12, boundaries=2876, bombs=2390, markers=20,
                transients=6342, flames=7048, debris=569769, collapse=39162))

FIRST_WRITE, RETIRE = 21005, 21241
LEGACY_SLOT = bytes.fromhex('000d019201027200000000')
FIRST_SLOT = bytes.fromhex('2d1d55c103e503e5014700')
RETIRED_SLOT = bytes.fromhex('51137dc100010000004900')


def check_reuse(ds, tick, phase, *, legacy):
    """Check physical slot 828, including its inactive and compacted tail bytes."""
    require(phase in ('present', 'post_update'), 'unexpected Level 6 boundary')
    last = struct.unpack_from('<H', ds, 0x207e)[0]
    slot = ds[0x4427:0x4432]
    post = phase == 'post_update'
    if tick < FIRST_WRITE or (tick == FIRST_WRITE and not post):
        require(last < 828 and (tick != FIRST_WRITE or last == 820), 'early Level 6 debris slot reuse')
        require(slot == (LEGACY_SLOT if legacy else bytes(11)), 'inactive Level 6 debris bytes changed')
        return True
    if tick == FIRST_WRITE:
        require(last == 835 and slot == FIRST_SLOT, 'first Level 6 debris write differs')
    elif tick < RETIRE or (tick == RETIRE and not post):
        require(last >= 828 and (tick != RETIRE or last == 836), 'premature Level 6 debris retirement')
    else:
        require(last < 828 and (tick != RETIRE or last == 824), 'retired Level 6 debris slot went live')
        require(slot == RETIRED_SLOT, 'retired Level 6 debris tail differs')
    return False


def inventory_bytes(players):
    first, second = (p['inventory'] for p in players)
    require(len(first) == len(second) == 5 and all(type(v) is int for v in first + second)
            and all(0 <= slot < 4 for slot in (first[4], second[4])), 'invalid campaign inventory')
    return bytes([*first[:4], *second[:4], first[4] + 1, second[4] + 1])


def motion_context(state):
    player = state['players'][0]
    x, y = player['x'], player['y']
    seed = state['random_seed']
    require(type(seed) is int and 0 <= seed <= 0xffffffff and
            all(type(v) in (float, int) and -32768 <= v <= 32767 and v == int(v) for v in (x, y)),
            'invalid motion RNG or target coordinates')
    require(state['dimensions'] == [180, 64], 'Level 6 terrain dimensions differ')
    tiles, words = bytes.fromhex(state['tiles_hex']), bytes.fromhex(state['words_hex'])
    require(len(tiles) == 11520 and len(words) == 23040, 'Level 6 motion plane extents differ')
    return struct.pack('<Ihh', seed, int(x), int(y)) + tiles + words


def run(exe, case, window):
    # The full campaign only retains Level 7. Stop before acknowledging the
    # sixth result so the same bounded replay can observe both palette slots.
    require(sha256(ROUTE) == ROUTE_SHA, 'campaign input differs')
    lines = ROUTE.read_text(encoding='ascii').splitlines()
    events = [line for line in lines[4:-1] if int(line.split()[1]) < window.last]
    source = case / 'level6.route'
    source.write_bytes(('\n'.join([*lines[:2], f'ticks {window.last}', lines[3], *events, 'end', ''])).encode('ascii'))
    require(sha256(source) == window.route, 'Level 6 input prefix differs')
    entry.previous.run_pinned_route(exe, case, source, window.route, first=window.first, campaign=True,
                                    damage_storage=True)


def compare(case, window):
    folder = case / 'run'
    sequences = entry.previous.entry_reference()['score_reels'] + [entry.original()['fifth_reel']]
    entry.previous.check_reels(folder / 'result_reels.jsonl', sequences, expected_sizes=[42, 34, 58, 42, 58])
    effects = CampaignEffects((entry.previous.ROOT / 'BOMOMIMK.SPR').read_bytes(), window.first, window.clock)
    pixels, actors, typed, inventory = (hashlib.sha256() for _ in range(4))
    motion = hashlib.sha256()
    inactive = 0
    for row, raw, orders in campaign_rows(case, first=window.first, last=window.last, level=6,
                                          clear=window.last, route_sha=window.route):
        tick, phase, state = row['tick'], row['phase'], row['state']
        if phase not in backing.PHASES:
            continue
        if phase == 'present':
            pixels.update(read_ppm(safe_file(folder, row['frame'])))
        ds = effects.observe(row, raw, orders)
        inactive += check_reuse(ds, tick, phase, legacy=False)
        actors.update(raw)
        typed.update(bytes.fromhex(backing.cpp_typed_digest(state, orders)))
        inventory.update(inventory_bytes(state['players']))
        motion.update(motion_context(state))
        require(state['flow'][4] == int(tick == EXIT.last and phase == 'post_update'),
                f'{tick} {phase}: Level 6 exit differs')
    require(pixels.hexdigest() == window.rgb, 'Level 6 flash or completion RGB differs from DOS')
    require(motion.hexdigest() == window.motion, 'Level 6 RNG, player target or map planes differ from DOS')
    require(actors.hexdigest() == window.actors, 'Level 6 physical actor records differ from DOS')
    require(typed.hexdigest() == window.typed, 'Level 6 typed actors or spawners differ from DOS')
    require(inventory.hexdigest() == window.inventory, 'Level 6 inventory differs from DOS')
    require(inactive == window.inactive, 'unexpected Level 6 inactive debris interval')
    totals = effects.finish(window.damage, **window.counts)
    return dict(first=window.first, last=window.last, frames=window.last - window.first + 1,
                rgb_sha256=pixels.hexdigest(), effects=totals, startup_bytes_different=0,
                legacy_startup_bytes_different=6, legacy_affected_boundaries=inactive,
                original_fidelity_claim=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--approach', action='store_true')
    args = parser.parse_args()
    selected = APPROACH if args.approach else EXIT
    result = entry.previous.replay_checked(args.exe, args.out,
        lambda exe, case: run(exe, case, selected), lambda case: compare(case, selected))
    print(json.dumps(result, sort_keys=True))
