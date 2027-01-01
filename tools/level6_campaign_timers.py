"""Timed actors and retired slots in the recorded Level 6 campaign."""
from collections import Counter
import struct
from typing import NamedTuple

from level1_fidelity import require
from level5_timed_motion import burst, convert, launch_velocity, move, record, remove, reward, transient_step, visual


class Handoff(NamedTuple):
    raw: bytes
    planes: bytes
    seed: int


def collected(row, picture, player):
    x, y = struct.unpack_from('<hh', picture)
    return abs(player[0] - x) < 10 and abs(player[1] - (y - row[20])) < 10


def marker(row, picture, plane, clock, draws, desc, stats):
    # The pickup changes velocity immediately. Its last gravity step still
    # uses the old type and hotspot; only then does the score marker take over.
    kind = row[0]
    require(kind in (19, 24), 'unobserved Level 6 reward contact')
    row[2] = 26
    speed = 1 + draws.take(1)[0] % 3
    struct.pack_into('<hh', row, 6, 0, -100 * speed)
    move(row, picture, plane, clock, stats, width=180, height=64)
    row[0], row[21] = 11, 5
    picture[4:] = desc[87 if kind == 19 else 85]
    y = struct.unpack_from('<h', picture, 2)[0] - row[20]
    row[20] = 16 - picture[5]
    struct.pack_into('<h', picture, 2, y + row[20])


def allocation(tick, old, slot, pre, raw, desc, *, level=6):
    row, picture = record(raw, slot), visual(raw, slot)
    kind, timer = row[0], row[2]
    message = f'{tick}: unexpected Level {level} allocation at slot {slot}'
    require(row[3:6] == old[3:6] and row[14:20] == old[14:20] and row[29:] == old[29:] and
            row[10:14] == bytes(4), message)
    if kind in (13, 16):
        # No side reflections on these throws. Use the player's final
        # velocity, but the position before the player step.
        vx, vy = struct.unpack_from('<hh', raw, 6)
        image = pre[1216:1220] + desc[44 + kind]
        require(timer == (20 if kind == 13 else 200) and picture == image and
                row[6:14] == launch_velocity(vx, vy) and
                row[20:29] == bytes((16 - image[5], 2, 0, 0, 0, 0, 0, 0, 1)), message)
    elif kind == 10:
        vx, vy = struct.unpack_from('<hh', row, 6)
        require(timer == 12 and not vx and -239 <= vy <= -40 and picture[4:] in desc[79:88] and
                row[20:29] == bytes((16 - picture[5], 5, 0, 0, 0, 0, 0, 0, 1)), message)
    elif kind == 11 and timer == 5:
        # 1000:695F clears the animation mode alone.
        x, y = struct.unpack_from('<hh', pre, 1216)
        require(picture == struct.pack('<hh', x+4, (y & ~7)+13) + desc[90] and
                row[6:10] == struct.pack('<hh', 0, -200) and row[20:22] == bytes((6, 5)) and
                row[22:27] == old[22:27] and not row[27] and row[28] == old[28], message)
    else:
        require(kind == 11 and timer == 8 and row[6:10] == bytes(4) and picture[4:] == desc[73] and
                row[20:29] == bytes((0, 5, 74, 74, 79, 2, 2, 1, 1)), message)
    return kind, timer


class Timers:
    def __init__(self, desc):
        self.desc = desc
        self.motion = Counter()
        self.effects = Counter()
        self.events = Counter()
        self.allocated = Counter()
        self.rolls = []
        self.contacts = []

    def advance(self, tick, records, slot, active, plane, player, draws):
        clock = tick - 3153
        row, picture = records[slot]
        kind = row[0]
        if row[21] == 5:
            if not transient_step(row, picture, clock, self.desc, self.effects):
                remove(records, slot, active)
                return active - 1
            return active
        require(kind in (12, 13, 16, 19, 20, 21, 24, 25), f'{tick}: unexpected Level 6 timer')
        if kind >= 19 and collected(row, picture, player):
            self.contacts.append((tick, slot, kind, row[2]))
            marker(row, picture, plane, clock, draws, self.desc, self.motion)
            return active
        move(row, picture, plane, clock, self.motion, width=180, height=64)
        if row[2]:
            return active
        pick = 0
        if kind < 19:
            count, roll = burst(records, active, picture, draws, kind, self.desc)
            active += count
            self.events['particles'] += count
            if roll is not None:
                pick = reward(roll)
                self.rolls.append((tick, slot, roll, pick))
                self.events['drops'] += int(bool(pick))
            else:
                self.events['large' if kind == 16 else 'small'] += 1
        else:
            self.events['expired_rewards'] += 1
        convert(row, picture, pick, self.desc)
        return active

    def finish(self, tick, records, active, pre, raw, seed, handoff):
        require(active <= raw[-4], f'{tick}: missing Level 6 actor')
        for i in range(active, raw[-4]):
            self.allocated[allocation(tick, records[i][0], i, pre, raw, self.desc)] += 1
        for i in range(raw[-4], 30):
            require(records[i] == (record(raw, i), visual(raw, i)),
                    f'{tick}: Level 6 inactive slot {i} differs')
            self.events['inactive'] += 1
        if handoff is None:
            return
        # The DOS trace brackets the whole update. The App also exposes the
        # end of this pass, before late player allocations reuse the tail.
        mid = handoff.raw
        require(len(mid) == 1612 and mid[-4:-2] == bytes((active, active+2)) and
                handoff.seed == seed, f'{tick}: Level 6 actor count or RNG differs')
        for i in range(30):
            expected = (record(raw, i), visual(raw, i)) if i < active else records[i]
            require(expected == (record(mid, i), visual(mid, i)),
                    f'{tick}: Level 6 actor pass differs at slot {i}')

    def report(self):
        require(self.allocated == {(10, 12): 31, (11, 5): 3, (11, 8): 104, (13, 20): 20, (16, 200): 2},
                f'incomplete Level 6 allocations: {self.allocated}')
        require(self.motion == dict(steps=4430, decrements=2221, air=882, landings=50, braking=234) and
                self.effects == dict(steps=6143, moved=2270, expired=258, advances=1824, reverse=82, wrap=97) and
                self.events == dict(inactive=99577, particles=82, small=20, large=2, drops=11,
                                    shifted_timers=53, expired_rewards=9),
                f'incomplete Level 6 timers: {self.motion} {self.effects} {self.events}')
        require(self.rolls == [
            (18824, 4, 70, 20), (19066, 0, 56, 19), (19066, 6, 41, 19), (19320, 9, 0, 0),
            (19342, 6, 17, 0), (19390, 7, 77, 21), (19460, 8, 94, 25), (20248, 6, 46, 19),
            (20376, 5, 92, 24), (21022, 6, 97, 25), (21042, 2, 37, 0), (21042, 4, 58, 19),
            (21056, 3, 75, 21), (21064, 1, 17, 0), (21138, 0, 33, 0), (21146, 3, 40, 19),
        ] and self.contacts == [(20405, 6, 19, 22), (20421, 5, 24, 78)],
                f'incomplete Level 6 rewards: {self.rolls} {self.contacts}')
        return dict(motion=dict(self.motion), effects=dict(self.effects), events=dict(self.events),
                    allocated={f'{kind}:{timer}': n for (kind, timer), n in self.allocated.items()},
                    rolls=self.rolls, contacts=self.contacts)
