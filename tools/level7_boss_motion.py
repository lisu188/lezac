"""Predict the natural single-player Level 7 boss, its debris and fragment draws."""
from collections import Counter
import struct

from level1_fidelity import integer, require
from level4_flyer_motion import RandomWords
import level5_timed_motion as timed

FIRST, DEFEAT, CLEANUP = 22120, 23547, 23666
DOS_CLOCK = 18237


def reflect(speed):
    # IDIV precedes NEG at 6006 and 6044. Odd negatives truncate toward zero.
    return -(speed // 2) if speed > 0 else (-speed) // 2


class BossMotion:
    def __init__(self, descriptors):
        self.descriptors = descriptors
        self.debris = BossDebris(descriptors)
        self.stats = Counter()

    def step(self, tick, before, after, tiles, seed, end, debit, *, actor_pass):
        require(len(tiles) == 140 * 52 and len(before) == len(after) == 1612
                and all(integer(s, 0, 0xffffffff) for s in (seed, end))
                and integer(debit, 0, 24) and (tick <= DEFEAT or not debit),
                'invalid boss motion input')
        frame = DOS_CLOCK + tick - FIRST
        if DEFEAT <= tick <= CLEANUP:
            fatal = (seed, end, debit) if tick == DEFEAT else None
            self.debris.step(tick, before, after, tiles, fatal=fatal)
            if fatal:
                return  # The constructor already checked all six draws and the final seed.

        draws = RandomWords(seed, end)
        if tick < DEFEAT:
            self.head(tick, frame, before, after, tiles, draws, debit)
        if frame & 1:
            self.fragments(tick, before, after, draws)
        # DOS brackets the whole update, including later users of Random.
        if actor_pass:
            require(draws.seed == end, f'{tick}: nonplayer RNG differs')

    def head(self, tick, frame, before, after, tiles, draws, debit):
        row = bytearray(timed.record(before, 0))
        require(0 < before[-4] <= 30 and 6 < before[-3] <= 32
                and (row[0], row[1], row[21]) == (30, 6, 6) and row[14:16] == bytes((5, 4))
                and row[22:25] == bytes((40, 40, 40)) and row[25] <= row[26] == 9
                and row[27] == 1 and before[1] == 0, 'live head profile differs')
        image = bytearray(timed.visual(before, 4))
        x, y = struct.unpack_from('<hh', image)
        y -= struct.unpack_from('<b', row, 20)[0]
        vx, vy, fx, fy = struct.unpack_from('<hhHH', row, 6)
        col, line = x // 8, y // 8
        require(0 < col < 135 and 0 < line < 48 and max(fx, fy) < 256,
                'live head outside recorded terrain')
        base = line * 140 + col

        def edge(start, stride, count, limit=76):
            return any(1 <= tiles[base + start + stride * i] <= limit for i in range(count))

        top, floor = edge(-140, 1, 5), edge(560, 1, 5, 82)
        left, right = edge(-1, 140, 4), edge(5, 140, 4)
        if frame % 29 == 0:
            # The sound roll is consumed even when the odd clock suppresses it.
            _, speed = draws.take(2)
            player_x, = struct.unpack_from('<h', before, 1216)
            vx = (150 + speed % 800) * (1 if player_x > x else -1)
            if floor:
                vy = -300 - draws.take(1)[0] % 1500
                self.stats['jumps'] += 1
            self.stats['turns'] += 1
            self.stats['right'] += vx > 0

        # A hit overrides the animation refresh. Restoring sprite 40 later
        # does not undo the -4 hotspot written by the first hit.
        row[25] = (row[25] + 1) % 10
        if not row[25]:
            image[4:] = self.descriptors[39]
            self.stats['refresh'] += 1
        if debit:
            require(debit <= row[36] or row[2], 'unexpected fatal head debit')
            row[2] -= int(debit > row[36])
            row[36] = (row[36] - debit) & 255
            image[4:] = self.descriptors[46]
            row[20] = (16 - image[5]) & 255
            self.stats['hits'] += 1
            self.stats['overrides'] += not row[25]

        if not floor:
            vy = (vy + 64 + 0x8000) % 0x10000 - 0x8000
        if (top and vy < 0) or (floor and vy > 0):
            vy = reflect(vy)
            self.stats['vertical'] += 1
        if (left and vx < 0) or (right and vx > 0):
            vx = reflect(vx)
            self.stats['horizontal'] += 1
        dx, fx = divmod(vx + fx, 256)
        dy, fy = divmod(vy + fy, 256)
        struct.pack_into('<hhHH', row, 6, vx, vy, fx, fy)
        struct.pack_into('<hh', image, 0, x + dx, y + dy + struct.unpack_from('<b', row, 20)[0])
        require(0 < after[-4] <= 30 and 6 < after[-3] <= 32
                and row == timed.record(after, 0) and image == timed.visual(after, 4),
                f'{tick}: live head motion differs')
        self.stats['steps'] += 1
        self.stats['floor'] += floor

    def fragments(self, tick, before, after, draws):
        # The last odd tick of a fuse creates kind-11 particles. Newly
        # appended actors run in the same pass, reducing 15 to 14.
        old = (timed.record(before, i) for i in range(before[-4]))
        kinds = [row[0] for row in old if row[21] == 2 and row[2] == 1]
        require(all(kind in (13, 14, 15) for kind in kinds), 'unexpected Level 7 burst')
        expected = sum(kind - 11 for kind in kinds)
        new = (timed.record(after, i) for i in range(after[-4]))
        fresh = [row for row in new if row[0] == 11 and row[2] == 14]
        require(len(fresh) == expected, f'{tick}: new fragment count differs')
        for row in fresh:
            vx, vy = (word % 600 - 300 for word in draws.take(2))
            require((row[21], row[27]) == (5, 2) and
                    struct.unpack_from('<hhHH', row, 6) == (vx, vy, vx & 255, vy & 255),
                    f'{tick}: new fragment motion differs')
        self.stats['fragments'] += expected
        self.stats['bursts'] += len(kinds)
        self.stats['paired'] += len(kinds) == 2

    def finish(self):
        require(self.stats == Counter(steps=1427, turns=50, right=21, jumps=17, floor=328,
                                      vertical=163, horizontal=24, refresh=143, hits=122, overrides=9,
                                      fragments=149, bursts=63, paired=2), 'live head coverage differs')
        return dict(self.stats, debris=self.debris.finish())


class BossDebris:
    """Predict 38-byte records and their visual rows on the Level 7 defeat route."""

    def __init__(self, descriptors):
        self.descriptors = descriptors
        self.stats = Counter()

    def step(self, tick, before, after, tiles, *, fatal=None):
        require(DEFEAT <= tick <= CLEANUP and (fatal is not None) == (tick == DEFEAT),
                'boss debris phase differs')
        frame = DOS_CLOCK + tick - FIRST
        rows = [timed.record(before, i) for i in range(7)]
        if fatal is not None:
            seed, end, debit = fatal
            require(integer(seed, 0, 0xffffffff) and integer(end, 0, 0xffffffff),
                    'invalid boss debris RNG')
            draws = RandomWords(seed, end)
            timers = [60] + [40 + word % 10 for word in draws.take(6)]
            head = rows[0]
            group = int.from_bytes(head[18:20], 'little')
            require(draws.seed == end and (head[0], head[21]) == (30, 6)
                    and head[2] == 0 and head[36] < debit and head[27] and head[25] < head[26]
                    and all((r[0], r[21], r[37]) == (31, 5, group) for r in rows[1:]),
                    'boss debris constructor differs')

        # On the last tick two earlier explosions retire. 3358 adjusts
        # visual references above the removed row, even on earlier actors.
        retired = [r[1] for r in rows if (r[0], r[21], r[2]) == (0, 5, 1) and frame & 1]
        for slot, old in enumerate(rows):
            if fatal is None and old[0] != 14:
                continue
            row = bytearray(old)
            if fatal is not None:
                if slot == 0:
                    # Only the head ran its animation before the group changed mode.
                    row[25] += 1
                    row[36] = (row[36] - debit) & 255
                row[0], row[2], row[21], row[27] = 14, timers[slot], 2, 0
            require(2 <= row[1] < before[-3] and slot < before[-4], 'missing boss debris visual')
            image = bytearray(timed.visual(before, row[1] - 2))
            timed.move(row, image, tiles, frame, self.stats, width=140, height=52)
            if not row[2]:
                timed.convert(row, image, 0, self.descriptors)
                self.stats['explosions'] += 1
            shift = sum(index < row[1] for index in retired)
            row[1] -= shift
            self.stats['rebased'] += shift
            require(slot < after[-4] and 2 <= row[1] < after[-3]
                    and row == timed.record(after, slot) and image == timed.visual(after, row[1] - 2),
                    f'{tick}: boss debris slot {slot} differs')

    def finish(self):
        require(self.stats == Counter(steps=656, air=82, landings=8, braking=37, decrements=328,
                                      explosions=7, rebased=1), 'boss debris coverage differs')
        return dict(self.stats)
