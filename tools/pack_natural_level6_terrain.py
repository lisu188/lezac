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


def pack(dos, out):
    entry = terrain.entry
    for name,pin in SOURCES.items():
        require(entry.fidelity.sha256(dos/name) == pin, 'terrain capture identity differs: '+name)
    meta,raw = (json.loads((dos/n).read_bytes()) for n in ('capture.json','handoff-rows.json'))
    ref = entry.original()
    require(meta['restored'] is True and meta['child_terminal'] is True and
            meta['level6_frames'] == len(raw['level6']) == 2732 and
            raw['route'] == meta['level5_route_sha256'] == terrain.ROUTE_SHA and
            [h['reels'] for h in meta['handoffs']] == entry.previous.entry_reference()['score_reels']+[ref['fifth_reel']],
            'terrain capture or preceding reels differ')
    rows,actors = [],[]
    digest = lambda b: hashlib.sha256(b).hexdigest()
    with zipfile.ZipFile(dos/'private-level5to6.zip') as ar:
        for r in raw['level6']:
            t = r['tick']
            if t < terrain.FIRST:continue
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
                        list(ds[0x79c5:0x79c7]) == s['flags'], 'terrain map or counter source differs')
                s.update(hud=[int.from_bytes(ds[0x208a:0x208c],'little'),ds[0x79b6],ds[0x79b5]],
                         motion=[ds[0x1b8a],int.from_bytes(ds[0x1b96:0x1b98],'little')],
                         records=digest(queues.eastern_sample(queues.original_digest(t,ph,ds),flames.native_flames(ds))))
                row[ph] = s
                pair.append(backing.original_pair(ds))
            rows.append(row)
            actors.append(pair)
    entry.validate_rows(rows,terrain.FIRST,terrain.LAST)
    terrain.validate_progress(rows)
    require(rows[0] == terrain.upper.original(ref)[0][-1], 'prior upper-room frame differs')
    data = dict(format='lezac.level6.terrain.v1',route=terrain.ROUTE_SHA,sources=SOURCES,tail=rows[1:],actors=actors)
    buf = json.dumps(data,sort_keys=True,separators=(',',':')).encode('ascii')
    with out.open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0,filename='') as z:z.write(buf)
    print('terrain oracle:',len(buf),digest(buf))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dos',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    pack(args.dos,args.out)
