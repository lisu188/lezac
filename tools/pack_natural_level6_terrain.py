"""Regenerate the compact terrain oracle from the pinned private DOS capture."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import struct
import zipfile

import campaign_actor_backing as backing
import flame_state_projection as flames
import natural_level5_queues as queues
import natural_level6_terrain as terrain

SOURCES = {'capture.json':'cec04d468e17bfc93fa8881bcd7cb8a23ff1fb944294fa0ca7fa98dd9395e710',
           'handoff-rows.json':'962b4a4b7a3029f186494d3d6f457191e0cec0f9f664ff060377dfb19ee63639',
           'private-level5to6.zip':'9c4c412d4405a0154bd0e3874cd0b046246e8fa3e7529b561f25f00318f1f6ce'}
require = terrain.require
RETREAT_SOURCES = {'capture.json':'b179dccf9da60ce4d7ded1c694550e48751885eaf962c37e0e5ce7816e948911',
                   'handoff-rows.json':'554f871393f398be7fb7dbe81cf89255989dae3eca3fca66d2305c354ac298ca',
                   'private-level5to6.zip':'32de5c281d6cbdccf31e6d8dee265b7725fc73237bd1b40bd228fe1c7062de24'}
FRONTIER_SOURCES = {'capture.json':'b5a6e840744f245d08a43aaa75443ba796688af9fe317309b3de3555515e2ea4',
                    'handoff-rows.json':'167232c1937cd9e8d3916a0560e81eb4cce2c2b3dab9f90a3b7ff0e7fdc5fa4e',
                    'private-level5to6.zip':'95ae28c24d73d2a6a36e0026c7b59880eddabd5af919008c64003fa2a3e6db1e'}
WESTERN_SHAFT_SOURCES = {
    'capture.json':'53b2b93fc46ce9c4525c730e65041353dc47c774eb151b0230e2f4bf723ede85',
    'handoff-rows.json':'234ddb6c0f96153cd1c2ddf67ec39349dc44ff9700cbef51ed1f72305fa81684',
    'private-level5to6.zip':'ec4bc457374bad495b4cdf1049c6783c6d51f6e6dac907487288b8e3cfc9e5be',
}


def pack(dos, out, *, retreat=False, frontier=False, western_shaft=False):
    entry = terrain.entry
    require(sum((retreat,frontier,western_shaft)) <= 1, 'incompatible terrain windows')
    if western_shaft:
        window, sources, frames = terrain.WESTERN_SHAFT, WESTERN_SHAFT_SOURCES, 1859
    elif frontier:
        window, sources, frames = terrain.FRONTIER, FRONTIER_SOURCES, 859
    elif retreat:
        window, sources, frames = terrain.RETREAT, RETREAT_SOURCES, 411
    else:
        window, sources, frames = terrain.TERRAIN, SOURCES, 2732
    for name,pin in sources.items():
        require(entry.fidelity.sha256(dos/name) == pin, 'terrain capture identity differs: '+name)
    meta,raw = (json.loads((dos/n).read_bytes()) for n in ('capture.json','handoff-rows.json'))
    ref = entry.original()
    require(meta['restored'] is True and meta['child_terminal'] is True and
            meta['level6_frames'] == len(raw['level6']) == frames and
            raw['route'] == meta['level5_route_sha256'] == window.route_sha and
            [h['reels'] for h in meta['handoffs']] == entry.previous.entry_reference()['score_reels']+[ref['fifth_reel']],
            'terrain capture or preceding reels differ')
    rows,actors = [],[]
    digest = lambda b: hashlib.sha256(b).hexdigest()
    with zipfile.ZipFile(dos/'private-level5to6.zip') as ar:
        for r in raw['level6']:
            t = r['tick']
            if t < window.first:continue
            row = dict(tick=t,rgb=r['rgb'])
            rgb = ar.read(f'rgb-{t}.bin')
            require(len(rgb) == 192000 and digest(rgb) == row['rgb'], 'terrain RGB source differs')
            pair = []
            for ph in backing.PHASES:
                ds = ar.read(f'ds-6-{t}-{ph}.bin')
                planes = ar.read(f'planes-{t}-{ph}.bin')
                s = dict(r[ph])
                require(len(ds) == 65536 and len(planes) == 34560 and
                        (digest(planes[:11520]),digest(planes[11520:])) == (s['tiles'],s['words']) and
                        (ds[0x79b7],ds[0x79b4],ds[0x79b3]) == (6,111,40) and
                        struct.unpack_from('<HH',ds,0x78c6) == (2724,s['destroyed']) and
                        ds[0x1bac] == s['health'] and list(ds[0x79c5:0x79c7]) == s['flags'],
                        'terrain map, health or counter source differs')
                s.update(hud=[int.from_bytes(ds[0x208a:0x208c],'little'),ds[0x79b6],ds[0x79b5]],
                         motion=[ds[0x1b8a],int.from_bytes(ds[0x1b96:0x1b98],'little')],
                         records=digest(queues.eastern_sample(queues.original_digest(t,ph,ds),flames.native_flames(ds))))
                row[ph] = s
                pair.append(backing.original_pair(ds))
            rows.append(row)
            actors.append(pair)
    entry.validate_rows(rows,window.first,window.last)
    terrain.validate_progress(rows,window)
    shared, backing_pair = terrain.predecessor(ref, window)
    require(rows[0] == shared and (backing_pair is None or actors[0] == backing_pair),
            'previous original frame or actor storage differs')
    data = dict(format=f'lezac.level6.{window.name}.v1',route=window.route_sha,sources=sources,tail=rows[1:],actors=actors)
    buf = json.dumps(data,sort_keys=True,separators=(',',':')).encode('ascii')
    with out.open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0,filename='') as z:z.write(buf)
    print('terrain oracle:',len(buf),digest(buf))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dos',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    windows = parser.add_mutually_exclusive_group()
    windows.add_argument('--retreat',action='store_true')
    windows.add_argument('--frontier',action='store_true')
    windows.add_argument('--western-shaft',action='store_true')
    args = parser.parse_args()
    pack(args.dos,args.out,retreat=args.retreat,frontier=args.frontier,western_shaft=args.western_shaft)
