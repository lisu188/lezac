"""Verify consecutive natural Level 6 destruction windows against DOS."""
import argparse
from dataclasses import dataclass, field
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

@dataclass(frozen=True)
class Window:
    name: str
    first: int
    last: int
    route_sha: str
    data_sha: str
    initial_credit: int
    initial_display: int
    credits: dict
    display: dict
    health_changes: dict = field(default_factory=dict)

    @property
    def route(self):
        return entry.FIXTURE / (self.name+'.route')


TERRAIN = Window('terrain', FIRST, LAST, ROUTE_SHA, DATA_SHA, 0, 0, CREDIT, HUD)
RETREAT = Window('retreat', LAST, 19642,
    '7f8d7d4b2587b5c99f377b99f816e5536fe993e2a11df7c6778133a6eba8f2d0',
    'a30e2d1e594f6758d3ab933e1523b9d6876ab15e82e5026fa4e48cf802137c9f', 263, 8,
    {19307:279,19315:298,19324:310,19326:313,19365:319,19412:346,19415:362,19427:376,19434:382,
     19455:386,19477:400,19484:404,19498:436,19520:456,19574:481,19605:488,19634:500},
    {19233:9,19323:10,19353:11,19413:12,19443:14,19503:16,19593:17})
FRONTIER = Window('frontier', RETREAT.last, 20500,
    '7b37976ffd9a1f60cf7d8fd79efa90513dad84c7decaca2e92cc8d62c82f5a1f',
    'd411087ef9d7c6dea1ccd48940090bc903399b97ce52d116d379940676b2f87c', 500, 17,
    {19839:504}, {19653:18})
WESTERN_SHAFT = Window('western-shaft', RETREAT.last, 21500,
    'e4f9c73bbb59bed8b1e6690f9b756d8126b8cd425f14c6235735e9003494520f',
    'aea7385f51b52e19dd39ce29e6c1a9c54c983ffd0a9fdc2e15748aeca710f685', 500, 17,
    {19864:505,20117:509,20159:515,20227:534,20232:540,20238:549,20255:568,20387:582,20395:593,
     20404:614,20411:634,20419:646,20504:650,20513:672,20522:680,20542:705,20547:709,20580:713,
     20585:724,20596:733},
    {19653:18,20253:20,20403:21,20433:23,20523:24,20553:26},
    health_changes={19792:5,19793:4})


def validate_progress(rows, window=TERRAIN):
    require([r['tick'] for r in rows] == list(range(window.first,window.last+1)), 'terrain progress interval differs')
    credit, display = window.initial_credit, window.initial_display
    health = 6
    for r in rows:
        t = r['tick']
        display = window.display.get(t,display)
        for ph in upper.west.PHASES:
            if ph == 'post_update':
                credit = window.credits.get(t,credit)
                health = window.health_changes.get(t,health)
            s = r[ph]
            require((s['destroyed'],s['collected'],s['health'],s['flags'],s['hud']) ==
                    (credit,8,health,[1,0],[8,display,display]), f'{t} {ph}: terrain progress, health or HUD differs')


def predecessor(ref, window):
    if window == TERRAIN:
        return upper.original(ref)[0][-1], None
    require(window in (RETREAT, FRONTIER, WESTERN_SHAFT), 'unknown terrain window')
    rows, actors = original(ref, TERRAIN if window == RETREAT else RETREAT)
    return rows[-1], actors[-1]


def original(ref, window=TERRAIN):
    limit = 3_000_000 if window == WESTERN_SHAFT else 2_000_000
    with gzip.open(entry.FIXTURE/(window.name+'.json.gz'),'rb') as f:
        buf = f.read(limit+1)
    require(len(buf) <= limit and hashlib.sha256(buf).hexdigest() == window.data_sha,
            'Level 6 terrain reference fingerprint differs')
    data = entry.fidelity.strict_json(buf.decode('ascii'))
    require(data['format'] == f'lezac.level6.{window.name}.v1' and data['route'] == window.route_sha,
            'Level 6 terrain route binding differs')
    shared, actors = predecessor(ref, window)
    require(actors is None or actors == data['actors'][0], 'shared actor backing differs')
    rows = [shared,*data['tail']]
    entry.validate_rows(rows,window.first,window.last)
    validate_progress(rows,window)
    return rows,data['actors']


def compare(case, window=TERRAIN):
    ref = entry.original()
    rows,actors = original(ref,window)
    return entry.compare_route_rows(case,rows,window.first,window.last,window.route,window.route_sha,ref,actor_reference=actors)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    windows = parser.add_mutually_exclusive_group()
    for window in (RETREAT, FRONTIER, WESTERN_SHAFT):
        windows.add_argument('--'+window.name, dest='window', action='store_const', const=window)
    parser.set_defaults(window=TERRAIN)
    args = parser.parse_args()
    window = args.window
    result = entry.previous.replay_checked(args.exe,args.out,lambda exe,case:
            entry.previous.run_pinned_route(exe,case,window.route,window.route_sha,first=window.first,campaign=True),
            lambda case: compare(case,window))
    print(json.dumps(result,sort_keys=True))
