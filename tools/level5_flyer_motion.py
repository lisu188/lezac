"""Original-backed actors and behavior-4 motion on the Level 5 west route."""
from collections import Counter
import hashlib
import json
import struct

from capture_original_shipped_monster_profiles import profiles
from level1_fidelity import first_difference, require
import level4_flyer_motion as flight
from level6_flyer_motion import resolve
import natural_level3_gate_projections as actors


FIRST, LAST = 12961, 13896
PROFILES = {(1, 3, 1), (3, 4, 2), (3, 4, 3)}
# Regenerate only through the west export from its pinned DOS archive.
ACTORS_SHA = '028a7ef67f50ff7e4ba8320ebe53d09c643feef9b758d721370a30d174f182e8'


def sample(digest, tick, phase, sources, rows, sprites):
    value = [tick, phase, sources, rows, sprites]
    digest.update(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii') + b'\n')


def original_sample(digest, tick, phase, ds, state):
    require(len(ds) == 65536 and ds[0x79a6] == 3 and ds[0x208d] <= 30 and
            struct.unpack_from('<I', ds, 0x1afe)[0] == state['rng'] and
            list(struct.unpack_from('<hh', ds, 0xc21e)) == state['xy'],
            f'{tick} {phase}: original west actor boundary differs')
    count = ds[0x208d]
    records = ds[0x1bd4:0x1bd4 + count * 38]
    visuals = ds[0xc21e:0xc21e + 33 * 8]
    rows = actors.native_monsters(dict(actors=records.hex(), visuals=visuals.hex(), actor_count=count), PROFILES)
    sources = [[ds[0x74c6 + 30 * slot + offset] for offset in (9, 10, 27)] for slot in range(3)]
    sprites = []
    for pos in range(0, len(records), 38):
        if records[pos] not in (1, 3, 12):
            continue
        start = 8 * records[pos + 1] + 4
        descriptor = visuals[start:start + 4]
        matches = [i - 1 for i in range(1, 92) if ds[0xc322 + 4*i:0xc326 + 4*i] == descriptor]
        require(len(matches) == 1, f'{tick} {phase}: ambiguous west sprite')
        sprites.append(matches[0])
    sample(digest, tick, phase, sources, rows, sprites)


def terrain(plane, x, y):
    col, row = (x + 4) // 8, y // 8
    require(len(plane) == 110 * 62 and 1 <= col < 108 and 1 <= row < 60,
            'west flyer outside recorded map')
    center = row * 110 + col

    def edge(a, b, limit=0x4c):
        return int(any(1 <= plane[center + d] <= limit for d in (a, b)))

    # 6643 and 7062 examine the same pair with different upper limits.
    flags = [edge(-110, -109), edge(220, 221, 0x52), edge(-1, 109), edge(2, 112)]
    cells = (plane[center + d] for d in (0, 1, 111, 110))
    damage = sum(2 if cell == 0x75 else int(1 <= cell <= 0x4c) for cell in cells)
    return flags, edge(220, 221), damage


def key(row):
    # The source and three AI words survive corpse conversion and compaction.
    return row['identity'][2], tuple(row['ai'][:3])


def index_flyers(rows):
    flyers = [row for row in rows if row['identity'][2] != 0]
    by_key = {key(row): row for row in flyers}
    require(len(by_key) == len(flyers), 'ambiguous west flyer')
    return by_key


def predict(old, plane, frame, words):
    slot, (period, speed, radius) = key(old)
    x, y, hotspot = old['position']
    require(old['identity'] == [3, 4, slot, 1] and not hotspot and period > 0 and speed > 0,
            'unexpected west flyer profile')
    edges, solid, damage = terrain(plane, x, y)
    position = (x, y, *old['motion'])
    vx, vy = position[2:4]
    # Original 708E..70B6 precedes steering, which can overwrite the bounce.
    if solid and edges[0]:
        vy = 0
    bounce = solid and vy > 0
    if bounce:
        vy = -(vy // 2)
    timer = period - frame['frame'] % period
    steer = timer == period
    if steer:
        px, py = frame['xy']
        require(abs(px - x) + abs(py - y) >= radius and len(words) >= 2,
                'unexpected near target or short west steering prefix')
        vx, vy = (word % (2 * speed) - speed for word in words[:2])
        del words[:2]
    nx, ny, dx, dy, fx, fy = resolve(position, (vx, vy), edges)
    hp = old['hp'] - damage
    new = dict(position=[nx, ny, 0], motion=[dx, dy, fx, fy], ai=old['ai'],
               animation=flight.advance_animation(old['animation'], damage, hp <= 0))
    if hp <= 0:
        new.update(identity=[12, 2, slot, 0], raw_countdown=25)
    else:
        new.update(identity=old['identity'], hp=hp)
    stats = Counter(steps=1, bounces=int(bounce), overrides=int(bounce and steer),
                    retargets=int(steer), hits=int(damage > 0), conversions=int(hp <= 0))
    return new, (edges, timer), stats


class WestFlight:
    def __init__(self):
        self.raw = [raw for level, _, _, raw in profiles() if level == 5]
        require([(row[11], row[26]) for row in self.raw] == [(1, 3), (3, 4), (3, 4)],
                'west spawner profiles differ')
        self.digest = hashlib.sha256()
        self.tick = FIRST
        self.before = None
        self.cache = {}
        self.stats = Counter()

    def observe(self, state, want):
        tick, phase = want['tick'], want['phase']
        require(tick == self.tick and phase == ('present' if self.before is None else 'post_update'),
                'west actor boundaries out of order')
        rows = actors.cpp_monsters(state, PROFILES, phase=phase)
        ordered = sorted(state['monsters'], key=lambda row: row['order'])
        sample(self.digest, tick, phase, state['spawners'], rows, [m['animation'][1] for m in ordered])
        current = index_flyers(rows)
        if phase == 'present':
            self.before = current
            self.sources = state['spawners']
            self.frame = want['projection']
            self.plane = bytes.fromhex(state['tiles_hex'])
            require(hashlib.sha256(self.plane).hexdigest() == self.frame['tiles'],
                    f'{tick}: west terrain differs')
        else:
            self.advance(current, rows, state['spawners'], want['projection'])
            self.tick += 1
            self.before = None
        for actor in ordered:
            if actor['identity'][2] == 0:
                continue
            k = key(actor)
            # At the first presentation, the observed actors are in open space.
            # Later the timed corpse path retains the last live scan and timer.
            if tick == FIRST and phase == 'present':
                period = k[1][0]
                require(period > 0, 'invalid west flyer period')
                self.cache[k] = ([0] * 4, period - (self.frame['frame'] - 1) % period)
            require(k in self.cache, f'{tick} {phase}: unexpected west flyer {k}')
            edges, timer = self.cache[k]
            require(first_difference([edges, timer, 0],
                                     [actor['edges'], actor['health'][3], actor['ai'][3]]) is None,
                    f'{tick} {phase}: west contact cache differs for {k}')
            flight.check_sprite(actor, current[k], tick, phase)
            self.stats['sprites'] += 1

    def advance(self, current, rows, sources, after):
        require(self.frame['frame'] == after['frame'] == self.tick - 2423, 'west clock differs')
        live = [m for m in self.before.values() if m['identity'][0] == 3]
        born = []
        expected = []
        for slot, raw in enumerate(self.raw):
            left, available, cooldown = self.sources[slot]
            cooldown = (cooldown - 1) & 255
            spawn = cooldown == 0 and left > 0 and available > 0
            if spawn:
                born.append(slot)
            attached = sum(row['identity'][2:] == [slot, 1] for row in rows)
            expected.append([left - int(spawn), raw[10] - attached, raw[28] if spawn else cooldown])
        require(first_difference(expected, sources) is None, f'{self.tick}: west source counters differ')

        require(all(m['ai'][0] > 0 for m in live), 'invalid west flyer period')
        count = sum(after['frame'] % m['ai'][0] == 0 for m in live)
        if born:
            # One successful replacement. No flyer draws steering words on that tick.
            require(born == [1] and not count, 'unexpected west spawn schedule')
            replacement = flight.spawn(self.raw[1], self.frame, after, slot=1)
            live.append(replacement)
            self.stats['births'] += 1
        # The first words belong to steering in physical actor order. Others may
        # be consumed later in the tick; never search for a convenient subsequence.
        words = flight.prefix(self.frame['rng'], after['rng'], 2 * count)
        self.stats['double'] += int(count == 2)
        for old in live:
            k = key(old)
            predicted, self.cache[k], stats = predict(old, self.plane, self.frame, words)
            diff = first_difference(predicted, current.get(k))
            require(diff is None, f'{self.tick}: west flyer {k} differs: {diff}')
            self.stats.update(stats)
        require(not words, 'unused west steering draws')

    def report(self):
        require(self.tick == LAST + 1 and self.before is None and
                self.stats == dict(steps=2720, births=1, retargets=213, double=17, hits=5,
                                   conversions=1, bounces=16, overrides=1, sprites=5536),
                'incomplete west flyer motion')
        require(self.digest.hexdigest() == ACTORS_SHA, 'west actor digest differs from DOS')
        return dict(west_flyer_motion=dict(self.stats), west_actor_sha256=ACTORS_SHA)
