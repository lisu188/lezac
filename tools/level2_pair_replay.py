"""Common two-player Level 2 replay from the original menu and input stream."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import flame_state_projection as flames
import campaign_actor_backing as backing
import level1_fidelity as fidelity
import natural_explosion_playback as blast
import natural_level2 as level2
import natural_level5_entry as campaign
import two_player_handoff as handoff

require = fidelity.require
FIRST = handoff.INTRO + 1
PHASES = ('input', 'present', 'after_nonplayers', 'post_update')
# 10 initial records, four per playing tick, three during results and intro.
FIRST_SEQ = 10 + 4 * (handoff.CLEAR - handoff.FIRST + 1) + 3 * (handoff.INTRO - handoff.CLEAR)


def make_route(last, controls):
    require(fidelity.sha256(handoff.ROUTE) == handoff.ROUTE_SHA, 'two-player handoff changed')
    prefix, _, _ = handoff.ROUTE.read_bytes().partition(b'event 742 down x')
    require(prefix.endswith(b'event 731 up return\n'), 'wrong Level 2 input boundary')
    return prefix.replace(b'ticks 932\n', f'ticks {last}\n'.encode('ascii'), 1) + controls + b'end\n'


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode('ascii')


def contact_bytes(row, where):
    """DS:79E8..9 damage counts, then DS:79AE..F one-based reward kinds, in player order."""
    latches = row['pickup_latches']
    require(type(latches) is list and len(latches) == 2, where + ': expected two pickup latches')
    values = [player['health'][4] for player in row['state']['players']] + latches
    require(len(values) == 4 and all(type(value) is int and 0 <= value <= 255 for value in values),
            where + ': malformed player contact bytes')
    return bytes(values)


def checkpoints(case, name, last, expected, *, caption=range(0)):
    """Read both synchronized traces, accounting for the missing nonplayer pass during captions."""
    route, run = case / 'route.txt', case / 'run'
    require(fidelity.sha256(route) == expected['route'], 'wrong input route')
    settings, events = fidelity.read_route(route, campaign_start=FIRST)
    retained = 'damage' in expected
    pickups = 'contacts' in expected
    require(not pickups or retained, f'{name}: player contacts require retained damage')
    count = (last - FIRST + 1) * len(PHASES) - len(caption)
    with (run / 'trace.jsonl').open(encoding='ascii') as stream, backing.open_storage(case, FIRST, count) as physical:
        header = fidelity.strict_json(stream.readline())
        require(header['kind'] == 'header' and header['schema'] == 'lezac.level1.scout.v1'
                and header['route_fnv1a64'] == fidelity.fnv1a64(route.read_bytes())
                and header['ticks'] == settings['ticks'] == last and header['capture_from_tick'] == FIRST
                and header['actor_storage_mode'] == 'production-owned' and header['legacy_actor_seed_adapter'] is False
                and header['input_model'] == 'sdl-events-original-intro-wait-v1'
                and header['original_fidelity_claim'] is False, 'unexpected App replay protocol')
        require(header.get('damage_storage') == 'retained-damage-v1' if retained else 'damage_storage' not in header,
                f'{name}: wrong damage storage protocol')
        require(header.get('pickup_latches') == 'two-player-v1' if pickups else 'pickup_latches' not in header,
                f'{name}: wrong pickup latch protocol')
        seq = FIRST_SEQ
        for tick in range(FIRST, last + 1):
            for phase in PHASES:
                if phase == 'after_nonplayers' and tick in caption:
                    continue
                row = fidelity.strict_json(stream.readline())
                where = f'{name} {tick} {phase}'
                require(row['kind'] == 'checkpoint' and (row['tick'], row['phase'], row['seq']) == (tick, phase, seq)
                        and row['events'] == events.get(tick-1, []), where + ': wrong checkpoint or input')
                seq += 1
                raw, orders = physical(row)
                boundary = retained and phase in backing.PHASES
                require(('damage_storage_hex' in row) == boundary, where + ': misplaced or missing damage storage')
                require(('pickup_latches' in row) == (pickups and phase != 'input'),
                        where + ': misplaced or missing pickup latches')
                if phase == 'input':
                    continue
                state = row['state']
                fidelity.validate_state(state)
                require(state['level'] == 2 and state['dimensions'] == [100, 53] and state['player_count'] == 2,
                        where + ': wrong level or player count')
                rgb = None
                if phase == 'present':
                    require(row['frame'] == f'frame_{tick:06d}.ppm', where + ': wrong frame')
                    rgb = fidelity.read_ppm(fidelity.safe_file(run, row['frame']))
                yield row, raw, orders, rgb
        footer = fidelity.strict_json(stream.readline())
        require(footer['kind'] == 'complete' and footer['retained_checkpoints'] == count and not stream.read(1),
                'incomplete or trailing App replay')


def check_case(case, name, last, expected, observe, *, tables=level2.cpp_tables):
    hashes = {key: hashlib.sha256() for key in ('rgb', 'actors', 'terrain', 'states', 'live', 'weapons', 'flames')}
    retained = 'damage' in expected
    if retained:
        hashes.update(damage=hashlib.sha256(), boundary_actors=hashlib.sha256())
    if 'contacts' in expected:
        hashes.update(contacts=hashlib.sha256(), boundary_contacts=hashlib.sha256())
    require(hashes.keys() == expected.keys() - {'route'}, f'{name}: unexpected replay digests')
    indices = blast.sprite_indices((level2.ROOT / 'BOMOMIMK.SPR').read_bytes())
    boundaries = bombs = transients = 0
    for row, raw, orders, rgb in checkpoints(case, name, last, expected):
        tick, phase, state = row['tick'], row['phase'], row['state']
        where = f'{name} {tick} {phase}'
        if rgb is not None:
            hashes['rgb'].update(rgb)
        observe(name, tick, phase, state, raw)
        if 'contacts' in hashes:
            contacts = contact_bytes(row, where)
            hashes['contacts'].update(contacts)
            if phase in backing.PHASES:
                hashes['boundary_contacts'].update(contacts)
        # The DOSBox runs have two boundaries per tick. The calibrated
        # continuation also covers the intervening non-player update.
        if retained and phase in backing.PHASES:
            ds = blast.damage_projection(state, row['damage_storage_hex'], hashes['damage'])
            hashes['boundary_actors'].update(raw)
            boundaries += 1
        else:
            ds = bytearray(65536)
        blast.check_actor_playback(state, ds, raw, orders, indices, where)
        bombs += len(state['bombs'])
        transients += len(state['transients'])
        # Four counts, zero-based type, chord duration, fire latch, in slot order.
        for player in state['players']:
            hashes['weapons'].update(bytes((*player['inventory'], player['cooldowns'][2],
                                            player['waiting'][3])))
        hashes['flames'].update(encoded(flames.cpp_flames(state)))
        hashes['actors'].update(raw)
        hashes['terrain'].update(bytes.fromhex(state['tiles_hex']))
        hashes['terrain'].update(bytes.fromhex(state['words_hex']))
        hashes['states'].update(encoded([state['logic_tick'], state['random_seed'],
                                         *(player['score'] for player in state['players'])]))
        hashes['live'].update(encoded(tables(state)))
    for key, digest in hashes.items():
        require(digest.hexdigest() == expected[key], f'{name}: {key} differs from original')
    return boundaries, bombs, transients


def run_suite(description, label, expected, routes, observe, *, tables=level2.cpp_tables):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    require(routes.keys() == expected.keys(), 'wrong Level 2 route set')
    frames = 0
    recorded = boundaries = bombs = transients = 0
    for name, (last, controls) in routes.items():
        with tempfile.TemporaryDirectory(dir=args.out.resolve()) as tmp:
            case = Path(tmp)
            source = case / 'controls.route'
            source.write_bytes(make_route(last, controls))
            retained = 'damage' in expected[name]
            campaign.run_pinned_route(args.exe, case, source, expected[name]['route'], first=FIRST,
                                      campaign=True, damage_storage=retained, pickup_latches='contacts' in expected[name])
            samples, timed, sprites = check_case(case, name, last, expected[name], observe, tables=tables)
            recorded += int(retained)
            boundaries += samples
            bombs += timed
            transients += sprites
            frames += last - FIRST + 1
    print(f'{label}=ok routes={len(routes)} frames={frames} states={3 * frames} '
          f'checkpoint_continuation=1 fresh_dosbox=0 whole_game_claim=0 '
          f'dosbox_recordings={recorded} damage_boundaries={boundaries} bombs={bombs} transients={transients}')
