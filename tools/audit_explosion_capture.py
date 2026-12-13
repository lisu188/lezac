"""Audit one retained Level 2 DOS stream. Never consult C++ replay output."""
import argparse
import gzip
import hashlib
from pathlib import Path
import struct

from campaign_actor_backing import original_backing
from level1_fidelity import require, sha256
import natural_explosion_playback as playback
import natural_level2 as route

# Same route and data-segment boundaries, independent DOS launches.
CAPTURES = {
    '835d868d4dbdaa63543e29d5cebf039b969780a1eb581a3c7f1dae5420069500',
    '0e253e4947fdef811bfc5cd23576a9d4987cb243aabf69e1adb4df3ad43d8dc7',
    '362b195e7564cb0cad8241f14ca37790bbc9ff14187212e3577699f0f3be6ba0',
}
ALL_BANKS_SHA = '6296feb8fd2ed941571f237791a60b5c553554d8a5d42504859bc90a50f4da11'


def audit(capture):
    source = capture / 'extension-ds.bin.gz'
    require(sha256(source) in CAPTURES, 'unrecognized DOS capture')
    require(sha256(capture / 'extension-route.txt') == route.ROUTE_SHA256, 'unexpected route')
    require(route.original.fingerprint(capture) == route.handoff.PREFIX_SHA256, 'original prefix differs')
    native = route.handoff.load(capture / 'extension.jsonl.gz')
    reference = route.fixture()
    require(len(native) == route.FRAMES + 2 and native[-1]['patches_restored'], 'incomplete DOS capture')
    initial = (capture / 'initial-ds.bin').read_bytes()
    require(len(initial) == 65536 and initial[0x4428:0x442e] == bytes.fromhex('0d0192010272') and
            sum(map(bool, initial[0x292b:0x6569])) == 6, 'initial DOS residue differs')
    actors, damage, complete = hashlib.sha256(), hashlib.sha256(), hashlib.sha256()
    previous = bytes(192000)
    with gzip.open(source, 'rb') as stream:
        require(len(stream.read(65536)) == 65536, 'missing initial post-update state')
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
                complete.update(ds[0x209e:0x6569] + ds[0x6620:0x74c6] + ds[0x78d6:0x799d])
                damage.update(ds[0x2076:0x2078] + ds[0x207e:0x2082])
                damage.update(ds[0x209e:0x4428] + ds[0x442e:0x6569] + ds[0x6620:0x74c6] + ds[0x78d6:0x799d])
        require(not stream.read(1), 'extra DOS snapshot data')
    require(complete.hexdigest() == ALL_BANKS_SHA, 'full DOS banks differ')
    require(actors.hexdigest() == playback.ACTORS_SHA and damage.hexdigest() == playback.DAMAGE_SHA,
            'DOS playback hashes differ')
    return actors.hexdigest(), damage.hexdigest()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    print(*audit(parser.parse_args().capture))
