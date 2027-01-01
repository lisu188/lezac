"""Audit only the privately retained, continuous original Level 6 campaign."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import zipfile

from bomb_state_projection import native_bombs
import campaign_actor_backing as backing
from level1_fidelity import require, safe_file, sha256, strict_json
from level6_campaign_flight import Motion
import natural_level6_flash as flash
import natural_level6_storage as storage
from original_capture_contract import read_canonical_assets

CAPTURE_SHA = 'f22b721d3b399399731ecb5e0555e6eb443e433118e373eb17954a4084c8d673'


def capture(path):
    report = safe_file(path, 'capture.json')
    require(sha256(report) == CAPTURE_SHA, 'Level 6 DOS recording manifest differs')
    meta = strict_json(report.read_text(encoding='ascii'))
    assets = read_canonical_assets(storage.entry.ROOT)
    reels = storage.entry.entry_reference()['score_reels'] + [flash.entry.original()['fifth_reel']]
    require(meta['assets'] == {n: hashlib.sha256(v).hexdigest() for n, v in assets.items()} and
            meta['campaign'] == flash.ROUTE_SHA == sha256(flash.ROUTE) and
            meta['route'] == flash.EXIT.route and meta['status'] == 'observed' and
            meta['restored'] and meta['child_terminal'] and meta['audio'] == 'dummy' and
            meta['frames'] == 4889 and meta['exit'] == [21389, 8, 1495, 2] and
            len(meta['segments']) == 20 and [r['reels'] for r in meta['handoffs']] == reels,
            'Level 6 original recording provenance differs')
    return meta


def phases(path, meta):
    for first in range(storage.FIRST, storage.LAST + 1, 250):
        name = f'private-dos-{first}.zip'
        source = safe_file(path, name)
        require(sha256(source) == meta['segments'][name], f'{name}: Level 6 archive differs')
        end = min(first + 250, storage.LAST + 1)
        with zipfile.ZipFile(source) as archive:
            require(len(archive.infolist()) == len(set(archive.namelist())) == (end - first) * 7,
                    'wrong DOS segment size')
            for tick in range(first, end):
                pixels = archive.read(f'rgb-{tick}.bin')
                require(len(pixels) == 192000, 'invalid DOS frame size')
                for phase in backing.PHASES:
                    ds = archive.read(f'ds-6-{tick}-{phase}.bin')
                    planes = archive.read(f'planes-{tick}-{phase}.bin')
                    dac = archive.read(f'dac-{tick}-{phase}.bin')
                    require(len(ds) == 65536 and len(planes) == 34560 and len(dac) == 768 and
                            max(dac) <= 63 and ds[0x79b7] == 6 and ds[0x79a6] == 4 and
                            struct.unpack_from('<H', ds, 0x78c2)[0] == tick - 3153 and
                            struct.unpack_from('<H', ds, 0xc204)[0] == 180,
                            f'{tick} {phase}: invalid original Level 6 boundary')
                    yield tick, phase, ds, planes, pixels


def count_effects(ds, counts):
    for i in range(ds[0x208d]):
        offset = 0x1bd4 + i * 38
        actor = ds[offset:offset + 38]
        if actor[21] != 5:
            continue
        visual = 0xc222 + 8 * actor[1]
        sprite = 0xc322 + 4 * 91
        marker = ds[visual:visual+4] == ds[sprite:sprite+4]
        if marker:
            require(actor[0] == 11 and actor[27] == 0, 'unexpected launch marker')
        counts['markers' if marker else 'transients'] += 1


def original_player(ds):
    return (ds[0x78c2:0x78c4] + ds[0x1afe:0x1b02] + ds[0xc21e:0xc222] + ds[0x1b8e:0x1b96]
            + ds[0x1bac:0x1bad] + ds[0x785a:0x785e] + ds[0x2088:0x208a] + ds[0x78c8:0x78ca]
            + ds[0x1b6c:0x1b76] + ds[0x79c5:0x79c7])


def audit(path):
    meta = capture(path)
    motion = Motion((storage.entry.ROOT / 'BOMOMIMK.SPR').read_bytes())
    hashes = {key: hashlib.sha256() for key in storage.DOS}
    images = hashlib.sha256()
    counts = Counter()
    active = inactive = 0
    for tick, phase, ds, planes, pixels in phases(path, meta):
        if phase == 'present':
            hashes['rgb'].update(pixels)
            images.update(hashlib.sha256(pixels).digest())
        raw = backing.original_backing(ds)
        motion.observe(tick, phase, raw, planes, struct.unpack_from('<I', ds, 0x1afe)[0],
                       backing.original_sources(ds))
        storage.check_player_contacts(tick, phase, tuple(ds[0x79e8:0x79ea]), ds[0x1bac])
        hashes['actors'].update(raw)
        hashes['typed'].update(bytes.fromhex(backing.original_pair(ds)[1]))
        hashes['player'].update(original_player(ds))
        hashes['planes'].update(planes)
        inactive += flash.check_reuse(ds, tick, phase, legacy=False)
        bounds = ds[0x2076:0x2078] + ds[0x207e:0x2082]
        flames, last, collapse = struct.unpack('<3H', bounds)
        require(flames <= 198 and 199 <= last <= 1600 and collapse <= 250, 'invalid DOS damage counts')
        hashes['damage'].update(bounds + ds[0x209e:0x6569] + ds[0x6620:0x74c6] + ds[0x78d6:0x799d])
        bombs = len(native_bombs(ds))
        if phase == 'post_update':
            counts['placements'] += max(bombs - active, 0)
        active = bombs
        counts.update(boundaries=1, flames=flames, debris=last - 199, collapse=collapse, bombs=bombs)
        count_effects(ds, counts)
    require(images.hexdigest() == meta['rgb_hashes'], 'Level 6 DOS image manifest differs')
    require(counts == storage.COUNTS and inactive == storage.INACTIVE, 'Level 6 DOS population differs')
    calculated = {k: v.hexdigest() for k, v in hashes.items()}
    for key, value in calculated.items():
        require(value == storage.DOS[key], f'original Level 6 {key} differs: {value}')
    return dict(status='verified', frames=meta['frames'], effects=counts, inactive=inactive,
                digests=calculated, **motion.report())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    print(json.dumps(audit(parser.parse_args().capture), sort_keys=True))
