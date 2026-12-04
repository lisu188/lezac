"""Export the small public fixture from the closed DOS capture, never from port output."""
import argparse
import hashlib
import json
from pathlib import Path

from level1_fidelity import require, strict_json
from natural_level5_entry import ROUTE_SHA

PINS = {
    'capture.json': '2783149d275987113c0241b7d0f343778835353f8ade7d6f24be9a84b3cb6330',
    'level5-entry.json': '7c5dbbfc5052f18bd8f25dd29d2394353a2185cde447382ec528d5f20208d549',
}


def export(source):
    def read(name):
        raw = (source / name).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == PINS[name], f'{name}: closed DOS artifact differs')
        return strict_json(raw.decode('ascii'))
    report, rows = read('capture.json'), read('level5-entry.json')
    require(report['status'] == 'original_observed' and report['restored'] is True and report['child_terminal'] is True and
            report['host_sha256'] == '9213fb131e11cb195bdff40c24513740ce497c5caf1cef1900ad1faad5c5026b' and
            report['route_sha256'] == '134ab4a3b95ef63b3225de84e9d587724911c95af91ce2c858e3b1cffa8ba3c0' and
            [(h['from_level'], h['to_level']) for h in report['handoffs']] == [(1, 2), (2, 3), (3, 4), (4, 5)],
            'DOS handoff capture incomplete')
    return dict(schema='lezac.natural-level5-entry.v1', route_sha256=ROUTE_SHA, original_only=True, whole_game_claim=False,
                handoff=[4, 5], original_artifacts=PINS, score_reels=[h['reels'] for h in report['handoffs']], entry=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    result = export(args.capture)
    with args.destination.open('xb') as f:
        f.write((json.dumps(result, sort_keys=True, separators=(',', ':')) + '\n').encode('ascii'))
