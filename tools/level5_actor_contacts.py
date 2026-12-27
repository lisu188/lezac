"""Derived contacts and ordered walker motion on the recorded Level 5 exit."""
from collections import Counter
import struct

from level1_fidelity import first_difference, require
from level4_flyer_motion import spawn_parameters
from level6_flyer_motion import resolve


def terrain(plane, x, y, *, width=110, height=62):
    col, row = (x + 4) // 8, y // 8
    require(len(plane) == width * height and 1 <= col < width - 2 and 1 <= row < height - 2,
            'actor outside recorded map')
    center = row * width + col

    def edge(a, b, limit=0x4c):
        return int(any(1 <= plane[center + d] <= limit for d in (a, b)))

    # 6643 and 7062 examine the same pair with different upper limits.
    flags = [edge(-width, 1 - width), edge(2 * width, 2 * width + 1, 0x52),
             edge(-1, width - 1), edge(2, width + 2)]
    cells = (plane[center + d] for d in (0, 1, width + 1, width))
    damage = sum(2 if cell == 0x75 else int(1 <= cell <= 0x4c) for cell in cells)
    return flags, edge(2 * width, 2 * width + 1), damage


def walker_step(old, shown, plane, *, level):
    x, y, hotspot = old['position']
    vx, vy = old['motion'][:2]
    speed, second, third = old['ai']
    cursor, start, end, delay_tick, delay, mode, step = old['animation']
    kind, behavior, slot, attached = old['identity']
    red = kind == 4
    if level == 5:
        require((kind, slot) == (1, 0) and speed in (260, 266), 'unexpected Level 5 walker profile')
        width, height = 110, 62
    else:
        require(level == 6 and (kind, slot) in ((1, 0), (4, 2), (1, 3)) and speed > 0,
                'unexpected Level 6 walker profile')
        width, height = 180, 64
    require(behavior == 3 and attached == 1 and hotspot == (0 if red else 6) and
            second == third == 0 and start <= cursor <= end and
            ((start, end) == (53, 55) if red else start in (43, 45) and end == start + 1) and
            (delay, mode, step) == (2, 1, 1), 'unexpected walker animation')

    # The visible sprite advances before a landing, ledge or wall resets the cursor.
    delay_tick = (delay_tick + 1) & 255
    if delay_tick > delay:
        delay_tick = 0
        shown = cursor = start if cursor == end else cursor + 1

    edges, _, damage = terrain(plane, x, y, width=width, height=height)
    _, bottom, left, right = edges
    floor = (y // 8 + 2) * width + (x + 4) // 8
    landed = bottom and vy > 0
    turn = False
    face = left or right or landed
    if landed:
        y &= ~7
        vy = 0
    elif not bottom or vy < 0:
        vy = min(2047, vy + 64)
    if bottom:
        if vx and abs(vx) != speed:
            face = True
        vx = -speed if vx < 0 else speed
        gap_left, gap_right = (not 1 <= plane[floor + offset] <= 0x52 for offset in (-1, 2))
        face = face or gap_left or gap_right
        turn = gap_left != gap_right and (gap_left if vx < 0 else gap_right)
        if turn:
            vx = -vx
    if face and vx:
        start = 53 if red else 43 if vx < 0 else 45
        cursor, end = start, start + (2 if red else 1)

    # A hit uses the velocity after reflection, not the walking pair chosen above.
    wall = (vx < 0 and left) or (vx > 0 and right)
    nx, ny, dx, dy, fx, fy = resolve((x, y, *old['motion']), (vx, vy), edges)
    hp = old['hp'] - damage
    if damage:
        delay_tick = (delay - 4) & 255
        # 1000:745B takes the first descriptor for nonpositive speed.
        shown = 56 if red else 47 if dx <= 0 else 48
    new = dict(position=[nx, ny, hotspot], motion=[dx, dy, fx, fy], ai=old['ai'],
               animation=[cursor, start, end, delay_tick, delay, int(hp > 0), step])
    if hp <= 0:
        new.update(identity=[12, 2, slot, 0], raw_countdown=25)
    else:
        new.update(identity=old['identity'], hp=hp)
    stats = Counter(steps=1, landings=int(landed), ledges=int(turn), walls=int(wall),
                    resets=int(face and vx != 0), hits=int(damage > 0), conversions=int(hp <= 0),
                    deferred=int(not damage and cursor != shown))
    return new, shown, stats, edges


def predict_walker(old, shown, plane):
    new, shown, stats, _ = walker_step(old, shown, plane, level=5)
    return new, shown, stats


def walkers(rows, sprites, *, include_fatal=False):
    # The first two walkers share all three AI words for 1,812 ticks.
    # Preserve physical order. On this route the three fatal updates end on
    # even logic ticks, so the first retained corpse sample is already at 24.
    return [[row, sprite] for row, sprite in zip(rows, sprites, strict=True)
            if row['identity'][2] == 0 and
            (row['identity'][0] == 1 or (include_fatal and row.get('raw_countdown') == 25))]


def spawn_walker(raw, draws):
    speed, second, third, health = spawn_parameters(raw, draws)
    x, y = struct.unpack_from('<HH', raw)
    require((raw[11], raw[26], raw[29]) == (1, 3, 2), 'Level 5 walker source differs')
    return (dict(identity=[1, 3, 0, 1], position=[x, y - 6, 6], motion=[0, 0, 0, 0],
                 ai=[speed, second, third], hp=health + 1, animation=[43, 43, 44, 2, 2, 1, 1]), 43)


class Walkers:
    def __init__(self):
        self.live = []
        self.stats = Counter()

    def present(self, tick, rows, sprites):
        require(first_difference(self.live, walkers(rows, sprites)) is None,
                f'{tick}: Level 5 walker carry differs')

    def spawn(self, raw, draws):
        self.live.append(spawn_walker(raw, draws))
        self.stats['births'] += 1

    def update(self, tick, plane, rows, sprites):
        expected = []
        for old, shown in self.live:
            new, shown, counts = predict_walker(old, shown, plane)
            expected.append([new, shown])
            self.stats.update(counts)
        diff = first_difference(expected, walkers(rows, sprites, include_fatal=True))
        require(diff is None, f'{tick}: Level 5 walker update differs: {diff}')
        self.live = [pair for pair in expected if pair[0]['identity'][0] == 1]

    def report(self):
        require(not self.live and dict(self.stats) == dict(
            steps=3768, births=3, resets=130, walls=51, hits=16, ledges=8, landings=6,
            conversions=3, deferred=133), f'incomplete Level 5 walker motion: {self.stats}')
        return dict(self.stats)
