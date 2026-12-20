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
import level2_flyer_contacts as contacts
import level2_flyer_defeat as defeat
import level2_reentry as reentry
import level2_restart_return as resume
import level2_shared_restart as shared
from level2_pair_replay import FIRST, encoded, make_route
import level2_weapon_phases as weapons
from natural_explosion_playback import BANKS
from original_capture_contract import read_canonical_assets

ROOT = Path(__file__).resolve().parents[1]
DOSBOX = '9213fb131e11cb195bdff40c24513740ce497c5caf1cef1900ad1faad5c5026b'
OBSERVER = 'de1a9573836df2455fea1702303f2eaecef1bf7d330ae76686c86159042f5bb8'
DEFEAT_OBSERVER = '639f451fa24da7a578b108fb111821a68579dbd815eada13771ff9b5f9190e40'
REENTRY_OBSERVER = '3f259576f3c939773bfe68c1a22d6db4d70cd63c6a0c794ef527fe019515973a'
CONTACT_OBSERVER = '2acd95771cc591c29ecb93d4e8e81b88be1696536c4b44d682f0812f148e48a3'
SHARED_OBSERVER = '591011b5a4fa906d78a106a4d9b58449f7e303dec78dba6c9a5bdf14fcc364ea'
WAIT_OBSERVER = 'df4697ea9b0f47abae5b9dbe2cc57c82de047e755a30f48ac036014157c979cf'
RESUME_OBSERVER = '2b464833efa758f7ffa51e88c6068221d7567cf0aa58aaba8930482234b9e067'
MAX_ARCHIVE_BYTES = 40 * 1024 * 1024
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
    'b131f063beac0adfae12baf56c8923f77e44d441c3b3848b384247326312aa07': 'last-first',
    '3f0ac12cfb1a5155b095b0eecc354ae104485e94edfa1015af673f819f40e81d': 'last-second',
    '2f35a612da688985f7081c42e388fa5d773f32c2ee477c228771a35c6fc7dc3a': 'last-both',
    'ebac8729c4c3ee5cc55f70c70323193dc03d02ede71084c72f7ed86df2ada7ff': 'last-wait',
    '7f187c02b67febab404b9698de6f3b8204d8f6d991a72962c8ee9c560de25af6': 'timeout-return',
    'f82d8c68be7b31a58f29cef9c0d14ad74866ab9d57f6f3b8146d1fb6a39ccab4': 'flyer-threshold',
    '6c8fd9c3abff052332d5ebe70dfb16c98bd105d1bef8aabc745dc9ab68d06b1b': 'flyer-pair',
    '0a389eca2c82fb1b08f8e78f84b5fb7c44c1c0b6f85ef67d43da867c58637eed': 'flyer-first',
    '920f9595bad1a47125941d5373ce634d9ff5dffcc6c50899328bfb901cf50969': 'flyer-second',
}


def check_caption(archive, report, resumed):
    prefix = 'restart' if resumed else 'last'
    require(report[prefix + '_stage'] == 'level2_intro_wait'
            and report[prefix + '_watchpoint'] == 0x2c72
            and report[prefix + ('_is_regular_update' if resumed else '_stage_is_regular_update')] is False,
            'restart did not stop at the caption')
    if resumed:
        require(report['restart_intro_ack'] == 0x1c0d and report['ack_control_tick'] == resume.ACK,
                'wrong restart acknowledgement')
    ppm = archive.read('shared-level2-intro.ppm')
    require(ppm[:15] == b'P6\n320 200\n255\n'
            and hashlib.sha256(ppm[15:]).hexdigest() == report['intro_rgb_sha256'] == resume.INTRO_RGB,
            'wrong completed caption')


def check_recording(archive, name):
    def read_json(filename):
        return strict_json(archive.read(filename).decode('utf-8'))

    def digest(filename):
        return hashlib.sha256(archive.read(filename)).hexdigest()

    resumed = name == resume.NAME
    caption = resumed or name == 'last-wait'
    if resumed:
        suite, observer = resume, RESUME_OBSERVER
    elif name in shared.ROUTES:
        suite, observer = shared, WAIT_OBSERVER if caption else SHARED_OBSERVER
    elif name in reentry.ROUTES:
        suite, observer = reentry, REENTRY_OBSERVER
    elif name in contacts.ROUTES:
        suite, observer = contacts, CONTACT_OBSERVER
    elif name in defeat.ROUTES:
        suite, observer = defeat, DEFEAT_OBSERVER
    else:
        suite, observer = weapons, OBSERVER
    last, controls = suite.ROUTES[name]
    total = last - FIRST + 1 - (len(resume.CAPTION) if resumed else 0)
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
    if caption:
        check_caption(archive, report, resumed)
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
    player_contacts = hashlib.sha256()
    terrain = hashlib.sha256()
    decisions = hashlib.sha256()
    previous = bytes(192000)
    for i, line in enumerate(samples[1:]):
        row = strict_json(line.decode('utf-8'))
        tick = FIRST + i
        if resumed and tick > resume.RESTART:
            tick += len(resume.CAPTION)
        if resumed:
            require(row['tick'] == tick, 'missing or misplaced restart tick')
        if caption:
            stage = 'level2_intro_wait' if tick == resume.RESTART else 'post_update'
            require(row['boundary'] == stage, 'wrong restart observation boundary')
        require(row['sample'] == i and len(row['registers']) == 3
                and all(regs[:2] == [0x07ad, 0x124f] for regs in row['registers']), 'unexpected handoff sequence')
        previous = decode_frame(row['rgb_delta_zlib_hex'], previous, row['rgb_sha256'])
        frames.update(previous)
        for phase in ('rendered', 'post'):
            data = gzip.decompress(archive.read(f'ds-{tick}-{phase}.bin.gz'))
            require(len(data) == 65536 and int.from_bytes(data[0x78c2:0x78c4], 'little') == row[phase]['frame'] == 382 + i,
                    'wrong data segment or frame')
            require(data[0x4428:0x442e] == bytes(6) and int.from_bytes(data[0x207e:0x2080], 'little') < 828,
                    'recorder residue or active slot 828')
            if caption and tick >= resume.RESTART:
                held = tick == resume.RESTART and phase == 'rendered'
                keys = bytes.fromhex('00000100000000010000') if held else bytes(10)
                require(data[0x1b78:0x1b82] == keys and data[0x79b0:0x79b2] == bytes(2),
                        'wrong restart keys or switch counters')
            if resumed:
                terrain.update(bytes.fromhex(row[phase]['tiles']))
                terrain.update(bytes.fromhex(row[phase]['words']))
                rng = int.from_bytes(data[0x1afe:0x1b02], 'little')
                scores = [int.from_bytes(data[at:at+4], 'little') for at in (0x785a, 0x7888)]
                decisions.update(encoded([382 + i, rng, data[0x79ca], data[0x79b9], *scores]))
            physical = original_backing(data)
            if resumed and tick == resume.ACK + 1 and phase == 'post':
                require(hashlib.sha256(physical).hexdigest() == resume.FIRST_POST_ACTORS,
                        'wrong original first resumed actor bytes')
            actors.update(physical)
            if suite is contacts:
                updated = tick - int(phase == 'rendered')
                latches = data[0x79ae:0x79b0]
                reward = name == 'flyer-pair' and updated == 1237
                require(latches == (bytes([4, 4]) if reward else bytes(2)),
                        f'{name} {tick} {phase}: original pickup latches differ')
                player_contacts.update(data[0x79e8:0x79ea] + latches)
            for start, end in ((0x2076, 0x2078), (0x207e, 0x2082), *BANKS):
                damage.update(data[start:end])
    for key, result in [('rgb', frames), ('boundary_actors', actors), ('damage', damage)]:
        require(result.hexdigest() == ref[key], f'{name}: original {key} digest differs')
    if suite is contacts:
        require(player_contacts.hexdigest() == ref['boundary_contacts'], f'{name}: original contact digest differs')
    if resumed:
        require(terrain.hexdigest() == ref['terrain'] and decisions.hexdigest() == ref['decisions'],
                'original restart terrain or decisions differ')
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
