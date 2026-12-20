"""Check both sides of the odd-tick countdown against complete natural lifetimes."""
from collections import Counter
import unittest

import level1_fidelity as fidelity
import natural_level3_completion_gate as gate
import natural_level3_gate_projections as projection
import natural_level3_handoff as handoff
import natural_level4_support_column as column


def stimulus(actor, order, remaining):
    # Only the fields consumed by cpp_monsters. These are test inputs, not
    # archived C++ results. The native projection supplies the expected bytes.
    a = actor['animation']
    return dict(order=order, identity=actor['identity'], position=actor['position'],
                motion=actor['motion'], ai=actor['ai'], health=[0, 1, remaining, 0, 1, 1, 0],
                animation=[a[0], 0, a[1], a[2], a[4], a[5], a[6], a[3]])


class NaturalCorpseCountdowns(unittest.TestCase):
    def check_lifetimes(self, rows, expiration, expected_counts):
        counts = Counter()
        for row in rows[1:-1]:
            expected = [m for m in row['projection'].get('monsters', ()) if m['identity'][0] == 12]
            if not expected:
                continue
            phase = row['phase']
            tick = row.get('tick', row.get('index'))
            mapped = row['projection']['mapped']
            profiles = handoff.PROFILES[mapped['level']]
            # Count actual updates until disappearance, independent of both
            # the DOS countdown byte and the scheduling parity under test.
            actors = [stimulus(m, i, expiration[tuple(m['ai'])] - tick + int(phase == 'present'))
                      for i, m in enumerate(expected, 1)]
            state = dict(logic_tick=mapped['frame'], monsters=actors)
            self.assertEqual(projection.cpp_monsters(state, profiles, phase=phase), expected)
            counts[phase, len(actors)] += 1
            for actor in actors:
                remaining = actor['health'][2]
                # The former ceiling division accepted both members of this pair.
                actor['health'][2] = remaining + (1 if remaining % 2 else -1)
                with self.assertRaisesRegex(fidelity.EvidenceError, 'countdown phase'):
                    projection.cpp_monsters(state, profiles, phase=phase)
                actor['health'][2] = remaining
        self.assertEqual(counts, expected_counts)

    def test_completion_gate(self):
        self.check_lifetimes(gate.fixture(), {(20, 486, 100): 8752},
                             {('present', 1): 49, ('post_update', 1): 49})

    def test_overlapping_level4_deaths(self):
        self.check_lifetimes(column.fixture(), {(18, 445, 54): 9788, (14, 357, 53): 9812},
                             {('present', 1): 48, ('post_update', 1): 48,
                              ('present', 2): 25, ('post_update', 2): 25})

    def test_wrap_and_bounds(self):
        for tick in (0, 1, 65535, 65536, 0xffffffff):
            for phase in ('present', 'post_update'):
                for remaining in range(1, 51):
                    first = tick + int(phase == 'post_update')
                    # The last update consumes the final unit on an odd tick.
                    if (first + remaining - 1) % 2:
                        odd = sum(t % 2 for t in range(first, first + remaining))
                        self.assertEqual(projection.corpse_countdown(remaining, tick, phase), odd)
                    else:
                        with self.assertRaises(fidelity.EvidenceError):
                            projection.corpse_countdown(remaining, tick, phase)
        for args in ((0, 0, 'present'), (51, 1, 'present'), (True, 1, 'present'),
                     (2, -1, 'post_update'), (2, 2**32, 'present'), (2, 0, 'input')):
            with self.assertRaises(fidelity.EvidenceError):
                projection.corpse_countdown(*args)


if __name__ == '__main__':
    unittest.main()
