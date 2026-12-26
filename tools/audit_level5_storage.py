"""Audit the private continuous Level 5 oracle without launching or reading the C++ App."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import zipfile

from bomb_state_projection import native_bombs
from campaign_actor_backing import original_backing, PHASES
from level1_fidelity import require, safe_file, sha256, strict_json
import level5_flyer_motion as flight
from level5_timed_motion import TimedActors
import natural_level5_storage as storage
from original_capture_contract import read_canonical_assets

CAPTURE_SHA = '179fa6d5e94efeb06ddff6d20abcbae63af2d88d2f0b9aa0dd487f325dcecb20'


def capture(path):
    report = safe_file(path, 'capture.json')
    require(sha256(report) == CAPTURE_SHA, 'Level 5 DOS recording manifest differs')
    meta = strict_json(report.read_text(encoding='ascii'))
    assets = read_canonical_assets(storage.entry.ROOT)
    require(meta['assets'] == {n: hashlib.sha256(v).hexdigest() for n, v in assets.items()} and
            meta['route'] == storage.ROUTE_SHA == sha256(storage.ROUTE) and
            meta['status'] == 'observed' and meta['restored'] and meta['child_terminal'] and
            meta['audio'] == 'dummy' and meta['frames'] == 3500 and meta['exit'] == [15770, 8, 657, 6] and
            [r['reels'] for r in meta['handoffs']] == storage.entry.entry_reference()['score_reels'],
            'Level 5 original recording provenance differs')
    return meta


def records(path, meta):
    for first in range(storage.FIRST, storage.LAST + 1, 250):
        name = f'private-dos-{first}.zip'
        source = safe_file(path, name)
        require(sha256(source) == meta['segments'][name], f'{name}: DOS archive differs')
        with zipfile.ZipFile(source) as archive:
            require(len(archive.infolist()) == 1750, 'DOS archive extent differs')
            for tick in range(first, first + 250):
                rgb = archive.read(f'rgb-{tick}.bin')
                require(len(rgb) == 192000, 'invalid DOS frame')
                for phase in PHASES:
                    ds = archive.read(f'ds-5-{tick}-{phase}.bin')
                    planes = archive.read(f'planes-{tick}-{phase}.bin')
                    dac = archive.read(f'dac-{tick}-{phase}.bin')
                    require(len(ds) == 65536 and len(planes) == 20460 and len(dac) == 768 and
                            ds[0x79b7] == 5 and struct.unpack_from('<H', ds, 0x78c2)[0] == tick - 2423,
                            f'{tick} {phase}: bad original checkpoint')
                    yield tick, phase, ds, planes, rgb


def count_sprites(ds, tick, phase, counts):
    # Other kind-11 particles also use 74..79. The portal is fixed at its destination.
    portals = 0
    for slot in range(ds[0x208d]):
        offset = 0x1bd4 + 38 * slot
        actor = ds[offset:offset + 38]
        if actor[21] != 5:
            continue
        visual = 0xc21e + 8 * actor[1]
        xy = struct.unpack_from('<hh', ds, visual)
        if actor[0] == 11 and xy == (344, 72) and actor[23:25] == bytes((74, 79)):
            frame = actor[22]
            descriptor = 0xc322 + 4 * frame
            require(ds[0x6c:0x6e] == actor[23:25] and 74 <= frame <= 79 and
                    ds[visual + 4:visual + 8] == ds[descriptor:descriptor + 4], 'DOS portal sprite differs')
            portals += 1
        else:
            counts['transients'] += 1
    require(portals == int(15309 <= tick - (phase == 'present') < 15324), 'DOS portal lifetime differs')
    counts['markers'] += portals


def audit(path):
    meta = capture(path)
    hashes = {name: hashlib.sha256() for name in storage.DOS}
    motion = flight.Flight(flight.EXIT)
    timed = TimedActors((storage.entry.ROOT / 'BOMOMIMK.SPR').read_bytes())
    hashes['flight'] = motion.digest
    images = hashlib.sha256()
    counts = Counter()
    active = 0
    for tick, phase, ds, planes, rgb in records(path, meta):
        if phase == 'present':
            hashes['rgb'].update(rgb)
            images.update(hashlib.sha256(rgb).digest())
        hashes['planes'].update(planes)
        raw = original_backing(ds)
        hashes['backing'].update(raw)
        hashes['player'].update(ds[0x78c2:0x78c4] + ds[0x1afe:0x1b02] + ds[0xc21e:0xc222] +
                                ds[0x1b8e:0x1b96] + ds[0x1bac:0x1bad] + ds[0x785a:0x785e] +
                                ds[0x2088:0x208a] + ds[0x78c8:0x78ca] + ds[0x1b6c:0x1b76] + ds[0x79c5:0x79c7])
        frame = dict(frame=tick - 2423, rng=struct.unpack_from('<I', ds, 0x1afe)[0],
                     xy=list(struct.unpack_from('<hh', ds, 0xc21e)))
        motion.observe_original(tick, phase, frame, ds, planes[:6820])
        timed.observe(tick, phase, raw, planes[:6820], frame)
        bounds = ds[0x2076:0x2078] + ds[0x207e:0x2082]
        flames, last, collapse = struct.unpack('<HHH', bounds)
        require(flames <= 198 and 199 <= last < 828 and collapse <= 250 and ds[0x4427:0x4432] == bytes(11),
                'invalid Level 5 damage bounds or recorder residue')
        hashes['damage'].update(bounds + ds[0x209e:0x6569] + ds[0x6620:0x74c6] + ds[0x78d6:0x799d])
        bombs = len(native_bombs(ds))
        if phase == 'post_update':
            counts['placements'] += max(bombs - active, 0)
        active = bombs
        counts.update(boundaries=1, flames=flames, debris=last - 199, collapse=collapse, bombs=bombs)
        count_sprites(ds, tick, phase, counts)
    require(images.hexdigest() == meta['rgb_hashes'], 'original frame manifest differs')
    require(counts == storage.COUNTS, f'original effect counts differ: {counts}')
    calculated = {name: digest.hexdigest() for name, digest in hashes.items()}
    for name, value in calculated.items():
        require(value == storage.DOS[name], f'original {name} differs: {value}')
    return dict(status='verified', frames=meta['frames'], digests=calculated, effects=counts,
                motion=motion.report(), timed=timed.report())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    print(json.dumps(audit(parser.parse_args().capture), sort_keys=True))
