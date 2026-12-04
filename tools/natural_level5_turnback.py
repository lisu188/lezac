"""Replay the natural two-objective Level 5 turnback or export its DOS-only reference."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

import natural_level5_entry as entry

require = entry.require
ROUTE_SHA = '68e18d6031367d02e5a3b4a25682fb7f2a55fe1188b6a876b90688328ea3ff42'
PINS = {
    'capture.json': '3ea8425fa3ebf94e610d72e740b0bd2233864d11c4abc434a4d8b3e824a592e7',
    'level5-entry.json': '2357c35f4fc1e7cf55eb1840b1f4caf84f38f95fca4744b43495257e4505585e',
}
COMMON = 22
RAW_SIZE = 161431
TAIL_SHA = '3ffcee4f9f591b977685b8892840faf8ec5ad581684cc3259b968c38500ff59e'


def prefix():
    return (entry.entry_reference()['entry'] + entry.pickup_tail())[:COMMON]


def validate(raw):
    require(len(raw) == RAW_SIZE and hashlib.sha256(raw).hexdigest() == TAIL_SHA,
            'turnback DOS tail fingerprint differs')
    tail = entry.fidelity.strict_json(raw.decode('ascii'))
    require([r['index'] for r in tail] == list(range(COMMON+1, entry.PICKUP_LAST-entry.FIRST+2)),
            'turnback DOS indices differ')
    return tail


def export(source, destination):
    def read(name):
        raw = (source / name).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == PINS[name], f'{name}: closed turnback DOS artifact differs')
        return entry.fidelity.strict_json(raw.decode('ascii'))
    report, rows = read('capture.json'), read('level5-entry.json')
    require(report['status'] == 'original_observed' and report['restored'] is True and
            report['child_terminal'] is True and report['level5_route_sha256'] == ROUTE_SHA and
            [(h['from_level'], h['to_level']) for h in report['handoffs']] == [(1,2),(2,3),(3,4),(4,5)] and
            [h['reels'] for h in report['handoffs']] == entry.entry_reference()['score_reels'] and
            rows[:COMMON] == prefix(), 'turnback DOS prefix or handoffs differ')
    raw = (json.dumps(rows[COMMON:], sort_keys=True, separators=(',', ':')) + '\n').encode('ascii')
    validate(raw)
    with destination.open('xb') as f, gzip.GzipFile(filename='', mode='wb', fileobj=f, mtime=0) as compressed:
        compressed.write(raw)


def reference():
    with gzip.open(entry.FIXTURE / 'turnback.json.gz', 'rb') as f:
        return prefix() + validate(f.read(RAW_SIZE + 1))


def run_case(exe, case):
    entry.run_pinned_route(exe, case, entry.FIXTURE / 'turnback.route', ROUTE_SHA)


def compare_case(case):
    return entry.compare_rows(case, reference(), ROUTE_SHA)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='command', required=True)
    replay = subs.add_parser('replay')
    replay.add_argument('--exe', type=Path, required=True)
    replay.add_argument('--out', type=Path, required=True)
    extract = subs.add_parser('export')
    extract.add_argument('capture', type=Path)
    extract.add_argument('destination', type=Path)
    args = parser.parse_args()
    if args.command == 'export':
        export(args.capture, args.destination)
    else:
        print(json.dumps(entry.replay_checked(args.exe, args.out, run_case, compare_case), sort_keys=True))
