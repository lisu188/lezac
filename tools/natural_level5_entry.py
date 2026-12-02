"""Replay the natural Level 4 clear, score reels and first eight Level 5 frames."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import level1_fidelity as fidelity
from natural_route_window import compare_window
from original_capture_contract import read_canonical_assets

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'tests/fixtures/natural_level5_entry'
ROUTE_SHA = '4fc015bdc9a3a24e970d86d9fd4eac29e01032c0fd7a5e611f1c77f9679f367d'
FIXTURE_SHA = '2b2ed4e848a3cce51723dbd159345d938496f1f77432fdaf417e416feca57f8d'
FIRST, LAST = 12271, 12278
require = fidelity.require


def projection(state):
    p = state['players'][0]
    return dict(frame=state['logic_tick'], rng=state['random_seed'], xy=[p['x'], p['y']],
                velocity=[p['vx8'], p['vy8']], fraction=[p['frac_x'], p['frac_y']],
                health=p['health'][0], inventory=p['inventory'], score=p['score'],
                collected=state['progress'][0], destroyed=state['progress'][1],
                tiles=hashlib.sha256(bytes.fromhex(state['tiles_hex'])).hexdigest(),
                words=hashlib.sha256(bytes.fromhex(state['words_hex'])).hexdigest())


def check_state(state, want):
    require(state['level'] == 5 and state['dimensions'] == [110, 62] and
            projection(state) == want['projection'], f"{want['tick']} {want['phase']}: Level 5 state differs")


def run_case(exe, case):
    route = case / 'route.txt'
    shutil.copyfile(FIXTURE / 'entry.route', route)
    require(fidelity.sha256(route) == ROUTE_SHA, 'Level 5 campaign input differs')
    runtime = case / 'assets'
    runtime.mkdir()
    assets = read_canonical_assets(ROOT)
    for name in fidelity.ASSETS:
        (runtime / name).write_bytes(assets[name])
    cmd = [str(exe.resolve(strict=True)), '--replay-level1-scout', str(route), str(case / 'run'),
           str(FIRST), '--original-intro-wait', '--result-reels']
    with (case / 'child.log').open('wb') as log:
        subprocess.run(cmd, check=True, stdout=log, stderr=subprocess.STDOUT, cwd=runtime, timeout=550,
                       env=dict(os.environ, SDL_AUDIODRIVER='dummy', SDL_VIDEODRIVER='dummy',
                                LEZAC_LOAD_JSON_ASSETS='0', LEZAC_LOAD_ORIGINAL_ASSETS='1'))


def check_reels(path, sequences):
    sizes = [len(seq) for seq in sequences]
    require(sizes == [42, 34, 58, 42], 'original result sequence lengths differ')
    with path.open(encoding='utf-8') as stream:
        require(fidelity.strict_json(stream.readline()) == dict(kind='header', schema='lezac.level1.result-reels.v1',
                boundary='prepared-score-then-after-delayed-rng', original_fidelity_claim=False), 'result header differs')
        index = 0
        for level, seq in enumerate(sequences, 1):
            for local_index, want in enumerate(seq):
                row = fidelity.strict_json(stream.readline())
                require(set(row) == {'kind', 'player', 'sample', 'frame', 'state'} and row['kind'] == 'sample' and
                        type(row['player']) is int and row['player'] == 1 and type(row['sample']) is int and
                        row['sample'] == index and row['frame'] == f'result_frame_{index:06d}.ppm', 'result boundary differs')
                s = row['state']
                fidelity.validate_state(s)
                p = s['players'][0]
                require(s['level'] == level and want == dict(index=local_index, phase=p['hud_score'][1],
                        rng=s['random_seed'], score=p['score']), f'level {level} result sample {local_index} differs')
                index += 1
        require(fidelity.strict_json(stream.readline()) == dict(kind='complete', samples=index, original_fidelity_claim=False)
                and not stream.read(), 'result footer differs')
    return sizes


def compare_case(case):
    raw = (FIXTURE / 'original.json').read_bytes()
    require(hashlib.sha256(raw).hexdigest() == FIXTURE_SHA, 'Level 5 DOS fixture fingerprint differs')
    data = fidelity.strict_json(raw.decode('ascii'))
    require(data['schema'] == 'lezac.natural-level5-entry.v1' and data['route_sha256'] == ROUTE_SHA and data['original_only'] is True and
            data['whole_game_claim'] is False and data['handoff'] == [4, 5] and
            [r['index'] for r in data['entry']] == list(range(1, 9)), 'Level 5 original manifest differs')
    expected = {(FIRST+i, phase): dict(tick=FIRST+i, phase=phase, projection=r[phase], rgb_sha256=r['rgb'])
                for i, r in enumerate(data['entry']) for phase in ('present', 'post_update')}
    require(fidelity.sha256(case / 'route.txt') == ROUTE_SHA, 'replayed route differs')
    settings, events = fidelity.read_route(case / 'route.txt')
    result = compare_window(case, first=FIRST, last=LAST, settings=settings, events=events,
                            expected=expected, asset_root=ROOT, compare_state=check_state)
    result['result_reels_by_level'] = check_reels(case / 'run/result_reels.jsonl', data['score_reels'])
    return result


def replay(exe, out):
    out.mkdir(parents=True, exist_ok=True)
    case = Path(tempfile.mkdtemp(prefix='level5-entry-', dir=out.resolve()))
    try:
        run_case(exe, case)
        result = compare_case(case)
    except Exception as error:
        (case / 'failure.json').write_text(json.dumps(dict(status='failed', error=str(error))), encoding='utf-8')
        raise RuntimeError(f'Level 5 evidence retained at {case}: {error}') from error
    shutil.rmtree(case)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(replay(args.exe, args.out), sort_keys=True))
