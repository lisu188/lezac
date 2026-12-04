"""Replay the natural Level 5 turnback or export its DOS-only references."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import gzip
import hashlib
import io
import json
from pathlib import Path
import zipfile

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


@dataclass(frozen=True)
class Segment:
    stem: str
    route_sha: str
    capture_sha: str
    rows_sha: str
    capture_first: int
    tail_first: int
    tail_last: int
    size: int
    digest: str
    ds_sha: str | None = None


TURNBACK = Segment('turnback', ROUTE_SHA, PINS['capture.json'], PINS['level5-entry.json'],
                   1, COMMON + 1, entry.PICKUP_LAST - entry.FIRST + 1, RAW_SIZE, TAIL_SHA)
DESCENT = Segment(
    'descent',
    'c6218f4cbadebd0a73f8a38579dad6149b87da62c1a60cf0994a00fa42d0a4dc',
    '9cfd0287750d4b91537c8b9681874dc8ccfa11837a3b55c3dc89dcc5ee16874c',
    '2a63b7047890256e7881d6beada6250935b60f3e0f527a696dd875144c326e48',
    238, 239, 666, 345987,
    '194fe4574ce6d996a2bac5aa4ba41197d1b53fefcbdd7917407b5146f4cd1168',
    '08c13d736f303f8c995a9acb87dce9c66227e6984e1562887a9e2aa4f51773e5',
)


def prefix():
    return (entry.entry_reference()['entry'] + entry.pickup_tail())[:COMMON]


def validate(raw, segment=TURNBACK):
    require(len(raw) == segment.size and hashlib.sha256(raw).hexdigest() == segment.digest,
            'turnback DOS tail fingerprint differs')
    tail = entry.fidelity.strict_json(raw.decode('ascii'))
    require([r['index'] for r in tail] == list(range(segment.tail_first, segment.tail_last + 1)),
            'turnback DOS indices differ')
    return tail


def add_motion_bytes(source, rows, archive_sha):
    # Player 1's original actor is at DS:1B88: idle byte +2, drop countdown word +14.
    archive = source / 'private-level5-entry.zip'
    with archive.open('rb') as f:
        raw = f.read(32 * 1024 * 1024 + 1)
    require(len(raw) <= 32 * 1024 * 1024 and hashlib.sha256(raw).hexdigest() == archive_sha,
            'turnback DOS snapshot archive differs')
    with zipfile.ZipFile(io.BytesIO(raw)) as snapshots:
        for row in rows:
            for phase in ('present', 'post_update'):
                data = snapshots.read(f"ds-{row['index']}-{phase}.bin")
                state = row[phase]
                require(len(data) == 65536 and data[0x79B7] == 5 and
                        int.from_bytes(data[0x78C2:0x78C4], 'little') == state['frame'],
                        'turnback DOS snapshot boundary differs')
                state['idle_ticks'] = data[0x1B8A]
                state['drop_ticks'] = int.from_bytes(data[0x1B96:0x1B98], 'little')


def export(source, destination, segment=TURNBACK):
    def read(name, digest):
        raw = (source / name).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == digest, f'{name}: closed turnback DOS artifact differs')
        return entry.fidelity.strict_json(raw.decode('ascii'))
    report = read('capture.json', segment.capture_sha)
    rows = read('level5-entry.json', segment.rows_sha)
    prior = prefix() if segment == TURNBACK else reference()
    overlap = prior[segment.capture_first - 1:]
    require(report['status'] == 'original_observed' and report['restored'] is True and
            report['child_terminal'] is True and report['level5_route_sha256'] == segment.route_sha and
            [(h['from_level'], h['to_level']) for h in report['handoffs']] == [(1,2),(2,3),(3,4),(4,5)] and
            [h['reels'] for h in report['handoffs']] == entry.entry_reference()['score_reels'] and
            len(prior) + 1 == segment.tail_first and overlap and rows[:len(overlap)] == overlap,
            'turnback DOS prefix or handoffs differ')
    tail = rows[len(overlap):]
    if segment.ds_sha is not None:
        add_motion_bytes(source, tail, segment.ds_sha)
    raw = (json.dumps(tail, sort_keys=True, separators=(',', ':')) + '\n').encode('ascii')
    validate(raw, segment)
    with destination.open('xb') as f, gzip.GzipFile(filename='', mode='wb', fileobj=f, mtime=0) as compressed:
        compressed.write(raw)


def read_tail(segment):
    with gzip.open(entry.FIXTURE / (segment.stem + '.json.gz'), 'rb') as f:
        return validate(f.read(segment.size + 1), segment)


def reference(segment=TURNBACK):
    rows = prefix() + read_tail(TURNBACK)
    return rows if segment == TURNBACK else rows + read_tail(segment)


def run_case(exe, case, segment=TURNBACK):
    entry.run_pinned_route(exe, case, entry.FIXTURE / (segment.stem + '.route'), segment.route_sha)


def check_descent_state(state, want):
    if want['tick'] > entry.PICKUP_LAST:
        fields = want['projection'].copy()
        require('idle_ticks' in fields and 'drop_ticks' in fields and
                [fields.pop('idle_ticks'), fields.pop('drop_ticks')] == state['players'][0]['sprite'][2:4],
                f"{want['tick']} {want['phase']}: Level 5 idle/drop counters differ")
        want = dict(want, projection=fields)
    entry.check_state(state, want)


def compare_case(case, segment=TURNBACK):
    checker = check_descent_state if segment.ds_sha is not None else entry.check_state
    return entry.compare_rows(case, reference(segment), segment.route_sha, compare_state=checker)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='command', required=True)
    replay = subs.add_parser('replay')
    replay.add_argument('--exe', type=Path, required=True)
    replay.add_argument('--out', type=Path, required=True)
    replay.add_argument('--descent', action='store_true', help='continue through the third and fourth pickups')
    extract = subs.add_parser('export')
    extract.add_argument('capture', type=Path)
    extract.add_argument('destination', type=Path)
    extract.add_argument('--descent', action='store_true', help='export the additional DOS rows and drop counters')
    args = parser.parse_args()
    segment = DESCENT if args.descent else TURNBACK
    if args.command == 'export':
        export(args.capture, args.destination, segment)
    else:
        result = entry.replay_checked(args.exe, args.out, lambda exe, case: run_case(exe, case, segment),
                                      lambda case: compare_case(case, segment))
        print(json.dumps(result, sort_keys=True))
