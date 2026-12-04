import copy
import hashlib
import tempfile
import unittest
from pathlib import Path

import natural_level5_entry as entry
from export_natural_level5_entry import export


class EntryTest(unittest.TestCase):
    def test_closed_original_inputs_only(self):
        self.assertEqual(entry.fidelity.sha256(entry.FIXTURE / 'original.json'), entry.FIXTURE_SHA)
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            (p / 'capture.json').write_bytes(b'{"status":"original_observed"}')
            with self.assertRaisesRegex(entry.fidelity.EvidenceError, 'closed DOS artifact differs'):
                export(p)

    def test_route_and_earlier_campaign_prefix(self):
        route = entry.FIXTURE / 'entry.route'
        self.assertEqual(entry.fidelity.sha256(route), entry.ROUTE_SHA)
        settings, inputs = entry.fidelity.read_route(route)
        earlier, events = entry.fidelity.read_route(entry.ROOT / 'tests/fixtures/level1_original/completion_gate/route.txt')
        self.assertEqual(settings, dict(earlier, ticks=entry.LAST))
        self.assertEqual({t: ev for t, ev in inputs.items() if t < earlier['ticks']}, events)
        self.assertEqual(inputs[12270], [dict(action='down', key='return')])
        self.assertEqual(inputs[12271], [dict(action='up', key='return')])

    def test_entry_projection_detects_changed_carry_and_maps(self):
        digest = lambda byte: hashlib.sha256(bytes([byte])).hexdigest()
        state = dict(level=5, dimensions=[110, 62], logic_tick=23, random_seed=42, progress=[0, 0],
                     tiles_hex='03', words_hex='04', players=[dict(x=11, y=12, vx8=-17, vy8=21,
                     frac_x=123, frac_y=100, health=[16], inventory=[1, 2, 3, 4, 0], score=314)])
        want = dict(tick=entry.FIRST, phase='present', projection=dict(frame=23, rng=42, xy=[11, 12],
                    velocity=[-17, 21], fraction=[123, 100], health=16, inventory=[1, 2, 3, 4, 0],
                    score=314, collected=0, destroyed=0, tiles=digest(3), words=digest(4)))
        entry.check_state(state, want)
        for key, new in (('level', 4), ('dimensions', [110, 61]), ('logic_tick', 24), ('random_seed', 41),
                         ('tiles_hex', '02'), ('words_hex', '03'), ('progress', [0, 1])):
            with self.subTest(key=key), self.assertRaises(entry.fidelity.EvidenceError):
                entry.check_state(dict(state, **{key: new}), want)
        for key, new in (('x', 12), ('vy8', -21), ('frac_x', 122), ('health', [17]),
                         ('inventory', [1, 2, 2, 4, 0]), ('score', 315)):
            changed = copy.deepcopy(state)
            changed['players'][0][key] = new
            with self.subTest(key=key), self.assertRaises(entry.fidelity.EvidenceError):
                entry.check_state(changed, want)


if __name__ == '__main__':
    unittest.main()
