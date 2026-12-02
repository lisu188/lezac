import copy
import hashlib
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path

import natural_level4_far_span as span
import recapture_level4_far_span as capture


class FarSpanTest(unittest.TestCase):
    def test_pinned_observer_and_prefix(self):
        session = capture.campaign_session(dict(handoffs=[]))
        self.assertTrue(issubclass(session, capture.original.OriginalSession))
        self.assertNotIn('observe', vars(session))
        self.assertNotIn('walk', vars(session))
        initial, inputs = span.fidelity.read_route(span.ROOT / 'tests/fixtures/level1_original/completion_gate/route.txt')
        settings, events = span.fidelity.read_route(span.FIXTURE / 'far-span.route')
        self.assertEqual(settings, dict(initial, ticks=span.LAST))
        self.assertEqual({t:r for t,r in events.items() if t < initial['ticks']}, inputs)

    def test_private_shard_rollover(self):
        class FakeSession:
            ds = 0
            tick = span.FIRST - 1

            def wait(self, stage):
                if stage == 2:
                    self.tick += 1

            def release(self, stage):
                pass

            def native_state(self):
                ds = bytearray(65536)
                struct.pack_into('<H', ds, 0x78c2, self.tick - 1623)
                ds[0x79b7] = 4
                ds[0x78c8:0x78ca] = struct.pack('<H', 286)
                return dict(tiles='01', words='0200'), bytes(ds), None, None

            def read(self, address, length):
                return self.native_state()[1][address:address + length]

            def screenshot(self):
                return bytes(320 * 200 * 3)

        with tempfile.TemporaryDirectory() as temp:
            out, rows = Path(temp), []
            capture.gameplay(FakeSession(), {}, out, rows, span.FIRST, span.FIRST + 100, 4, 1623)
            self.assertEqual([r['tick'] for r in rows], list(range(span.FIRST, span.FIRST + 101)))
            for start, n in ((span.FIRST, 100), (span.FIRST + 100, 1)):
                with zipfile.ZipFile(out / f'private-ds-{start}.zip') as z:
                    self.assertEqual(z.namelist(), [f'ds-{t}-{ph}.bin' for t in range(start, start + n)
                                                    for ph in ('present', 'post_update')])
                    self.assertIsNone(z.testzip())
            wrong = FakeSession()
            with self.assertRaisesRegex(span.fidelity.EvidenceError, 'tick differs'):
                capture.observe(wrong, span.FIRST, 'present', None)

    def test_route_and_dos_window(self):
        route = span.FIXTURE / 'far-span.route'
        self.assertEqual(span.fidelity.sha256(route), span.ROUTE_SHA)
        settings, _ = span.fidelity.read_route(route)
        self.assertEqual(settings['ticks'], span.LAST)
        window = span.original_window()
        self.assertEqual(len(window), 1172)
        self.assertEqual(window[19125, 'present']['rgb_sha256'],
                         '2918bc0f901252448a3f33de77149c3a850e99d9435369d15fec814bbad7d817')
        self.assertEqual(window[19285, 'post_update']['collapse_count'], 0)
        self.assertEqual({entry['destroyed'] for entry in window.values()}, {286})

    def test_active_span_changes_are_detected(self):
        # Typed C++ stimulus at this boundary; the expected record digest comes from DOS.
        state = dict(level=4, logic_tick=17502, progress=[3, 286], debris=[], tiles_hex='0102', words_hex='03000400',
                     collapse=[[87, 46, 9374, 9386, 54, 32822, 0, 0, -1, 0, 0, 2, 0, 14, 7],
                               [73, 45, 9146, 9186, 14, 32782, 0, 1, 0, 1, 0, 1, 1, 42, 21]])
        wanted = dict(span.original_window()[19125, 'post_update'])
        # Synthetic map planes isolate the record test without publishing captured maps.
        for plane in ('tiles', 'words'):
            wanted[plane + '_sha256'] = hashlib.sha256(bytes.fromhex(state[plane + '_hex'])).hexdigest()
        span.check_state(state, wanted)
        for field, mutate in (
                ('destroyed', lambda s: s['progress'].__setitem__(1, 287)),
                ('collapse_count', lambda s: s['collapse'].pop()),
                ('collapse_sha256', lambda s: s['collapse'][1].__setitem__(11, 2)),
                ('collapse_sha256', lambda s: s['collapse'][1].__setitem__(12, 0)),
                ('malformed collapse record', lambda s: s['collapse'][1].__setitem__(12, True)),
                ('malformed collapse record', lambda s: s['collapse'][1].append(0)),
                ('tiles_sha256', lambda s: s.update(tiles_hex='0103')),
                ('words_sha256', lambda s: s.update(words_hex='03000401')),
                ('level or native frame', lambda s: s.update(level=5)),
                ('level or native frame', lambda s: s.update(logic_tick=17501))):
            with self.subTest(field=field):
                altered = copy.deepcopy(state)
                mutate(altered)
                with self.assertRaisesRegex(span.fidelity.EvidenceError, '19125 post_update: ' + field):
                    span.check_state(altered, wanted)


if __name__ == '__main__':
    unittest.main()
