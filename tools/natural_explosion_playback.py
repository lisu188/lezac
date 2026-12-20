"""Original Level 2 blast playback: physical storage, typed sprites and full frames."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

import bomb_state_projection as bombs
import flame_state_projection as flames
import level1_fidelity as fidelity
import natural_level2 as route
from natural_route_window import compare_window
from original_capture_contract import read_canonical_assets

require = fidelity.require
# Independent DOS streams, in present/post-update order. See natural_explosion_playback.md.
ACTORS_SHA = 'afee6e94d628a22bb6d0fc688a1fa2499318ac7fc59187b68d4b490aa651dcde'
# Recorder with DX=0600: all three bound words and all banks, including slot 828.
DAMAGE_SHA = '1a764e64b868b092b69cdc3d93ed8ccc4443e4fcf8cf664ac83e3ff352017e7e'
BANKS = ((0x209e, 0x6569), (0x6620, 0x74c6), (0x78d6, 0x799d))
DAMAGE_SIZE = sum(end - start for start, end in BANKS)


def sprite_indices(bank):
    """SPR stores packed pixels after each dimension pair; runtime offsets omit the pairs."""
    indices = {}
    pos, pixels = 1, 0
    for index in range(bank[0]):
        width, height = bank[pos:pos + 2]
        require(width and height and pixels <= 65535, 'invalid sprite dimensions or offset')
        indices[struct.pack('<BBH', width, height, pixels)] = index
        pixels += width * height
        pos += 2 + width * height
    require(pos == len(bank) and len(indices) == bank[0] == 91, 'sprite directory differs')
    return indices


def check_transients(state, ds, indices):
    """Bind typed state to physical slot order, not to the sprite visible on top."""
    expected = []
    for slot in range(ds[0x208d]):
        offset = 0x1bd4 + slot * 38
        actor = ds[offset:offset + 38]
        if actor[0] not in (0, 10, 11):
            continue
        require(actor[21] == 5 and actor[1] < ds[0xc496], 'transient visual reference differs')
        visual = 0xc21e + actor[1] * 8
        descriptor = bytes(ds[visual + 4:visual + 8])
        require(descriptor in indices, 'unknown transient sprite')
        expected.append([*struct.unpack_from('<hh', ds, visual), *struct.unpack_from('<hhHH', actor, 6),
                         actor[0], actor[2], actor[20], indices[descriptor], *actor[22:28],
                         struct.unpack_from('<b', actor, 28)[0]])
    actual = []
    for item in sorted(state['transients'], key=lambda x: x['order']):
        require(len(item['state']) == 10 and len(item['animation']) == 7, 'transient shape differs')
        fields = item['state'] + item['animation']
        require(all(type(v) is int for v in fields), 'non-integer transient field')
        actual.append(fields)
    require(expected == actual, f'transient playback differs: {fidelity.first_difference(expected, actual)}')


def damage_segment(state, data):
    require(type(data) is str and len(data) == 2 * DAMAGE_SIZE, 'damage storage extent differs')
    raw = bytes.fromhex(data)
    require(raw.hex() == data, 'noncanonical damage storage')
    ds = bytearray(65536)
    offset = 0
    for start, end in BANKS:
        ds[start:end] = raw[offset:offset + end - start]
        offset += end - start
    last = 199 + len(state['debris'])
    require(last <= 1600 and len(state['flames']) <= 198 and len(state['collapse']) <= 250,
            'invalid damage storage counts')
    struct.pack_into('<H', ds, 0x2076, len(state['flames']))
    struct.pack_into('<HH', ds, 0x207e, last, len(state['collapse']))
    flames.compare(state, flames.native_flames(ds))
    return ds


def damage_projection(state, data, digest):
    ds = damage_segment(state, data)
    require(199 + len(state['debris']) < 828, 'previously inactive startup slot entered the live bank')
    # Still fail if that slot becomes live or inherits the older recorder's stack.
    require(ds[0x4428:0x442e] == bytes(6), 'unowned startup bytes changed')
    digest.update(ds[0x2076:0x2078] + ds[0x207e:0x2082])
    for start, end in BANKS:
        digest.update(ds[start:end])
    return ds


def observe_actors(ds, physical, orders, where):
    require(len(physical) == 1612, 'invalid actor backing size')
    ds[0x1b88:0x2048] = physical[:1216]
    ds[0xc21e:0xc326] = physical[1216:1480]
    ds[0x208d], ds[0xc496] = physical[-4:-2]
    require([kind for _, kind in orders] == [ds[0x1bd4 + i * 38] for i in range(ds[0x208d])],
            f'{where}: typed actor order differs')


def check_actor_playback(state, ds, physical, orders, indices, where):
    """Compare typed playback to the retained physical actor and visual bytes."""
    observe_actors(ds, physical, orders, where)
    bombs.compare(state, bombs.native_bombs(ds))
    check_transients(state, ds, indices)


def compare_state(state, expected):
    mapped = route.compact_boundary(route.handoff.boundary(state, bytes.fromhex(state['palette_rgb_hex'])))
    require(mapped == expected['mapped'] and route.cpp_tables(state) == expected['tables'],
            f"Level 2 map, player or tables differ at {expected['tick']} {expected['phase']}")


def check_case(case):
    reference = route.fixture()
    expected = {(sample['tick'], sample['phase']): sample for sample in reference[1:-1]}
    require(fidelity.sha256(case / 'route.txt') == route.ROUTE_SHA256, 'Level 2 input differs')
    settings, events = fidelity.read_route(case / 'route.txt')
    indices = sprite_indices((route.ROOT / 'BOMOMIMK.SPR').read_bytes())
    actors = hashlib.sha256()
    damage = hashlib.sha256()
    counts = dict(bombs=0, flames=0, transients=0)

    def check(row, physical, orders):
        state = row['state']
        where = f"{row['tick']} {row['phase']}"
        actors.update(physical)
        # Reuse the native field decoders on the observed C++ bytes. Both raw
        # streams are checked against DOS hashes independently of the decoders.
        ds = damage_projection(state, row['damage_storage_hex'], damage)
        check_actor_playback(state, ds, physical, orders, indices, where)
        for key in counts:
            counts[key] += len(state[key])

    result = compare_window(case, first=route.FIRST_TICK, last=settings['ticks'], settings=settings,
                            events=events, expected=expected, asset_root=route.ROOT,
                            compare_state=compare_state, explosion=check)
    require(actors.hexdigest() == ACTORS_SHA, 'Level 2 actor or visual backing differs from DOS')
    require(damage.hexdigest() == DAMAGE_SHA, 'Level 2 damage backing differs from DOS')
    require(counts == dict(bombs=158, flames=272, transients=374), 'blast sample totals differ')
    return dict(result, **counts, damage_bytes_per_boundary=6 + DAMAGE_SIZE,
                startup_bytes_different_per_boundary=0, legacy_startup_bytes_different_per_boundary=6,
                original_fidelity_claim=False)


def replay(exe, out):
    out.mkdir(parents=True, exist_ok=True)
    case = Path(tempfile.mkdtemp(prefix='explosion-', dir=out.resolve()))
    try:
        assets = read_canonical_assets(route.ROOT)
        runtime = case / 'assets'
        runtime.mkdir()
        for name in fidelity.ASSETS:
            (runtime / name).write_bytes(assets[name])
        source = case / 'route.txt'
        shutil.copyfile(route.FIXTURE / 'route.txt', source)
        require(fidelity.sha256(source) == route.ROUTE_SHA256, 'unexpected Level 2 input')
        cmd = [str(exe.resolve(strict=True)), '--replay-explosion-scout', str(source), str(case / 'run'),
               str(route.FIRST_TICK), '--original-intro-wait']
        with (case / 'child.log').open('wb') as log:
            subprocess.run(cmd, check=True, stdout=log, stderr=subprocess.STDOUT, cwd=runtime, timeout=180,
                           env=dict(os.environ, SDL_AUDIODRIVER='dummy', SDL_VIDEODRIVER='dummy',
                                    LEZAC_LOAD_JSON_ASSETS='0', LEZAC_LOAD_ORIGINAL_ASSETS='1'))
        result = check_case(case)
    except Exception as error:
        (case / 'failure.json').write_text(json.dumps(dict(status='failed', error=str(error))), encoding='utf-8')
        raise RuntimeError(f'Explosion replay retained at {case}: {error}') from error
    shutil.rmtree(case)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(replay(args.exe, args.out), sort_keys=True))
