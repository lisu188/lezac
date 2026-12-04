import gzip
import tempfile
import unittest
from pathlib import Path

import natural_level5_turnback as turnback

entry = turnback.entry


class TurnbackTest(unittest.TestCase):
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
