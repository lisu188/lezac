"""Bind production-owned actor storage and selected typed fields to natural DOS frames."""
from contextlib import contextmanager
import hashlib
import json
import struct

import bomb_state_projection as bombs
import level1_fidelity as fidelity
import level6_monster_projection as monsters

require = fidelity.require
LAYOUT = (('player1',38), ('actors',1178), ('visuals',264), ('links',128))
PHASES = ('present','post_update')


def original_backing(ds):
    require(len(ds) == 65536, 'incomplete DOS actor storage')
    return b''.join(ds[i:i+n] for i,n in ((0x1b88,38),(0x1bae,1178),(0xc21e,264),
                     (0x79ea,128),(0x208d,1),(0xc496,1),(0x2072,2)))


def cpp_backing(r):
    count, visual, result = r['count'],r['visual_count'],r['success']
    require(fidelity.integer(count,0,30) and fidelity.integer(visual,0,32) and
            fidelity.integer(result,0,65535), 'invalid owned actor counters')
    parts = []
    for key,n in LAYOUT:
        value = r[key+'_hex']
        require(type(value) is str and len(value) == 2*n, f'invalid owned {key} extent')
        part = bytes.fromhex(value)
        require(part.hex() == value, f'invalid owned {key} bytes')
        parts.append(part)
    return b''.join(parts) + struct.pack('<BBH',count,visual,result)


def typed_digest(kinds,spawners,bomb_rows,live):
    value = [kinds,spawners,bomb_rows,monsters.digest(live)]
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode('ascii')).hexdigest()


def original_sources(ds):
    require(len(ds) == 65536 and ds[0x79a6] == 4, 'unexpected Level 6 spawner extent')
    return [[ds[0x74c6+30*i+j] for j in (9,10,27)] for i in range(4)]


def original_pair(ds):
    raw = original_backing(ds)
    require(ds[0x208d] <= 30, 'unexpected Level 6 actor extent')
    kinds = [ds[0x1bd4+38*i] for i in range(ds[0x208d])]
    spawners = original_sources(ds)
    return [hashlib.sha256(raw).hexdigest(),
            typed_digest(kinds,spawners,bombs.native_bombs(ds),monsters.original_rows(ds))]


def cpp_kinds(state):
    actors = [(v['order'],v['identity'][0]) for v in state['monsters']]
    actors.extend((v['order'],13+v['type']) for v in state['bombs'])
    actors.extend((v['order'],19+v['state'][0]) for v in state['rewards'])
    actors.extend((v['order'],v['state'][6]) for v in state['transients'])
    actors.extend((v['order'],v['state'][8]) for v in state['markers'])
    require(len(actors) <= 30 and len({i for i,_ in actors}) == len(actors) and
            all(fidelity.integer(i,1,2**64-1) for i,_ in actors), 'invalid typed actor orders')
    return sorted(actors)


@contextmanager
def open_storage(case, first, checkpoints):
    """Read each physical record in lockstep with the corresponding App checkpoint."""
    def line(stream):
        buf = stream.readline(32769)
        require(0 < len(buf) <= 32768, 'missing or oversized owned actor record')
        return fidelity.strict_json(buf)
    with (case/'run/actor_storage.jsonl').open(encoding='ascii') as f:
        header = dict(kind='header',schema='lezac.actor-storage.scout.v1',actor_storage_mode='production-owned',
                      legacy_actor_seed_adapter=False,candidate_only=True,original_fidelity_claim=False,
                      capture_from_tick=first,actor_layout=[31,38],visual_layout=[33,8],link_layout=[8,16],
                      separate_player1_layout=[1,38],reserved_player2_slot=0,inactive_tails_included=True,
                      visual_guard_included=True,route_fnv1a64=fidelity.fnv1a64((case/'route.txt').read_bytes()))
        # Canonical JSON comparison also distinguishes true/false from 1/0.
        require(json.dumps(line(f),sort_keys=True) == json.dumps(header,sort_keys=True), 'owned header differs')
        def check(row):
            r = line(f)
            keys = {'kind','seq','tick','phase','orders','count','visual_count','success'} | {k+'_hex' for k,_ in LAYOUT}
            require(set(r) == keys and type(r['seq']) is type(r['tick']) is int and
                    all(r[k] == row[k] for k in ('kind','seq','tick','phase')), 'owned sidecar phase differs')
            raw = cpp_backing(r)
            actors = cpp_kinds(row['state'])
            require(isinstance(r['orders'],list) and all(type(i) is int for i in r['orders']) and
                    r['orders'] == [i for i,_ in actors] and r['count'] == len(actors), 'owned actor order differs')
            return raw, actors
        yield check
        footer = dict(kind='complete',candidate_only=True,original_fidelity_claim=False,retained_checkpoints=checkpoints)
        require(json.dumps(line(f),sort_keys=True) == json.dumps(footer,sort_keys=True) and not f.read(1),
                'owned actor footer differs')


def cpp_typed_digest(state, actors):
    # Corpses retain their physical rows but no longer run the movement AI.
    live = monsters.cpp_rows(dict(monsters=[m for m in state['monsters'] if m['identity'][0] != 12]))
    return typed_digest([k for _, k in actors], state['spawners'], bombs.cpp_bombs(state), live)


@contextmanager
def open_sidecar(case, first, last, expected):
    require(len(expected) == last-first+1, 'owned reference interval differs')
    with open_storage(case, first, 4*len(expected)) as read:
        def check(row):
            raw, actors = read(row)
            ph,t = row['phase'],row['tick']
            if ph in PHASES:
                state = row['state']
                actual = [hashlib.sha256(raw).hexdigest(), cpp_typed_digest(state, actors)]
                require(actual == expected[t-first][PHASES.index(ph)], f'{t} {ph}: owned or typed actor state differs')
        yield check
