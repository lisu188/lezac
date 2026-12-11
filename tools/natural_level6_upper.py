"""Verify the naturally earned eighth Level 6 objective, not the level exit."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

import level6_monster_projection as monsters
import natural_level6_west as west

entry = west.entry
require = entry.require
FIRST, LAST = west.LAST, 18197
ROUTE = entry.FIXTURE / 'upper-objectives.route'
ROUTE_SHA = 'c9098b3f8d99cef20013500a66764284c8b0671fce5653aa61f92eebada97a35'
DATA_SHA = '14caa04fc3e232975c54fb02fbc51a07fac443b28c19863d199f9c8f12ee6873'
PICKUPS = {17196:(83,29), 17396:(94,13), 17825:(132,26), 18102:(61,25)}


def original(ref):
    with gzip.open(entry.FIXTURE / 'upper-objectives.json.gz','rb') as stream:
        buf = stream.read(2_000_001)
    require(len(buf) <= 2_000_000 and hashlib.sha256(buf).hexdigest() == DATA_SHA,
            'upper Level 6 original fingerprint differs')
    data = entry.fidelity.strict_json(buf.decode('ascii'))
    require(data['format'] == 'lezac.level6.upper-objectives.v1' and data['route'] == ROUTE_SHA,
            'upper Level 6 route binding differs')
    rows = [west.original(ref)[0][-1], *data['tail']]
    entry.validate_rows(rows, FIRST, LAST)
    for r in rows:
        t = r['tick']
        for ph in west.PHASES:
            s = r[ph]
            collected = 4 + sum(p < t or (p == t and ph == 'post_update') for p in PICKUPS)
            require((s['collected'],s['health'],s['destroyed'],s['flags']) ==
                    (collected,6,0,[int(t >= 18103),0]), f'{t} {ph}: upper Level 6 progress differs')
    require(len(data['monsters']) == len(rows) and all(len(pair) == 2 for pair in data['monsters']),
            'upper Level 6 monster interval differs')
    return rows, data['markers'], data['monsters']


def check_upper(state, tick, phase, markers, monster_ref):
    if tick == 17265:
        cell = 50*180+67
        tiles = bytes.fromhex(state['tiles_hex'])
        words = bytes.fromhex(state['words_hex'])
        require(len(tiles) == 180*64 and len(words) == 2*len(tiles) and
                (tiles[cell], int.from_bytes(words[2*cell:2*cell+2],'little')) ==
                ((109,16505) if phase == 'present' else (0,0)),
                f'{tick} {phase}: off-screen monster consumption differs')
    if tick in PICKUPS:
        x,y = PICKUPS[tick]
        tiles = bytes.fromhex(state['tiles_hex'])
        require(len(tiles) == 180*64 and tiles[180*y+x] == (111 if phase == 'present' else 0),
                f'{tick} {phase}: upper objective cell differs')
    west.check_west(state, tick, phase, markers)
    actual = monsters.cpp_rows(state)
    require([len(actual),monsters.digest(actual)] == monster_ref,
            f'{tick} {phase}: live monster records differ')


def compare(case):
    ref = entry.original()
    rows, markers, actor_refs = original(ref)
    def extra(state, tick, phase):
        check_upper(state, tick, phase, markers, actor_refs[tick-FIRST][west.PHASES.index(phase)])
    return entry.compare_route_rows(case, rows, FIRST, LAST, ROUTE, ROUTE_SHA, ref, extra=extra)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    result = entry.previous.replay_checked(args.exe, args.out, lambda exe, case:
            entry.previous.run_pinned_route(exe, case, ROUTE, ROUTE_SHA, first=FIRST, hud_completion=True), compare)
    print(json.dumps(result,sort_keys=True))
