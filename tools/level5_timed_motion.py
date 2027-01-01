"""Timed records on Level 5 and shared actor rules for Levels 6 and 7."""
from collections import Counter
import struct

from level1_fidelity import require
from level4_flyer_motion import RandomWords
from level5_actor_contacts import terrain
from level6_flyer_motion import resolve
from natural_explosion_playback import sprite_indices


def record(raw, index):
    # The first two 38-byte records and visual rows belong to the players.
    start = 76 + 38 * index
    return raw[start:start + 38]


def visual(raw, index):
    start = 1232 + 8 * index
    return raw[start:start + 8]


def small_edges(plane, x, y, *, width=110, height=62):
    # 65DA..6642 tests one cell per side. Column 108 is reached three times.
    col, line = (x + 4) // 8, y // 8
    require((width, height) in ((110, 62), (180, 64), (140, 52)) and len(plane) == width * height and
            1 <= col < width - 1 and 1 <= line < height - 2,
            'small bomb outside recorded map')
    center = line * width + col
    return [int(1 <= plane[center + delta] <= bound)
            for delta, bound in ((0, 0x4c), (2 * width, 0x52), (width-1, 0x4c), (width+1, 0x4c))]


def move(row, shown, plane, frame, stats, *, width=110, height=62):
    require(row[2] and row[21] == 2 and row[27] == 0, 'unexpected timer or mode')
    x, y = struct.unpack_from('<hh', shown)
    # 629D and 7517 sign-extend the hotspot in both directions.
    hotspot, = struct.unpack_from('<b', row, 20)
    y -= hotspot
    vx, vy, fx, fy = struct.unpack_from('<hhHH', row, 6)
    if row[0] == 13:
        edges = small_edges(plane, x, y, width=width, height=height)
        if (x + 4) // 8 == width - 2:
            stats['edge_column'] += 1
    else:
        edges, _, _ = terrain(plane, x, y, width=width, height=height)
    floor = edges[1]
    if floor and vy >= 0:
        if vy:
            stats['landings'] += 1
            y &= ~7
        vy = 0
    else:
        stats['air'] += 1
        vy = min(2047, ((vy + 64 + 32768) & 0xffff) - 32768)
    if floor and vx:
        stats['braking'] += 1
        vx = max(vx - 42, 0) if vx > 0 else min(vx + 42, 0)
    x, y, vx, vy, fx, fy = resolve((x, y, 0, 0, fx, fy), (vx, vy), edges)
    struct.pack_into('<hhHH', row, 6, vx, vy, fx, fy)
    struct.pack_into('<hh', shown, 0, x, y + hotspot)
    row[2] -= frame & 1
    stats['decrements'] += frame & 1
    stats['steps'] += 1


def reward(roll):
    require(0 <= roll < 100, 'invalid reward draw')
    if roll < 40:
        return 0
    return next(kind for kind, end in enumerate((65, 71, 78, 83, 89, 93, 99), 19) if roll <= end)


def convert(row, shown, kind, desc):
    sprite = 43 + kind if kind else (69 if row[0] < 19 else 74)
    shown[4:] = desc[sprite - 1]
    row[0] = kind
    row[20] = 16 - shown[5]
    if kind:
        row[2] = 100
        row[27] = 0
        vy = struct.unpack_from('<h', row, 8)[0]
        struct.pack_into('<H', row, 8, (vy - 200) & 0xffff)
    else:
        row[2] = 18
        row[6:10] = bytes(4)
        row[21:29] = bytes((5, sprite, sprite, 79, 2, 2, 1, 1))


def transient_step(row, shown, frame, desc, stats):
    mode = row[27]
    require(row[21] == 5 and row[2] and
            (row[0], mode) in ((0, 1), (10, 0), (11, 0), (11, 1), (11, 2)), 'unexpected transient')
    stats['steps'] += 1
    if mode:
        require(row[23] in (69, 74) and row[24] == 79 and row[23] <= row[22] <= row[24]
                and row[25] <= row[26] == 2 and (row[28] == 1 or (mode == 2 and row[28] == 255)),
                'unexpected transient animation')
        row[25] += 1
        if row[25] > row[26]:
            row[25] = 0
            row[22] += 1 if row[28] == 1 else -1
            if mode == 2 and row[22] in (row[23], row[24]):
                row[28] = (-row[28]) & 255
                stats['reverse'] += 1
            elif row[22] > row[24]:
                row[22] = row[23]
                stats['wrap'] += 1
            # 1000:6156 writes the pixel offset alone; keep dimensions and hotspot.
            shown[6:8] = desc[row[22] - 1][2:4]
            stats['advances'] += 1
    row[2] -= frame & 1
    if not row[2]:
        stats['expired'] += 1
        return False
    vx, vy, fx, fy = struct.unpack_from('<hhHH', row, 6)
    x, y = struct.unpack_from('<hh', shown)
    dx, fx = divmod(vx + fx, 256)
    dy, fy = divmod(vy + fy, 256)
    struct.pack_into('<HH', row, 10, fx, fy)
    struct.pack_into('<hh', shown, 0, x + dx, y + dy)
    if dx or dy:
        stats['moved'] += 1
    return True


def burst(records, count, point, draws, kind, desc):
    require(kind in (12, 13, 14, 15, 16), 'unobserved particle burst')
    size = 2 if kind == 12 else kind - 11
    require(count + size <= 30, 'insufficient backing for particles')
    # Corpses draw the reward and sound before any fragment velocities.
    roll = draws.take(2)[0] % 100 if kind == 12 else None
    for i in range(size):
        row = records[count + i][0]
        row[:3] = bytes((11, count + i + 2, 15))
        vx, vy = (word % 600 - 300 for word in draws.take(2))
        struct.pack_into('<hhHH', row, 6, vx, vy, 0, 0)
        row[20:29] = bytes((0, 5, 69, 69, 79, 2, 2, 2, 1))
        # Sprite 13 until the actor pass reaches the new fragment this tick.
        records[count + i] = row, bytearray(point[:4] + desc[12])
    return size, roll


def far_draws(row, shown, pre, clock):
    period, speed, radius = struct.unpack_from('<HHH', row, 14)
    require(period and speed and row[21] == 4 and not row[20], 'unexpected Level 5 flyer')
    x, y = struct.unpack_from('<hh', shown)
    px, py = struct.unpack_from('<hh', pre, 1216)
    return 2 if not clock % period and abs(x - px) + abs(y - py) >= radius else 0


def remove(records, index, active):
    # 3358..340A compacts both tables independently, leaving the former
    # tail in place. GRAN can assign an earlier actor a later visual.
    removed = records[index][0][1]
    require(2 <= removed < active + 2, 'invalid retired visual')
    for j in range(index, active - 1):
        records[j][0][:] = records[j + 1][0]
    for j in range(removed - 2, active - 1):
        records[j][1][:] = records[j + 1][1]
    for row, _ in records[:active - 1]:
        if row[1] > removed:
            row[1] -= 1


def launch_velocity(vx, vy):
    vx = (3 * abs(vx) // 2) * (-1 if vx < 0 else 1)
    return struct.pack('<hhHH', vx, vy - 500, 0, 0)


def launch(pre, raw, plane, kind, desc):
    x, y = struct.unpack_from('<hh', pre, 1216)
    vx, vy = struct.unpack_from('<hh', raw, 6)
    top, _, left, right = terrain(plane, x, y)[0]
    require(not pre[20] and not top and not left, 'unobserved Level 5 launch contact')
    if right:
        # The one right-wall throw keeps the incoming speed until after 6C5B.
        incoming = struct.unpack_from('<h', pre, 6)[0]
        require(incoming > 0 and vx == -(incoming // 2), 'Level 5 launch reflection differs')
        vx = incoming
    return launch_velocity(vx, vy), pre[1216:1220] + desc[44 + kind]


def birth(old, row, image, pre, raw, plane, desc, tick):
    message = f'{tick}: unexpected Level 5 allocation'
    kind = row[0]
    if kind in (1, 3):
        # Flight and Walkers independently verify live spawn parameters.
        require(row[5] == old[5] and row[29:36] == old[29:36], message)
        return
    require(row[3:6] == old[3:6] and row[14:20] == old[14:20] and row[29:] == old[29:], message)
    if kind in (13, 14):
        velocity, picture = launch(pre, raw, plane, kind, desc)
        require(row[2] == (20 if kind == 13 else 30) and row[6:14] == velocity and
                row[20:29] == bytes((16 - image[5], 2, 0, 0, 0, 0, 0, 0, 1)) and image == picture, message)
    elif kind == 10:
        vy = struct.unpack_from('<h', row, 8)[0]
        require(row[2] == 12 and -239 <= vy <= -40 and row[6:8] == bytes(2) and row[10:14] == bytes(4)
                and row[20:29] == bytes((16 - image[5], 5, 0, 0, 0, 0, 0, 0, 1))
                and image[4:] in desc[79:87], message)
    else:
        require(kind == 11 and row[2] == 8 and row[6:14] == bytes(8) and image[4:] == desc[73]
                and row[20:29] == bytes((0, 5, 74, 74, 79, 2, 2, 1, 1)), message)


class TimedActors:
    """Check individual updates independently of the aggregate DOS digests."""

    def __init__(self, sprites):
        self.desc = list(sprite_indices(sprites))
        self.motion = {kind: Counter() for kind in (12, 13, 14, 20, 25)}
        self.effects = {pair: Counter() for pair in ((0, 1), (10, 0), (11, 1), (11, 2))}
        self.births = Counter()
        self.events = Counter()
        self.starts = []
        self.rolls = []
        self.expired = []
        self.before = None
        self.carry = None
        self.tick = 12271

    def observe(self, tick, phase, raw, plane, frame):
        require(tick == self.tick and frame['frame'] == tick - 2423 and len(raw) == 1612 and
                raw[-4] <= 30 and raw[-3] == raw[-4] + 2 and
                all(record(raw, i)[1] == i + 2 for i in range(raw[-4])),
                f'{tick}: invalid Level 5 timed actor boundary')
        nonplayers = raw[76:1216], raw[1232:-2]
        if phase == 'present':
            require(self.before is None and (self.carry is None or self.carry == nonplayers),
                    f'{tick}: Level 5 actor carry differs')
            self.before = raw, plane, frame['rng']
            return
        require(phase == 'post_update' and self.before is not None, f'{tick}: unpaired Level 5 update')
        self.advance(*self.before, raw, frame['frame'], frame['rng'])
        self.before = None
        self.carry = nonplayers
        self.tick += 1

    def advance(self, pre, plane, seed, raw, clock, end):
        records = [(bytearray(record(pre, i)), bytearray(visual(pre, i))) for i in range(30)]
        active = pre[-4]
        slot = retired = used = emitted = 0
        # The bound grows on particle creation. Retirement moves an unvisited
        # record under the cursor, which must be processed before advancing.
        while slot < active:
            row, shown = records[slot]
            kind = row[0]
            if kind in (1, 3):
                if kind == 3:
                    used += far_draws(row, shown, pre, clock)
                self.enemy(row, raw, slot)
                slot += 1
                continue
            if row[21] == 5:
                key = kind, row[27]
                require(key in self.effects, f'{self.tick}: unobserved Level 5 transient')
                if not transient_step(row, shown, clock, self.desc, self.effects[key]):
                    remove(records, slot, active)
                    active -= 1
                    retired += 1
                    continue
                if retired and slot + retired < pre[-4]:
                    self.events['shifted_effects'] += 1
            else:
                require(kind in self.motion, f'{self.tick}: unobserved Level 5 timed kind')
                move(row, shown, plane, clock, self.motion[kind])
                if retired:
                    self.events['shifted_timers'] += 1
                if not row[2]:
                    pick = 0
                    if kind in (12, 13, 14):
                        require(not emitted, f'{self.tick}: overlapping Level 5 bursts')
                        draws = RandomWords(seed, end)
                        draws.take(used)
                        emitted, roll = burst(records, active, shown, draws, kind, self.desc)
                        active += emitted
                        self.events['particles'] += emitted
                        self.events['steering_draws'] += used
                        if roll is not None:
                            pick = reward(roll)
                            self.rolls.append((self.tick, slot, roll, pick))
                    else:
                        self.expired.append((self.tick, slot, kind))
                    convert(row, shown, pick, self.desc)
            require(slot < raw[-4] and row == record(raw, slot) and shown == visual(raw, slot),
                    f'{self.tick}: Level 5 timed actor or visual differs at slot {slot}')
            slot += 1
        if retired and emitted:
            self.events['mixed'] += 1
        require(active <= raw[-4], f'{self.tick}: missing Level 5 actor')
        for i in range(active, raw[-4]):
            new = record(raw, i)
            birth(records[i][0], new, visual(raw, i), pre, raw, plane, self.desc, self.tick)
            self.births[new[0]] += 1
        for i in range(raw[-4], 30):
            require(records[i] == (record(raw, i), visual(raw, i)),
                    f'{self.tick}: Level 5 inactive slot {i} differs')
            self.events['inactive'] += 1

    def enemy(self, old, raw, slot):
        after = record(raw, slot)
        require(slot < raw[-4] and after[0] in (old[0], 12),
                f'{self.tick}: unexpected enemy transition')
        if after[0] == 12:
            require(after[2] == 25 and after[21] == 2 and not after[27] and
                    after[3:6] == old[3:6] and after[14:20] == old[14:20] and after[29:] == old[29:],
                    f'{self.tick}: Level 5 corpse inheritance differs')
            self.starts.append((self.tick, slot))

    def report(self):
        require(self.before is None and self.tick == 15771 and
                self.starts == [(13365, 1), (14349, 2), (14417, 0), (14549, 5)] and
                self.rolls == [(13414, 1, 35, 0), (14398, 2, 94, 25),
                               (14466, 0, 71, 20), (14598, 5, 15, 0)] and
                self.expired == [(14598, 2, 25), (14666, 0, 20)],
                'incomplete Level 5 timed transitions')
        require(self.motion == {
            12: Counter(steps=196, decrements=100, air=32, landings=3, braking=21),
            13: Counter(steps=275, decrements=140, air=152, landings=8, braking=65, edge_column=3),
            14: Counter(steps=298, decrements=150, air=67, landings=5, braking=45),
            20: Counter(steps=200, decrements=100, air=11, landings=1),
            25: Counter(steps=200, decrements=100, air=1, landings=1),
        }, f'Level 5 timed motion differs: {self.motion}')
        require(self.effects == {
            (0, 1): Counter(steps=576, advances=192, wrap=18, expired=16),
            (10, 0): Counter(steps=1221, moved=677, expired=52),
            (11, 1): Counter(steps=1063, advances=373, wrap=28, expired=69),
            (11, 2): Counter(steps=1073, moved=862, advances=370, reverse=37, expired=37),
        }, f'Level 5 transient motion differs: {self.effects}')
        require(self.births == {1: 3, 3: 4, 10: 52, 11: 69, 13: 7, 14: 5} and
                self.events == Counter(particles=37, steering_draws=10, mixed=2, inactive=86604,
                                       shifted_timers=8, shifted_effects=181),
                f'Level 5 slot accounting differs: {self.births} {self.events}')
        return dict(motion=self.motion, effects={f'{k}:{m}': c for (k, m), c in self.effects.items()},
                    starts=self.starts, rolls=self.rolls, expired=self.expired, events=self.events, births=self.births)
