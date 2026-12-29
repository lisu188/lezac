"""Predict the six Level 7 GRAN links and their live segments from presentation storage."""
from collections import Counter
import struct

from check_boss_links_fixture import read_fixture
from level1_fidelity import require
from level5_timed_motion import record, visual

# The packed actor projection includes both player slots and 33 visual rows.
LINK_BASE = 32 * 38 + 33 * 8


def sine(table, phase, radius):
    # DS:7BDA is the Pascal Real48 table from the original initializer.
    pos = 6 * (phase & 127)
    exponent = table[pos]
    if not exponent:
        return 0
    mantissa = int.from_bytes(table[pos+1:pos+6], 'little')
    magnitude = ((mantissa | (1 << 39)) * radius) >> (168 - exponent)
    return -magnitude if mantissa >> 39 else magnitude


def spring(speed, impulse, resistance):
    value = ((speed + impulse + 32768) & 0xffff) - 32768
    # ABS(-32768) is still negative in the signed WORD comparison at 58EE.
    if value == -32768 or abs(value) <= resistance:
        return value
    return value - resistance if value > 0 else value + resistance


def advance(link, raw, table):
    # 432A runs before the head moves. The visual index is physical, even
    # after the final live effect has gone away (e.g. at tick 23750).
    target, own, gain, mode, rx, ry, phase = link[:7]
    require(2 <= target <= 8 and 2 <= own <= 8, 'unexpected Level 7 link visual')
    x, y = struct.unpack_from('<hh', visual(raw, target - 2))
    ox, oy = struct.unpack_from('<hh', link, 7)
    if mode == 255:
        phase = link[6] = (phase + gain) & 127
        mx, my = x + ox + sine(table, phase + 32, rx), y + oy + sine(table, phase, ry)
    else:
        sx, sy = struct.unpack_from('<hh', visual(raw, own - 2))
        bias, = struct.unpack_from('<b', link, 15)
        mx, my = (x - sx + ox) * gain, (y - sy + oy) * gain + bias
    struct.pack_into('<hh', link, 11, mx, my)
    return mx, my


def segment(before, serial, link, movement, frame, descriptors):
    actor = bytearray(record(before, serial))
    slot, mode = link[1], link[3]
    require(actor[0] == 31 and actor[1] == slot and actor[14:17] == bytes((serial, 0, 0))
            and actor[20:22] == bytes((0, 5)) and actor[27] == int(mode != 255),
            'unexpected Level 7 boss segment')
    image = bytearray(visual(before, slot - 2))
    x, y = struct.unpack_from('<hh', image)
    vx, vy, fx, fy = struct.unpack_from('<hhHH', actor, 6)
    actor[2] = 250 - (frame & 1)
    if mode == 255:
        # 5967 replaces coordinates and velocities, not the fractional words.
        x, y = movement
        vx = vy = 0
    else:
        vx, vy = spring(vx, movement[0], mode), spring(vy, movement[1], mode)
        actor[25] = (actor[25] + 1) % (actor[26] + 1)
        if not actor[25]:
            actor[22] = actor[23] if actor[22] >= actor[24] else actor[22] + 1
            require(1 <= actor[22] <= len(descriptors), 'unexpected Level 7 segment sprite')
            image[4:] = descriptors[actor[22] - 1]
    dx, fx = divmod(fx + vx, 256)
    dy, fy = divmod(fy + vy, 256)
    struct.pack_into('<hhHH', actor, 6, vx, vy, fx, fy)
    struct.pack_into('<hh', image, 0, x + dx, y + dy)
    return actor, image


class BossLinks:
    def __init__(self, descriptors):
        # LZLINK01 and its four-byte case count precede 128 six-byte samples.
        self.table = read_fixture()[12:12 + 128 * 6]
        self.descriptors = descriptors
        self.counts = Counter()

    def step(self, tick, frame, before, after, *, live):
        require(len(before) == len(after) == 1612
                and before[LINK_BASE + 15] == after[LINK_BASE + 15] == 6
                and before[-4] <= 30, f'{tick}: unexpected Level 7 link bank')
        expired = []
        if frame & 1:
            for index in range(before[-4]):
                actor = record(before, index)
                if actor[21] == 5 and actor[2] == 1:
                    expired.append(actor[1])
        self.counts['retired'] += len(expired)
        for serial in range(1, 7):
            start = LINK_BASE + 16 * serial
            link = bytearray(before[start:start+16])
            target, slot = link[:2]
            movement = advance(link, before, self.table)
            self.counts['wraps'] += link[6] < before[start + 6]
            if target >= before[-3] or (link[3] != 255 and slot >= before[-3]):
                self.counts['tail'] += 1
            if live:
                actor, image = segment(before, serial, link, movement, frame, self.descriptors)
                require(record(after, serial) == actor and visual(after, slot - 2) == image,
                        f'{tick}: Level 7 segment {serial} motion or sprite differs')
                self.counts['orbit' if link[3] == 255 else 'spring'] += 1
                self.counts['animated'] += actor[22] != record(before, serial)[22]
            # 3441/3453 skip equal indices. Use all removed slots in their
            # original numbering: e.g. on 23678, slots 4 and 2 move 5 to 3.
            for field in (0, 1):
                link[field] -= sum(slot_id < link[field] for slot_id in expired)
            require(after[start:start+16] == link, f'{tick}: Level 7 link {serial} differs')
            self.counts['links'] += 1
            self.counts['rebased'] += (target, slot) != tuple(link[:2])

    def finish(self):
        require(self.counts == dict(links=10158, spring=2854, orbit=5708, animated=833,
                                    wraps=158, tail=60, retired=244, rebased=26),
                'Level 7 link or segment coverage differs')
        return dict(self.counts)
