"""Verify the Level 6 reference from the private DOS capture, without a C++ run."""
import argparse
from collections import Counter
import hashlib
import io
from pathlib import Path
import struct
import zipfile

import campaign_actor_backing as backing
from level1_fidelity import require
import level6_flyer_motion as flyers
import natural_level6_flash as flash

ARCHIVE_SHA = '560b30a900160b8c89f72daa9db3c22c4cc702d155a256f225b3f2100c3d6fb9'
DOS_DAMAGE_SHA = '4cb8e955887de8526ca16aac4e0d8b7c620ca1c37803dcf143ab949a9d5c1d0f'


def audit(path):
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == ARCHIVE_SHA, 'unexpected Level 6 observation')
    pixels, actors, typed, inventory, original, projected = (hashlib.sha256() for _ in range(6))
    counts = Counter()
    motion, movement = hashlib.sha256(), Counter()
    with zipfile.ZipFile(io.BytesIO(data)) as capture:
        for tick in range(flash.FIRST, flash.LAST + 1):
            frame = capture.read(f'rgb-{tick}.bin')
            require(len(frame) == 192000, 'invalid DOS frame extent')
            pixels.update(frame)
            snapshots = []
            for phase in ('present', 'post_update'):
                ds = capture.read(f'ds-6-{tick}-{phase}.bin')
                clock = flash.DOS_CLOCK + tick - flash.FIRST
                require(len(ds) == 65536 and struct.unpack_from('<H', ds, 0x78c2)[0] == clock,
                        f'{tick} {phase}: original frame counter differs')
                actors.update(backing.original_backing(ds))
                typed.update(bytes.fromhex(backing.original_pair(ds)[1]))
                inventory.update(ds[0x1b6c:0x1b76])
                planes = capture.read(f'planes-{tick}-{phase}.bin')
                require(len(planes) == 34560 and struct.unpack_from('<H', ds, 0xc204)[0] == 180,
                        'invalid Level 6 motion plane')
                motion.update(ds[0x1afe:0x1b02] + ds[0xc21e:0xc222] + planes)
                snapshots.append((ds, planes))

                # Keep the original stream intact. The second stream represents
                # zero-initialized storage only until slot 828 first goes live.
                head = ds[0x2076:0x2078] + ds[0x207e:0x2082] + ds[0x209e:0x4428]
                tail = ds[0x442e:0x6569] + ds[0x6620:0x74c6] + ds[0x78d6:0x799d]
                original.update(head + ds[0x4428:0x442e] + tail)
                before = flash.check_reuse(ds, tick, phase, original=True)
                projected.update(head + (bytes(6) if before else ds[0x4428:0x442e]) + tail)
                flames, last, collapse = struct.unpack_from('<HHH', head)
                require(flames <= 198 and 199 <= last <= 1600 and collapse <= 250, 'invalid damage bound')
                counts.update(boundaries=1, affected_boundaries=int(before), flames=flames,
                              debris=last-199, collapse=collapse)
            (before, terrain), (after, _) = snapshots
            movement.update(flyers.check_update(before, after, terrain[:11520]))
    require(motion.hexdigest() == flash.DOS_MOTION_SHA, 'original motion context differs')
    require(movement == dict(draws=12200, starts=5, off_gate=3236, homing=13, random=223, random_contact=6),
            'unexpected Level 6 movement coverage')
    require(pixels.hexdigest() == flash.DOS_RGB_SHA and actors.hexdigest() == flash.DOS_BACKING_SHA,
            'original Level 6 RGB or actor backing differs')
    require(typed.hexdigest() == flash.DOS_TYPED_SHA and inventory.hexdigest() == flash.DOS_INVENTORY_SHA,
            'original Level 6 typed movement or inventory differs')
    require(counts['affected_boundaries'] == 2107 and original.hexdigest() == DOS_DAMAGE_SHA
            and projected.hexdigest() == flash.APP_DAMAGE_SHA, 'original Level 6 damage banks differ')
    return dict(counts, movement=dict(movement), damage_sha256=original.hexdigest(),
                app_damage_sha256=projected.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    print(audit(parser.parse_args().capture))
