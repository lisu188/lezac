"""Exercise continuous Level 6 joins, ordered enemies and map contacts."""
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
import struct
import unittest
from unittest.mock import patch

from level1_fidelity import EvidenceError
from level6_campaign_pickups import CELLS, check_pickups
from level6_campaign_walkers import Walker
import natural_level6_storage as storage


class Joins(unittest.TestCase):
    def replay(self, change=None):
        def samples(part, *, first, last, level, clear, route_sha):
            self.assertEqual((part.name, level, clear), (str(first), 6, last))
            self.assertIn(storage.Span(first, last, route_sha), storage.SPANS)
            for tick in (first, last):
                for phase in ('input', 'present', 'after_nonplayers', 'post_update'):
                    row = dict(tick=tick, phase=phase, events=[], frame=f'{tick}.ppm')
                    raw, orders = b'actor', [(4, 1), (7, 4)]
                    if change and (tick, phase) == change[:2]:
                        target = change[2]
                        if target == 'absent' or (target == 'missing' and tick == first):
                            continue
                        if tick == first:
                            if target == 'orders':
                                orders.reverse()
                            elif target == 'actor':
                                raw += b'x'
                            elif target == 'event':
                                row['events'].append(dict(key='x', action='down'))
                            elif target == 'pixels':
                                row['frame'] = 'other.ppm'
                    yield row, raw, orders

        with ExitStack() as context:
            for module, name, value in (
                    (storage.entry, 'entry_reference', lambda: {'score_reels': []}),
                    (storage.flash.entry, 'original', lambda: {'fifth_reel': []}),
                    (storage.entry, 'check_reels', lambda *args, **kwargs: None),
                    (storage, 'campaign_rows', samples),
                    (storage, 'safe_file', lambda _folder, name: name),
                    (storage, 'read_ppm', lambda name: name.encode('ascii'))):
                context.enter_context(patch.object(module, name, value))
            return list(storage.joined_rows(Path('test')))

    def test_overlap_counted_once(self):
        rows = self.replay()
        ticks = [row['tick'] for row, *_ in rows]
        self.assertEqual(ticks, [16501]*4 + [18100]*4 + [19952]*4 + [21389]*4)

    def test_reject_different_boundaries(self):
        for tick in (18100, 19952):
            for phase in ('input', 'present', 'after_nonplayers', 'post_update'):
                targets = ['actor', 'orders', 'event', 'absent', 'missing']
                if phase == 'present':
                    targets.append('pixels')
                for target in targets:
                    with self.subTest(tick=tick, phase=phase, target=target), self.assertRaises(EvidenceError):
                        self.replay((tick, phase, target))


class Pickups(unittest.TestCase):
    @staticmethod
    def map_with(*items):
        planes = bytearray(3 * CELLS)
        for cell, glyph, word in items:
            planes[cell] = glyph
            struct.pack_into('<H', planes, CELLS + 2 * cell, word)
        return planes

    def test_consumed_at_actor_pass_not_later(self):
        # Tick 17265: the biased x column is 68, not 67.
        before = self.map_with((9067, 109, 16505))
        positions = [(4, (540, 405))]
        empty = self.map_with()
        later = self.map_with((8339, 71, 49399))
        counts = Counter()
        check_pickups(17265, positions, before, later, empty, counts)
        self.assertEqual(counts, dict(probes=2, repeated=0, first=1, flyer=1))
        for cell, glyph, word in ((9067, 109, 16505), (9067, 109, 0), (9067, 0, 16505),
                                  (9067, 0, 1), (9067, 0, 256), (8339, 71, 49399)):
            changed = self.map_with((cell, glyph, word))
            with self.subTest(cell=cell, glyph=glyph, word=word), self.assertRaisesRegex(EvidenceError, 'actor-pass'):
                check_pickups(17265, positions, before, empty, changed, Counter())
            if cell == 9067:
                with self.assertRaisesRegex(EvidenceError, 'pickup result'):
                    check_pickups(17265, positions, before, changed, empty, Counter())

    def test_second_cell_never_seeds_above(self):
        # Tick 20920: the above word stays 86 even though it is unflagged.
        above = (9965, 78, 86)
        old = self.map_with(above, (10145, 105, 16522))
        expected = self.map_with(above)
        counts = Counter()
        check_pickups(20920, [(4, (523, 441))], old, expected, expected, counts)
        self.assertEqual(counts, dict(probes=2, repeated=0, second=1, second_above=1, flyer=1))
        with self.assertRaisesRegex(EvidenceError, 'actor-pass'):
            check_pickups(20920, [(4, (523, 441))], old, expected, self.map_with(), Counter())
        with self.assertRaisesRegex(EvidenceError, 'seed above'):
            check_pickups(20920, [(4, (528, 448))], old, expected, expected, Counter())

    def test_repeated_hits_and_flagged_word(self):
        # Synthetic boundary cases; the recorded pickups all have clear high bits.
        positions = [(3, (540, 405)), (4, (540, 405))]
        before = self.map_with((9067, 0x67, 0x7fff), (9248, 0x72, 0x8000))
        after = self.map_with((9248, 0xff, 0x8000))
        counts = Counter()
        check_pickups(1, positions, before, after, after, counts)
        self.assertEqual(counts, dict(probes=4, repeated=2, first=1, second=1, flagged=1, walker=2))
        for low, high in ((0x66, 0x73), (0, 0xff)):
            untouched = self.map_with((9067, low, 1), (9248, high, 1))
            check_pickups(1, positions, untouched, untouched, untouched, Counter())

    def test_extent_and_bad_coordinates(self):
        empty = self.map_with()
        for x, y in ((-8, 8), (0, 0), (12, -1), (1440, 100), (100, 512)):
            with self.subTest(x=x, y=y), self.assertRaises(EvidenceError):
                check_pickups(1, [(4, (x, y))], empty, empty, empty, Counter())
        with self.assertRaises(EvidenceError):
            check_pickups(1, [], empty, empty[:-1], empty, Counter())
        with self.assertRaises(EvidenceError):
            check_pickups(1, [], empty, empty, empty[:-1], Counter())


class FlightTest(unittest.TestCase):
    def setUp(self):
        self.flight = storage.Motion((storage.entry.ROOT / 'BOMOMIMK.SPR').read_bytes())
        self.plane = bytes(180 * 64)

    @staticmethod
    def actors(*rows, player=(666, 424)):
        raw = bytearray(1612)
        raw[-4:-2] = bytes((len(rows), len(rows) + 2))
        struct.pack_into('<hh', raw, 1216, *player)
        for i, (row, shown) in enumerate(rows):
            offset = 76 + 38 * i
            raw[offset:offset+38] = row
            raw[offset+1] = i + 2
            struct.pack_into('<hh4s', raw, 1232 + 8*i, *shown)
        return raw

    def test_four_spawns_before_steering(self):
        self.flight.tick = 16756
        before = [[6, 3, 1], [9, 3, 1], [2, 2, 1], [4, 2, 1]]
        after = [[5, 2, 70], [8, 2, 60], [1, 1, 60], [3, 1, 60]]
        plane = bytearray(self.plane)
        plane[13*180 + 69:13*180 + 73] = bytes((62, 60, 61, 61))
        rows = []
        for source, (speed, hp, x, y) in enumerate(((263, 3, 792, 328), (18, 7, 488, 344),
                                                    (387, 10, 561, 88), (258, 4, 472, 184)), 1):
            actor = bytearray(38)
            actor[36:38] = bytes((hp, source))
            struct.pack_into('<H', actor, 14, speed)
            if source in (2, 3):
                actor[0] = 4
                actor[3:5] = bytes((13, 13))
                actor[21:29] = bytes((4 if source == 2 else 3, 55, 54, 56, 0, 2, 1, 1))
                if source == 2:
                    struct.pack_into('<2H', actor, 16, 352, 100)
                else:
                    struct.pack_into('<hhHH', actor, 6, 387, 0, 131, 0)
            else:
                actor[0], actor[3], actor[4] = 1, 1, 2
                actor[20:29] = bytes((6, 3, 45, 44, 45, 0, 2, 1, 1))
                struct.pack_into('<hhHH', actor, 6, 0, 64, 0, 64)
            rows.append((actor, (x, y, self.flight.desc[actor[22]-1])))
        raw = self.actors(*rows)
        args = self.actors(player=(610, 377)), plane, 1902809706, before
        planes = plane + bytes(2 * CELLS)
        self.flight.observe(16756, 'present', args[0], planes, args[2], before)
        self.flight.observe(16756, 'post_update', raw, planes, 2496025562, after, handoff=planes)
        self.assertEqual(self.flight.pickups, dict(probes=4, repeated=0))
        walkers = self.flight.walkers
        self.assertEqual(walkers.stats['births'], 3)
        for slot in (0, 2, 3):
            for start, size in ((76+38*slot, 38), (1232+8*slot, 8)):
                for offset in range(start, start+size):
                    changed = raw.copy()
                    changed[offset] ^= 1
                    with self.subTest(slot=slot, byte=offset), self.assertRaises(EvidenceError):
                        walkers.match(16757, changed)
        self.assertEqual(self.flight.cache, {(18, 352, 100): ([0]*4, 5)})
        with self.assertRaises(EvidenceError):
            self.flight.advance_flyers(*args, raw, 2496025562, [after[1], after[0], *after[2:]])
        for offset in (3, 6, 14, 16, 18, 22, 25, 36, 37):
            changed = raw.copy()
            changed[76 + 38 + offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(EvidenceError):
                self.flight.advance_flyers(*args, changed, 2496025562, after)

    def assert_typed(self, check, actor):
        check([actor])
        for bad in ([], [actor, actor], [dict(actor, order=actor['order']+1)]):
            with self.assertRaises(EvidenceError):
                check(bad)
        for key in ('identity', 'position', 'motion', 'ai', 'animation', 'edges', 'health'):
            for i in range(len(actor[key])):
                changed = actor[key].copy()
                changed[i] ^= 1
                with self.subTest(key=key, index=i), self.assertRaises(EvidenceError):
                    check([dict(actor, **{key: changed})])

    def test_stationary_fatal_spawn_uses_first_impact_sprite(self):
        # Reduced tick 19410: the first source rolls speed 263 again,
        # but the cells around the spawn have filled since tick 16756.
        self.flight.tick = 19410
        plane = bytearray(self.plane)
        for y in range(39, 43):
            plane[180*y+98:180*y+102] = bytes([0x47]*4)
        actor = bytearray(38)
        actor[0:5] = bytes((12, 2, 25, 1, 2))
        struct.pack_into('<H', actor, 14, 263)
        actor[20:29] = bytes((6, 2, 46, 46, 47, 254, 2, 0, 1))
        actor[36:38] = bytes((2, 1))
        shown = (792, 328, self.flight.desc[47])
        raw = self.actors((actor, shown))
        before = [[1, 3, 1], [5, 3, 147], [0, 2, 27], [2, 2, 27]]
        after = [[0, 3, 70], [5, 3, 146], [0, 2, 26], [2, 2, 26]]
        self.flight.observe(19410, 'present', self.actors(), plane + bytes(2 * CELLS), 2113531414, before)
        self.flight.observe(19410, 'post_update', raw, plane + bytes(2 * CELLS), 1318222930, after)
        self.assertEqual(self.flight.walkers.stats['fatal_births'], 1)
        for offset in (2, 22, 25, 27, 36):
            changed = raw.copy()
            changed[76+offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(EvidenceError):
                self.flight.walkers.match(19410, changed)
        with self.assertRaises(EvidenceError):
            self.flight.walkers.match(19410, self.actors((actor, (792, 328, self.flight.desc[48]))))
        corpse = dict(order=103, identity=[12, 2, 0, 0], position=[792, 322, 6], motion=[0]*4,
                      ai=[263, 0, 0, 0], animation=[45, 47, 45, 46, 2, 0, 1, 254],
                      edges=[1]*4, health=[0, 1, 50, 0, 1, 1, 47])

        def check(monsters):
            self.flight.check_typed(dict(logic_tick=16257, monsters=monsters), 19410, 'post_update', raw, [(103, 1)])

        self.assert_typed(check, corpse)

    def test_corpse_keeps_last_scan_while_braking_and_shifting(self):
        # Tick 20994's floor contact, with one expiring particle before it.
        self.flight.tick = 20994
        plane = bytearray(self.plane)
        plane[26*180 + 60] = 0x49
        particle, body = bytearray(38), bytearray(38)
        particle[0], particle[2], particle[21] = 11, 1, 5
        body[:5] = bytes((12, 3, 25, 1, 2))
        struct.pack_into('<hhHHH', body, 6, 129, 0, 129, 128, 258)
        body[20:29] = bytes((6, 2, 44, 44, 45, 254, 2, 0, 1))
        body[37] = 4
        shown = (473, 198, self.flight.desc[48])
        pre = self.actors((particle, (0, 0, bytes(4))), (body, shown))
        scan = [0, 1, 1, 0]
        self.flight.walkers.rows = [Walker(body.copy(), bytearray(struct.pack('<hh4s', *shown)), scan, 48)]
        before = [[0, 3, 23], [3, 3, 219], [0, 2, 235], [2, 2, 235]]
        self.flight.observe(20994, 'present', pre, plane + bytes(2 * CELLS), 7, before)
        body[2] = 24
        struct.pack_into('<hhHH', body, 6, 87, 0, 216, 128)
        raw = self.actors((body, shown))
        after = [[remaining, free, timer-1] for remaining, free, timer in before]
        self.flight.observe(20994, 'post_update', raw, self.plane + bytes(2 * CELLS), 7, after)
        self.assertEqual(self.flight.walkers.timers['braking'], 1)
        self.assertEqual(self.flight.walkers.rows[0].edges, [0, 1, 1, 0])
        for offset in (1, 2, 6, 10, 12):
            changed = raw.copy()
            changed[76+offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(EvidenceError):
                self.flight.walkers.match(20994, changed)

    def test_expiry_shifts_slot_and_platform_keeps_flag(self):
        self.flight.tick = 16758
        transient, old = bytearray(38), bytearray(38)
        transient[0], transient[2], transient[21] = 11, 1, 5
        old[0], old[36], old[37] = 4, 7, 2
        old[21:29] = bytes((4, 55, 54, 56, 1, 2, 1, 1))
        struct.pack_into('<hh5H', old, 6, 0, 48, 0, 0, 18, 352, 100)
        shown = (488, 344, self.flight.desc[54])
        pre = self.actors((transient, (0, 0, bytes(4))), (old, shown))
        new = old.copy()
        new[12], new[25] = 48, 2
        raw = self.actors((new, shown))
        plane = bytearray(self.plane)
        plane[45*180 + 61] = 0x4d
        before = [[0, 3, 10], [8, 2, 59], [0, 2, 10], [0, 2, 10]]
        after = [[0, 3, 9], [8, 2, 58], [0, 2, 9], [0, 2, 9]]
        self.flight.advance_flyers(pre, plane, 7, before, raw, 7, after)
        self.assertEqual(self.flight.stats['shifted'], 1)
        self.assertEqual(self.flight.stats['platforms'], 1)
        actor = dict(order=4, identity=[4, 4, 1, 1], position=[488, 344, 0], motion=[0, 48, 0, 48],
                     ai=[18, 352, 100, 0], animation=[54, 54, 53, 55, 2, 1, 1, 2],
                     edges=[0, 1, 0, 0], health=[8, 1, 0, 3, 0, 0, 47])

        def check(monsters):
            state = dict(logic_tick=13605, monsters=monsters)
            self.flight.check_typed(state, 16758, 'post_update', raw, [(4, 4)])

        self.assert_typed(check, actor)
        pre[78] = 2
        with self.assertRaises(EvidenceError):
            self.flight.advance_flyers(pre, plane, 7, before, raw, 7, after)

    def test_two_fragments_precede_turn(self):
        # Reduced tick 20346: retain only the two actors that consume the
        # first six words. Particle velocities are observed, not regenerated.
        self.flight.tick = 20346
        bomb, old = bytearray(38), bytearray(38)
        bomb[0], bomb[2], bomb[21] = 13, 1, 2
        old[0], old[37] = 4, 2
        old[21:29] = bytes((4, 56, 54, 56, 0, 2, 1, 1))
        struct.pack_into('<hh5H', old, 6, 183, 291, 145, 109, 11, 386, 51)
        before = self.actors((bomb, (622, 432, bytes(4))), (old, (480, 348, self.flight.desc[55])))
        new = old.copy()
        new[25] = 1
        struct.pack_into('<hhHH', new, 6, -377, 176, 24, 29)
        rows = [(bytearray(38), (622, 432, self.flight.desc[68])), (new, (479, 349, self.flight.desc[55]))]
        for vx, vy in ((142, -69), (145, 234)):
            particle = bytearray(38)
            particle[0], particle[2] = 11, 14
            particle[21:29] = bytes((5, 70, 69, 79, 0, 2, 2, 1))
            struct.pack_into('<hhHH', particle, 6, vx, vy, vx, vy % 256)
            rows.append((particle, (622, 432 + vy // 256, self.flight.desc[69])))
        after = self.actors(*rows)
        first = [[0, 3, 159], [4, 2, 39], [0, 2, 115], [2, 2, 115]]
        last = [[0, 3, 158], [4, 2, 38], [0, 2, 114], [2, 2, 114]]

        def check(pre, post):
            self.flight.advance_flyers(pre, self.plane, 972940174, first, post, 2904798785, last)

        check(before, after)
        self.assertEqual(self.flight.stats['bursts'], 1)
        for slot in (1, 2, 3):
            changed = after.copy()
            changed[76 + 38*slot + 6] ^= 1
            with self.subTest(slot=slot), self.assertRaises(EvidenceError):
                check(before, changed)
        for timer in (2, 3):
            changed = before.copy()
            changed[78] = timer
            with self.assertRaises(EvidenceError):
                check(changed, after)


if __name__ == '__main__':
    unittest.main()
