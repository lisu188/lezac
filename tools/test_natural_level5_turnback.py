import gzip
import tempfile
import unittest
from pathlib import Path

import natural_level5_turnback as turnback

entry = turnback.entry


class TurnbackTest(unittest.TestCase):
    def test_descent_route_preserves_turnback(self):
        source = entry.FIXTURE / 'descent.route'
        self.assertEqual(entry.fidelity.sha256(source), turnback.DESCENT.route_sha)
        settings, inputs = entry.fidelity.read_route(source)
        old_settings, old = entry.fidelity.read_route(entry.FIXTURE / 'turnback.route')
        self.assertEqual(settings, dict(old_settings, ticks=12936))
        self.assertEqual({t: v for t, v in inputs.items() if t <= entry.PICKUP_LAST}, old)

    def test_descent_drop_countdown_and_pickups(self):
        rows = turnback.reference(turnback.DESCENT)
        self.assertEqual(len(rows), 666)
        self.assertEqual(rows[:238], turnback.reference())
        at = lambda tick, phase: rows[tick-entry.FIRST][phase]
        for tick in (12711, 12726):
            self.assertEqual(at(tick, 'present')['drop_ticks'], 0)
            self.assertEqual([at(tick+i, 'post_update')['drop_ticks'] for i in range(4)], [3, 2, 1, 0])
        self.assertEqual([at(12721, phase)['idle_ticks'] for phase in ('present', 'post_update')], [255, 0])
        awards = [(entry.FIRST+i, r['present']['score'], r['post_update']['score'])
                  for i, r in enumerate(rows) if r['present']['collected'] != r['post_update']['collected']]
        self.assertEqual(awards, [(12326, 57740, 58240), (12416, 58840, 59340),
                                  (12726, 59540, 60040), (12783, 60140, 60640)])
        self.assertEqual([at(12936, 'post_update')[k] for k in ('collected', 'destroyed', 'health')], [4, 77, 16])

    def test_motion_fields_must_exist_and_match(self):
        state = {'players': [{'sprite': [0, 0, 248, 3, 0]}]}
        for fields in ({'idle_ticks': 247, 'drop_ticks': 3}, {'idle_ticks': 248, 'drop_ticks': 2},
                       {'drop_ticks': 3}, {'idle_ticks': 248}):
            with self.subTest(fields=fields), self.assertRaisesRegex(entry.fidelity.EvidenceError, 'idle/drop counters'):
                turnback.check_descent_state(state, dict(tick=12726, phase='post_update', projection=fields))

    def test_descent_rejects_altered_reference_and_snapshot_archive(self):
        segment = turnback.DESCENT
        raw = gzip.decompress((entry.FIXTURE / 'descent.json.gz').read_bytes())
        for altered in (raw[:-1], raw + b' ', bytes([raw[0] ^ 1]) + raw[1:]):
            with self.assertRaisesRegex(entry.fidelity.EvidenceError, 'tail fingerprint'):
                turnback.validate(altered, segment)
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp)
            (source / 'private-level5-entry.zip').write_bytes(b'wrong archive')
            with self.assertRaisesRegex(entry.fidelity.EvidenceError, 'snapshot archive differs'):
                turnback.add_motion_bytes(source, [], segment.ds_sha)

    def test_input_fork(self):
        source = entry.FIXTURE / 'turnback.route'
        self.assertEqual(entry.fidelity.sha256(source), turnback.ROUTE_SHA)
        settings, inputs = entry.fidelity.read_route(source)
        old_settings, old = entry.fidelity.read_route(entry.FIXTURE / 'first-objective.route')
        self.assertEqual(settings, old_settings)
        self.assertEqual({t:v for t,v in inputs.items() if t<12292}, {t:v for t,v in old.items() if t<12292})
        self.assertEqual(inputs[12292], [dict(action='down', key=k) for k in ('z','m')])
        self.assertEqual(inputs[12328], [dict(action='down', key='x')])

    def test_original_objective_awards(self):
        rows = turnback.reference()
        self.assertEqual(len(rows), 238)
        changes = [(entry.FIRST+i,r['present']['score'],r['post_update']['score'],r['post_update']['collected'])
                   for i,r in enumerate(rows) if r['present']['collected'] != r['post_update']['collected']]
        self.assertEqual(changes, [(12326,57740,58240,1),(12416,58840,59340,2)])
        self.assertEqual([rows[-1]['post_update'][k] for k in ('health','destroyed','score')], [16,18,59540])
        self.assertNotEqual(rows[turnback.COMMON], entry.pickup_tail()[turnback.COMMON-8])

    def test_rejects_altered_expected_and_unrelated_capture(self):
        raw = gzip.decompress((entry.FIXTURE / 'turnback.json.gz').read_bytes())
        for altered in (raw[:-1],raw+b' ',bytes([raw[0]^1])+raw[1:]):
            with self.assertRaisesRegex(entry.fidelity.EvidenceError, 'tail fingerprint'):
                turnback.validate(altered)
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            (p/'capture.json').write_bytes(b'{}')
            with self.assertRaisesRegex(entry.fidelity.EvidenceError, 'closed turnback DOS artifact'):
                turnback.export(p,p/'invalid.gz')
            self.assertFalse((p/'invalid.gz').exists())


if __name__ == '__main__':
    unittest.main()
