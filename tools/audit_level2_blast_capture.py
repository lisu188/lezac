"""Verify the original two-player Level 2 recordings without running the port."""
import argparse
import gzip
import hashlib
import io
from pathlib import Path
import zipfile

from campaign_actor_backing import original_backing
from level1_fidelity import require, strict_json
from level1_original import decode_frame
import level2_flyer_defeat as defeat
import level2_reentry as reentry
from level2_pair_replay import FIRST, make_route
import level2_weapon_phases as weapons
from natural_explosion_playback import BANKS
from original_capture_contract import read_canonical_assets

ROOT = Path(__file__).resolve().parents[1]
DOSBOX = '9213fb131e11cb195bdff40c24513740ce497c5caf1cef1900ad1faad5c5026b'
OBSERVER = 'de1a9573836df2455fea1702303f2eaecef1bf7d330ae76686c86159042f5bb8'
DEFEAT_OBSERVER = '639f451fa24da7a578b108fb111821a68579dbd815eada13771ff9b5f9190e40'
REENTRY_OBSERVER = '3f259576f3c939773bfe68c1a22d6db4d70cd63c6a0c794ef527fe019515973a'
MAX_ARCHIVE_BYTES = 32 * 1024 * 1024
RECORDER = '701714780be9d892b87fd889748dc04a308602fc727df8c81a43093376ca32d7'
# The digest covers the complete archive, including producer, route, raw
# snapshots, prefix, handoff and compressed RGB. No archive member is executed.
CAPTURES = {
    '37445c7b00dbb77e7ee407734565519db7a15f66a3adde4c734aec39ad65268f': 'burst-center',
    'ca1970099e74f49b0e8def278a31dea72f185f3f5ac6932c12f59a2e3b9d1b6f': 'burst-offset',
    '5302e729b841d63b89ec379aabcfd026c3e14b589b2d597d0a6a9deffc7747c5': 'burst-late',
    '3151dc64803d09d91b93dd9fad8e6408c349ec6907c6fd78ec781c59cecd1f1f': 'dual-key',
    'dbd920934df6e89ad002e334ba6b48b563fe9eff38cbf9c175c4ab04a5d4a247': 'switch-reentry',
    '9d101b1329818e43c36153b0a69c251f13314f892cbc71bb3223107d14554041': 'flyer-survives',
    'dbe237e2a4db86622bffb31a6aca31d4d5bd74d6f7a876387751d9bfa40ec5fa': 'flyer-fades',
    '46961177be349042075204bd2dcbc7d05ec91b1bfbc362c9fce414f47b359e36': 'flyer-reward',
    '4bf2ea76f632ce27787b932202f78a849ff7860008dec56088b210b125635c32': 'twin-tap',
    '0d59b92132ffeb070b619768b12a3b7f4dab01d52d5f0abc7c2ffe946c913f5e': 'twin-stagger',
    'a500dcefb48ca469f25bf38c9422395c8484f30b8b373c140b30755a4e6eec6f': 'twin-hold',
    'cf348f33a42e5a20c8f20040f0fe12bee4cee2a1b3065af128583c6804d3cb8f': 'pillar-fall',
}


def check_recording(archive, name):
    def read_json(filename):
        return strict_json(archive.read(filename).decode('utf-8'))

    def digest(filename):
        return hashlib.sha256(archive.read(filename)).hexdigest()

    if name in reentry.ROUTES:
        suite, observer = reentry, REENTRY_OBSERVER
    elif name in defeat.ROUTES:
        suite, observer = defeat, DEFEAT_OBSERVER
    else:
        suite, observer = weapons, OBSERVER
    last, controls = suite.ROUTES[name]
    total = last - FIRST + 1
    ref = suite.EXPECTED[name]
    route = make_route(last, controls)
    require(archive.read('combined.route') == route and digest('combined.route') == ref['route'],
            'wrong original input sequence')
    report = read_json('private-report.json')
    require(report['route_name'] == name and report['route_sha256'] == ref['route'] and report['last'] == last
            and report['status'] == 'original_two_player_route_captured'
            and report['patches_restored'] and report['protected_inputs_preserved'] and report['owned_child_terminal']
            and not report['gameplay_state_injections'] and report['audio'] == 'dummy', 'wrong launch or capture')
    require(report['host_sha256'] == DOSBOX and digest('observer.py') == report['observer_sha256'] == observer
            and digest('L1ORACLE.COM') == report['recorder_sha256'] == RECORDER
            and report['recorder_paragraphs'] == 0x600 and report['resident_segment'] == 0x192
            and (report['runtime_cs'], report['runtime_ds']) == (0x07ad, 0x124f), 'wrong recorder placement')
    assets = read_canonical_assets(ROOT)
    require({key: report['canonical_assets'][key] for key in assets} == {
        key: dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest()) for key, data in assets.items()
    }, 'original asset hashes differ')
    require(archive.read('runtime/LEZAC.EXE') == assets['LEZAC.EXE'], 'wrong original executable')
    samples = gzip.decompress(archive.read('handoff.jsonl.gz')).splitlines()
    require(len(samples) == total + 1, 'wrong handoff length')
    header = strict_json(samples[0].decode('utf-8'))
    require(header['frames'] == total and header['observer_sha256'] == observer and header['dimensions'] == [100, 53]
            and header['exe_sha256'] == digest('runtime/LEZAC.EXE'), 'unexpected handoff header')
    frames = hashlib.sha256()
    actors = hashlib.sha256()
    damage = hashlib.sha256()
    previous = bytes(192000)
    for i, line in enumerate(samples[1:]):
        row = strict_json(line.decode('utf-8'))
        require(row['sample'] == i and len(row['registers']) == 3
                and all(regs[:2] == [0x07ad, 0x124f] for regs in row['registers']), 'unexpected handoff sequence')
        previous = decode_frame(row['rgb_delta_zlib_hex'], previous, row['rgb_sha256'])
        frames.update(previous)
        for phase in ('rendered', 'post'):
            data = gzip.decompress(archive.read(f'ds-{FIRST + i}-{phase}.bin.gz'))
            require(len(data) == 65536 and int.from_bytes(data[0x78c2:0x78c4], 'little') == row[phase]['frame'] == 382 + i,
                    'wrong data segment or frame')
            require(data[0x4428:0x442e] == bytes(6) and int.from_bytes(data[0x207e:0x2080], 'little') < 828,
                    'recorder residue or active slot 828')
            actors.update(original_backing(data))
            for start, end in ((0x2076, 0x2078), (0x207e, 0x2082), *BANKS):
                damage.update(data[start:end])
    for key, result in [('rgb', frames), ('boundary_actors', actors), ('damage', damage)]:
        require(result.hexdigest() == ref[key], f'{name}: original {key} digest differs')
    return total


def audit(path):
    # Authenticate the same immutable bytes we parse.
    with path.open('rb') as stream:
        data = stream.read(MAX_ARCHIVE_BYTES + 1)
    sha = hashlib.sha256(data).hexdigest()
    require(sha in CAPTURES and len(data) <= MAX_ARCHIVE_BYTES, 'unknown original archive')
    name = CAPTURES[sha]
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        count = check_recording(archive, name)
    print(f'level2_blast_archive=ok route={name} frames={count} boundaries={2 * count} cpp_input=0')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path, nargs='+')
    for path in parser.parse_args().archive:
        audit(path)
