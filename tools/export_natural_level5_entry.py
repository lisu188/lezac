"""Export the small public fixture from the closed DOS capture, never from port output."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

from level1_fidelity import require, strict_json
from natural_level5_entry import FIRST, PICKUP_LAST, PICKUP_ROUTE_SHA, PICKUP_TAIL_SHA, ROUTE_SHA, entry_reference

PINS = {
    'capture.json': '2783149d275987113c0241b7d0f343778835353f8ade7d6f24be9a84b3cb6330',
    'level5-entry.json': '7c5dbbfc5052f18bd8f25dd29d2394353a2185cde447382ec528d5f20208d549',
}
PICKUP_PINS = {
    'capture.json': 'fef1086c418cab1927c8b679785ac3c21ea7792ef8182c64a5e56ff17e3d664b',
    'level5-entry.json': '9e69142daaa6f14195bd499371174b18a178b65bd625d8f024ea3e67eed6fdb5',
}


def export(source, first_objective=False):
    pins = PICKUP_PINS if first_objective else PINS
    def read(name):
        raw = (source / name).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == pins[name], f'{name}: closed DOS artifact differs')
        return strict_json(raw.decode('ascii'))
    report, rows = read('capture.json'), read('level5-entry.json')
    require(report['status'] == 'original_observed' and report['restored'] is True and report['child_terminal'] is True and
            report['host_sha256'] == '9213fb131e11cb195bdff40c24513740ce497c5caf1cef1900ad1faad5c5026b' and
            report['route_sha256'] == '134ab4a3b95ef63b3225de84e9d587724911c95af91ce2c858e3b1cffa8ba3c0' and
            [(h['from_level'], h['to_level']) for h in report['handoffs']] == [(1, 2), (2, 3), (3, 4), (4, 5)],
            'DOS handoff capture incomplete')
    if first_objective:
        prior = entry_reference()
        require(report['level5_route_sha256'] == PICKUP_ROUTE_SHA and rows[:8] == prior['entry'] and
                [h['reels'] for h in report['handoffs']] == prior['score_reels'] and
                [r['index'] for r in rows] == list(range(1, PICKUP_LAST-FIRST+2)), 'first pickup capture prefix or extent differs')
        return rows[8:]
    return dict(schema='lezac.natural-level5-entry.v1', route_sha256=ROUTE_SHA, original_only=True, whole_game_claim=False,
                handoff=[4, 5], original_artifacts=PINS, score_reels=[h['reels'] for h in report['handoffs']], entry=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--first-objective', action='store_true')
    args = parser.parse_args()
    result = export(args.capture, args.first_objective)
    raw = (json.dumps(result, sort_keys=True, separators=(',', ':')) + '\n').encode('ascii')
    if args.first_objective:
        require(hashlib.sha256(raw).hexdigest() == PICKUP_TAIL_SHA, 'first pickup export differs')
    with args.destination.open('xb') as f:
        if args.first_objective:
            with gzip.GzipFile(filename='', mode='wb', fileobj=f, compresslevel=9, mtime=0) as compressed:
                compressed.write(raw)
        else:
            f.write(raw)
