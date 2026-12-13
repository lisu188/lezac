"""Check both collision axes and the original 3D2D subset against two-player DOS runs."""
import argparse
from collections import deque
import filecmp
import hashlib
import json
from pathlib import Path
import struct
import tempfile

import level1_fidelity as fidelity
import natural_level5_entry as campaign

require = fidelity.require
ROUTE = campaign.ROOT / 'tests/routes/two_player_handoff.route'
ROUTE_SHA = '7e7da09b41929384dd5caed985819184c036e086bebccdddbb686d381d7d8f46'
WRITES = 'forward_debris.jsonl'
TRANSFERS = 'damage_transfers.jsonl'
TRANSFERS_SHA = 'da13934000fb8f3107e2a33117968c0c55dd2d367cbd0508ba15060c53c0e3f1'
STORAGE = 'fracture_storage.bin'
STORAGE_SHA = '8f2532d137e90effaa743fd65e782d737f1b4f8e5b7d80ca1a20ebc23013fb1c'
WRITES_SHA = 'bdcee204180a749bcd183a6b22c94d38c3ee24b6aaa96cafe508f98cea6c12c9'
RGB_SHA = 'b1c8e0a35b38ca30bc987998d3e7fd08c2af5e286b1a0247887205da5ce561e5'


def check_writes(raw):
    rows = [json.loads(line) for line in raw.splitlines()]
    require(len(rows) == 219, 'wrong number of forward debris writes')
    ticks = set()
    level1 = 0
    changed = seeded = weighted = negative_fractions = 0
    for i, row in enumerate(rows):
        require(isinstance(row, list) and len(row) == 13 and all(type(v) is int for v in row),
                f'event {i}: invalid forward debris observation')
        (tick, frame, collapse, incoming, mass, cell, initial, bound, slot,
         previous, numerator, divisor, stored) = row
        require((4 <= tick <= 384 and frame == tick - 3) or
                (731 <= tick <= 932 and frame == tick - 349), f'event {i}: clock mismatch')
        require(199 <= initial <= bound <= 1600 and 200 <= slot <= bound and
                bound - initial <= 1, f'event {i}: invalid live target')
        if bound > initial:
            require(slot == bound and previous == 0, f'event {i}: newly seeded target differs')
            seeded += 1
        require(1 <= mass <= 255 and divisor == mass + 1 and numerator == incoming * mass + previous,
                f'event {i}: contact inputs differ at tick {tick}, cell {cell}')
        magnitude = abs(numerator) // divisor
        require(stored == (-magnitude if numerator < 0 else magnitude),
                f'event {i}: signed velocity differs at tick {tick}, slot {slot}')
        ticks.add(tick)
        level1 += tick <= 384
        weighted += collapse
        changed += previous != stored
        negative_fractions += numerator < 0 and numerator % divisor != 0
    require((level1, len(rows) - level1) == (192, 27),
            'forward debris writes differ across the Level 1 to Level 2 handoff')
    require((len(ticks), changed, seeded, weighted, negative_fractions) == (117, 173, 4, 2, 81),
            'forward debris witness coverage differs')
    require(hashlib.sha256(raw).hexdigest() == WRITES_SHA, 'ordered DOS contact stream differs')


def check_storage(path):
    # Every retained tick has two records. Only the two ReadKey presentations
    # are aligned during the results/intro waits, not the intervening ticks.
    digest = hashlib.sha256()
    samples = 0
    with path.open('rb') as stream:
        for tick in range(4, 933):
            for post in (0, 1):
                require(stream.read(5) == struct.pack('<IB', tick, post),
                        f'wrong fracture boundary at tick {tick}, post={post}')
                rows = stream.read(21560)
                require(len(rows) == 21560, f'incomplete fracture storage at tick {tick}')
                if tick <= 384 or tick >= 731 or (not post and tick in (660, 730)):
                    digest.update(rows)
                    samples += 1
        require(not stream.read(1), 'trailing fracture storage')
    require(samples == 1168 and digest.hexdigest() == STORAGE_SHA,
            'physical DOS flame, debris, guard or collapse storage differs')


def check_transfers(raw):
    calls = [json.loads(line) for line in raw.splitlines()]
    require(len(calls) == 451, 'wrong number of contact calls')
    stores = [[0, 0], [0, 0]]  # axis, then collapse/debris
    multiple = 0
    pair = None
    for i, call in enumerate(calls):
        require(isinstance(call, list) and len(call) >= 2 and
                all(isinstance(row, list) and len(row) == (14 if j == 0 else 6)
                    and all(type(v) is int for v in row) for j, row in enumerate(call)),
                f'call {i}: invalid contact fields')
        header, *targets = call
        (tick, frame, axis, collapse, source, incoming, mass, old_d, live_d, old_c, live_c,
         numerator, divisor, returned) = header
        require(axis in (0, 1) and collapse in (0, 1) and 199 <= old_d <= live_d <= 1600
                and 0 <= old_c <= live_c <= 250, f'call {i}: invalid axis or bounds')
        require(1 <= source <= old_c if collapse else 200 <= source <= old_d and mass == 1,
                f'call {i}: invalid source slot')
        require((pair is not None) == bool(axis and not collapse), f'call {i}: broken X/Y sequence')
        if pair is not None:
            require((tick, frame, source, targets[0][:3]) == pair,
                    f'call {i}: Y did not follow X on the same fragment contact')
            pair = None
        if not collapse:
            require(len(targets) == 1, f'call {i}: fragment contact count differs')
            if not axis:
                cell, word, tag = targets[0][:3]
                pair = (tick, frame, source, [cell, word | 0x8000, tag])

        multiple += len(targets) > 1
        total, weight = incoming * mass, mass
        for cell, word, tag, contribution, previous, stored in targets:
            debris = tag >= 20000
            stores[axis][debris] += 1
            if debris:
                slot = tag - 20000
                require(200 <= slot <= live_d and contribution == 1, f'call {i}: wrong debris target')
            else:
                slot = tag
                require(1 <= slot <= live_c, f'call {i}: wrong collapse target')
            fresh = slot > (old_d if debris else old_c)
            require(fresh == (word < 0x8000) and (not fresh or previous == 0),
                    f'call {i}: seeding mismatch at cell {cell}')
            total += previous * contribution
            weight += contribution
            require(stored == returned, f'call {i}: target and caller differ at cell {cell}')
        require((numerator, divisor) == (total, weight) and weight > 0, f'call {i}: wrong weighted inputs')
        magnitude = abs(total) // weight
        require(returned == (-magnitude if total < 0 else magnitude), f'call {i}: signed result differs')
    require(pair is None and multiple == 7 and stores == [[2, 219], [13, 227]],
            'incomplete contact coverage')
    require(hashlib.sha256(raw).hexdigest() == TRANSFERS_SHA, 'ordered DOS contact calls differ')


def check_replays(control, observed):
    files = {path.name for path in control.iterdir()}
    extra = {WRITES, TRANSFERS, STORAGE}
    require(files.isdisjoint(extra) and {path.name for path in observed.iterdir()} == files | extra,
            'unexpected replay output files')
    check_writes((observed / WRITES).read_bytes())
    check_transfers((observed / TRANSFERS).read_bytes())
    check_storage(observed / STORAGE)
    for name in sorted(files):
        require(filecmp.cmp(control / name, observed / name, shallow=False),
                f'observing contacts changed {name}')

    # Align the two waits by their ReadKey events, not by elapsed time.
    frames = hashlib.sha256()
    for tick in (*range(4, 385), 660, 730, *range(731, 933)):
        frames.update(fidelity.read_ppm(control / f'frame_{tick:06d}.ppm'))
    require(frames.hexdigest() == RGB_SHA, 'two-player DOS frames differ')
    with (control / 'trace.jsonl').open(encoding='ascii') as stream:
        header = fidelity.strict_json(next(stream))
        footer = fidelity.strict_json(deque(stream, maxlen=1).pop())
    require(header['kind'] == 'header' and header['capture_from_tick'] == 4 and
            header['route_fnv1a64'] == fidelity.fnv1a64(ROUTE.read_bytes()) and
            header['actor_storage_mode'] == 'production-owned' and
            header['legacy_actor_seed_adapter'] is False and header['original_fidelity_claim'] is False,
            'unexpected replay source')
    require(footer['kind'] == 'complete' and footer['ticks'] == 932 and footer['frames'] == 929
            and footer['retained_checkpoints'] == 3370, 'incomplete replay')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out.resolve()) as temp:
        control, observed = Path(temp) / 'control', Path(temp) / 'observed'
        for case in (control, observed):
            case.mkdir()
            campaign.run_pinned_route(args.exe, case, ROUTE, ROUTE_SHA, first=4,
                                      campaign=True, forward_debris=case == observed)
        check_replays(control / 'run', observed / 'run')
    print('natural_forward_debris=ok writes=219 ticks=117 frames=585 observer_neutral=1 '
          'storage_samples=1168 storage_bytes=25182080 calls=451 targets=461 '
          'vertical_writes=240 multi_target=7 whole_game_claim=0')


if __name__ == '__main__':
    main()
