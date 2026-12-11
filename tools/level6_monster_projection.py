"""Level 6 live, spawned walkers and flyers; not a full actor-table comparison."""
import hashlib
import struct

from level1_fidelity import require

# Kind, behavior, source, hotspot, visual X/Y, signed speed, fractional carries,
# three AI words, HP-minus-one, seven active animation bytes, displayed sprite.
ROW = struct.Struct('<4B4h5HB6BbB')


def original_rows(ds):
    require(len(ds) == 65536 and ds[0x208d] <= 30, 'original actor extent differs')
    result = []
    for i in range(ds[0x208d]):
        actor = 0x1bd4 + i*38
        kind, visual = ds[actor:actor+2]
        if kind not in (1, 4):
            continue
        require(visual < 33 and ds[actor+21] in (3, 4) and ds[actor+37] in range(1, 5),
                'unexpected Level 6 spawned monster')
        display = ds[0xc222+8*visual:0xc226+8*visual]
        sprites = [i for i in range(1,92) if ds[0xc322+4*i:0xc326+4*i] == display]
        require(len(sprites) == 1, 'ambiguous or missing original monster sprite descriptor')
        result.append((kind, ds[actor+21], ds[actor+37], ds[actor+20],
                       *struct.unpack_from('<hh', ds, 0xc21e+8*visual),
                       *struct.unpack_from('<hh5H', ds, actor+6), ds[actor+36],
                       *struct.unpack_from('<6Bb', ds, actor+22), sprites[0]))
    return result


def fields(m, name, size):
    values = m.get(name)
    require(isinstance(values, list) and len(values) == size and
            all(type(v) is int for v in values), f'invalid C++ monster {name}')
    return values[:size]


def cpp_rows(state):
    result = []
    for m in state['monsters']:
        kind, behavior, source, spawned = fields(m, 'identity', 4)
        x,y,hotspot = fields(m, 'position', 3)
        cursor,frame,first,last,delay,mode,step,tick = fields(m, 'animation', 8)
        hp,alive = fields(m, 'health', 7)[:2]
        require(kind in (1,4) and behavior in (3,4) and spawned == alive == 1 and 0 <= source < 4,
                'unexpected C++ Level 6 monster')
        result.append((kind, behavior, source+1, hotspot, x, y+hotspot, *fields(m, 'motion', 4),
                       *fields(m, 'ai', 4)[:3], hp-1, cursor+1, first+1, last+1, tick, delay, mode, step, frame+1))
    return result


def digest(rows):
    require(len(rows) <= 30, 'monster count exceeds original capacity')
    return hashlib.sha256(bytes([len(rows)]) + b''.join(ROW.pack(*r) for r in rows)).hexdigest()
