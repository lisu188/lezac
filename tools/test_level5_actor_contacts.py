"""Level 5 actor controls from the continuous DOS exit recording."""
import unittest

from level1_fidelity import EvidenceError
from level4_flyer_motion import prefix, spawn_parameters
import level5_actor_contacts as ground
import level5_flyer_motion as flight
from natural_level5_storage import visual_xy


def patch(plane, x, y, cells):
    start = (y // 8 - 1) * 110 + (x + 4) // 8 - 1
    for i, row in enumerate(cells):
        offset = start + i * 110
        plane[offset:offset + 4] = bytes(row)
    return plane


def walker(x, y, motion, animation, hp=7):
    return dict(identity=[1, 3, 0, 1], position=[x, y, 6], motion=motion,
                animation=[*animation, 2, 1, 1], hp=hp, ai=[260, 0, 0])


def flyer(slot, x, y, motion, ai, cursor, timer, hp):
    return dict(identity=[3, 4, slot, 1], position=[x, y, 0], motion=motion,
                animation=[cursor, 49, 51, timer, 2, 1, 1], hp=hp, ai=ai)


class WalkerTests(unittest.TestCase):
    def test_landing_keeps_the_old_display_and_fraction(self):
        old = walker(344, 378, [0, 704, 0, 128], [43, 43, 44, 1])
        plane = patch(bytearray(6820), 344, 378, [[0]*4]*3 + [[3, 2, 2, 2]])
        new, sprite, stats = ground.predict_walker(old, 43, plane)
        self.assertEqual(new, walker(345, 376, [260, 0, 4, 128], [45, 45, 46, 2]))
        self.assertEqual((sprite, stats['landings'], stats['deferred']), (43, 1, 1))

    def test_wall_reflects_after_facing_and_reverses_the_pair_next_tick(self):
        plane = patch(bytearray(6820), 388, 376, [
            [0, 0, 0, 2], [111, 110, 0, 3], [110, 110, 109, 3], [3, 2, 2, 2]])
        old = walker(388, 376, [260, 0, 176, 128], [46, 45, 46, 0])
        new, sprite, stats = ground.predict_walker(old, 46, plane)
        self.assertEqual(new, walker(387, 376, [-130, 0, 46, 128], [45, 45, 46, 1]))
        self.assertEqual((sprite, stats['walls']), (46, 1))
        plane = patch(plane, 387, 376, [
            [0, 0, 0, 0], [0, 111, 110, 0], [108, 110, 110, 109], [3, 3, 2, 2]])
        again, shown, _ = ground.predict_walker(new, sprite, plane)
        self.assertEqual(again, walker(386, 376, [-260, 0, 42, 128], [43, 43, 44, 2]))
        self.assertEqual(shown, 46)

    def test_hit_uses_reflected_velocity_not_walking_pair(self):
        old = walker(359, 376, [-260, 0, 68, 128], [43, 43, 44, 2])
        plane = patch(bytearray(6820), 359, 376, [
            [3, 3, 87, 0], [4, 5, 87, 0], [0, 0, 87, 108], [2, 2, 3, 3]])
        new, sprite, _ = ground.predict_walker(old, 43, plane)
        self.assertEqual(new, walker(360, 376, [130, 0, 198, 128], [43, 43, 44, 254], 6))
        self.assertEqual(sprite, 48)

    def test_fatal_hit_is_a_new_corpse_not_a_lost_walker(self):
        old = walker(322, 424, [-260, 0, 46, 0], [44, 43, 44, 254], 1)
        plane = patch(bytearray(6820), 322, 424, [
            [0, 0, 73, 0], [0, 0, 73, 0], [106, 112, 73, 0], [73, 73, 73, 73]])
        new, sprite, _ = ground.predict_walker(old, 47, plane)
        self.assertEqual(new['identity'], [12, 2, 0, 0])
        self.assertEqual((new['animation'], sprite), ([43, 43, 44, 254, 2, 0, 1], 47))
        self.assertEqual(ground.walkers([new], [sprite]), [])
        self.assertEqual(ground.walkers([new], [sprite], include_fatal=True), [[new, 47]])
        self.assertEqual(new.pop('raw_countdown'), 25)
        self.assertNotIn('hp', new)

    def test_equal_ai_words_do_not_merge_two_walkers(self):
        first = walker(383, 376, [-260, 0, 30, 128], [44, 43, 44, 2])
        second = walker(344, 362, [0, 64, 0, 64], [44, 43, 44, 0])
        updated = walker(382, 376, [-260, 0, 26, 128], [43, 43, 44, 0])
        plane = patch(bytearray(6820), 383, 376, [
            [0, 0, 0, 0], [0, 111, 110, 0], [108, 110, 110, 109], [3, 3, 2, 2]])
        motion = ground.Walkers()
        motion.live = [[first, 44]]
        draws = prefix(0xf4736b80, 0x347dcc1c, 4)
        motion.spawn(flight.Flight(flight.EXIT).raw[0], draws)
        self.assertEqual(first['ai'], second['ai'])
        with self.assertRaisesRegex(EvidenceError, 'walker update differs'):
            motion.update(12586, plane, [second, updated], [44, 43])
        motion.update(12586, plane, [updated, second], [43, 44])
        motion.present(12587, [updated, second], [43, 44])
        with self.assertRaisesRegex(EvidenceError, 'walker carry differs'):
            motion.present(12587, [updated, second], [44, 44])

    def test_motion_uses_exact_pixels(self):
        self.assertIs(type(visual_xy(dict(x=5.0, y=2))[0]), int)
        for v in (False, 1.5, '5', float('nan'), float('inf')):
            with self.assertRaisesRegex(EvidenceError, 'fractional'):
                visual_xy(dict(x=10.0, y=v))


class ExitFlightTests(unittest.TestCase):
    def test_three_successes_consume_twelve_ordered_words(self):
        motion = flight.Flight(flight.EXIT)
        motion.tick = 12526
        before = dict(frame=10103, rng=0x441c1592, xy=[371, 112])
        after = dict(before, rng=706256988)
        plane = bytes(6820)
        motion._record(12526, 'present', before, plane, [[3, 2, 1], [6, 2, 1], [2, 1, 1]], [], [])
        records = [walker(344, 362, [0, 64, 0, 64], [44, 43, 44, 0]),
                   flyer(1, 480, 72, [0]*4, [13, 240, 63], 50, 0, 3),
                   flyer(2, 184, 64, [0]*4, [11, 457, 86], 50, 0, 4)]
        motion._record(12526, 'post_update', after, plane, [[2, 1, 60], [5, 1, 80], [1, 0, 80]],
                       records, [44, 50, 50])
        self.assertEqual((motion.walkers.stats['births'], motion.stats['births']), (1, 2))
        with self.assertRaisesRegex(EvidenceError, 'short'):
            prefix(before['rng'], 0x62d65cca, 12)
        with self.assertRaisesRegex(EvidenceError, 'spawn draws'):
            spawn_parameters(motion.raw[0], [1, 2, 3])

    def test_spawn_before_steering(self):
        # Reduced 14438: retain the new walker and the one flyer due to turn.
        plane = patch(bytearray(6820), 344, 362, [
            [0, 0, 0, 0], [0, 0, 0, 0], [71, 0, 71, 0], [3, 3, 71, 0]])
        patch(plane, 473, 15, [[0, 1, 0, 0]] + [[0]*4]*3)
        motion = flight.Flight(flight.EXIT)
        motion.tick = 14438
        before = dict(frame=12015, xy=[346, 424], rng=0x3aa92fe5)
        after = dict(before, rng=0xc3712295)
        old = flyer(1, 473, 15, [69, 1, 157, 76], [15, 416, 100], 50, 2, 5)
        new = flyer(1, 475, 15, [377, 1, 22, 77], [15, 416, 100], 51, 0, 5)
        born = walker(345, 362, [133, 0, 133, 0], [43, 43, 44, 254], 6)
        born['ai'][0] = 266
        motion._record(14438, 'present', before, plane, [[1, 2, 1], [3, 1, 121], [1, 1, 217]],
                       [old], [50])
        motion._record(14438, 'post_update', after, plane, [[0, 1, 60], [3, 1, 120], [1, 1, 216]],
                       [new, born], [51, 48])
        self.assertEqual(motion.stats['retargets'], 1)
        self.assertEqual((motion.walkers.stats['hits'], motion.walkers.stats['walls']), (1, 1))

    def test_no_partial_or_reordered_exit(self):
        motion = flight.Flight(flight.EXIT)
        with self.assertRaisesRegex(EvidenceError, 'out of order'):
            motion.observe_original(flight.EXIT.first, 'post_update', {}, b'', b'')
        with self.assertRaisesRegex(EvidenceError, 'out of order'):
            motion.observe({}, dict(tick=flight.EXIT.first + 1, phase='present'))
        with self.assertRaisesRegex(EvidenceError, 'incomplete'):
            motion.report()
        with self.assertRaisesRegex(EvidenceError, 'incomplete'):
            motion.walkers.report()


if __name__ == '__main__':
    unittest.main()
