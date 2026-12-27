"""Follow the three ordered walker sources on the continuous Level 6 exit."""
from collections import Counter
import struct
from typing import NamedTuple

from level1_fidelity import require
from level4_flyer_motion import spawn_parameters
from level5_actor_contacts import walker_step
from level5_timed_motion import move, record, visual


class Walker(NamedTuple):
    row: bytearray
    picture: bytearray
    edges: list[int]
    sprite: int


def spawn(source, index, slot, draws):
    kind = source[11]
    require((kind, index) in ((1, 0), (4, 2), (1, 3)) and source[26] == 3 and source[29] == 2,
            'unexpected Level 6 walker source')
    speed, second, third, hp = spawn_parameters(source, draws)
    red = kind == 4
    first, last = (54, 56) if red else (44, 45)
    row = bytearray(38)
    row[0], row[1] = kind, slot + 2
    row[3:5] = bytes((13, 13) if red else (1, 2))
    struct.pack_into('<3H', row, 14, speed, second, third)
    row[20:29] = bytes((0 if red else 6, 3, first, first, last, 2, 2, 1, 1))
    row[36:38] = bytes((hp, index + 1))
    return Walker(row, bytearray(source[:4] + bytes(4)), [], first - 1)


def step(walker, plane, desc, stats):
    row, picture, _, shown = walker
    x, y = struct.unpack_from('<hh', picture)
    old = dict(identity=[row[0], row[21], row[37]-1, 1], hp=row[36]+1,
               position=[x, y-row[20], row[20]], motion=list(struct.unpack_from('<hhHH', row, 6)),
               ai=list(struct.unpack_from('<3H', row, 14)),
               animation=[row[22]-1, row[23]-1, row[24]-1, *row[25:29]])
    new, sprite, counts, edges = walker_step(old, shown, plane, level=6)
    stats.update(counts)
    stats['red'] += int(row[0] == 4)
    stats['stationary_hits'] += int(counts['hits'] and new['motion'][0] == 0)
    struct.pack_into('<hhHH', row, 6, *new['motion'])
    x, y, hotspot = new['position']
    struct.pack_into('<hh', picture, 0, x, y + hotspot)
    picture[4:] = desc[sprite]
    cursor, start, end, *tail = new['animation']
    row[22:29] = bytes((cursor+1, start+1, end+1, *tail))
    row[0], row[21] = new['identity'][:2]
    if row[0] == 12:
        row[2] = new['raw_countdown']
    else:
        row[36] = new['hp'] - 1
    return Walker(row, picture, edges, sprite)


class Walkers:
    def __init__(self, desc):
        self.desc = desc
        self.rows = []
        self.stats = Counter()
        self.timers = Counter()

    def match(self, tick, raw):
        indices = [i for i in range(raw[-4]) if (r := record(raw, i))[0] in (1, 4, 12) and r[37] != 2]
        require(len(indices) == len(self.rows), f'{tick}: Level 6 walker population differs')
        for index, walker in zip(indices, self.rows, strict=True):
            require(walker.row == record(raw, index) and walker.picture == visual(raw, index),
                    f'{tick}: Level 6 walker differs at slot {index}')

    def update(self, tick, pre, plane, raw, sources, born, words):
        # The same source rolls speed 263 twice. Carry by physical order,
        # not AI parameters, including corpses until the conversion tick.
        clock = tick - 3153
        for n, index in enumerate(born):
            if index != 1:
                self.rows.append(spawn(sources[index], index, pre[-4]+n, words[4*n:4*n+4]))
                self.stats['births'] += 1
        removed = [i for i in range(pre[-4]) if clock & 1 and
                   (r := record(pre, i))[21] == 5 and r[2] == 1]
        survivors = []
        for walker in self.rows:
            row = walker.row
            slot = row[1] - 2
            shift = sum(i < slot for i in removed)
            row[1] -= shift
            if row[0] == 12:
                move(row, walker.picture, plane, clock, self.timers, width=180, height=64)
                if not row[2]:
                    self.timers['expired'] += 1
                    continue
            else:
                self.stats['shifted'] += int(shift > 0)
                walker = step(walker, plane, self.desc, self.stats)
                self.stats['fatal_births'] += int(slot >= pre[-4] and row[0] == 12)
            survivors.append(walker)
        self.rows = survivors
        self.match(tick, raw)

    def report(self):
        require(self.stats == dict(steps=23942, red=8451, births=12, fatal_births=3, shifted=14,
                                   landings=13, ledges=266, walls=393, resets=936, deferred=1220,
                                   hits=34, stationary_hits=20, conversions=11),
                f'incomplete Level 6 walkers: {self.stats}')
        require(self.timers == dict(steps=538, decrements=271, air=111, braking=9, landings=4, expired=10),
                f'incomplete Level 6 walker timers: {self.timers}')
        return dict(self.stats, corpses=dict(self.timers))
