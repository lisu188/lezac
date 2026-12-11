"""Verify the naturally reached western Level 6 pad and objectives two through four."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

import natural_level6_entry as entry

FIRST, LAST = entry.PICKUP_LAST, 17093
ROUTE = entry.FIXTURE / 'western-objectives.route'
ROUTE_SHA = 'd39ea3aed4fe5483e2725d57e9497ac1637c46a51bc22157b49ece0d57027464'
DATA_SHA = '947567275a01edb9f60e34e415a3a2b4aa91231f130f5f2f628a7afd245eaed0'
PICKUPS = {16905:(28,55), 17029:(29,33), 17077:(42,24)}
PHASES = ('present', 'post_update')
require = entry.require


def original(ref):
    with gzip.open(entry.FIXTURE / 'western-objectives.json.gz', 'rb') as f:
        buf = f.read(700_001)
    require(len(buf) <= 700_000 and hashlib.sha256(buf).hexdigest() == DATA_SHA,
            'western Level 6 reference fingerprint differs')
    data = entry.fidelity.strict_json(buf.decode('ascii'))
    require(data['format'] == 'lezac.level6.western-objectives.v1' and data['route'] == ROUTE_SHA,
            'western Level 6 route binding differs')
    rows = [entry.pickup_rows(ref['entry'][-1])[-1], *data['tail']]
    entry.validate_rows(rows, FIRST, LAST)
    awards = [(r['tick'], r['present']['collected'], r['post_update']['collected']) for r in rows
              if r['present']['collected'] != r['post_update']['collected']]
    require(awards == [(16905,1,2), (17029,2,3), (17077,3,4)], 'western objective awards differ')
    require(all(r[ph]['health'] == 6 and r[ph]['destroyed'] == 0 for r in rows for ph in PHASES),
            'western original health or destruction differs')
    return rows, data['markers']


def check_west(state, tick, phase, markers):
    if tick in PICKUPS:
        x,y = PICKUPS[tick]
        tiles = bytes.fromhex(state['tiles_hex'])
        require(len(tiles) == 180*64 and tiles[180*y+x] == (111 if phase == 'present' else 0),
                f'{tick} {phase}: western objective cell differs')
    got = [dict(state=m['state'], animation=m['animation']) for m in state['markers']]
    require(got == markers.get(f'{tick}:{phase}', []), f'{tick} {phase}: western pad marker differs')


def compare(case):
    ref = entry.original()
    rows, markers = original(ref)
    return entry.compare_route_rows(case, rows, FIRST, LAST, ROUTE, ROUTE_SHA, ref,
                                    extra=lambda s,t,ph: check_west(s,t,ph,markers))


def replay(exe, out):
    return entry.previous.replay_checked(exe, out, lambda binary, case:
            entry.previous.run_pinned_route(binary, case, ROUTE, ROUTE_SHA, first=FIRST, hud_completion=True), compare)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(replay(args.exe, args.out), sort_keys=True))
