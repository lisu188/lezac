"""Exercise both overlaps in the Level 6 campaign comparison."""
from contextlib import ExitStack
from pathlib import Path
import struct
import unittest
from unittest.mock import patch

from level1_fidelity import EvidenceError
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


class FlightTest(unittest.TestCase):
    def setUp(self):
        self.flight = storage.Flight((storage.entry.ROOT / 'BOMOMIMK.SPR').read_bytes())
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
        rows = []
        for source, kind in enumerate((1, 4, 4, 1), 1):
            actor = bytearray(38)
            actor[0], actor[21], actor[37] = kind, 3, source
            if source == 2:
                actor[3:5] = bytes((13, 13))
                struct.pack_into('<3H', actor, 14, 18, 352, 100)
                actor[21:29] = bytes((4, 55, 54, 56, 0, 2, 1, 1))
                actor[36] = 7
            rows.append((actor, (488, 344, self.flight.desc[54])))
        raw = self.actors(*rows)
        args = self.actors(player=(610, 377)), self.plane, 1902809706, before
        self.flight.advance(*args, raw, 2496025562, after)
        self.assertEqual(self.flight.cache, {(18, 352, 100): ([0]*4, 5)})
        with self.assertRaises(EvidenceError):
            self.flight.advance(*args, raw, 2496025562, [after[1], after[0], *after[2:]])
        for offset in (3, 6, 14, 16, 18, 22, 25, 36, 37):
            changed = raw.copy()
            changed[76 + 38 + offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(EvidenceError):
                self.flight.advance(*args, changed, 2496025562, after)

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
        self.flight.advance(pre, plane, 7, before, raw, 7, after)
        self.assertEqual(self.flight.stats['shifted'], 1)
        self.assertEqual(self.flight.stats['platforms'], 1)
        actor = dict(order=4, identity=[4, 4, 1, 1], position=[488, 344, 0], motion=[0, 48, 0, 48],
                     ai=[18, 352, 100, 0], animation=[54, 54, 53, 55, 2, 1, 1, 2],
                     edges=[0, 1, 0, 0], health=[8, 1, 0, 3, 0, 0, 47])

        def check(monsters):
            state = dict(logic_tick=13605, monsters=monsters)
            self.flight.check_typed(state, 16758, 'post_update', raw, [(4, 4)])

        check([actor])
        for bad in ([], [actor, actor], [dict(actor, order=6)]):
            with self.assertRaises(EvidenceError):
                check(bad)
        for key in ('identity', 'position', 'motion', 'ai', 'animation', 'edges', 'health'):
            for i in range(len(actor[key])):
                changed = actor[key].copy()
                changed[i] ^= 1
                with self.subTest(key=key, index=i), self.assertRaises(EvidenceError):
                    check([dict(actor, **{key: changed})])
        pre[78] = 2
        with self.assertRaises(EvidenceError):
            self.flight.advance(pre, plane, 7, before, raw, 7, after)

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
            self.flight.advance(pre, self.plane, 972940174, first, post, 2904798785, last)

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
