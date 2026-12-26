"""Controls for the ordered timer and transient pass on the Level 5 exit."""
from collections import Counter
import struct
import unittest

from level1_fidelity import EvidenceError
import level5_timed_motion as timers
from natural_level5_entry import ROOT


def put(raw, slot, kind, timer, motion, animation, image, fill=0):
    row = bytearray([fill] * 38)
    row[:3] = bytes((kind, slot + 2, timer))
    struct.pack_into('<hhHH', row, 6, *motion)
    row[20:29] = bytes(animation)
    raw[76 + 38 * slot:114 + 38 * slot] = row
    struct.pack_into('<hhBBH', raw, 1232 + 8 * slot, *image)


def double_retirement():
    # Synthetic small bomb and two expiring effects. Free slots 3 and 4
    # retain different bytes from previous occupants.
    before = bytearray(1612)
    before[-4:-2] = bytes((3, 5))
    put(before, 0, 13, 1, (0, -64, 0, 0), (8, 2, 0, 0, 0, 0, 0, 0, 1),
        (100, 100, 8, 8, 0x36fc))
    for slot in (1, 2):
        put(before, slot, 11, 1, (0, 0, 0, 0), (0, 5, 74, 74, 79, 0, 2, 1, 1),
            (0, 0, 16, 16, 0x437d))
    before[190:228] = bytes([0xa5] * 38)
    before[228:266] = bytes([0x5a] * 38)
    after = before.copy()
    put(after, 0, 0, 18, (0, 0, 0, 0), (0, 5, 69, 69, 79, 2, 2, 1, 1),
        (100, 100, 16, 16, 0x3e7d))
    # Seed 0x1234 gives words 15107, 18790, 26377, 64775. Each live
    # fragment moves immediately; the inactive copies have not yet moved.
    first = (0, 5, 70, 69, 79, 0, 2, 2, 1)
    put(after, 1, 11, 14, (-193, -110, 63, 146), first, (99, 99, 16, 16, 0x3f7d), 0xa5)
    put(after, 2, 11, 14, (277, 275, 21, 19), first, (101, 101, 16, 16, 0x3f7d), 0x5a)
    for slot in (3, 4):
        put(after, slot, 11, 15, (277, 275, 0, 0), (0, 5, 69, 69, 79, 2, 2, 2, 1),
            (100, 100, 16, 16, 0x0c00), 0x5a)
    return bytes(before), bytes(after)


class TimedActorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sprites = (ROOT / 'BOMOMIMK.SPR').read_bytes()

    def compare(self, before, after, end=0xfd070990):
        check = timers.TimedActors(self.sprites)
        check.tick = 12272
        check.observe(12272, 'present', before, bytes(6820), dict(frame=9849, rng=0x1234))
        check.observe(12272, 'post_update', after, bytes(6820), dict(frame=9849, rng=end))
        return check

    def test_fragment_creation_precedes_two_removals(self):
        before, after = double_retirement()
        check = self.compare(before, after)
        self.assertEqual(check.events['particles'], 2)
        self.assertEqual(check.effects[11, 1]['expired'], 2)
        self.assertEqual(check.effects[11, 2]['advances'], 2)
        self.assertEqual(check.events['inactive'], 27)
        with self.assertRaisesRegex(EvidenceError, 'short'):
            self.compare(before, after, end=0x67097f83)
        for offset in (76, 77, 78, 114 + 6, 152 + 12, 190 + 5, 228 + 2, 1232 + 6,
                       1240, 1248 + 4, 1256 + 6, 1264 + 7, 1471, 1608, 1609):
            damaged = bytearray(after)
            damaged[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(EvidenceError):
                self.compare(before, bytes(damaged))

    def test_order_and_carry(self):
        before, after = double_retirement()
        check = self.compare(before, after)
        step = dict(frame=9850, rng=0xfd070990)
        for tick, phase, data in ((12273, 'post_update', after), (12274, 'present', after),
                                  (12273, 'present', before)):
            with self.subTest(tick=tick, phase=phase), self.assertRaises(EvidenceError):
                check.observe(tick, phase, data, bytes(6820), step)
        check.observe(12273, 'present', after, bytes(6820), step)
        with self.assertRaises(EvidenceError):
            check.observe(12273, 'present', after, bytes(6820), step)
        with self.assertRaises(EvidenceError):
            check.report()

    def test_right_edge_and_one_cell_probes(self):
        plane = bytearray(6820)
        center = 53 * 110 + 108
        for slot, limit in enumerate((0x4c, 0x52, 0x4c, 0x4c)):
            address = center + (0, 220, 109, 111)[slot]
            for tile in (0, 1, limit, limit + 1):
                plane[address] = tile
                expected = [0] * 4
                expected[slot] = int(1 <= tile <= limit)
                self.assertEqual(timers.small_edges(plane, 865, 428), expected)
            plane[address] = 0
        with self.assertRaises(EvidenceError):
            timers.small_edges(plane, 868, 428)

    def test_throw_before_reflection(self):
        before = bytearray(1612)
        plane = bytearray(6820)
        plane[50 * 110 + 33 + 2] = 1
        struct.pack_into('<hh', before, 1216, 261, 402)
        struct.pack_into('<hh', before, 6, 808, 192)
        after = before.copy()
        struct.pack_into('<hh', after, 6, -404, 256)
        desc = timers.TimedActors(self.sprites).desc
        motion, image = timers.launch(before, after, plane, 14, desc)
        self.assertEqual(struct.unpack('<hhHH', motion), (1212, -244, 0, 0))
        self.assertEqual(struct.unpack('<hhBBH', image), (261, 402, 13, 13, 0x373c))
        after[6] ^= 1
        with self.assertRaisesRegex(EvidenceError, 'reflection'):
            timers.launch(before, after, plane, 14, desc)

    def test_sprite_offset_only_and_ping_pong(self):
        desc = timers.TimedActors(self.sprites).desc
        row = bytearray(38)
        row[0], row[2] = 11, 5
        row[20:29] = bytes((11, 5, 78, 69, 79, 2, 2, 2, 1))
        shown = bytearray(struct.pack('<hhBBH', 15, 17, 2, 5, 0x477d))
        stats = Counter()
        self.assertTrue(timers.transient_step(row, shown, 100, desc, stats))
        self.assertEqual(tuple(row[20:29]), (11, 5, 79, 69, 79, 0, 2, 2, 255))
        self.assertEqual(struct.unpack('<hhBBH', shown), (15, 17, 2, 5, 0x487d))
        self.assertEqual(stats['reverse'], 1)

    def test_drop_thresholds_and_carried_bytes(self):
        self.assertEqual(Counter(map(timers.reward, range(100))),
                         {0: 40, 19: 26, 20: 6, 21: 7, 22: 5, 23: 6, 24: 4, 25: 6})
        desc = timers.TimedActors(self.sprites).desc
        row = bytearray([0xcc] * 38)
        row[0], row[21] = 12, 2
        struct.pack_into('<hhHH', row, 6, 32, -32768, 51, 239)
        image = bytearray(8)
        timers.convert(row, image, 20, desc)
        self.assertEqual((row[0], row[2], row[20], row[27]), (20, 100, 6, 0))
        self.assertEqual(struct.unpack_from('<hhHH', row, 6), (32, 32568, 51, 239))
        self.assertEqual(image[4:], bytes.fromhex('100a5d3a'))
        self.assertEqual(row[29:], bytes([0xcc] * 9))


if __name__ == '__main__':
    unittest.main()
