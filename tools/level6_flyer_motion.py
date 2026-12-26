"""Characterize the captured Level 6 behavior-4 steps, without C++ inputs."""
from collections import Counter
import math
import struct

from level1_fidelity import require
from level6_monster_projection import original_rows


def flyers(ds):
    # AI triples distinguish the eight profiles on this route, not in general.
    rows = {}
    for actor in original_rows(ds):
        if actor[1] != 4:
            continue
        key = actor[10:13]
        require(actor[:4] == (4, 4, 2, 0) and key not in rows and all(key),
                'ambiguous Level 6 flyer profile')
        rows[key] = actor[4:10]
    return rows


def frame_draws(before, after):
    seed, end = (struct.unpack_from('<I', ds, 0x1afe)[0] for ds in (before, after))
    words = []
    while seed != end:
        require(len(words) < 65536, 'no bounded Level 6 RNG stream')
        seed = (seed * 0x08088405 + 1) & 0xffffffff
        words.append(seed >> 16)
    return words


def homing(dx, dy, speed):
    # An independent check for the observed Level 5 and 6 vectors only. An integer
    # norm is NOT equivalent to Pascal Real48 rounding for arbitrary inputs.
    square = dx*dx + dy*dy
    require(square > 0, 'unexpected coincident flyer target')

    def axis(value):
        magnitude = math.isqrt((value*speed)**2 // square)
        return -magnitude if value < 0 else magnitude

    return axis(dx), axis(dy)


def resolve(position, velocity, edges):
    x, y, _, _, fx, fy = position
    vx, vy = velocity
    top, _, left, right = edges
    if top and vy < 0:
        vy = 1
    if left and right:
        vx = 0
    elif (left and vx < 0) or (right and vx > 0):
        vx = -(vx // 2) if vx > 0 else (-vx) // 2
        x += -1 if vx < 0 else 1
    ix, fx = divmod(fx + vx, 256)
    iy, fy = divmod(fy + vy, 256)
    return x + ix, y + iy, vx, vy, fx, fy


def contacts(plane, x, y):
    col, row = (x + 4) // 8, y // 8
    require(1 <= col < 178 and 1 <= row < 62, 'flyer edge scan left the captured map')
    start = row * 180 + col

    def solid(i, j):
        return any(1 <= plane[start + offset] <= 0x4c for offset in (i, j))

    return solid(-180, -179), solid(360, 361), solid(-1, 179), solid(2, 182)


def random_pair(draws, start, speed, position, edges, expected):
    # Other systems draw during this update too. Require one unique consecutive
    # pair in the full interval and no reuse or reordering.
    values = [word % (2 * speed) - speed for word in draws]
    matches = [(index, pair) for index, pair in enumerate(zip(values, values[1:]))
               if resolve(position, pair, edges) == expected]
    require(len(matches) == 1 and matches[0][0] >= start, 'ambiguous or reordered flyer draws')
    return matches[0]


def check_update(before, after, plane):
    """Match survivors and fresh spawns only; retired actors have no endpoint."""
    original = flyers(before)
    clock = struct.unpack_from('<H', before, 0x78c2)[0]
    px, py = struct.unpack_from('<hh', before, 0xc21e)
    draws = frame_draws(before, after)
    counts = Counter(draws=len(draws))
    next_draw = 0
    for key, expected in flyers(after).items():
        period, speed, radius = key
        if key in original:
            position = original[key]
        else:
            # Source 2, second 30-byte spawner record, before its first update.
            position = (*struct.unpack_from('<hh', before, 0x74c6 + 30), 0, 0, 0, 0)
            counts['starts'] += 1
        x, y, vx, vy, _, _ = position
        edges = contacts(plane, x, y)
        if clock % period:
            if edges[1]:
                if edges[0]:
                    vy = 0
                elif vy > 0:
                    vy = -(vy // 2)
            counts['off_gate'] += 1
        elif abs(px - x) + abs(py - y) < radius:
            vx, vy = homing(px - x, py - y, speed)
            counts['homing'] += 1
        else:
            index, (vx, vy) = random_pair(draws, next_draw, speed, position, edges, expected)
            next_draw = index + 2
            counts['random'] += 1
            counts['random_contact'] += (vx, vy) != expected[2:4]
        require(resolve(position, (vx, vy), edges) == expected, f'flyer motion differs: {clock} {key}')
    return counts
