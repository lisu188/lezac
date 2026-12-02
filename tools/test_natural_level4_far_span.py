import copy
import hashlib
import unittest

import natural_level4_far_span as span


class FarSpanTest(unittest.TestCase):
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
