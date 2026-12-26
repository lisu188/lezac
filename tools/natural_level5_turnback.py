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
import natural_level5_demolition as demolition
import natural_level5_queues as queues
import level5_flyer_motion as flight
import flame_state_projection as flames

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
    parent: Segment | None = None
    replay_from_overlap: bool = False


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
    parent=TURNBACK,
)
EAST = Segment(
    'east',
    '99e3a8968a0c3c776d8b47e6e0191a90fa4acced289321e62e0fcd1fb6ce005c',
    '684d4d2bc5cda934c9d0aa9c52a612347df1a7f4875902aaa188b1dd517072dd',
    'cf917324d219bcb1f33b98f37e01d66262a2bdfeedee7ae04d99d7bb8895fc33',
    514, 515, 802, 232838,
    '6a676597a5f1cd6dcd775e39d5c775485b586ef107770140a4df42fcd19ba6ae',
    '26277394fcc8e7e9fceabf735e9dd08c74c5b012d36521ad0a76c7e4905f0301',
    parent=DESCENT, replay_from_overlap=True,
)
DEMOLITION = Segment(
    'demolition',
    'e609dcf39f7b9f6feeac6f5dca7e3c62020ea1cadd8492cf097add7cf23b0860',
    'cc1f2959d64b41d52128634557a1635f307fad6cac17b36a01c550ef1d397941',
    'd4122703df12822628c4384683baa151b755921bdfea059ab73c1f74b8f8a470',
    802, 803, 1218, 335474,
    'ddcc7d6b7dc4d37e5d5d61fa81aa64a82611c1e2ef7e884685f6ceff68783c58',
    'fcadca02ad06bee125cd20976a4b5dc0a4a73680603da6dbec385711b55b41c3',
    parent=EAST,
)
LOWER = Segment(
    'lower',
    '14012713bc9cd42325a18e3a7e03ee77b94bc18224dfec3ed75e410c4f800b84',
    '07d1de19914e3accfaf837bc33667cd675655726b15cd14fdf5fa054827811d8',
    'd053bb482f27670ab7c5be52ccd5dae8ec933d7139a966c9cadb83200908ea1a',
    691, 692, 1434, 600808,
    'd004312c9e421313758d692aa09856658a1b7c9aae61591f79ffaa8d4b74214b',
    'd5bbee85f0186cc0203acd3d222acbb02c21b275260496860f590c1945000930',
    parent=EAST, replay_from_overlap=True,
)
WEST = Segment(
    'west',
    '423c10b97902695f92157d7528cfae5709bf5dac00a5259fd4cf6fdd4a082ede',
    'de35cfa6b1b414b79cd6457b75cfedbe4a95a4e821a31a45c959b25dbef54721',
    '8ff492f03c0832a419cb2a79eacfba8f582a83bd12f62ff631d7806a9285c290',
    691, 1412, 1626, 174776,
    'ed1162a9833b999600a48df0dcc1851c34c0f7adcb04cd9ae279ca03b2908d24',
    'e240f3d9d623d0794af3d91ab91c05090957857a19c20743e54cc650d51e0772',
    parent=LOWER, replay_from_overlap=True,
)
FALLEN = Segment(
    'fallen', '32db0d15a5218ae10549ccebcb51dc9dc19daedd2b8be35ba527f702da22e81e',
    '3c93cb15490643906d208046c29000d8841c778fb90282a8f704aed860543341',
    '352d55f0c3690a9228231c447e3a19a8c36a6f0386d0c31d163cc3f2f49de02e',
    1605, 1607, 2090, 392111,
    'fd958cbea725be9ee201b66313b3b186bd9775c5b1a83e402093e6e53e80ffc0',
    '4d2ef414740581b05c3fcb0bb50b2d63d48d59a4f734ff9f065fbec0bbac3dde',
    parent=WEST, replay_from_overlap=True,
)
FALLING_FLOOR = Segment(
    'falling-floor', '83dfa70420e780190f47207f334f1bcf05d16d098dc7869f58326dd06cd1abec',
    '73f5233ec9f4a082440591591e7404e16542022025191b08be341ad569c25596',
    '3f830a771f8c7a2685ee8f0ee532ff43350491d524c6988eab8dec372a6c6202',
    1605, 2025, 2185, 130625, '9b6f3dce700517ebc149192cffb7d61fcc4faf9633bbf00dca495560caca232a',
    'e92afd7a28fb4667b6b7ca5befc9dd9692f874e3eba79bab0246d22bfc58a3f5',
    parent=FALLEN, replay_from_overlap=True,
)
EASTERN_DROP = Segment(
    'eastern-drop', '7036ec1c61f36b3d4c01e4dda744900ece265cc5e9e5d8197cbefbc8237ff2b6',
    'd64b7129f77c7afe7618ef117080956457df1ef873e974ef32c783fd05d7cfd9',
    '5c1d8c4c66df46351d101273e4afc30e5a71f8528a6da2935b3e016bb59a2652',
    2185, 2186, 2730, 440920, '2b51707e47e1ff97ffd07c0268a3c7801e9f903bab2ff0529490d5fc97b52c7e',
    'b3f632b7acbc471937d1c32d3e113c93257b1d3c027f6f4a02e0babde203d23b', parent=FALLING_FLOOR,
)
WEST_THRESHOLD = Segment(
    'west-threshold', 'a93b3aa1b026189a32e11fd4dea5004418c3127cf7b6471eb410fa6bcd6252e4',
    'a98f4614aa8c709ced49c8560f18eb940d548f03e2990a3bc52c28033b1549a7',
    '5e7ebe6a9bbe87cb4505b3a7c34aaa8675520c5b2d0e0f9b828d6a565b8276ee',
    2730, 2731, 2994, 250691, '1e30323b0753f18e0df6aa9c05f6a68311bc4c527922fc05a4719a66e69218dc',
    '5564a51febb4aef1fad4253021e457c2e6b1817a1941bb9a1d977db8c1f11dc9', parent=EASTERN_DROP,
)
EASTERN_EIGHTH = Segment(
    'eastern-eighth', 'ca0f12fef6efe0477f6a5f53c2f6b4bde84794f9a76a126957dcd7100211ba90',
    'ca6f3208539b1a5c601f8d602ecd4a2ccdb087ba4ac36f5b03b692205de132f8',
    '199c4022911b882fd3a0ff565862d9e0861aed091bff57f76b504f5266a1dbbb',
    2185, 2186, 2678, 399036, 'fca9ae86118b689bc89823872fb5120b7c353a04aca938451078af7cf4e0f7cb',
    '4c99a6edccb1fa75a35541ef5eab626796a52a658029c8b70c36135bb3c87e3d', parent=FALLING_FLOOR, replay_from_overlap=True,
)
FALL_PATH = {14276: (38,48), 14328: (38,48), 14336: (38,50), 14344: (38,54), 14345: (38,54)}


def prefix():
    return (entry.entry_reference()['entry'] + entry.pickup_tail())[:COMMON]


def validate(raw, segment=TURNBACK):
    require(len(raw) == segment.size and hashlib.sha256(raw).hexdigest() == segment.digest,
            'turnback DOS tail fingerprint differs')
    tail = entry.fidelity.strict_json(raw.decode('ascii'))
    require([r['index'] for r in tail] == list(range(segment.tail_first, segment.tail_last + 1)),
            'turnback DOS indices differ')
    return tail


def threshold_gate(ds):
    word = lambda at: int.from_bytes(ds[at:at+2], 'little')
    require(len(ds) == 65536 and word(0x2086) == 8 and ds[0x79B3] == 65,
            'Level 5 DOS gate settings differ')
    return dict(hud=[word(0x208A), ds[0x79B6], ds[0x79B5]], collapse=word(0x2080),
                original_flags=list(ds[0x79C5:0x79C7]))


def hud_completion_oracle(segment):
    if segment == EASTERN_EIGHTH:
        return lambda tick: [int(tick >= 14935), 0]
    if segment == FALLEN:
        return lambda tick: [int(tick >= 14347), 0]
    if segment in (FALLING_FLOOR, EASTERN_DROP, WEST_THRESHOLD):
        return lambda tick: [0, int(tick >= 15263)]
    return None


FLIGHT_ROUTES = {EAST: flight.EAST, WEST: flight.WEST}


def add_motion_bytes(source, rows, archive_sha, *, verify_fallen_queues=False, gate_indices=(), hud_completion=None,
                     verify_eastern_records=False, flight_route=None):
    # Player 1's original actor is at DS:1B88: idle byte +2, drop countdown word +14.
    archive = source / 'private-level5-entry.zip'
    with archive.open('rb') as f:
        raw = f.read(32 * 1024 * 1024 + 1)
    require(len(raw) <= 32 * 1024 * 1024 and hashlib.sha256(raw).hexdigest() == archive_sha,
            'turnback DOS snapshot archive differs')
    with zipfile.ZipFile(io.BytesIO(raw)) as snapshots:
        eastern = hashlib.sha256() if verify_eastern_records else None
        actors = hashlib.sha256() if flight_route is not None else None
        if verify_fallen_queues:
            require(queues.original_reference(snapshots) == queues.read_reference(entry.FIXTURE),
                    'fallen live queue reference differs from original DOS records')
        for row in rows:
            for phase in ('present', 'post_update'):
                data = snapshots.read(f"ds-{row['index']}-{phase}.bin")
                state = row[phase]
                require(len(data) == 65536 and data[0x79B7] == 5 and
                        int.from_bytes(data[0x78C2:0x78C4], 'little') == state['frame'],
                        'turnback DOS snapshot boundary differs')
                state['idle_ticks'] = data[0x1B8A]
                state['drop_ticks'] = int.from_bytes(data[0x1B96:0x1B98], 'little')
                if actors is not None:
                    flight.original_sample(actors, entry.FIRST + row['index'] - 1, phase, data, state)
                if eastern is not None:
                    tick = entry.FIRST + row['index'] - 1
                    eastern.update(queues.eastern_sample(queues.original_digest(tick, phase, data), flames.native_flames(data)))
                if hud_completion is not None:
                    tick = entry.FIRST + row['index'] - 1
                    require(list(data[0x79C5:0x79C7]) == hud_completion(tick),
                            f'{tick} {phase}: original HUD completion flags differ')
                if row['index'] in gate_indices:
                    state['threshold_gate'] = threshold_gate(data)
        if eastern is not None:
            require(eastern.hexdigest() == queues.EASTERN_RECORDS_SHA, 'original eastern live records differ')
        if actors is not None:
            require(actors.hexdigest() == flight_route.actor_sha, f'original {flight_route.name} actor records differ')


def export(source, destination, segment=TURNBACK):
    def read(name, digest):
        raw = (source / name).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == digest, f'{name}: closed turnback DOS artifact differs')
        return entry.fidelity.strict_json(raw.decode('ascii'))
    report = read('capture.json', segment.capture_sha)
    rows = read('level5-entry.json', segment.rows_sha)
    prior = shared_prefix(segment)
    overlap = prior[segment.capture_first - 1:]
    require(report['status'] == 'original_observed' and report['restored'] is True and
            report['child_terminal'] is True and report['level5_route_sha256'] == segment.route_sha and
            [(h['from_level'], h['to_level']) for h in report['handoffs']] == [(1,2),(2,3),(3,4),(4,5)] and
            [h['reels'] for h in report['handoffs']] == entry.entry_reference()['score_reels'] and
            len(prior) + 1 == segment.tail_first and overlap and len(rows) >= len(overlap),
            'turnback DOS prefix or handoffs differ')
    tail = rows[len(overlap):]
    if segment.ds_sha is not None:
        # A fork inside an already instrumented parent must also match both
        # original motion counters on its shared boundary.
        motion_overlap = [r for r, old in zip(rows, overlap) if 'idle_ticks' in old['present']]
        gate_indices = {r['index'] for r in overlap if 'threshold_gate' in r['present']}
        if segment == WEST_THRESHOLD:
            gate_indices.update(r['index'] for r in tail)
        add_motion_bytes(source, motion_overlap + tail, segment.ds_sha, verify_fallen_queues=segment == FALLEN,
                         gate_indices=gate_indices, hud_completion=hud_completion_oracle(segment),
                         verify_eastern_records=segment == EASTERN_EIGHTH, flight_route=FLIGHT_ROUTES.get(segment))
    require(rows[:len(overlap)] == overlap, 'turnback DOS overlap differs')
    if segment == DEMOLITION:
        demolition.verify_export(source, rows)
    if segment == FALLEN:
        def tiles_at(t, phase):
            row = rows[t - (12270 + segment.capture_first)]
            require(row['index'] + 12270 == t, 'missing fallen-object boundary')
            return demolition.original_plane(source / f'original-{t}-{phase}-tiles.z',
                                             110*62, row[phase]['tiles'])
        for t, cell in FALL_PATH.items():
            check_object_cell(tiles_at(t, 'post_update'), cell)
        check_fallen_pickup(tiles_at(14346, 'present'), tiles_at(14346, 'post_update'))
    pickups = {LOWER: [(13677,(56,45))], WEST: [(13677,(56,45)), (13875,(29,48))],
               EASTERN_EIGHTH: [(14934,(99,57))]}
    for tick, cell in pickups.get(segment, []):
        row = rows[tick - (12270 + segment.capture_first)]
        require(12270 + row['index'] == tick, 'missing lower pickup capture boundary')
        check_lower_tiles(*(demolition.original_plane(source / f'original-{tick}-{ph}-tiles.z',
                                                      110*62, row[ph]['tiles'])
                            for ph in ('present', 'post_update')), cell=cell)
    raw = (json.dumps(tail, sort_keys=True, separators=(',', ':')) + '\n').encode('ascii')
    validate(raw, segment)
    with destination.open('xb') as f, gzip.GzipFile(filename='', mode='wb', fileobj=f, mtime=0) as compressed:
        compressed.write(raw)


def read_tail(segment):
    with gzip.open(entry.FIXTURE / (segment.stem + '.json.gz'), 'rb') as f:
        return validate(f.read(segment.size + 1), segment)


def shared_prefix(segment):
    rows = prefix() if segment.parent is None else reference(segment.parent)
    return rows[:segment.tail_first-1]


def reference(segment=TURNBACK):
    return shared_prefix(segment) + read_tail(segment)


def replay_offset(segment):
    if segment == WEST:
        # The earlier shared frames include the flyer's conversion and replacement.
        return segment.capture_first - 1
    if segment.replay_from_overlap:
        # A fresh original may repeat a longer prefix for independent verification.
        # Retain its last shared frame and the entire new tail in the registered replay.
        return segment.tail_first - 2
    return replay_offset(segment.parent) if segment.parent is not None else 0


def run_case(exe, case, segment=TURNBACK):
    entry.run_pinned_route(exe, case, entry.FIXTURE / (segment.stem + '.route'), segment.route_sha,
                           first=entry.FIRST + replay_offset(segment), hud_completion=hud_completion_oracle(segment) is not None)


def check_descent_state(state, want):
    if want['tick'] > entry.PICKUP_LAST:
        fields = want['projection'].copy()
        if 'threshold_gate' in fields:
            check_threshold_state(state, fields.pop('threshold_gate'), want['tick'], want['phase'])
        require('idle_ticks' in fields and 'drop_ticks' in fields and
                [fields.pop('idle_ticks'), fields.pop('drop_ticks')] == state['players'][0]['sprite'][2:4],
                f"{want['tick']} {want['phase']}: Level 5 idle/drop counters differ")
        want = dict(want, projection=fields)
    entry.check_state(state, want)


def check_threshold_state(state, gate, tick, phase):
    # The two live flags are tested separately from the caches and flow.
    require(state['hud'][:3] == gate['hud'] and len(state['collapse']) == gate['collapse'] and
            state['progress'][2:4] == [8, 65] and state['flow'][3:5] == [0, 0],
            f'{tick} {phase}: threshold HUD, collapse count or gameplay flow differs')


def tile_changes(before, after):
    require(len(before) == len(after) == 110*62, 'pickup map dimensions differ')
    return [(i % 110, i // 110, a, b) for i, (a, b) in enumerate(zip(before, after)) if a != b]


def check_east_tiles(before, after):
    require(tile_changes(before, after) == [(24, 28, 71, 0), (25, 28, 0, 71), (63, 28, 107, 0)],
            'eastern pickup simultaneous tile changes differ')


def check_lower_tiles(before, after, *, cell=(56,45)):
    require(tile_changes(before, after) == [(*cell, 107, 0)], 'lower pickup tile changes differ')


def check_object_cell(tiles, cell):
    require(len(tiles) == 110*62 and tiles.count(107) == 1 and tiles[cell[1]*110 + cell[0]] == 107,
            'falling objective cell differs')


def check_fallen_pickup(before, after):
    check_object_cell(before, (38,54))
    top, middle, bottom = (slice(y*110+34, y*110+42) for y in (44,45,46))
    require(before[top] == bytes((0,2,3,3,3,3,3,3)) and before[middle] == bytes((80,3,3,4,4,4,4,5))
            and before[bottom] == bytes(8) and before[54*110+37] == 118, 'falling pickup source differs')
    expected = bytearray(before)
    expected[top], expected[middle], expected[bottom] = bytes(8), before[top], before[middle]
    expected[54*110+37:54*110+39] = bytes((119,0))
    require(after == expected, 'falling pickup or collapse differs')


def compare_case(case, segment=TURNBACK):
    checker = check_descent_state if segment.ds_sha is not None else entry.check_state
    # The registered demolition replay includes EAST; its standalone export does not.
    route = FLIGHT_ROUTES.get(EAST if segment == DEMOLITION else segment)
    flyers = flight.Flight(route) if route is not None else None
    queue_reference = queues.read_reference(entry.FIXTURE) if segment == FALLEN else None
    eastern = hashlib.sha256() if segment == EASTERN_EIGHTH else None
    before = None
    floor_start = None

    def check(state, want):
        nonlocal before, floor_start
        checker(state, want)
        if flyers is not None and flyers.route.first <= want['tick'] <= flyers.route.last:
            flyers.observe(state, want)
        if eastern is not None:
            eastern.update(queues.eastern_sample(queues.cpp_digest(want['tick'], want['phase'], state), flames.cpp_flames(state)))
        if queue_reference is not None:
            queues.check(state, want['tick'], want['phase'], queue_reference)
        east_pickup = segment in (EAST, DEMOLITION) and want['tick'] == 12960
        lower_pickup = segment in (LOWER, WEST) and want['tick'] == 13677
        west_pickup = segment == WEST and want['tick'] == 13875
        fallen_pickup = segment == FALLEN and want['tick'] == 14346
        eastern_eighth = segment == EASTERN_EIGHTH and want['tick'] == 14934
        if segment == FALLEN and want['phase'] == 'post_update' and want['tick'] in FALL_PATH:
            check_object_cell(bytes.fromhex(state['tiles_hex']), FALL_PATH[want['tick']])
        if east_pickup or lower_pickup or west_pickup or fallen_pickup or eastern_eighth:
            tiles = bytes.fromhex(state['tiles_hex'])
            if want['phase'] == 'present':
                before = tiles
            else:
                require(before is not None, 'missing pickup presentation')
                if east_pickup:
                    check_east_tiles(before, tiles)
                elif fallen_pickup:
                    check_fallen_pickup(before, tiles)
                elif eastern_eighth:
                    check_lower_tiles(before, tiles, cell=(99,57))
                else:
                    check_lower_tiles(before, tiles, cell=(29,48) if west_pickup else (56,45))
        if segment == DEMOLITION and want['phase'] == 'post_update' and want['tick'] in (demolition.FIRST, demolition.LAST):
            planes = {k:bytes.fromhex(state[k + '_hex']) for k in ('tiles', 'words')}
            if want['tick'] == demolition.FIRST:
                floor_start = planes
            else:
                require(floor_start is not None, 'missing demolition start')
                demolition.check_planes(floor_start, planes)

    offset = replay_offset(segment)
    result = entry.compare_rows(case, reference(segment)[offset:], segment.route_sha, compare_state=check,
                                first=entry.FIRST + offset, hud_completion=hud_completion_oracle(segment))
    if eastern is not None:
        require(eastern.hexdigest() == queues.EASTERN_RECORDS_SHA, 'C++ eastern live records differ')
    if flyers is not None:
        result.update(flyers.report())
    return result


def add_segment_arg(parser):
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--descent', action='store_const', dest='segment', const=DESCENT,
                       help='continue through the third and fourth pickups')
    group.add_argument('--east', action='store_const', dest='segment', const=EAST,
                       help='follow the eastern fork through the fifth pickup')
    group.add_argument('--demolition', action='store_const', dest='segment', const=DEMOLITION,
                       help='continue the eastern fork through seven destruction updates')
    group.add_argument('--lower', action='store_const', dest='segment', const=LOWER,
                       help='pass under the eastern wall and take the sixth objective')
    group.add_argument('--west', action='store_const', dest='segment', const=WEST,
                       help='turn west and take the seventh objective')
    group.add_argument('--fallen', action='store_const', dest='segment', const=FALLEN,
                       help='take the eighth objective during the lower-room collapse')
    group.add_argument('--falling-floor', action='store_const', dest='segment', const=FALLING_FLOOR,
                       help='leave the eighth object in the falling floor')
    group.add_argument('--eastern-drop', action='store_const', dest='segment', const=EASTERN_DROP,
                       help='reach the second available object and 531 destruction credits')
    group.add_argument('--west-threshold', action='store_const', dest='segment', const=WEST_THRESHOLD,
                       help='return west and exceed the destruction requirement with seven pickups')
    group.add_argument('--eastern-eighth', action='store_const', dest='segment', const=EASTERN_EIGHTH,
                       help='shatter the eastern floor and collect the eighth objective with six HP')
    parser.set_defaults(segment=TURNBACK)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='command', required=True)
    replay = subs.add_parser('replay')
    replay.add_argument('--exe', type=Path, required=True)
    replay.add_argument('--out', type=Path, required=True)
    add_segment_arg(replay)
    extract = subs.add_parser('export')
    extract.add_argument('capture', type=Path)
    extract.add_argument('destination', type=Path)
    add_segment_arg(extract)
    args = parser.parse_args()
    segment = args.segment
    if args.command == 'export':
        export(args.capture, args.destination, segment)
    else:
        result = entry.replay_checked(args.exe, args.out, lambda exe, case: run_case(exe, case, segment),
                                      lambda case: compare_case(case, segment))
        print(json.dumps(result, sort_keys=True))
