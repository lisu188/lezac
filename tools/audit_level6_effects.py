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

LEGACY_SHA = '560b30a900160b8c89f72daa9db3c22c4cc702d155a256f225b3f2100c3d6fb9'
RELOCATED_SHA = '0c9a4ef949d27fe19c4220b8ba0a7711be20a65192a3efe5af1537db2a1bee9d'
LEGACY_DAMAGE = {
    flash.APPROACH.first: '275b2cb2c9eb727f051620ee699118e87b4bc634acce1722f89b911da6833854',
    flash.EXIT.first: '4cb8e955887de8526ca16aac4e0d8b7c620ca1c37803dcf143ab949a9d5c1d0f',
}
MOVEMENT = {
    flash.APPROACH.first: dict(draws=2934, off_gate=2019, random=144, random_contact=1),
    flash.EXIT.first: dict(draws=12200, starts=5, off_gate=3236, homing=13, random=223, random_contact=6),
}


def audit_window(capture, window, legacy):
    pixels, actors, typed, inventory, damage = (hashlib.sha256() for _ in range(5))
    counts = Counter()
    motion, movement = hashlib.sha256(), Counter()
    for tick in range(window.first, window.last + 1):
        frame = capture.read(f'rgb-{tick}.bin')
        require(len(frame) == 192000, 'invalid DOS frame extent')
        pixels.update(frame)
        snapshots = []
        for phase in ('present', 'post_update'):
            ds = capture.read(f'ds-6-{tick}-{phase}.bin')
            clock = window.clock + tick - window.first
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

            before = flash.check_reuse(ds, tick, phase, legacy=legacy)
            bounds = ds[0x2076:0x2078] + ds[0x207e:0x2082]
            damage.update(bounds + ds[0x209e:0x6569] + ds[0x6620:0x74c6] + ds[0x78d6:0x799d])
            flames, last, collapse = struct.unpack('<HHH', bounds)
            require(flames <= 198 and 199 <= last <= 1600 and collapse <= 250, 'invalid damage bound')
            counts.update(boundaries=1, inactive=int(before), flames=flames, debris=last-199, collapse=collapse)
        (before, terrain), (after, _) = snapshots
        movement.update(flyers.check_update(before, after, terrain[:11520]))
    require(motion.hexdigest() == window.motion, 'original motion context differs')
    require(movement == MOVEMENT[window.first], 'unexpected Level 6 movement coverage')
    require(pixels.hexdigest() == window.rgb and actors.hexdigest() == window.actors,
            'original Level 6 RGB or actor backing differs')
    require(typed.hexdigest() == window.typed and inventory.hexdigest() == window.inventory,
            'original Level 6 typed movement or inventory differs')
    expected = LEGACY_DAMAGE[window.first] if legacy else window.damage
    require(counts['inactive'] == window.inactive and damage.hexdigest() == expected,
            'original Level 6 damage banks differ')
    for key in ('boundaries', 'flames', 'debris', 'collapse'):
        require(counts[key] == window.counts[key], 'unexpected Level 6 population: ' + key)
    return dict(counts, movement=dict(movement), damage_sha256=damage.hexdigest())


def audit(path):
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    require(digest in (LEGACY_SHA, RELOCATED_SHA), 'unexpected Level 6 observation')
    legacy = digest == LEGACY_SHA
    with zipfile.ZipFile(io.BytesIO(data)) as capture:
        return dict(legacy=legacy, approach=audit_window(capture, flash.APPROACH, legacy),
                    exit=audit_window(capture, flash.EXIT, legacy))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    print(audit(parser.parse_args().capture))
