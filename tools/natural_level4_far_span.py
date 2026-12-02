"""Replay the ordinary Level 4 route and check the far span against the DOS capture."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

import level1_fidelity as fidelity
from natural_level3_gate_projections import cpp_terrain
from natural_route_window import compare_window
from original_capture_contract import read_canonical_assets

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'tests/fixtures/natural_level4_far_span'
FIRST, LAST = 18700, 19285
ROUTE_SHA = '021b38e53beeef901fd33250dd7009ab9aab652d3be8aba7e877e17eb9bb1933'
DIGESTS_SHA = '7fddc895926ebcbc5d20adbb66f3c7b444d53376a5809587da91ccaf28144fd4'
RECORD = struct.Struct('<HHHBBbbHBBB')
require = fidelity.require


def original_rows():
    raw = (FIXTURE / 'digests.json.gz').read_bytes()
    require(hashlib.sha256(raw).hexdigest() == DIGESTS_SHA, 'far-span DOS fixture fingerprint differs')
    data = fidelity.strict_json(gzip.decompress(raw).decode('ascii'))
    require(data['schema'] == 'lezac-private-far-span-digest-v1' and data['original_only'] is True and
            data['full_game_claim'] is False and data['route_sha256'] == ROUTE_SHA and
            (data['first'], data['last']) == (FIRST, LAST) and len(data['rows']) == LAST - FIRST + 1,
            'far-span DOS window differs')
    for tick, row in enumerate(data['rows'], FIRST):
        require(row['tick'] == tick, 'far-span DOS tick differs')
    return data['rows']


def original_window():
    expected = {}
    for row in original_rows():
        tick = row['tick']
        for phase in ('present', 'post_update'):
            expected[tick, phase] = dict(row[phase], tick=tick, phase=phase, rgb_sha256=row['rgb_sha256'])
    return expected


def check_state(state, wanted):
    tick, phase = wanted['tick'], wanted['phase']
    require(state['level'] == 4 and state['logic_tick'] == tick - 1623,
            f'{tick} {phase}: level or native frame differs')
    require(all(isinstance(row, list) and len(row) == 15 and all(type(value) is int for value in row)
                for row in state['collapse']), f'{tick} {phase}: malformed collapse record')
    records = cpp_terrain(state)['collapse']
    raw = b''.join(RECORD.pack(*record) for record in records)
    observed = dict(destroyed=state['progress'][1], collapse_count=len(records),
                    collapse_sha256=hashlib.sha256(raw).hexdigest(),
                    tiles_sha256=hashlib.sha256(bytes.fromhex(state['tiles_hex'])).hexdigest(),
                    words_sha256=hashlib.sha256(bytes.fromhex(state['words_hex'])).hexdigest())
    for field, value in observed.items():
        require(value == wanted[field], f'{tick} {phase}: {field} differs from DOS')


def replay(exe, out):
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    case = Path(tempfile.mkdtemp(prefix='far-span-', dir=out)).resolve()
    require(case.parent == out, 'far-span output directory escaped its parent')
    try:
        expected = original_window()
        route = case / 'route.txt'
        shutil.copyfile(FIXTURE / 'far-span.route', route)
        require(fidelity.sha256(route) == ROUTE_SHA, 'far-span route fingerprint differs')
        settings, events = fidelity.read_route(route)
        assets = read_canonical_assets(ROOT)
        runtime = case / 'assets'
        runtime.mkdir()
        for name in fidelity.ASSETS:
            (runtime / name).write_bytes(assets[name])
        cmd = [str(exe.resolve(strict=True)), '--replay-level1-scout', str(route), str(case / 'run'),
               str(FIRST), '--original-intro-wait', '--result-reels']
        with (case / 'child.log').open('wb') as log:
            subprocess.run(cmd, check=True, stdout=log, stderr=subprocess.STDOUT, cwd=runtime, timeout=550,
                           env=dict(os.environ, SDL_AUDIODRIVER='dummy', SDL_VIDEODRIVER='dummy',
                                    LEZAC_LOAD_JSON_ASSETS='0', LEZAC_LOAD_ORIGINAL_ASSETS='1'))
        result = compare_window(case, first=FIRST, last=LAST, settings=settings, events=events,
                                expected=expected, asset_root=ROOT, compare_state=check_state)
    except Exception as error:
        (case / 'failure.json').write_text(json.dumps(dict(status='failed', error=str(error))), encoding='utf-8')
        raise RuntimeError(f'far-span evidence retained at {case}: {error}') from error
    shutil.rmtree(case)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(replay(args.exe, args.out), sort_keys=True))
