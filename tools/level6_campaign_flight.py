"""Predict the recorded Level 6 nonplayer pass in physical actor order."""
from collections import Counter
import struct

from capture_original_shipped_monster_profiles import profiles
from level1_fidelity import first_difference, require
from level4_flyer_motion import RandomWords, spawn_parameters
from level5_actor_contacts import terrain
from level5_timed_motion import record, visual
from level6_campaign_pickups import CELLS, check_pickups, red_positions
from level6_campaign_timers import Timers
from level6_campaign_walkers import Walkers, spawn
from level6_flyer_motion import homing, resolve
from natural_explosion_playback import sprite_indices


def spawned(sources, previous, current, raw):
    born = []
    expected = []
    for index, (source, counters) in enumerate(zip(sources, previous, strict=True)):
        remaining, available, timer = counters
        timer = (timer - 1) & 255
        start = timer == 0 and remaining > 0 and available > 0
        if start:
            born.append(index)
        attached = sum(1 for i in range(raw[-4]) if (row := record(raw, i))[0] in (1, 4)
                       and row[37] == index + 1)
        expected.append([remaining - int(start), source[10] - attached, source[28] if start else timer])
    require(first_difference(expected, current) is None, 'Level 6 source counters differ')
    return born


def newborn(source, words):
    period, speed, radius, hp = spawn_parameters(source, words)
    row = bytearray(38)
    row[0], row[3], row[4] = 4, 13, 13
    struct.pack_into('<3H', row, 14, period, speed, radius)
    row[21:29] = bytes((4, 54, 54, 56, source[29], source[29], 1, 1))
    row[36:38] = bytes((hp, 2))
    return row, bytearray(source[:4] + bytes(4))


def step(actor, shown, slot, plane, target, clock, draw, desc, stats):
    row, picture = bytearray(actor), bytearray(shown)
    period, speed, radius = struct.unpack_from('<3H', row, 14)
    require(row[0] == 4 and row[20:22] == bytes((0, 4)) and row[37] == 2 and
            period and speed and radius, 'unexpected Level 6 flyer')
    x, y = struct.unpack_from('<hh', shown)
    vx, vy, fx, fy = struct.unpack_from('<hhHH', row, 6)
    edges, solid, damage = terrain(plane, x, y, width=180, height=64)
    stats['steps'] += 1
    stats['platforms'] += int(edges[1] and not solid)
    if solid and edges[0]:
        vy = 0
    if solid and vy > 0:
        vy = -(vy // 2)
        stats['bounces'] += 1
    timer = period - clock % period
    if timer == period:
        dx, dy = target[0] - x, target[1] - y
        if abs(dx) + abs(dy) < radius:
            vx, vy = homing(dx, dy, speed)
            stats['near'] += 1
        else:
            vx, vy = (word % (2 * speed) - speed for word in draw())
            stats['far'] += 1
    nx, ny, vx, vy, fx, fy = resolve((x, y, 0, 0, fx, fy), (vx, vy), edges)
    struct.pack_into('<hhHH', row, 6, vx, vy, fx, fy)
    struct.pack_into('<hh', picture, 0, nx, ny)
    row[1] = slot + 2
    row[25] = (row[25] + 1) & 255
    if row[25] > row[26]:
        row[25] = 0
        row[22] = row[23] if row[22] == row[24] else row[22] + 1
    if damage:
        row[25] = (row[26] - 4) & 255
        stats['hits'] += 1
        # Fatal damage leaves the previous HP-minus-one byte in the corpse.
        if damage > row[36]:
            row[0], row[2], row[21], row[27] = 12, 25, 2, 0
            stats['conversions'] += 1
        else:
            row[36] -= damage
    picture[4:] = desc[56 if damage else row[22] - 1]
    return row, picture, edges, timer


class Motion:
    def __init__(self, sprites):
        self.desc = list(sprite_indices(sprites))
        self.walkers = Walkers(self.desc)
        self.timers = Timers(self.desc)
        self.pickups = Counter()
        self.sources = [raw for level, _, _, raw in profiles() if level == 6]
        require([(row[11], row[26]) for row in self.sources] == [(1, 3), (4, 4), (4, 3), (1, 3)],
                'Level 6 spawner profiles differ')
        self.tick = 16501
        self.before = None
        self.stats = Counter()
        self.cache = {}

    def observe(self, tick, phase, raw, planes, seed, sources, *, handoff=None):
        require(tick == self.tick and len(raw) == 1612 and len(planes) == 3 * CELLS and
                raw[-4] <= 30 and raw[-3] == raw[-4] + 2 and
                all(record(raw, i)[1] == i + 2 for i in range(raw[-4])),
                f'{tick}: invalid Level 6 actor boundary')
        if phase == 'present':
            require(self.before is None, 'duplicate Level 6 presentation')
            self.walkers.match(tick, raw)
            self.before = raw, planes, seed, sources
        else:
            require(phase == 'post_update' and self.before is not None, 'unpaired Level 6 update')
            pre, before, start, previous = self.before
            tiles = before[:CELLS]
            born, words = self.advance(pre, tiles, start, previous, raw, seed, sources, handoff)
            self.walkers.update(tick, pre, tiles, raw, self.sources, born, words)
            positions = red_positions(pre, self.sources, born)
            mid = handoff.planes if handoff is not None else None
            check_pickups(tick, positions, before, planes, mid, self.pickups)
            self.before = None
            self.tick += 1

    def advance(self, pre, plane, seed, previous, raw, end, current, handoff=None):
        clock = self.tick - 3153
        target = struct.unpack_from('<hh', pre, 1216)
        born = spawned(self.sources, previous, current, raw)
        draws = RandomWords(seed, end)
        words = draws.take(4 * len(born))
        records = [(bytearray(record(pre, i)), bytearray(visual(pre, i))) for i in range(30)]
        active = pre[-4] + len(born)
        require(active <= 30, f'{self.tick}: too many Level 6 spawns')
        for n, index in enumerate(born):
            slot = pre[-4] + n
            params = words[4*n:4*n+4]
            if index == 1:
                row, picture = newborn(self.sources[index], params)
                row[1] = slot + 2
                self.stats['births'] += 1
            else:
                walker = spawn(self.sources[index], index, slot, params)
                row, picture = walker.row, walker.picture
            # A retirement may strand this pre-update image in the old tail.
            picture[4:] = self.desc[row[22] - 1]
            records[slot] = row, picture

        # Visit appended fragments this tick. A retirement moves the next
        # actor under the cursor and leaves a stale copy in the old tail.
        slot = retired = survivors = pending = 0

        def draw():
            nonlocal pending
            self.stats['bursts'] += pending
            pending = 0
            return draws.take(2)

        while slot < active:
            row, picture = records[slot]
            if row[21] == 3:
                # The ordered walker pass checks the resulting row and image.
                require(row[0] in (1, 4) and row[37] in (1, 3, 4), 'unexpected Level 6 walker')
                slot += 1
                continue
            if row[21] == 4:
                self.stats['shifted'] += int(retired > 0)
                row, picture, edges, timer = step(row, picture, slot, plane, target, clock, draw, self.desc, self.stats)
                self.cache[struct.unpack_from('<3H', row, 14)] = (edges, timer)
                survivors += row[0] == 4
            else:
                if retired and row[21] == 2:
                    self.timers.events['shifted_timers'] += 1
                old = active
                active = self.timers.advance(self.tick, records, slot, active, plane, target, draws)
                if active < old:
                    retired += 1
                    continue
                pending += int(active > old)
            require(slot < raw[-4] and row == record(raw, slot) and picture == visual(raw, slot),
                    f'{self.tick}: Level 6 actor prediction differs at slot {slot}')
            slot += 1
        require(survivors == sum(record(raw, i)[21] == 4 for i in range(raw[-4])),
                f'{self.tick}: Level 6 flyer population differs')
        self.timers.finish(self.tick, records, active, pre, raw, draws.seed, handoff)
        return born, words

    def check_typed(self, state, tick, phase, raw, orders):
        # The typed stream omits corpses from its live digest. Include
        # them here until reward conversion, retaining the last AI scan.
        require(state['logic_tick'] == tick - 3153 and len(orders) == raw[-4],
                'Level 6 typed clock or extent differs')
        names = ('order', 'identity', 'position', 'motion', 'ai', 'animation', 'edges', 'health')
        monsters = sorted(state['monsters'], key=lambda m: m['order'])
        actual = [[actor[name] for name in names] for actor in monsters]
        walkers = {w.row[1] - 2: w for w in self.walkers.rows}
        expected = []
        seen = set()
        for index, (order, _) in enumerate(orders):
            row = record(raw, index)
            if row[0] not in (1, 4, 12):
                continue
            key = struct.unpack_from('<3H', row, 14)
            dead = row[0] == 12
            if row[37] == 2:
                require(key in self.cache and key not in seen, f'{tick}: unexpected Level 6 flyer {key}')
                seen.add(key)
                edges, timer = self.cache[key]
                sprite = 56 if dead or row[25] == 254 else row[22] - 1
            else:
                require(index in walkers, f'{tick}: unexpected Level 6 walker at slot {index}')
                walker = walkers.pop(index)
                edges, timer, sprite = walker.edges, 0, walker.sprite
            remaining = 2 * row[2] - ((state['logic_tick'] + int(phase == 'post_update')) & 1) if dead else 0
            picture = visual(raw, index)
            x, y = struct.unpack_from('<hh', picture)
            require(picture[4:] == self.desc[sprite], f'{tick}: Level 6 monster descriptor differs')
            expected.append([order, [row[0], row[21], row[37]-1, int(not dead)],
                             [x, y-row[20], row[20]], list(struct.unpack_from('<hhHH', row, 6)),
                             [*key, 0], [row[22]-1, sprite, row[23]-1, row[24]-1, row[26], row[27], row[28], row[25]],
                             edges, [0 if dead else row[36]+1, 1, remaining, timer, int(dead), int(dead),
                                     sprite if dead else 47]])
        require(not walkers, f'{tick}: missing Level 6 walker slot')
        difference = first_difference(expected, actual)
        require(difference is None, f'{tick} {phase}: Level 6 typed monster differs: {difference}')

    def report(self):
        require(self.tick == 21390 and self.before is None and len(self.cache) == 9 and
                self.stats == dict(steps=12676, births=9, shifted=31, far=859, near=17, bursts=1,
                                   platforms=318, bounces=36, hits=25, conversions=6),
                f'incomplete Level 6 flight: {self.stats}')
        require(self.pickups == dict(probes=42254, repeated=305, first=5, second=5, flyer=10, second_above=1),
                f'incomplete Level 6 pickup contacts: {self.pickups}')
        return dict(flight=dict(self.stats), walkers=self.walkers.report(), pickups=dict(self.pickups),
                    timed=self.timers.report())
