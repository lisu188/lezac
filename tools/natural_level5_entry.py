"""Replay the natural Level 4 clear, score reels and first eight Level 5 frames."""
import argparse
import gzip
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
PICKUP_LAST = 12508
PICKUP_ROUTE_SHA = 'bd69877679af0f47677c796a4a86edf97dc815fa947efd5cd4e123d7efc59c53'
PICKUP_TAIL_SHA = '8bbd71d456d8bc376927693f60041becb381056b7b7ac7c060034a4e3799d7db'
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


def run_case(exe, case, first_objective=False):
    source = FIXTURE / ('first-objective.route' if first_objective else 'entry.route')
    run_pinned_route(exe, case, source, PICKUP_ROUTE_SHA if first_objective else ROUTE_SHA)


def run_pinned_route(exe, case, source, route_sha, *, first=FIRST, hud_completion=False, campaign=False,
                     damage_storage=False, forward_debris=False, pickup_latches=False):
    require(not (damage_storage and forward_debris), 'conflicting campaign observers')
    require(not pickup_latches or damage_storage, 'pickup latches require damage storage')
    require(not damage_storage or campaign, 'damage storage requires the campaign scout')
    route = case / 'route.txt'
    shutil.copyfile(source, route)
    require(fidelity.sha256(route) == route_sha, 'Level 5 campaign input differs')
    runtime = case / 'assets'
    runtime.mkdir()
    assets = read_canonical_assets(ROOT)
    for name in fidelity.ASSETS:
        (runtime / name).write_bytes(assets[name])
    mode = '--replay-level1-hud-scout' if hud_completion else '--replay-level1-scout'
    if campaign:
        mode = '--replay-campaign-scout'
    cmd = [str(exe.resolve(strict=True)), mode, str(route), str(case / 'run'),
           str(first), '--original-intro-wait', '--result-reels']
    if damage_storage:
        cmd.append('--pickup-latches' if pickup_latches else '--damage-storage')
    if forward_debris:
        require(campaign, 'forward debris comparison requires a campaign replay')
        cmd.append('--forward-debris')
    with (case / 'child.log').open('wb') as log:
        subprocess.run(cmd, check=True, stdout=log, stderr=subprocess.STDOUT, cwd=runtime, timeout=550,
                       env=dict(os.environ, SDL_AUDIODRIVER='dummy', SDL_VIDEODRIVER='dummy',
                                LEZAC_LOAD_JSON_ASSETS='0', LEZAC_LOAD_ORIGINAL_ASSETS='1'))


def check_reels(path, sequences, *, expected_sizes=(42, 34, 58, 42)):
    sizes = [len(seq) for seq in sequences]
    require(sizes == list(expected_sizes), 'original result sequence lengths differ')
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


def entry_reference():
    raw = (FIXTURE / 'original.json').read_bytes()
    require(hashlib.sha256(raw).hexdigest() == FIXTURE_SHA, 'Level 5 DOS fixture fingerprint differs')
    data = fidelity.strict_json(raw.decode('ascii'))
    require(data['schema'] == 'lezac.natural-level5-entry.v1' and data['route_sha256'] == ROUTE_SHA and data['original_only'] is True and
            data['whole_game_claim'] is False and data['handoff'] == [4, 5] and
            [r['index'] for r in data['entry']] == list(range(1, 9)), 'Level 5 original manifest differs')
    return data


def pickup_tail():
    with gzip.open(FIXTURE / 'first-objective.json.gz', 'rb') as stream:
        raw = stream.read(170815)
    require(len(raw) == 170814 and hashlib.sha256(raw).hexdigest() == PICKUP_TAIL_SHA, 'Level 5 pickup fixture differs')
    rows = fidelity.strict_json(raw.decode('ascii'))
    require([r['index'] for r in rows] == list(range(9, PICKUP_LAST-FIRST+2)), 'Level 5 pickup extent differs')
    return rows


def compare_case(case, first_objective=False):
    data = entry_reference()
    rows = data['entry'] + (pickup_tail() if first_objective else [])
    return compare_rows(case, rows, PICKUP_ROUTE_SHA if first_objective else ROUTE_SHA)


def compare_rows(case, rows, route_sha, *, compare_state=check_state, first=FIRST, hud_completion=None):
    expected = {(first+i, phase): dict(tick=first+i, phase=phase, projection=r[phase], rgb_sha256=r['rgb'])
                for i, r in enumerate(rows) for phase in ('present', 'post_update')}
    require(fidelity.sha256(case / 'route.txt') == route_sha, 'replayed route differs')
    settings, events = fidelity.read_route(case / 'route.txt')
    result = compare_window(case, first=first, last=first+len(rows)-1, settings=settings, events=events,
                            expected=expected, asset_root=ROOT, compare_state=compare_state,
                            hud_completion=hud_completion)
    result['result_reels_by_level'] = check_reels(case / 'run/result_reels.jsonl', entry_reference()['score_reels'])
    return result


def replay(exe, out, first_objective=False):
    return replay_checked(exe, out, lambda binary,case: run_case(binary, case, first_objective),
                          lambda case: compare_case(case, first_objective))


def replay_checked(exe, out, run, compare):
    out.mkdir(parents=True, exist_ok=True)
    case = Path(tempfile.mkdtemp(prefix='level5-entry-', dir=out.resolve()))
    try:
        run(exe, case)
        result = compare(case)
    except Exception as error:
        (case / 'failure.json').write_text(json.dumps(dict(status='failed', error=str(error))), encoding='utf-8')
        raise RuntimeError(f'Level 5 evidence retained at {case}: {error}') from error
    shutil.rmtree(case)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--first-objective', action='store_true', help='also compare the first pickup and ensuing collapse')
    args = parser.parse_args()
    print(json.dumps(replay(args.exe, args.out, args.first_objective), sort_keys=True))
