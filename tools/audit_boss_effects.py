"""Audit the private Level 7 DOS capture without loading any C++ traces."""
import argparse
from collections import Counter
import hashlib
import io
from pathlib import Path
import struct
import zipfile

from boss_effect_playback import DOS_CLOCK, DOS_DAMAGE_SHA
from campaign_actor_backing import original_backing
from level1_fidelity import require
from natural_campaign_clear import CLEAR, DOS_BACKING_SHA, DOS_RGB_SHA, FIRST

ARCHIVE_SHA = '674e3c632ce30c3bbcc4d27eb1414374a5231bf7cd6ef7caf3a66784aa6810d7'


def audit(path):
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == ARCHIVE_SHA, 'unexpected Level 7 observation')
    pixels, actors, damage = hashlib.sha256(), hashlib.sha256(), hashlib.sha256()
    counts = Counter()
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
    return dict(counts, damage_sha256=damage.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    print(audit(parser.parse_args().capture))
