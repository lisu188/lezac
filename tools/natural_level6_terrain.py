"""Verify the naturally earned first 263 Level 6 destruction credits."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

import natural_level6_upper as upper

entry = upper.entry
require = entry.require
FIRST, LAST = upper.LAST, 19232
ROUTE = entry.FIXTURE / 'terrain.route'
ROUTE_SHA = 'e1616bf404d2a0791e91a3b6435f76f8d7299ec06a179797cd7b3580c19510f2'
DATA_SHA = '8b0279234d2f759f7301c6ca84df4bd73fdcd9728288a3932ef88faf41d0ab90'
CREDIT = {18314:5,18359:22,18372:28,18381:40,18388:62,18418:82,18762:97,18789:103,
          19017:108,19025:130,19052:143,19063:157,19073:175,19082:187,19091:210,
          19140:231,19220:249,19228:263}
HUD = {18393:2,18423:3,19053:5,19083:6,19113:7,19143:8}


def validate_progress(rows):
    require([r['tick'] for r in rows] == list(range(FIRST,LAST+1)), 'terrain progress interval differs')
    credit = display = 0
    for r in rows:
        t = r['tick']
        display = HUD.get(t,display)
        for ph in upper.west.PHASES:
            if ph == 'post_update':
                credit = CREDIT.get(t,credit)
            s = r[ph]
            require((s['destroyed'],s['collected'],s['health'],s['flags'],s['hud']) ==
                    (credit,8,6,[1,0],[8,display,display]), f'{t} {ph}: terrain credit or HUD differs')


def original(ref):
    with gzip.open(entry.FIXTURE/'terrain.json.gz','rb') as f:
        buf = f.read(2_000_001)
    require(len(buf) <= 2_000_000 and hashlib.sha256(buf).hexdigest() == DATA_SHA,
            'Level 6 terrain reference fingerprint differs')
    data = entry.fidelity.strict_json(buf.decode('ascii'))
    require(data['format'] == 'lezac.level6.terrain.v1' and data['route'] == ROUTE_SHA,
            'Level 6 terrain route binding differs')
    rows = [upper.original(ref)[0][-1],*data['tail']]
    entry.validate_rows(rows,FIRST,LAST)
    validate_progress(rows)
    return rows,data['actors']


def compare(case):
    ref = entry.original()
    rows,actors = original(ref)
    return entry.compare_route_rows(case,rows,FIRST,LAST,ROUTE,ROUTE_SHA,ref,actor_reference=actors)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    result = entry.previous.replay_checked(args.exe,args.out,lambda exe,case:
            entry.previous.run_pinned_route(exe,case,ROUTE,ROUTE_SHA,first=FIRST,campaign=True), compare)
    print(json.dumps(result,sort_keys=True))
