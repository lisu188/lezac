"""Replay the earned Level 6 color-zero flashes through the original exit frame."""
import argparse
import hashlib
import json
from pathlib import Path

import natural_level6_entry as entry
from level1_fidelity import read_ppm, require, safe_file, sha256
from natural_campaign_clear import ROUTE, ROUTE_SHA

FIRST, LAST = 19952, 21389
PREFIX_SHA = 'f8b0f9bae22618c0fe0127264a3308981651820f214aef656700d341abad0437'
DOS_RGB_SHA = 'c38c8659dabd291aafae27a13bb304ee8183d52f71b1e94e61be4fc74c1bf0fd'


def run(exe, case):
    # The full campaign only retains Level 7. Stop before acknowledging the
    # sixth result so the same bounded replay can observe both palette slots.
    require(sha256(ROUTE) == ROUTE_SHA, 'campaign input differs')
    lines = ROUTE.read_text(encoding='ascii').splitlines()
    events = [line for line in lines[4:-1] if int(line.split()[1]) < LAST]
    source = case / 'level6.route'
    source.write_bytes(('\n'.join([*lines[:2], f'ticks {LAST}', lines[3], *events, 'end', ''])).encode('ascii'))
    require(sha256(source) == PREFIX_SHA, 'Level 6 input prefix differs')
    entry.previous.run_pinned_route(exe, case, source, PREFIX_SHA, first=FIRST, campaign=True)


def compare(case):
    require(sha256(case / 'route.txt') == PREFIX_SHA, 'Level 6 replay input differs')
    folder = case / 'run'
    sequences = entry.previous.entry_reference()['score_reels'] + [entry.original()['fifth_reel']]
    entry.previous.check_reels(folder / 'result_reels.jsonl', sequences, expected_sizes=[42, 34, 58, 42, 58])
    digest = hashlib.sha256()
    for tick in range(FIRST, LAST + 1):
        digest.update(read_ppm(safe_file(folder, f'frame_{tick:06d}.ppm')))
    require(digest.hexdigest() == DOS_RGB_SHA, 'Level 6 flash or completion RGB differs from DOS')
    return dict(first=FIRST, last=LAST, frames=LAST - FIRST + 1, rgb_sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(entry.previous.replay_checked(args.exe, args.out, run, compare), sort_keys=True))
