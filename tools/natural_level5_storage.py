"""Compare the full natural Level 5 exit route with a continuous DOS recording."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import campaign_actor_backing as backing
from campaign_actor_pass import ActorHandoff, ActorScratch, ReplayWindow
from campaign_effect_playback import CampaignEffects
from level1_fidelity import read_ppm, require, safe_file, sha256, validate_state
import level5_flyer_motion as flight
from level5_timed_motion import TimedActors
import natural_level5_entry as entry
import natural_level6_entry as gate
from natural_campaign_clear import campaign_rows
from natural_level6_flash import inventory_bytes

FIRST, JOIN, LAST = 12271, 13875, 15770
ROUTE = gate.FIXTURE / 'gate.route'
ROUTE_SHA = 'b46cfc141bc39d8811daefc5b8492ba2065ecb837592b2f70457f36874225edb'
PREFIX_SHA = 'd447a132814d5c0f373c209fd342d57cafaca2f4357a6a5859d264b7d89942f9'
WINDOWS = ((FIRST, JOIN, PREFIX_SHA), (JOIN, LAST, ROUTE_SHA))

# Independently reproducible with audit_level5_storage.py. No C++ output is an input.
DOS = {
    'rgb': 'bf98004d272b46815e0147a96e931d1c7519928731feb602ff7f3f1ed12ad6b1',
    'backing': 'b8956bc3b5a5b090db213244d0de322b42d405c07d141e48dbe4c67dfe48b04b',
    'planes': 'a36e9cd641fa003b41c5e33036adac270f571c8bd9512c9f6e8657a2fb2c8272',
    'player': '448dcd8ad9a44d4b715e49623b6d9acea1dc3e73452a32625e9382ee52643b6d',
    'flight': flight.EXIT.actor_sha,
    'damage': '19730dfb782e0b2a166e062dfd6a3f0f60e19a480b5b20cdb3b4e0cd95771d76',
}
COUNTS = dict(boundaries=7000, placements=12, bombs=1146, markers=30, transients=7762,
              flames=1744, debris=373195, collapse=48340)

# Original instruction replay, distinct from the two observed DOS phases.
REPLAY = ReplayWindow(
    5, FIRST, LAST, FIRST - 2423, 110, 62,
    actors='d2bec47c37f7f66f6a05f7d57d99c051f3d9988ede910f3e7d03d021a32beb5d',
    damage='9b17acf09a6aad8f575a83e32748a2ae54cd860a3314140d30435506e6c05127',
    shared='7d80f3fda25bf85e77deb863a0910cf3116b3cd7a2952e904eab14f097d61d64',
    dos_elapsed='8a20e3dca09f7d9b5a10dbd7d8c3da0a3f88380ad98393f8b828cfcea5c28fa7',
    cpp_elapsed='cfddf53d5df3696cc60518c86e234b607bb8ffda4826ec6b382608981c099402',
    cursor='fb9ae5a2e647620cbd4e3d1682686f305d8285e2df79bf227d0ce3021200cbd6',
    ink='023fa9978b31a44ced0f9990c16a841acd71b67ab8c2b178501e32eb7f256dae',
    requests='e421a5b20f63736a618282b10a9f5d383a657bea53561d4e7cce17728f0a7f74',
)


def run(exe, case):
    require(sha256(ROUTE) == ROUTE_SHA == gate.original()['gate_route'], 'Level 5 gate input differs')
    # Both processes replay from startup. The scout retains at most 2,048 ticks.
    lines = ROUTE.read_text(encoding='ascii').splitlines()
    events = [line for line in lines[4:-1] if int(line.split()[1]) < JOIN]
    prefix = case / 'prefix.route'
    prefix.write_bytes(('\n'.join([*lines[:2], f'ticks {JOIN}', lines[3], *events, 'end', ''])).encode('ascii'))
    for first, last, pin in WINDOWS:
        destination = case / str(first)
        destination.mkdir()
        entry.run_pinned_route(exe, destination, prefix if last == JOIN else ROUTE, pin,
                               first=first, campaign=True, damage_storage=True)


def joined_rows(case):
    reels = entry.entry_reference()['score_reels']
    overlap = {}
    for first, last, pin in WINDOWS:
        part = case / str(first)
        folder = part / 'run'
        entry.check_reels(folder / 'result_reels.jsonl', reels)
        for row, raw, orders in campaign_rows(part, first=first, last=last, level=5, clear=last, route_sha=pin):
            phase = row['phase']
            pixels = read_ppm(safe_file(folder, row['frame'])) if phase == 'present' else None
            if row['tick'] == JOIN:
                # Bind all four phases, including input and after_nonplayers.
                sample = (json.dumps([row, orders], sort_keys=True, allow_nan=False), raw, pixels)
                if first == JOIN:
                    require(overlap.pop(phase, None) == sample, f'{JOIN} {phase}: campaign join differs')
                    continue
                overlap[phase] = sample
            yield row, raw, orders, pixels
    require(not overlap, 'incomplete Level 5 join')


def portal_frame(tick, phase, markers):
    # The portal is allocated after presentation and expires before the post-update at 15324.
    age = tick - 15309 - int(phase == 'present')
    active = 0 <= age < 15
    require(len(markers) == int(active), f'{tick} {phase}: portal presence differs')
    if not active:
        return None
    marker, = markers
    advance, counter = divmod(age + 2, 3)
    frame = 74 + advance
    timer = 8 - (age + 1) // 2
    require(all(type(v) is int for v in marker['state'] + marker['animation']) and
            marker['state'] == [344, 72, 0, 0, 0, 0, timer, frame, 11, 5] and
            marker['animation'] == [frame, 74, 79, counter, 2, 1, 1],
            f'{tick} {phase}: portal marker differs')
    return frame


def visual_xy(player):
    xy = [player['x'], player['y']]
    require(all(type(v) is int or (type(v) is float and v.is_integer()) for v in xy),
            'fractional Level 5 visual position')
    return [int(v) for v in xy]


def player_bytes(state, flags):
    p = state['players'][0]
    x, y = visual_xy(p)
    require(isinstance(flags, list) and len(flags) == 2 and all(type(v) is int and v in (0, 1) for v in flags),
            'invalid Level 5 HUD completion flags')
    return (struct.pack('<HIhhhhHHBIHH', state['logic_tick'], state['random_seed'], x, y,
                        p['vx8'], p['vy8'], p['frac_x'], p['frac_y'], p['health'][0], p['score'],
                        *state['progress'][:2]) + inventory_bytes(state['players']) + bytes(flags))


def compare(case):
    sprites = (entry.ROOT / 'BOMOMIMK.SPR').read_bytes()
    effects = CampaignEffects(sprites, FIRST, FIRST - 2423)
    timed = TimedActors(sprites)
    actor_pass = ActorHandoff(REPLAY)
    scratch = ActorScratch(REPLAY)
    hashes = {key: hashlib.sha256() for key in DOS if key != 'damage'}
    motion = flight.Flight(flight.EXIT)
    hashes['flight'] = motion.digest
    for row, raw, orders, pixels in joined_rows(case):
        scratch.observe(row)
        tick, phase, state = row['tick'], row['phase'], row['state']
        if phase == 'after_nonplayers':
            validate_state(state)
            actor_pass.observe(tick, raw, state)
            continue
        if phase not in backing.PHASES:
            continue
        if phase == 'present':
            validate_state(state)
            hashes['rgb'].update(pixels)
        gate.check_flow(state, tick, phase)
        expected = portal_frame(tick, phase, state['markers'])
        effects.observe(row, raw, orders, marker_frame=expected)
        hashes['backing'].update(raw)
        hashes['player'].update(player_bytes(state, row['hud_completion']))
        tiles, words = bytes.fromhex(state['tiles_hex']), bytes.fromhex(state['words_hex'])
        require(state['dimensions'] == [110, 62] and len(tiles) == 6820 and len(words) == 13640,
                'Level 5 plane geometry differs')
        hashes['planes'].update(tiles + words)
        frame = dict(frame=state['logic_tick'], rng=state['random_seed'], xy=visual_xy(state['players'][0]),
                     tiles=hashlib.sha256(tiles).hexdigest())
        motion.observe(state, dict(tick=tick, phase=phase, projection=frame))
        timed.observe(tick, phase, raw, tiles, frame)
    actor_pass.finish()
    scratch.finish()
    for name, digest in hashes.items():
        require(digest.hexdigest() == DOS[name], f'Level 5 {name} differs from DOS')
    totals = effects.finish(DOS['damage'], **COUNTS)
    return dict(status='match', first=FIRST, last=LAST, frames=LAST - FIRST + 1,
                join=JOIN, effects=totals, digests=DOS, motion=motion.report(), timed=timed.report(),
                original_fidelity_claim=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(entry.replay_checked(args.exe, args.out, run, compare), sort_keys=True))
