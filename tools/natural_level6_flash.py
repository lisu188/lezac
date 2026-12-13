"""Check Level 6 from the earned Super pickup approach through the original exit frame."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import campaign_actor_backing as backing
from campaign_effect_playback import CampaignEffects
import natural_level6_entry as entry
from level1_fidelity import read_ppm, require, safe_file, sha256
from natural_campaign_clear import ROUTE, ROUTE_SHA, campaign_rows

FIRST, LAST = 19952, 21389
PREFIX_SHA = 'f8b0f9bae22618c0fe0127264a3308981651820f214aef656700d341abad0437'
DOS_RGB_SHA = 'c38c8659dabd291aafae27a13bb304ee8183d52f71b1e94e61be4fc74c1bf0fd'
DOS_CLOCK = 16799
DOS_BACKING_SHA = 'eefbb5274c7744c6d2d52d75c25f6c0a3c5b73fcb1023c77b450a2a48f625779'
DOS_TYPED_SHA = '5fff55347985ea96fe27c6c36692fd9bd21594d8e264c2223d5ef47e0692b2ab'
DOS_INVENTORY_SHA = '15ecde64968e4678442d0e9b6a8f3a9018f0bcd6ebd3ab43eea87c3713b3a136'
DOS_MOTION_SHA = 'bc3784eba4d6f86e7304f10cb6959a3b05515f3a4785a7a538c0474707d286c6'
# Derived from DOS by audit_level6_effects.py. The replay itself is never masked.
APP_DAMAGE_SHA = '86ebdd3e08ffbad232ef7b5bb00ac75a89a51691df0a6561b821a2eb6e58d106'
FIRST_WRITE = 21005


def check_reuse(ds, tick, phase, *, original):
    """Distinguish inactive launch residue from the first gameplay write."""
    last = struct.unpack_from('<H', ds, 0x207e)[0]
    before = tick < FIRST_WRITE or (tick == FIRST_WRITE and phase == 'present')
    if before:
        require(last < 828, 'early Level 6 debris slot reuse')
        residue = bytes.fromhex('0d0192010272') if original else bytes(6)
        require(ds[0x4428:0x442e] == residue, 'inactive Level 6 debris bytes changed')
    elif tick == FIRST_WRITE:
        require(last == 835 and ds[0x4427:0x4432] == bytes.fromhex('2d1d55c103e503e5014700'),
                'first Level 6 debris write differs')
    return before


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


def run(exe, case):
    # The full campaign only retains Level 7. Stop before acknowledging the
    # sixth result so the same bounded replay can observe both palette slots.
    require(sha256(ROUTE) == ROUTE_SHA, 'campaign input differs')
    lines = ROUTE.read_text(encoding='ascii').splitlines()
    events = [line for line in lines[4:-1] if int(line.split()[1]) < LAST]
    source = case / 'level6.route'
    source.write_bytes(('\n'.join([*lines[:2], f'ticks {LAST}', lines[3], *events, 'end', ''])).encode('ascii'))
    require(sha256(source) == PREFIX_SHA, 'Level 6 input prefix differs')
    entry.previous.run_pinned_route(exe, case, source, PREFIX_SHA, first=FIRST, campaign=True,
                                    damage_storage=True)


def compare(case):
    folder = case / 'run'
    sequences = entry.previous.entry_reference()['score_reels'] + [entry.original()['fifth_reel']]
    entry.previous.check_reels(folder / 'result_reels.jsonl', sequences, expected_sizes=[42, 34, 58, 42, 58])
    effects = CampaignEffects((entry.previous.ROOT / 'BOMOMIMK.SPR').read_bytes(), FIRST, DOS_CLOCK)
    pixels, actors, typed, inventory = (hashlib.sha256() for _ in range(4))
    motion = hashlib.sha256()
    inactive = 0
    for row, raw, orders in campaign_rows(case, first=FIRST, last=LAST, level=6, clear=LAST, route_sha=PREFIX_SHA):
        tick, phase, state = row['tick'], row['phase'], row['state']
        if phase not in backing.PHASES:
            continue
        if phase == 'present':
            pixels.update(read_ppm(safe_file(folder, row['frame'])))
        ds = effects.observe(row, raw, orders)
        inactive += check_reuse(ds, tick, phase, original=False)
        actors.update(raw)
        typed.update(bytes.fromhex(backing.cpp_typed_digest(state, orders)))
        inventory.update(inventory_bytes(state['players']))
        motion.update(motion_context(state))
        require(state['flow'][4] == int(tick == LAST and phase == 'post_update'),
                f'{tick} {phase}: Level 6 exit differs')
    require(pixels.hexdigest() == DOS_RGB_SHA, 'Level 6 flash or completion RGB differs from DOS')
    require(motion.hexdigest() == DOS_MOTION_SHA, 'Level 6 RNG, player target or map planes differ from DOS')
    require(actors.hexdigest() == DOS_BACKING_SHA, 'Level 6 physical actor records differ from DOS')
    require(typed.hexdigest() == DOS_TYPED_SHA, 'Level 6 typed actors or spawners differ from DOS')
    require(inventory.hexdigest() == DOS_INVENTORY_SHA, 'Level 6 inventory differs from DOS')
    require(inactive == 2107, 'unexpected Level 6 inactive debris interval')
    totals = effects.finish(APP_DAMAGE_SHA, placements=12, boundaries=2876, bombs=2390, markers=20,
                            transients=6342, flames=7048, debris=569769, collapse=39162)
    return dict(first=FIRST, last=LAST, frames=LAST - FIRST + 1, rgb_sha256=pixels.hexdigest(),
                effects=totals, startup_bytes_different=6, affected_boundaries=inactive,
                original_fidelity_claim=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(entry.previous.replay_checked(args.exe, args.out, run, compare), sort_keys=True))
