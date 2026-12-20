"""Original Level 4 motion samples with sparse copies of the relevant cells."""
import copy
import unittest

from level1_fidelity import EvidenceError
from level4_actor_contacts import Level4Contacts, actor_key, scan
from level4_flyer_motion import check_sprite, check_step
import natural_level4_support_column as column


def footprint(tick):
    # The full replay supplies and verifies the entire 5,800-byte plane.
    plane = bytearray(5800)
    if tick in (9677, 9687):
        plane[2149] = plane[2249] = 87
    elif tick in (9738, 9739):
        left = 2148 if tick == 9738 else 2248
        plane[left:left + 4] = bytes([9] * 4)
    elif tick in (9762, 9763):
        plane[2048:2052] = bytes([7] * 4)
        plane[2148:2152] = bytes([76] * 4)
    elif tick in (10368, 10379):
        left = 58 if tick == 10368 else 57
        plane[left:left + 4] = bytes([1] * 4)
    return plane


class FlyerMotion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = Level4Contacts().rows[0]
        cls.rows = {(row['index'], row['phase']): row['projection'] for row in column.fixture()[1:-1]
                    if row['section'] == 'level4'}

    def case(self, tick):
        start = self.rows[tick, 'present']
        end = self.rows[tick, 'post_update']
        old = {actor_key(m): m for m in start['monsters']}
        retired = {k for k, m in old.items() if m['identity'][0] == 12}
        new, = [m for m in end['monsters'] if m['identity'][2] == 0 and actor_key(m) not in retired]
        previous = old.get(actor_key(new))
        x, y = previous['position'][:2] if previous else (392, 168)
        plane = footprint(tick)
        return dict(raw=self.raw, old=previous, new=new, plane=plane, edges=scan(plane, x, y),
                    before=start['mapped'], after=end['mapped'], tick=tick)

    def test_spawn_and_steering(self):
        for tick, delay in ((9677, 10), (9747, 10), (9817, 1)):
            for offset in range(delay + 1):
                args = self.case(tick + offset)
                result = check_step(**args)
                self.assertEqual(result['births'], int(offset == 0))
                self.assertEqual(result['retargets'], int(offset == delay))
                self.assertEqual(args['new']['motion'] == [0] * 4, offset < delay)
            for changed in (tick, tick + delay):
                args = self.case(changed)
                args['before'] = dict(args['before'], rng=args['before']['rng'] ^ 1)
                with self.assertRaisesRegex(EvidenceError, 'predicted update'):
                    check_step(**args)
            args = self.case(tick)
            args['after'] = dict(args['after'], rng=args['before']['rng'])
            with self.assertRaisesRegex(EvidenceError, 'short Level 4 RNG'):
                check_step(**args)

    def test_motion_and_damage(self):
        impacts = (9738, 9739, 9762, 9763)
        for tick in (*impacts, 10368, 10379):
            args = self.case(tick)
            result = check_step(**args)
            self.assertEqual(result['hits'], int(tick in impacts))
            self.assertEqual(result['clamps'], int(tick in (10368, 10379)))
            self.assertEqual(result['conversions'], int(tick in (9739, 9763)))
            for key, value in args['new'].items():
                for index in range(len(value) if isinstance(value, list) else 1):
                    changed = copy.deepcopy(args['new'])
                    if isinstance(value, list):
                        changed[key][index] ^= 1
                    else:
                        changed[key] ^= 1
                    with self.assertRaisesRegex(EvidenceError, 'predicted update'):
                        check_step(**{**args, 'new': changed})

        args = self.case(9738)
        args['plane'][2149] = 0
        with self.assertRaisesRegex(EvidenceError, 'predicted update'):
            check_step(**args)

    def test_visual_and_death_latch(self):
        for tick, displayed, latched in ((9677, 50, 47), (9738, 52, 47), (9739, 52, 52),
                                         (9740, 52, 52), (9762, 52, 47), (9763, 52, 52)):
            period = 14 if tick in (9762, 9763) else 18
            native, = [m for m in self.rows[tick, 'post_update']['monsters'] if m['ai'][0] == period]
            state = dict(animation=[native['animation'][0], displayed], health=[0] * 6 + [latched])
            check_sprite(state, native, tick, 'post_update')
            for field, offset in (('animation', 1), ('health', 6)):
                wrong = copy.deepcopy(state)
                wrong[field][offset] ^= 1
                with self.assertRaisesRegex(EvidenceError, 'sprite differs'):
                    check_sprite(wrong, native, tick, 'post_update')

    def test_out_of_scope_paths(self):
        args = self.case(10368)
        args['before'] = dict(args['before'], players=[dict(xy=args['old']['position'][:2])])
        with self.assertRaisesRegex(EvidenceError, 'close target'):
            check_step(**args)
        args = self.case(9739)
        args['edges'][1] = 1
        with self.assertRaisesRegex(EvidenceError, 'floor contact'):
            check_step(**args)
        args = self.case(9738)
        args['after'] = dict(args['after'], frame=args['after']['frame'] + 1)
        with self.assertRaisesRegex(EvidenceError, 'motion clock'):
            check_step(**args)


if __name__ == '__main__':
    unittest.main()
