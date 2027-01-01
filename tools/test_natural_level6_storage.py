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


class PlayerContacts(unittest.TestCase):
    def test_adjacent_hits_are_not_coalesced_or_charged_early(self):
        check = storage.check_player_contacts
        check(19772, 'present', (0, 0), 6)
        for tick, before in ((19772, 6), (19773, 5), (19774, 4), (20190, 3)):
            check(tick, 'after_nonplayers', (1, 0), before)
            check(tick, 'post_update', (1, 0), before - 1)
            check(tick + 1, 'present', (1, 0), before - 1)
            self.assertRaises(EvidenceError, check, tick, 'after_nonplayers', (1, 0), before - 1)
            self.assertRaises(EvidenceError, check, tick, 'post_update', (1, 0), before)
            self.assertRaises(EvidenceError, check, tick + 1, 'present', (0, 0), before - 1)
            for hits in ((0, 0), (0, 1), (2, 0), (1, 1)):
                self.assertRaises(EvidenceError, check, tick, 'post_update', hits, before - 1)
        check(19775, 'after_nonplayers', (0, 0), 3)
        self.assertRaises(EvidenceError, check, 19775, 'post_update', (1, 0), 3)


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
        mid = storage.Handoff(raw, planes, 2496025562)
        self.flight.observe(16756, 'post_update', raw, planes, 2496025562, after, handoff=mid)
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
            self.flight.advance(*args, raw, 2496025562, [after[1], after[0], *after[2:]])
        for offset in (3, 6, 14, 16, 18, 22, 25, 36, 37):
            changed = raw.copy()
            changed[76 + 38 + offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(EvidenceError):
                self.flight.advance(*args, changed, 2496025562, after)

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
        raw[114:152], raw[1240:1248] = pre[114:152], pre[1240:1248]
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
        raw[114:152], raw[1240:1248] = pre[114:152], pre[1240:1248]
        plane = bytearray(self.plane)
        plane[45*180 + 61] = 0x4d
        before = [[0, 3, 10], [8, 2, 59], [0, 2, 10], [0, 2, 10]]
        after = [[0, 3, 9], [8, 2, 58], [0, 2, 9], [0, 2, 9]]
        self.flight.advance(pre, plane, 7, before, raw, 7, after)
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
            self.flight.advance(pre, plane, 7, before, raw, 7, after)

    def test_retirement_keeps_pre_impact_spawn_image(self):
        # Tick 19340, reduced to one earlier retirement and one new walker.
        self.flight.tick = 19340
        plane = bytearray(self.plane)
        for y in range(39, 43):
            plane[180*y+98:180*y+102] = bytes([0x47]*4)
        retired = bytearray(38)
        retired[0], retired[2], retired[21] = 11, 1, 5
        pre = self.actors((retired, (0, 0, bytes(4))))
        first = [[2, 3, 1], [5, 3, 217], [0, 2, 97], [2, 2, 97]]
        last = [[1, 3, 70], [5, 3, 216], [0, 2, 96], [2, 2, 96]]
        old = bytearray(38)
        old[:5] = bytes((1, 3, 0, 1, 2))
        struct.pack_into('<H', old, 14, 468)
        old[20:29] = bytes((6, 3, 44, 44, 45, 2, 2, 1, 1))
        old[36:38] = bytes((2, 1))
        body = old.copy()
        body[0], body[2] = 12, 25
        body[21:28] = bytes((2, 46, 46, 47, 254, 2, 0))
        post = self.actors((body, (792, 328, self.flight.desc[47])))
        post[114:152] = old
        struct.pack_into('<hh4s', post, 1240, 792, 328, self.flight.desc[43])
        planes = plane + bytes(2 * CELLS)
        self.flight.observe(19340, 'present', pre, planes, 4192521089, first)
        self.flight.observe(19340, 'post_update', post, planes, 239795853, last)
        self.assertEqual(self.flight.walkers.stats['fatal_births'], 1)
        self.flight.tick = 19340
        changed = post.copy()
        changed[1244:1248] = self.flight.desc[47]
        with self.assertRaisesRegex(EvidenceError, 'inactive slot 1 '):
            self.flight.advance(pre, plane, 4192521089, first, changed, 239795853, last)
        for offset in (114, 115, 128, 150, 1240, 1244, 1247):
            changed = post.copy()
            changed[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaisesRegex(EvidenceError, 'inactive slot 1 '):
                self.flight.advance(pre, plane, 4192521089, first, changed, 239795853, last)

    def check_pass(self, tick, before, after, seed, end, *, plane=None, mid=None):
        self.flight.tick = tick
        first = [[0, 3, 10], [0, 3, 10], [0, 2, 10], [0, 2, 10]]
        last = [[0, free, 9] for _, free, _ in first]
        tiles = self.plane if plane is None else plane
        if mid is None:
            mid = storage.Handoff(after, tiles + bytes(2 * CELLS), end)
        self.flight.advance(before, tiles, seed, first, after, end, last, mid)

    @staticmethod
    def fragments(x, y, velocities, sprite):
        rows = []
        for vx, vy in velocities:
            part = bytearray(38)
            part[0], part[2] = 11, 14
            part[21:29] = bytes((5, 70, 69, 79, 0, 2, 2, 1))
            struct.pack_into('<hhHH', part, 6, vx, vy, vx % 256, vy % 256)
            rows.append((part, (x + vx // 256, y + vy // 256, sprite)))
        return rows

    def test_two_rewards_consume_six_words_each(self):
        # Reduced tick 21042: two falling corpses, rolls 37 and 58.
        desc = self.flight.desc
        rows = []
        for x, y, fx, fy, sprite in ((473, 378, 216, 185, 49), (477, 338, 82, 62, 47)):
            body = bytearray(38)
            body[0], body[2], body[37] = 12, 1, 4
            body[20:29] = bytes((6, 2, 44, 44, 45, 254, 2, 0, 1))
            struct.pack_into('<hhHH', body, 6, 0, 2047, fx, fy)
            rows.append((body, (x, y, desc[sprite])))
        before = self.actors(*rows)
        fade, present = (row for row, _ in rows)
        fade[0], fade[2] = 0, 18
        fade[20:29] = bytes((0, 5, 69, 69, 79, 2, 2, 1, 1))
        struct.pack_into('<hhHH', fade, 6, 0, 0, 216, 184)
        present[0], present[2], present[20] = 19, 100, 4
        struct.pack_into('<hhHH', present, 6, 0, 1847, 82, 61)
        parts = self.fragments(473, 386, [(75, -19), (103, -176)], desc[69])
        parts += self.fragments(477, 346, [(130, -300), (21, -79)], desc[69])
        after = self.actors((fade, (473, 386, desc[68])), (present, (477, 346, desc[61])), *parts)
        args = 21042, before, after, 3576765308, 1744692432
        self.check_pass(*args)
        self.assertEqual(self.flight.timers.rolls, [(21042, 0, 37, 0), (21042, 1, 58, 19)])
        mid = storage.Handoff(after, bytes(3 * CELLS), args[-1])
        for offset in (78, 114, 116, 122, 158, 196, 234, 272, 1278, 1215, 1471, -3, -4):
            changed = after.copy()
            changed[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(EvidenceError):
                self.check_pass(*args, mid=mid._replace(raw=changed))
        with self.assertRaisesRegex(EvidenceError, 'RNG'):
            self.check_pass(*args, mid=mid._replace(seed=args[-1] ^ 1))
        with self.assertRaisesRegex(EvidenceError, 'short actor RNG'):
            self.check_pass(*args[:-1], 3704368798)

    def test_collection_applies_gravity_before_replacing_hotspot(self):
        desc = self.flight.desc
        # The first contact is only one pixel inside the horizontal limit.
        for tick, kind, timer, x, player, fx, fy, seed, end, speed, fraction, sprite in (
            (20405, 19, 22, 551, (560, 423), 104, 64, 3653712617, 445401742, -136, 184, 88),
            (20421, 24, 78, 502, (509, 416), 107, 219, 320511908, 922070581, -236, 239, 86),
        ):
            item = bytearray(38)
            item[0], item[2] = kind, timer
            height = 16 - desc[42+kind][1]
            item[20:29] = bytes((height, 2, 54, 54, 56, 254, 2, 0, 1))
            struct.pack_into('<HH', item, 10, fx, fy)
            picture = x, 416 + height, desc[42+kind]
            before = self.actors((item, picture), player=player)
            score = item.copy()
            score[0], score[2], score[20], score[21] = 11, 26, 10, 5
            struct.pack_into('<hhHH', score, 6, 0, speed, fx, fraction)
            after = self.actors((score, (x, 425, desc[sprite-1])), player=player)
            self.check_pass(tick, before, after, seed, end)
            for outside in ((x+10, 416), (x, 406)):
                wrong = self.actors((item, picture), player=outside)
                with self.subTest(tick=tick, player=outside), self.assertRaises(EvidenceError):
                    self.check_pass(tick, wrong, after, seed, end)
            for offset in (76, 78, 84, 86, 88, 96, 97, 1234, 1239):
                bad = after.copy()
                bad[offset] ^= 1
                with self.subTest(tick=tick, offset=offset), self.assertRaises(EvidenceError):
                    self.check_pass(tick, before, bad, seed, end)

    def test_large_bomb_and_immediate_fragments(self):
        desc = self.flight.desc
        bomb = bytearray(38)
        bomb[0], bomb[2], bomb[21], bomb[28] = 16, 1, 2, 1
        struct.pack_into('<HH', bomb, 10, 210, 36)
        before = self.actors((bomb, (420, 416, desc[60])))
        plane = bytearray(self.plane)
        plane[54*180 + 53] = 1
        bomb[0], bomb[2] = 0, 18
        bomb[21:29] = bytes((5, 69, 69, 79, 2, 2, 1, 1))
        velocities = [(-20, -126), (87, -115), (-76, 0), (133, 183), (-74, -6)]
        parts = self.fragments(420, 416, velocities, desc[69])
        after = self.actors((bomb, (420, 416, desc[68])), *parts)
        self.check_pass(20958, before, after, 882111000, 3361627670, plane=plane)
        for offset in (98, 1239, 76+5*38+8, 1232+5*8+2):
            changed = after.copy()
            changed[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(EvidenceError):
                self.check_pass(20958, before, changed, 882111000, 3361627670, plane=plane)

    def test_player_allocations_follow_actor_handoff(self):
        # One example of each recorded constructor, reduced to slot zero.
        desc = self.flight.desc
        for tick, pos, speed, kind, timer, velocity, point, sprite, animation in (
            (16589, (1184, 432), (-1071, 0), 10, 12, (0, -147), (1182, 442), 88, (10, 5, 0, 0, 0, 0, 0, 0, 1)),
            (16803, (463, 436), (-528, -2000), 11, 5, (0, -200), (467, 445), 91, (6, 5, 78, 74, 79, 0, 2, 0, 1)),
            (18252, (752, 227), (506, -308), 13, 20, (759, -808), (752, 227), 58, (8, 2, 0, 0, 0, 0, 0, 0, 1)),
            (18314, (700, 232), (0, 0), 11, 8, (0, 0), (848, 328), 74, (0, 5, 74, 74, 79, 2, 2, 1, 1)),
            (20559, (381, 410), (192, -720), 16, 200, (288, -1220), (381, 410), 61, (0, 2, 0, 0, 0, 0, 0, 0, 1)),
        ):
            before = self.actors(player=pos)
            row = bytearray([0x5a]*38)
            row[22:29] = bytes((78, 74, 79, 0, 2, 1, 1))
            before[76:114] = row
            row[0], row[2] = kind, timer
            row[20:29] = bytes(animation)
            struct.pack_into('<hhHH', row, 6, *velocity, 0, 0)
            after = self.actors((row, (*point, desc[sprite-1])))
            struct.pack_into('<hh', after, 6, *speed)
            mid = storage.Handoff(before, bytes(3 * CELLS), 7)
            self.check_pass(tick, before, after, 7, 7, mid=mid)
            for offset in (78, 79, 82, 86, 90, 96, 98, 103, 105, 113, 1239):
                bad = after.copy()
                bad[offset] ^= 0x40
                with self.subTest(tick=tick, offset=offset), self.assertRaisesRegex(EvidenceError, 'allocation'):
                    self.check_pass(tick, before, bad, 7, 7, mid=mid)
            early = before.copy()
            early[76:114] = after[76:114]
            with self.subTest(tick=tick), self.assertRaisesRegex(EvidenceError, 'actor pass differs'):
                self.check_pass(tick, before, after, 7, 7, mid=mid._replace(raw=early))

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
        fade = bytearray(38)
        fade[2] = 18
        fade[21:29] = bytes((5, 69, 69, 79, 2, 2, 1, 1))
        plane = bytearray(self.plane)
        plane[56*180 + 78] = 1
        rows = [(fade, (622, 432, self.flight.desc[68])), (new, (479, 349, self.flight.desc[55]))]
        rows += self.fragments(622, 432, [(142, -69), (145, 234)], self.flight.desc[69])
        after = self.actors(*rows)
        first = [[0, 3, 159], [4, 2, 39], [0, 2, 115], [2, 2, 115]]
        last = [[0, 3, 158], [4, 2, 38], [0, 2, 114], [2, 2, 114]]

        def check(pre, post):
            self.flight.advance(pre, plane, 972940174, first, post, 2904798785, last)

        check(before, after)
        self.assertEqual(self.flight.stats['bursts'], 1)
        for slot in (0, 1, 2, 3):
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
