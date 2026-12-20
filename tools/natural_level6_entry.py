"""Verify the naturally earned Level 5 exit and first playable Level 6 frames."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

import natural_level5_entry as previous
import natural_level5_queues as queues
import flame_state_projection as flames
import level5_flyer_motion as flight
from natural_route_window import compare_window

fidelity = previous.fidelity
require = fidelity.require
FIXTURE = previous.ROOT / 'tests/fixtures/natural_level6_entry'
ROUTE_SHA = '0319a795b97022b8677c1069c6cd481ade7c62a340b44494947c3714ecdec516'
REFERENCE_SHA = '2c26bd26574f5665927bacee233249264d87a3d95f4930964c37632dde4c17dc'
PICKUP_SHA = '0e7f705314896eef9223d262a2dfcbc3799f32b4cc7375df8143b75b8c0c63ce'
PICKUP_ROUTE_SHA = 'ca8a042acc3806091df82fe780edabf67f58b1bf688897d0598f872432d1547c'
GATE_FIRST, GATE_LAST = flight.GATE.first, flight.GATE.last
ENTRY_FIRST, ENTRY_LAST = 16501, 16515
PICKUP_LAST = 16636
PICKUP_CELLS = {16589: (148, 55, 114), 16608: (140, 54, 111)}


def original():
    with gzip.open(FIXTURE / 'original.json.gz', 'rb') as stream:
        raw = stream.read(2_000_001)
    require(len(raw) <= 2_000_000 and hashlib.sha256(raw).hexdigest() == REFERENCE_SHA,
            'Level 6 original reference fingerprint differs')
    expected = fidelity.strict_json(raw.decode('ascii'))
    require(expected['format'] == 'lezac.natural-level6-entry.v1' and expected['route'] == ROUTE_SHA,
            'Level 6 original route binding differs')
    return expected


def validate_rows(rows, first, last):
    require([r['tick'] for r in rows] == list(range(first, last + 1)), 'original gameplay interval differs')
    if first == GATE_FIRST:
        by_tick = {r['tick']: r for r in rows}
        before, award = (by_tick[15572][phase] for phase in ('present', 'post_update'))
        require((before['destroyed'], award['destroyed'], award['collected'], award['health']) == (640, 657, 8, 6),
                'original Level 5 threshold award differs')
        flags = [r['tick'] for r in rows if r['present']['flags'] == [1, 1]]
        eligible = [(r['tick'], phase) for r in rows for phase in ('present', 'post_update')
                    if r[phase]['flags'] == [1, 1] and r[phase]['collapse'] == 0]
        require(flags == list(range(15593, last + 1)) and eligible == [(last, 'post_update')],
                'original Level 5 gate timing differs')
    else:
        require(all(r[ph]['level'] == 6 and (r[ph]['width'], r[ph]['height']) == (180, 64)
                    for r in rows for ph in ('present', 'post_update')), 'original Level 6 geometry differs')


def pickup_rows(shared):
    with gzip.open(FIXTURE / 'first-objective.json.gz', 'rb') as stream:
        raw = stream.read(200_001)
    require(len(raw) <= 200_000 and hashlib.sha256(raw).hexdigest() == PICKUP_SHA,
            'Level 6 pickup reference fingerprint differs')
    data = fidelity.strict_json(raw.decode('ascii'))
    require(data['format'] == 'lezac.level6.first-objective.v1' and data['route'] == PICKUP_ROUTE_SHA
            and (data['objective_tile'], data['required']) == (111, 8), 'Level 6 pickup source differs')
    rows = [shared] + data['tail']
    validate_rows(rows, ENTRY_LAST, PICKUP_LAST)
    changes = [(r['tick'], a['score'], b['score'], a['collected'], b['collected'])
               for r in rows for a,b in [(r['present'], r['post_update'])]
               if a['score'] != b['score'] or a['collected'] != b['collected']]
    require(changes == [(16589, 80010, 81010, 0, 0), (16608, 81010, 83010, 0, 1)],
            'Level 6 score-only or objective pickup boundary differs')
    return rows


def check_pickup_cell(tiles, tick, phase):
    x, y, tile = PICKUP_CELLS[tick]
    require(len(tiles) == 180*64 and tiles[180*y+x] == (tile if phase == 'present' else 0),
            f'{tick} {phase}: Level 6 pickup cell differs')


def check_trigger_cells(tiles, tick, phase):
    changed = tick == 16589 and phase == 'post_update'
    require(len(tiles) == 180*64 and (tiles[180*53+142], tiles[180*54+142]) ==
            ((97, 96) if changed else (37, 38)), f'{tick} {phase}: ladder trigger timing differs')


def check_flow(state, tick, phase):
    results = int(tick == GATE_LAST and phase == 'post_update')
    menu, _, paused, intro, outro = state['flow'][:5]
    require((menu, paused, intro, outro) == (0, 0, 0, results) and state['intro'][0] == 0
            and bool(state['outro'][0]) == bool(results), f'{tick} {phase}: level flow differs')


def compare_state(state, want):
    target = want['projection']
    records = queues.eastern_sample(queues.cpp_digest(want['tick'], want['phase'], state), flames.cpp_flames(state))
    got = dict(previous.projection(state), level=state['level'], width=state['dimensions'][0],
               height=state['dimensions'][1], collapse=len(state['collapse']), hud=state['hud'][:3],
               motion=state['players'][0]['sprite'][2:4], records=hashlib.sha256(records).hexdigest())
    expected = {k: v for k, v in target.items() if k != 'flags'}
    if got != expected:
        raise fidelity.EvidenceError(f"{want['tick']} {want['phase']}: Level {target['level']} "
                                    f"projection differs: {fidelity.first_difference(expected, got)}")
    check_flow(state, want['tick'], want['phase'])


def window_input(ref, gate, pickup):
    if pickup:
        require(not gate, 'incompatible Level 6 replay windows')
        return ENTRY_LAST, PICKUP_LAST, FIXTURE / 'first-objective.route', PICKUP_ROUTE_SHA
    if gate:
        return GATE_FIRST, GATE_LAST, FIXTURE / 'gate.route', ref['gate_route']
    return ENTRY_FIRST, ENTRY_LAST, FIXTURE / 'entry.route', ref['route']


def compare_route_rows(case, rows, first, last, route, pin, ref, *, gate=False, extra=None, actor_reference=None):
    require(fidelity.sha256(case / 'route.txt') == fidelity.sha256(route) == pin,
            'natural exit replay input differs')
    settings, events = fidelity.read_route(case / 'route.txt', campaign_start=first if actor_reference is not None else None)
    validate_rows(rows, first, last)
    by_tick = {r['tick']:r for r in rows}
    for r in rows:
        require(r['present']['flags'] == r['post_update']['flags'], 'original HUD latches changed at wrong boundary')
    expected = {(r['tick'],ph):dict(tick=r['tick'], phase=ph, projection=r[ph], rgb_sha256=r['rgb'])
                for r in rows for ph in ('present', 'post_update')}
    flyers = flight.Flight(flight.GATE) if gate else None
    def check(state, want):
        compare_state(state, want)
        if flyers is not None:
            flyers.observe(state, want)
        if extra is not None:
            extra(state, want['tick'], want['phase'])
    result = compare_window(case, first=first, last=last, settings=settings, events=events, expected=expected,
                            asset_root=previous.ROOT, compare_state=check,
                            hud_completion=lambda t: by_tick[t]['present']['flags'], actor_reference=actor_reference)
    seqs = previous.entry_reference()['score_reels']
    if not gate:
        seqs = seqs + [ref['fifth_reel']]
    result['result_reels_by_level'] = previous.check_reels(case / 'run/result_reels.jsonl', seqs,
            expected_sizes=[42, 34, 58, 42] if gate else [42, 34, 58, 42, 58])
    if flyers is not None:
        result.update(flyers.report())
    return result


def compare_case(case, ref, gate, pickup=False):
    first, last, route, pin = window_input(ref, gate, pickup)
    rows = pickup_rows(ref['entry'][-1]) if pickup else ref['gate' if gate else 'entry']
    def check_pickup(state, tick, phase):
        if tick in PICKUP_CELLS:
            check_pickup_cell(bytes.fromhex(state['tiles_hex']), tick, phase)
        if tick in (16588, 16589):
            check_trigger_cells(bytes.fromhex(state['tiles_hex']), tick, phase)
    return compare_route_rows(case, rows, first, last, route, pin, ref, gate=gate,
                              extra=check_pickup if pickup else None)


def replay(exe, out, gate, pickup=False):
    ref = original()
    first, _, route, pin = window_input(ref, gate, pickup)
    return previous.replay_checked(exe, out,
            lambda binary, case: previous.run_pinned_route(binary, case, route,
                pin, first=first, hud_completion=True), lambda case: compare_case(case, ref, gate, pickup))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--gate', action='store_true')
    modes.add_argument('--first-objective', action='store_true')
    args = parser.parse_args()
    print(json.dumps(replay(args.exe, args.out, args.gate, args.first_objective), sort_keys=True))
