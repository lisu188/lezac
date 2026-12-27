"""Level 4 support prediction and shared kind-3 flyer rules for Levels 4 and 5."""
from collections import Counter
import struct

from level1_fidelity import first_difference, require
from level6_flyer_motion import resolve


class RandomWords:
    """Consume only the known prefix of a tick, never seeking a matching roll."""

    def __init__(self, seed, end):
        self.seed = seed
        self.end = end

    def take(self, size, *, label='actor'):
        values = []
        for _ in range(size):
            require(self.seed != self.end, f'short {label} RNG prefix')
            self.seed = (self.seed * 0x08088405 + 1) & 0xffffffff
            values.append(self.seed >> 16)
        return values


def prefix(seed, end, size):
    return RandomWords(seed, end).take(size, label='kind-3')


def spawn_parameters(raw, draws):
    # The file stores three base/span word pairs, then one byte pair.
    pairs = struct.unpack_from('<6H2B', raw, 12)
    require(len(draws) == 4 and all(pairs[1::2]), 'invalid recorded spawn draws or spans')
    return [(base + word % span) & mask for base, span, word, mask in
            zip(pairs[::2], pairs[1::2], draws, (0xffff, 0xffff, 0xffff, 0xff), strict=True)]


def spawn(raw, before, after, *, slot=0):
    return spawn_from_draws(raw, prefix(before['rng'], after['rng'], 4), slot)


def spawn_from_draws(raw, draws, slot):
    period, speed, radius, health = spawn_parameters(raw, draws)
    delay = raw[29]
    return dict(identity=[3, 4, slot, 1], ai=[period, speed, radius], hp=health + 1,
                position=[*struct.unpack_from('<HH', raw), 0], motion=[0, 0, 0, 0],
                animation=[49, 49, 51, delay, delay, 1, 1])


def advance_animation(previous, damage, fatal):
    cursor, start, end, counter, delay, mode, step = previous
    require((start, end, delay, mode, step) == (49, 51, 2, 1, 1),
            'unexpected kind-3 flyer animation')
    counter = (counter + 1) & 255
    if counter > delay:
        counter = 0
        cursor = start if cursor == end else cursor + 1
    # 1000:749A and 74BE. A hit changes the delay counter, not the cursor.
    if damage:
        counter = (delay - 4) & 255
    return [cursor, start, end, counter, delay, 0 if fatal else mode, step]


def check_step(raw, old, new, plane, edges, before, after, tick):
    """Check one kind-3 update, including the two recorded conversions."""
    where = f'Level 4 flyer at {tick}'
    born = old is None
    if born:
        old = spawn(raw, before, after)
    require(old['identity'] == [3, 4, 0, 1] and old['position'][2] == 0,
            f'{where}: unexpected source')
    period, speed, radius = old['ai']
    position = (*old['position'][:2], *old['motion'])
    x, y, vx, vy, _, _ = position
    clock = before['frame']
    require(clock == after['frame'] == tick - 1623 and period > 0 and speed > 0,
            f'{where}: invalid motion clock or profile')
    # No floor response, near targeting or simultaneous birth/retarget on
    # this route. Stop rather than generalize beyond the measured branches.
    require(not edges[1], f'{where}: unexpected floor contact')
    retarget = clock % period == 0
    if retarget:
        px, py = before['players'][0]['xy']
        require(not born and abs(px - x) + abs(py - y) >= radius,
                f'{where}: unexpected close target or first-tick steering')
        vx, vy = (word % (2 * speed) - speed for word in prefix(before['rng'], after['rng'], 2))
    nx, ny, dx, dy, fx, fy = resolve(position, (vx, vy), edges)

    # 1000:7439 reuses the saved pre-motion origin even across a tile row.
    center = (y // 8) * 100 + (x + 4) // 8
    interior = (plane[center + offset] for offset in (0, 1, 101, 100))
    damage = sum(2 if cell == 0x75 else int(1 <= cell <= 0x4c) for cell in interior)
    hp = old['hp'] - damage
    fatal = hp <= 0
    expected = dict(position=[nx, ny, 0], motion=[dx, dy, fx, fy], ai=old['ai'],
                    animation=advance_animation(old['animation'], damage, fatal))
    if fatal:
        expected.update(identity=[12, 2, 0, 0], raw_countdown=25)
    else:
        expected.update(identity=[3, 4, 0, 1], hp=hp)
    difference = first_difference(expected, new)
    require(difference is None, f'{where}: predicted update differs: {difference}')
    return Counter(steps=1, births=int(born), retargets=int(retarget),
                   clamps=int(edges[0] and vy < 0), hits=int(damage > 0), conversions=int(fatal))


def check_sprite(actor, native, tick, phase):
    # Kind 3 uses impact sprite 52 in either direction. A surviving hit
    # changes the displayed sprite but not the C++ death-sprite latch.
    cursor, _, _, counter, delay, _, _ = native['animation']
    retired = native['identity'][0] == 12
    hit = counter == ((delay - 4) & 255)
    expected = [52 if hit or retired else cursor, 52 if retired else 47]
    actual = [actor['animation'][1], actor['health'][6]]
    require(first_difference(expected, actual) is None,
            f'Kind-3 flyer sprite differs at {tick} {phase}')
