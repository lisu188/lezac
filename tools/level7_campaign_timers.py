"""Predict timed actors in the recorded Level 7 campaign, including inactive storage."""
from collections import Counter
import struct

from level1_fidelity import require
from level4_flyer_motion import RandomWords
from level5_actor_contacts import terrain
import level5_timed_motion as timed
from level6_campaign_timers import allocation


def pickup(before, tiles, draws, desc):
    # 6D29..6DFA scans the original cells but places the popup using the
    # local Y, which may have snapped to the floor since the scan.
    x, y = struct.unpack_from('<hh', before, 1216)
    vy, = struct.unpack_from('<h', before, 8)
    floor = terrain(tiles, x, y, width=140, height=52)[0][1]
    center = (y // 8) * 140 + (x + 4) // 8
    corners = ((0, -2, -2), (1, 10, -2), (141, 10, 10), (140, -2, 10))
    hits = [(tiles[center + k], dx, dy) for k, dx, dy in corners if 0x67 <= tiles[center + k] <= 0x72]
    require(len(hits) == 1 and hits[0][0] != 0x72, 'unexpected Level 7 pickup cells')
    glyph, dx, dy = hits[0]
    if floor and vy > 0:
        y &= ~7
    sprite = desc[79 + glyph - 0x67]
    velocity = -40 - draws.take(1)[0] % 200
    return struct.pack('<hh', x + dx, y + dy) + sprite, velocity


def late_allocation(tick, old, slot, before, after, tiles, desc, draws):
    # These are the only allocations between the nonplayer and final samples.
    row, image = timed.record(after, slot), timed.visual(after, slot)
    message = f'{tick}: Level 7 allocation differs at slot {slot}'
    require(row[1] == slot + 2, message)
    if row[0] == 11:
        # Fracture smoke and launch-pad markers have the same constructors on Level 6.
        if row[2] == 8:
            x, y = struct.unpack_from('<hh', image)
            require(0 <= x < 140 * 8 and 0 <= y < 52 * 8 and x % 8 == y % 8 == 0, message)
        return allocation(tick, old, slot, before, after, desc, level=7)
    require(row[3:6] == old[3:6] and row[14:20] == old[14:20] and row[29:] == old[29:] and
            row[22:29] == bytes((0, 0, 0, 0, 0, 0, 1)) and row[20] == 16 - image[5], message)
    if row[0] == 10:
        picture, vy = pickup(before, tiles, draws, desc)
        require(row[2] == 12 and row[21] == 5 and row[6:14] == struct.pack('<hhHH', 0, vy, 0, 0)
                and image == picture, message)
    else:
        require(row[0] in (13, 14, 15) and row[21] == 2, message)
        x, y = struct.unpack_from('<hh', before, 1216)
        top, floor, left, right = terrain(tiles, x, y, width=140, height=52)[0]
        vx, vy = struct.unpack_from('<hh', after, 6)
        require(not top and not before[20], message)
        if right:
            # At 23529 left input slows the throw before the wall reverses the player.
            vx = struct.unpack_from('<h', before, 6)[0] - 64
            require(not floor and not left and vx > 0 and
                    struct.unpack_from('<h', after, 6)[0] == -(vx // 2), message)
        require(row[2] == (row[0] - 11) * 10 and row[6:14] == timed.launch_velocity(vx, vy)
                and image == before[1216:1220] + desc[44 + row[0]], message)
    return row[0], row[2]


def nonplayer_draws(frame, before, tiles, seed, end, *, fatal):
    draws = RandomWords(seed, end)
    head = timed.record(before, 0)
    if before[-4] and head[0] == 30:
        if fatal:
            # One conversion timer per body segment, before the next actor.
            draws.take(6)
        elif frame % 29 == 0:
            x, y = struct.unpack_from('<hh', timed.visual(before, head[1] - 2))
            y -= struct.unpack_from('<b', head, 20)[0]
            below = (y // 8 + 4) * 140 + x // 8
            require(0 <= below <= len(tiles) - 5, 'head outside Level 7 terrain')
            grounded = any(1 <= cell <= 82 for cell in tiles[below:below + 5])
            draws.take(3 if grounded else 2)
    return draws


class TimedActors:
    """Check timed slots after physical compaction, before later allocations reuse the tail."""

    def __init__(self, descriptors, *, defeat):
        self.defeat = defeat
        self.desc = descriptors
        self.motion = Counter()
        self.effects = Counter()
        self.events = Counter()
        self.allocations = Counter()

    def step(self, tick, frame, before, after, tiles, seed, end, *, handoff=None):
        require(len(before) == len(after) == 1612 and len(tiles) == 140 * 52,
                'wrong Level 7 timed actor input extent')
        for raw in (before, after):
            count = raw[-4]
            require(count <= 30 and raw[-3] == count + 2 and
                    sorted(timed.record(raw, i)[1] for i in range(count)) == list(range(2, count + 2)),
                    f'{tick}: invalid Level 7 visual layout')
        draws = nonplayer_draws(frame, before, tiles, seed, end, fatal=tick == self.defeat)
        records = [(bytearray(timed.record(before, i)), bytearray(timed.visual(before, i))) for i in range(30)]
        active = before[-4]
        slot = retired = emitted = 0
        # 7ECB reads the bound again after every call. 65C6 rewinds the
        # cursor on expiry, and fragments appended at 7750 also run this tick.
        while slot < active:
            row = records[slot][0]
            image = records[row[1] - 2][1]
            kind = row[0]
            if kind in (0, 10, 11):
                if not timed.transient_step(row, image, frame, self.desc, self.effects):
                    timed.remove(records, slot, active)
                    active -= 1
                    retired += 1
                    continue
            elif kind in (13, 14, 15):
                timed.move(row, image, tiles, frame, self.motion, width=140, height=52)
                if not row[2]:
                    count, _ = timed.burst(records, active, image, draws, kind, self.desc)
                    active += count
                    emitted += count
                    timed.convert(row, image, 0, self.desc)
                    self.events['bursts'] += 1
            else:
                require(kind in (30, 31), f'{tick}: unexpected Level 7 actor')
            slot += 1
        self.events.update(ticks=1, particles=emitted, overlap=bool(retired and emitted))

        require(active <= after[-4] <= active + 1, f'{tick}: wrong Level 7 timed actor count')
        for i in range(active):
            row = records[i][0]
            if row[0] in (30, 31):
                continue  # Boss logic, including the first conversion tick, is separate.
            v = row[1] - 2
            require(row == timed.record(after, i) and records[v][1] == timed.visual(after, v),
                    f'{tick}: Level 7 timed actor or visual differs at slot {i}')
            self.events['live'] += 1
        if handoff is not None:
            # DOS brackets the whole update. On the App side, the middle sample
            # still exposes the old slot before a player or fracture reuses it.
            mid, mid_seed = handoff
            require(len(mid) == 1612 and mid[-4:-2] == bytes((active, active + 2))
                    and draws.seed == mid_seed, f'{tick}: Level 7 timed pass count or RNG differs')
            for i in range(30):
                expected = (timed.record(after, i), timed.visual(after, i)) if i < active else records[i]
                require(expected == (timed.record(mid, i), timed.visual(mid, i)),
                        f'{tick}: Level 7 timed handoff differs at slot {i}')
        if active < after[-4]:
            key = late_allocation(tick, records[active][0], active, before, after, tiles, self.desc, draws)
            self.allocations[key] += 1
        for i in range(after[-4], 30):
            require(records[i] == (timed.record(after, i), timed.visual(after, i)),
                    f'{tick}: Level 7 inactive slot {i} differs')
            self.events['inactive'] += 1

    def finish(self):
        require(self.motion == dict(steps=3181, decrements=1608, air=1419, landings=70, braking=785)
                and self.effects == dict(steps=7192, moved=3644, advances=2329, reverse=149, wrap=71, expired=244)
                and self.events == dict(ticks=1693, particles=149, bursts=63, overlap=10, live=10129, inactive=30576)
                and self.allocations == {(13, 20): 45, (14, 30): 6, (15, 40): 5,
                                          (10, 12): 15, (11, 5): 3, (11, 8): 15},
                'incomplete Level 7 timed actor playback')
        return dict(motion=dict(self.motion), effects=dict(self.effects), events=dict(self.events),
                    allocations=sum(self.allocations.values()))
