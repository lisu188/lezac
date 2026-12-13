"""Audit the private Level 7 DOS capture without loading any C++ traces."""
import argparse
from collections import Counter
import hashlib
import io
from pathlib import Path
import struct
import zipfile

from campaign_actor_backing import original_backing
from level1_fidelity import require
from natural_campaign_clear import (CLEAR, DEFEAT, DOS_BACKING_SHA, DOS_CLOCK, DOS_DAMAGE_SHA,
                                    DOS_HIT_CELLS_SHA, DOS_RGB_SHA, FIRST)

ARCHIVE_SHA = '674e3c632ce30c3bbcc4d27eb1414374a5231bf7cd6ef7caf3a66784aa6810d7'


def last_hit_cell(ds, plane):
    """Derive 5F27's final sampled flame directly from the original 5x4 box."""
    head = ds[0x1bd4:0x1bfa]
    require(head[0] == 30 and head[1] == 6 and tuple(head[14:16]) == (5, 4)
            and len(plane) == 21840, 'unexpected Level 7 boss or object plane')
    stride, = struct.unpack_from('<H', ds, 0xc204)
    x, y = struct.unpack_from('<HH', ds, 0xc21e + head[1] * 8)
    hotspot, = struct.unpack_from('<b', head, 20)
    base = (((y - hotspot) & 0xffff) >> 3) * stride + (x >> 3)
    last = None
    for row in range(head[15]):
        for column in range(0, head[14], 2):
            cell = (base + row * stride + column) & 0xffff
            require(cell < len(plane), 'original boss box outside captured object plane')
            if plane[cell] == 117:
                last = cell
    return last


def audit(path):
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == ARCHIVE_SHA, 'unexpected Level 7 observation')
    pixels, actors, damage = hashlib.sha256(), hashlib.sha256(), hashlib.sha256()
    counts = Counter()
    hit_cells = hashlib.sha256()
    with zipfile.ZipFile(io.BytesIO(data)) as capture:
        for tick in range(FIRST, CLEAR + 1):
            frame = capture.read(f'rgb-{tick}.bin')
            require(len(frame) == 192000, 'invalid DOS frame extent')
            pixels.update(frame)
            for phase in ('present', 'post_update'):
                ds = capture.read(f'ds-7-{tick}-{phase}.bin')
                require(len(ds) == 65536 and struct.unpack_from('<H', ds, 0x78c2)[0] == DOS_CLOCK + tick - FIRST,
                        f'{tick} {phase}: original frame counter differs')
                actors.update(original_backing(ds))
                if phase == 'present' and tick <= DEFEAT:
                    cell = last_hit_cell(ds, capture.read(f'planes-{tick}-present.bin'))
                    if cell is not None:
                        hit_cells.update(struct.pack('<HH', tick, cell))
                        counts['head_hits'] += 1
                # Keep the native address ranges independent of the C++ encoder.
                damage.update(ds[0x2076:0x2078] + ds[0x207e:0x2082])
                damage.update(ds[0x209e:0x6569] + ds[0x6620:0x74c6] + ds[0x78d6:0x799d])
                flames = struct.unpack_from('<H', ds, 0x2076)[0]
                last, collapse = struct.unpack_from('<HH', ds, 0x207e)
                require(flames <= 198 and 199 <= last <= 1600 and collapse <= 250, 'invalid damage bound')
                counts.update(boundaries=1, flames=flames, debris=last-199, collapse=collapse)
    require(pixels.hexdigest() == DOS_RGB_SHA and actors.hexdigest() == DOS_BACKING_SHA,
            'original Level 7 RGB or actor backing differs')
    require(damage.hexdigest() == DOS_DAMAGE_SHA, 'original Level 7 damage banks differ')
    require(counts['head_hits'] == 123 and hit_cells.hexdigest() == DOS_HIT_CELLS_SHA,
            'original Level 7 boss hit cells differ')
    return dict(counts, damage_sha256=damage.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    print(audit(parser.parse_args().capture))
