"""Original-backed actors and behavior-4 motion on recorded Level 5 routes."""
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import struct

from capture_original_shipped_monster_profiles import profiles
from level1_fidelity import first_difference, require
import level4_flyer_motion as flight
from level5_actor_contacts import terrain, Walkers
from level6_flyer_motion import homing, resolve
import natural_level3_gate_projections as actors


PROFILES = {(1, 3, 1), (3, 4, 2), (3, 4, 3)}


@dataclass(frozen=True)
class Route:
    name: str
    first: int
    last: int
    actor_sha: str
    expected: dict


# The digests come from original_sample over pinned DOS snapshots, not C++.
EAST = Route('east', 12784, 13072, '4fbf39f7eeea1510a88bdacc46bdbb0bd8fd431807db6f348cf62b2f8d95d9bf',
             dict(steps=867, births=0, retargets=70, homing=9, double=6, mixed=1,
                  hits=0, conversions=0, bounces=12, overrides=1, sprites=1734))
WEST = Route('west', 12961, 13896, '028a7ef67f50ff7e4ba8320ebe53d09c643feef9b758d721370a30d174f182e8',
             dict(steps=2720, births=1, retargets=213, homing=0, double=17, mixed=0,
                  hits=5, conversions=1, bounces=16, overrides=1, sprites=5536))
GATE = Route('gate', 14853, 15770, '82868c996795203da5bb418ebf4ab854bd1da51cb4b08a8ef0d2b945b6bbe437',
             dict(steps=2754, births=0, retargets=211, homing=2, double=15, mixed=0,
                  hits=0, conversions=0, bounces=0, overrides=0, sprites=5508))
EXIT = Route('exit', 12271, 15770, 'e750b5ef0c1ad35790744286340d1849a1525b8e90e4f0da7812cb25d6cd1a28',
             dict(steps=9567, births=4, retargets=739, homing=11, double=53, triple=1, mixed=1,
                  hits=5, conversions=1, bounces=38, overrides=1, sprites=19227))


def sample(digest, tick, phase, sources, rows, sprites):
    value = [tick, phase, sources, rows, sprites]
    digest.update(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii') + b'\n')


def original_actors(tick, phase, ds, state):
    require(len(ds) == 65536 and ds[0x79b7] == 5 and ds[0x79a6] == 3 and ds[0x208d] <= 30 and
            struct.unpack_from('<H', ds, 0x78c2)[0] == state['frame'] == tick - 2423 and
            struct.unpack_from('<I', ds, 0x1afe)[0] == state['rng'] and
            list(struct.unpack_from('<hh', ds, 0xc21e)) == state['xy'],
            f'{tick} {phase}: original Level 5 actor boundary differs')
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
        require(len(matches) == 1, f'{tick} {phase}: ambiguous Level 5 sprite')
        sprites.append(matches[0])
    return sources, rows, sprites


def original_sample(digest, tick, phase, ds, state):
    sample(digest, tick, phase, *original_actors(tick, phase, ds, state))


def key(row):
    # The source and three AI words survive corpse conversion and compaction.
    return row['identity'][2], tuple(row['ai'][:3])


def index_flyers(rows):
    flyers = [row for row in rows if row['identity'][2] != 0]
    by_key = {key(row): row for row in flyers}
    require(len(by_key) == len(flyers), 'ambiguous Level 5 flyer')
    return by_key


def near_target(old, frame):
    px, py = frame['xy']
    x, y, _ = old['position']
    return abs(px - x) + abs(py - y) < old['ai'][2]


def predict(old, plane, frame, words):
    slot, (period, speed, _) = key(old)
    x, y, hotspot = old['position']
    require(old['identity'] == [3, 4, slot, 1] and not hotspot and period > 0 and speed > 0,
            'unexpected Level 5 flyer profile')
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
    chase = steer and near_target(old, frame)
    if chase:
        px, py = frame['xy']
        vx, vy = homing(px - x, py - y, speed)
    elif steer:
        require(len(words) >= 2, 'short Level 5 steering prefix')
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
                    retargets=int(steer), homing=int(chase), hits=int(damage > 0), conversions=int(hp <= 0))
    return new, (edges, timer), stats


class Flight:
    def __init__(self, route):
        self.route = route
        self.raw = [raw for level, _, _, raw in profiles() if level == 5]
        require([(row[11], row[26]) for row in self.raw] == [(1, 3), (3, 4), (3, 4)],
                'Level 5 spawner profiles differ')
        self.digest = hashlib.sha256()
        self.tick = route.first
        self.before = None
        self.cache = {}
        self.stats = Counter(births=0)
        self.walkers = Walkers() if route == EXIT else None

    def check_boundary(self, tick, phase):
        require(tick == self.tick and phase == ('present' if self.before is None else 'post_update'),
                'Level 5 actor boundaries out of order')

    def observe_original(self, tick, phase, frame, ds, plane):
        self.check_boundary(tick, phase)
        self._record(tick, phase, frame, plane, *original_actors(tick, phase, ds, frame))

    def _record(self, tick, phase, frame, plane, sources, rows, sprites):
        sample(self.digest, tick, phase, sources, rows, sprites)
        current = index_flyers(rows)
        self.stats['sprites'] += len(current)
        if phase == 'present':
            self.before = current
            self.sources = sources
            self.frame = frame
            self.plane = plane
            if self.walkers:
                self.walkers.present(tick, rows, sprites)
        else:
            self.advance(current, rows, sources, frame)
            if self.walkers:
                self.walkers.update(tick, self.plane, rows, sprites)
            self.tick += 1
            self.before = None
        return current

    def observe(self, state, want):
        tick, phase = want['tick'], want['phase']
        self.check_boundary(tick, phase)
        frame = want['projection']
        rows = actors.cpp_monsters(state, PROFILES, phase=phase)
        ordered = sorted(state['monsters'], key=lambda row: row['order'])
        plane = bytes.fromhex(state['tiles_hex']) if phase == 'present' else None
        if phase == 'present':
            require(hashlib.sha256(plane).hexdigest() == frame['tiles'], f'{tick}: Level 5 terrain differs')
        current = self._record(tick, phase, frame, plane, state['spawners'], rows,
                               [m['animation'][1] for m in ordered])
        for actor in ordered:
            if actor['identity'][2] == 0:
                continue
            k = key(actor)
            # At the first presentation, the observed actors are in open space.
            # Later the timed corpse path retains the last live scan and timer.
            if tick == self.route.first and phase == 'present':
                period = k[1][0]
                require(period > 0, 'invalid Level 5 flyer period')
                self.cache[k] = ([0] * 4, period - (self.frame['frame'] - 1) % period)
            require(k in self.cache, f'{tick} {phase}: unexpected Level 5 flyer {k}')
            edges, timer = self.cache[k]
            require(first_difference([edges, timer, 0],
                                     [actor['edges'], actor['health'][3], actor['ai'][3]]) is None,
                    f'{tick} {phase}: Level 5 contact cache differs for {k}')
            flight.check_sprite(actor, current[k], tick, phase)

    def advance(self, current, rows, sources, after):
        require(self.frame['frame'] == after['frame'] == self.tick - 2423, 'Level 5 clock differs')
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
        require(first_difference(expected, sources) is None, f'{self.tick}: Level 5 source counters differ')

        # All spawners run before the first steering decision. Tick 12526
        # consumes twelve words; at 14438 a walker precedes a far turn.
        used = 4 * len(born)
        draws = flight.prefix(self.frame['rng'], after['rng'], used)
        for i, slot in enumerate(born):
            batch = draws[4*i:4*i + 4]
            if slot == 0:
                require(self.walkers is not None, 'unexpected Level 5 walker spawn')
                self.walkers.spawn(self.raw[slot], batch)
            else:
                live.append(flight.spawn_from_draws(self.raw[slot], batch, slot))
                self.stats['births'] += 1
        require(all(m['ai'][0] > 0 for m in live), 'invalid Level 5 flyer period')
        due = [m for m in live if self.frame['frame'] % m['ai'][0] == 0]
        if born and self.route != EXIT:
            require(self.route == WEST and born == [1] and not due, 'unexpected Level 5 spawn schedule')
        # Only far turns draw words. At 12895 the near turn leaves six later
        # draws untouched. Never search the stream for a convenient subsequence.
        far = sum(not near_target(m, self.frame) for m in due)
        words = flight.prefix(self.frame['rng'], after['rng'], used + 2 * far)[used:]
        self.stats['double'] += int(len(due) == 2)
        if len(due) == 3:
            self.stats['triple'] += 1
        self.stats['mixed'] += int(0 < far < len(due))
        for old in live:
            k = key(old)
            predicted, self.cache[k], stats = predict(old, self.plane, self.frame, words)
            diff = first_difference(predicted, current.get(k))
            require(diff is None, f'{self.tick}: Level 5 flyer {k} differs: {diff}')
            self.stats.update(stats)
        require(not words, 'unused Level 5 steering draws')

    def report(self):
        name = self.route.name
        require(self.tick == self.route.last + 1 and self.before is None and
                dict(self.stats) == self.route.expected, f'incomplete {name} flyer motion: {self.stats}')
        require(self.digest.hexdigest() == self.route.actor_sha, f'{name} actor digest differs from DOS')
        result = {f'{name}_flyer_motion': dict(self.stats), f'{name}_actor_sha256': self.digest.hexdigest()}
        if self.walkers:
            result['exit_walker_motion'] = self.walkers.report()
        return result
