"""Exercise the contact observer, including fields omitted by the old projection."""
import copy
import hashlib
import unittest

from level1_fidelity import EvidenceError
from level4_actor_contacts import Level4Contacts, actor_key, check_cache, scan
import natural_level4_support_column as column


def keyed(actors):
    return {actor_key(m): m for m in actors}


class Level4ActorContacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {(row['index'], row['phase']): row['projection'] for row in column.fixture()[1:-1]
                    if row['section'] == 'level4'}

    def test_source_clocks_and_conversion(self):
        # Only the spawn/slot calculation is under test here. The real replay
        # binds every sampled window to its complete original plane digest.
        probe = Level4Contacts()
        probe.plane = bytes(5800)
        expected = {
            9676: [[3, 2, 1], [1, 1, 1]],
            9677: [[2, 1, 70], [0, 0, 50]],
            9727: [[2, 1, 20], [0, 0, 0]],
            9728: [[2, 1, 19], [0, 0, 255]],
            9739: [[2, 2, 8], [0, 0, 244]],
            9763: [[1, 2, 54], [0, 0, 220]],
            9817: [[0, 1, 70], [0, 0, 166]],
            11740: [[0, 1, 195], [0, 0, 35]],
        }
        for tick in range(column.ENTRY, column.LAST + 1):
            probe.tick = tick
            probe.before = keyed(self.rows[tick, 'present']['monsters'])
            after = self.rows[tick, 'post_update']
            probe.advance(keyed(after['monsters']), after['mapped']['frame'])
            if tick in expected:
                self.assertEqual(probe.spawners, expected[tick])
            if tick == 9763:
                self.assertEqual(probe.cache[0, (18, 445, 54)][1:], (2, True))
                self.assertEqual(probe.cache[0, (14, 357, 53)][1:], (8, True))
        self.assertEqual(probe.steps, {0: 2004, 1: 2064})

    def test_old_footprint_and_missed_fields(self):
        probe = Level4Contacts()
        probe.tick = 9738
        probe.before = keyed(self.rows[9738, 'present']['monsters'])
        probe.spawners = [[2, 1, 10], [0, 0, 246]]
        # Two sparse windows, in the old rows of the flyer and walker.
        plane = bytearray(5800)
        plane[2148:2152] = bytes([9] * 4)
        plane[3662:3664] = bytes([32, 32])
        probe.plane = plane
        after = self.rows[9738, 'post_update']
        probe.advance(keyed(after['monsters']), after['mapped']['frame'])
        state = dict(spawners=[[2, 1, 9], [0, 0, 245]], monsters=[
            dict(identity=[3, 4, 0, 1], ai=[18, 445, 54, 0], edges=[0, 0, 1, 1], health=[2, 1, 0, 3, 0, 0, 47]),
            dict(identity=[1, 3, 1, 1], ai=[300, 0, 0, 0], edges=[1, 0, 0, 0], health=[4, 1, 0, 0, 0, 0, 47]),
        ])
        for tick, phase in ((9738, 'post_update'), (9739, 'present')):
            def check(data):
                check_cache(data, probe.cache, probe.spawners, tick, phase)

            check(state)
            for i in range(2):
                for field, indices in (('edges', range(4)), ('health', (2, 3, 4, 5)),
                                       ('ai', (3,)), ('spawners', range(3))):
                    for j in indices:
                        changed = copy.deepcopy(state)
                        values = changed[field][i] if field == 'spawners' else changed['monsters'][i][field]
                        values[j] ^= 1
                        with self.assertRaises(EvidenceError):
                            check(changed)
            invalid = copy.deepcopy(state)
            invalid['monsters'][0]['edges'][2] = True
            with self.assertRaisesRegex(EvidenceError, 'contact flags'):
                check(invalid)

    def test_plane_and_phase(self):
        probe = Level4Contacts()
        plane = bytes(5800)
        state = dict(spawners=[[3, 2, 0], [1, 1, 0]], monsters=[], tiles_hex=plane.hex())
        sample = dict(index=column.ENTRY, phase='present', projection=dict(monsters=[], mapped=dict(
            tiles_hex=hashlib.sha256(plane).hexdigest())))
        with self.assertRaisesRegex(EvidenceError, 'pre-motion plane'):
            probe.observe({**state, 'tiles_hex': '01' + state['tiles_hex'][2:]}, sample)
        probe.observe(state, sample)
        with self.assertRaisesRegex(EvidenceError, 'phase'):
            probe.observe(state, sample)
        with self.assertRaisesRegex(EvidenceError, 'incomplete'):
            probe.report()

    def test_tile_limits(self):
        plane = bytearray(5800)
        for tile, mask in ((0x4c, [1] * 4), (0x4d, [0, 1, 0, 0]),
                           (0x52, [0, 1, 0, 0]), (0x53, [0] * 4)):
            for offset in (1, 301, 100, 103):
                plane[offset] = tile
            self.assertEqual(scan(plane, 4, 8), mask)
        with self.assertRaises(EvidenceError):
            scan(plane, 4, 0)


if __name__ == '__main__':
    unittest.main()
