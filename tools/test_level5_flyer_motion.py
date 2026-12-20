"""Small controls for the west-route DOS projection and motion prediction."""
import hashlib
import unittest

from level1_fidelity import EvidenceError
from level4_flyer_motion import prefix, spawn
import level5_flyer_motion as flight
import natural_level5_turnback as west


def actor(position, motion, ai, cursor=50, counter=1, hp=3):
    return dict(identity=[3, 4, 1, 1], position=[*position, 0], motion=motion,
                animation=[cursor, 49, 51, counter, 2, 1, 1], ai=ai, hp=hp)


class WestFlightTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = west.reference(west.WEST)

    def inputs(self, tick, count):
        sample = self.rows[tick - west.entry.FIRST]
        return sample['present'], prefix(sample['present']['rng'], sample['post_update']['rng'], count)

    def test_solid_and_platform_share_flags_not_bounce(self):
        old = actor((505, 96), [116, 161, 130, 19], [13, 240, 63])
        frame, words = self.inputs(13014, 0)
        floor = (96 // 8 + 2) * 110 + (505 + 4) // 8
        plane = bytearray(110 * 62)
        for tiles, bounce in [((4, 81), 1), ((0, 76), 1), ((1, 0), 1), ((81, 81), 0), ((77, 82), 0)]:
            with self.subTest(tiles=tiles):
                plane[floor:floor + 2] = bytes(tiles)
                new, (edges, _), stats = flight.predict(old, plane, frame, words)
                self.assertEqual(edges, [0, 1, 0, 0])
                self.assertEqual(stats['bounces'], bounce)
                self.assertEqual(new['motion'], [116, -80, 246, 195] if bounce else [116, 161, 246, 180])
                self.assertEqual(new['position'], [505, 95 if bounce else 96, 0])

    def test_steering_runs_after_reflection(self):
        old = actor((506, 99), [-181, -87, 147, 10], [13, 240, 63])
        frame, words = self.inputs(13122, 2)
        plane = bytearray(110 * 62)
        plane[14 * 110 + 63] = 4
        new, _, _ = flight.predict(old, plane, frame, words)
        self.assertEqual(new['motion'], [-169, 149, 234, 159])
        self.assertEqual(new['position'], [505, 99, 0])
        self.assertEqual(words, [])

    def test_same_source_steers_in_actor_order(self):
        a = actor((493, 73), [-201, -134, 26, 181], [13, 240, 63], counter=2)
        b = actor((463, 106), [-136, -106, 30, 208], [14, 277, 108], 51, 0, 4)
        frame, words = self.inputs(12979, 4)
        plane = bytes(110 * 62)
        expected = [[120, 200, 146, 125], [-233, 247, 53, 199]]
        self.assertEqual([flight.predict(m, plane, frame, words)[0]['motion'] for m in (a, b)], expected)
        self.assertEqual(words, [])
        with self.assertRaisesRegex(EvidenceError, 'short west steering'):
            flight.predict(b, plane, frame, words)
        with self.assertRaisesRegex(EvidenceError, 'ambiguous'):
            flight.index_flyers([a, b, a])

    def test_replacement_is_born_before_animation(self):
        row = self.rows[13454 - west.entry.FIRST]
        raw = flight.WestFlight().raw[1]
        new = spawn(raw, row['present'], row['post_update'], slot=1)
        self.assertEqual(new['identity'], [3, 4, 1, 1])
        self.assertEqual(new['ai'], [15, 416, 100])
        moved, _, stats = flight.predict(new, bytes(110 * 62), row['present'], [])
        self.assertEqual(moved['animation'], [50, 49, 51, 0, 2, 1, 1])
        self.assertEqual(moved['position'], [480, 72, 0])
        self.assertEqual((stats['retargets'], moved['hp']), (0, 5))
        with self.assertRaisesRegex(EvidenceError, 'short kind-3 RNG'):
            spawn(raw, row['present'], row['present'], slot=1)

    def test_reference_binds_order_sprite_and_source(self):
        ds = bytearray(65536)
        ds[0x79a6], ds[0x208d] = 3, 2
        for n in range(2):
            pos = 0x1bd4 + 38 * n
            ds[pos:pos + 2] = bytes([3, 2 + n])
            ds[pos + 21], ds[pos + 37] = 4, 2 + n
            ds[pos + 22:pos + 29] = bytes([50, 50, 52, 0, 2, 1, 1])
            ds[0xc222 + 8*(2 + n)] = ds[0xc322 + 4*(50 + n)] = n + 1

        def original(data):
            digest = hashlib.sha256()
            flight.original_sample(digest, 12961, 'present', data, dict(xy=[0, 0], rng=0))
            return digest.digest()

        baseline = original(ds)
        for offset in (0x74c6 + 30 + 9, 0x74c6 + 30 + 10, 0x74c6 + 30 + 27, 0x1bd4 + 6, 0x1bd4 + 36):
            changed = ds.copy()
            changed[offset] ^= 1
            self.assertNotEqual(baseline, original(changed))
        changed = ds.copy()
        changed[0xc222 + 16] = 2
        self.assertNotEqual(baseline, original(changed))
        changed = ds.copy()
        changed[0x1bd4:0x1bd4 + 76] = ds[0x1bd4 + 38:0x1bd4 + 76] + ds[0x1bd4:0x1bd4 + 38]
        self.assertNotEqual(baseline, original(changed))
        ds[0xc322 + 4*52] = 1
        with self.assertRaisesRegex(EvidenceError, 'ambiguous west sprite'):
            original(ds)

    def test_incomplete_stream_cannot_pass(self):
        probe = flight.WestFlight()
        with self.assertRaisesRegex(EvidenceError, 'out of order'):
            probe.observe({}, dict(tick=flight.FIRST, phase='post_update'))
        with self.assertRaisesRegex(EvidenceError, 'incomplete'):
            probe.report()


if __name__ == '__main__':
    unittest.main()
