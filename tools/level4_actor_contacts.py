"""Derived contact and spawner checks for the natural Level 4 support route."""
from collections import Counter
import hashlib
import struct

import capture_original_shipped_monster_profiles as shipped
from level1_fidelity import first_difference, require
import level4_flyer_motion as flight


def actor_key(actor):
    # Two corpses from the same source overlap. Their three AI words survive
    # conversion and distinguish them for the duration of this recording.
    return actor['identity'][2], tuple(actor['ai'][:3])


def scan(plane, x, y):
    # 1000:655B..65A2. These samples stay inside the 100 x 58 object plane.
    col, row = (x + 4) // 8, y // 8
    require(1 <= col < 98 and 1 <= row < 56, 'Level 4 contact outside captured plane')
    center = row * 100 + col

    def edge(a, b, limit=0x4c):
        return int(any(1 <= plane[center + d] <= limit for d in (a, b)))

    return [edge(-100, -99), edge(200, 201, 0x52), edge(-1, 99), edge(2, 102)]


def check_cache(state, expected, spawners, tick, phase):
    where = f'Level 4 at {tick} {phase}'
    require(first_difference(spawners, state['spawners']) is None, f'{where}: spawner fields differ')
    actors = state['monsters']
    require(len(actors) == len(expected) and {actor_key(m) for m in actors} == set(expected),
            f'{where}: contact identity differs')
    for actor in actors:
        key = actor_key(actor)
        edges, timer, retired = expected[key]
        # The fourth C++ trace slot is the already-consumed facing request.
        require(first_difference([0], actor['ai'][3:]) is None, f'{where}: pending facing request {key}')
        require(first_difference(edges, actor.get('edges')) is None, f'{where}: contact flags differ {key}')
        health = actor.get('health')
        require(isinstance(health, list) and len(health) == 7 and
                first_difference(timer, health[3]) is None,
                f'{where}: motion countdown differs {key}')
        # Live actors have no expiry timer. Converted actors have no HP;
        # the handoff projection already checks the odd-tick expiry clock.
        require(first_difference(0, health[0 if retired else 2]) is None and
                first_difference([int(retired)] * 2, health[4:6]) is None,
                f'{where}: inactive counter or death flags differ {key}')


class Level4Contacts:
    """Observe the already-verified handoff in order, without a second trace pass."""

    def __init__(self):
        self.rows = [raw for level, _, _, raw in shipped.profiles() if level == 4]
        require([(row[11], row[26]) for row in self.rows] == [(3, 4), (1, 3)],
                'Level 4 source profiles differ')
        self.spawners = [[row[9], row[10], row[27]] for row in self.rows]
        self.cache = {}
        self.steps = Counter()
        self.flyer = Counter()
        self.boundaries = 0
        self.tick = 9422
        self.before = None

    def observe(self, state, sample):
        tick, phase = sample['index'], sample['phase']
        require(tick == self.tick and phase == ('present' if self.before is None else 'post_update'),
                'Level 4 contact phase differs')
        native = sample['projection']
        actors = {actor_key(m): m for m in native['monsters']}
        require(len(actors) == len(native['monsters']), 'ambiguous Level 4 source and AI tuple')
        if phase == 'present':
            # Use C++ only to materialize the plane named by the original SHA.
            self.plane = bytes.fromhex(state['tiles_hex'])
            require(len(self.plane) == 5800 and
                    hashlib.sha256(self.plane).hexdigest() == native['mapped']['tiles_hex'],
                    'Level 4 pre-motion plane differs')
            self.before = actors
            self.mapped = native['mapped']
        else:
            self.advance(actors, native['mapped']['frame'])
            for key, new in actors.items():
                old = self.before.get(key)
                if key[0] != 0 or (old and old['identity'][0] == 12):
                    continue
                self.flyer.update(flight.check_step(self.rows[0], old, new, self.plane,
                                                    self.cache[key][0], self.mapped, native['mapped'], tick))
            self.tick += 1
            self.before = None
        check_cache(state, self.cache, self.spawners, tick, phase)
        for actor in state['monsters']:
            key = actor_key(actor)
            if key[0] == 0:
                flight.check_sprite(actor, actors[key], tick, phase)
                self.flyer['sprites'] += 1
        self.boundaries += 1

    def advance(self, actors, clock):
        # 7A6B decrements even exhausted sources. Only successful spawns
        # reload here; there is no allocation failure on this route.
        for slot, raw in enumerate(self.rows):
            left, available, cooldown = self.spawners[slot]
            cooldown = (cooldown - 1) & 255
            born = sum(k[0] == slot and k not in self.before for k in actors)
            require(born == int(cooldown == 0 and left > 0 and available > 0),
                    f'Level 4 spawn cadence differs at {self.tick}')
            attached = sum(m['identity'][2:] == [slot, 1] for m in actors.values())
            self.spawners[slot] = [left - born, raw[10] - attached, raw[28] if born else cooldown]
        cache = {}
        for key, actor in actors.items():
            slot, ai = key
            old = self.before.get(key)
            if old and old['identity'][0] == 12:
                # The timed path scans locally and leaves these two cached
                # C++ fields at the values from the fatal update.
                cache[key] = self.cache[key]
                continue
            if old:
                x, y = old['position'][:2]
            else:
                x, y = struct.unpack_from('<HH', self.rows[slot])
                y -= actor['position'][2]
            timer = ai[0] - clock % ai[0] if self.rows[slot][26] == 4 else 0
            cache[key] = scan(self.plane, x, y), timer, actor['identity'][0] == 12
            self.steps[slot] += 1
        self.cache = cache

    def report(self):
        require(self.tick == 11741 and self.before is None and self.boundaries == 4638 and
                self.steps == {0: 2004, 1: 2064},
                'incomplete Level 4 contact check')
        require(self.flyer == dict(steps=2004, births=3, retargets=179, clamps=2,
                                   hits=4, conversions=2, sprites=4199),
                'incomplete Level 4 flyer motion check')
        return dict(contact_steps=sum(self.steps.values()), spawner_boundaries=self.boundaries,
                    flyer_steps=self.flyer['steps'], flyer_retargets=self.flyer['retargets'],
                    flyer_sprite_samples=self.flyer['sprites'])
