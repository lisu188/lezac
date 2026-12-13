"""Audit one retained Level 2 DOS stream. Never consult C++ replay output."""
import argparse
import gzip
import hashlib
from pathlib import Path
import struct
from typing import NamedTuple

from campaign_actor_backing import original_backing
from level1_fidelity import require, safe_file, sha256
import natural_explosion_playback as playback
import natural_level2 as route
from original_capture_contract import read_canonical_assets


class Placement(NamedTuple):
    residue: bytes
    banks_sha: str
    damage_sha: str


LEGACY = Placement(bytes.fromhex('0d0192010272'),
                   '6296feb8fd2ed941571f237791a60b5c553554d8a5d42504859bc90a50f4da11',
                   'f0896cf7caaabb97311fef629a41eccd72247fd2551f1eefb2f9c7c9e0dfe9ee')
RELOCATED = Placement(bytes(6), '10f886612cb2c09fedae746790133e28e3748e4e1d84e1cb1e353d06f2630d0b',
                      playback.DAMAGE_SHA)

# Bind each private DS stream to its own prefix, handoff, frames and launch metadata.
COMPANIONS = ('manifest.json', 'reference.jsonl.gz', 'route.txt', 'initial-ds.bin', 'backdrop.bin',
              'dosbox.conf', 'L1ORACLE.COM', 'handoff.jsonl.gz', 'extension.jsonl.gz', 'observer.py', 'private.json',
              'extension-ds.json', 'extension-manifest.json')
CAPTURES = {
    '835d868d4dbdaa63543e29d5cebf039b969780a1eb581a3c7f1dae5420069500':
        ('d0ab7d5c13eb90c366977201a0079f3a1a64250e60593d38bb781b1b7098366e', LEGACY),
    '0e253e4947fdef811bfc5cd23576a9d4987cb243aabf69e1adb4df3ad43d8dc7':
        ('a01af5e34b4f9d01ef34345c507b834aba3b94812bf7568d392fae02103e27a0', LEGACY),
    '362b195e7564cb0cad8241f14ca37790bbc9ff14187212e3577699f0f3be6ba0':
        ('6fb15e7fdb487d50480c3b8ca1cf711bee9a3bb736e623d43dc5356ebbb8ec10', LEGACY),
    '262da71ff6b0272d311f2e4e059945fab1b1a885efcd96e0ebdc5b14aa0dfe30':
        ('203a928d5145abc02faf858717ab425f655cd7368b33e89b10c54191977d8e6a', RELOCATED),
    '1ee662883f88ba3353726a148fa4bf852a90cedaed01be0ee8ed15864910fdca':
        ('a7b60879c75c87ef4e95f99e380c8f192cddca494f4b94da483d7defafbc1f70', RELOCATED),
}


def identify(stream_sha, companions_sha):
    require(stream_sha in CAPTURES, 'unrecognized DOS capture')
    expected, placement = CAPTURES[stream_sha]
    require(companions_sha == expected, 'DOS launch files differ')
    return placement


def audit(capture):
    source = safe_file(capture, 'extension-ds.bin.gz')
    companions = hashlib.sha256()
    for name in COMPANIONS:
        companions.update(bytes.fromhex(sha256(safe_file(capture, name))))
    placement = identify(sha256(source), companions.hexdigest())
    require(not (capture / 'failure.json').exists(), 'failed DOS capture')
    route.check_producer(capture)
    route.handoff.check_sources()
    read_canonical_assets(route.ROOT)
    require(sha256(safe_file(capture, 'extension-route.txt')) == route.ROUTE_SHA256, 'unexpected route')
    if placement == LEGACY:
        require(route.original.fingerprint(capture) == route.handoff.PREFIX_SHA256, 'original prefix differs')
    else:
        # The canonical prefix validator deliberately rejects a different COM.
        # The byte-pinned prefix above was validated under its own loader at capture time.
        loader = route.original.resident_program()
        require((capture / 'L1ORACLE.COM').read_bytes() == loader[:7] + b'\x06' + loader[8:],
                'unexpected recorder allocation')
    route.handoff.validate(route.handoff.load(capture / 'handoff.jsonl.gz'))
    native = route.handoff.load(capture / 'extension.jsonl.gz')
    reference = route.fixture()
    require(len(native) == route.FRAMES + 2 and native[-1]['patches_restored'], 'incomplete DOS capture')
    initial = (capture / 'initial-ds.bin').read_bytes()
    require(len(initial) == 65536 and initial[0x4428:0x442e] == placement.residue and
            sum(map(bool, initial[0x292b:0x6569])) == sum(map(bool, placement.residue)),
            'initial DOS residue differs')
    actors, damage, complete = hashlib.sha256(), hashlib.sha256(), hashlib.sha256()
    previous = bytes(192000)
    with gzip.open(source, 'rb') as stream:
        route.validate_segment(stream.read(65536), native[0]['initial'])
        for i, row in enumerate(native[1:-1]):
            require(row['cpp_tick'] == route.FIRST_TICK + i and
                    row['sequences'] == [955 + 3*i + j for j in range(3)], 'wrong capture order')
            previous = route.original.decode_frame(row['rgb_delta_zlib_hex'], previous, row['rgb_sha256'])
            require(hashlib.sha256(previous).hexdigest() == reference[2*i+1]['rgb_sha256'], 'DOS frame differs')
            for j, phase in enumerate(('pre', 'rendered', 'post')):
                ds = stream.read(65536)
                route.validate_segment(ds, row[phase])
                if not j:
                    continue
                expected = reference[2*i+j]
                mapped = route.handoff.native_boundary(row[phase], row['dac'][j], native[0]['atlas'])
                require(route.compact_boundary(mapped) == expected['mapped'] and
                        route.native_tables(ds) == expected['tables'], 'DOS mapped state differs')
                require(struct.unpack_from('<H', ds, 0x207e)[0] < 828 and
                        ds[0x4428:0x442e] == initial[0x4428:0x442e], 'slot 828 no longer inactive or unchanged')
                actors.update(original_backing(ds))
                banks = ds[0x209e:0x6569] + ds[0x6620:0x74c6] + ds[0x78d6:0x799d]
                complete.update(banks)
                damage.update(ds[0x2076:0x2078] + ds[0x207e:0x2082] + banks)
        require(not stream.read(1), 'extra DOS snapshot data')
    require(complete.hexdigest() == placement.banks_sha, 'full DOS banks differ')
    require(actors.hexdigest() == playback.ACTORS_SHA and damage.hexdigest() == placement.damage_sha,
            'DOS playback hashes differ')
    return actors.hexdigest(), damage.hexdigest()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    print(*audit(parser.parse_args().capture))
