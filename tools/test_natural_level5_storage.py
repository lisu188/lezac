"""Negative controls for the continuous Level 5 exit comparison."""
import copy
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import audit_level5_storage as audit
from level1_fidelity import EvidenceError, read_route, sha256
import natural_level5_storage as storage


class ExitStorage(unittest.TestCase):
    def test_both_runs_start_from_the_same_input_prefix(self):
        with tempfile.TemporaryDirectory() as root, mock.patch.object(storage.entry, 'run_pinned_route') as run:
            storage.run('app', Path(root))
            self.assertEqual(len(run.call_args_list), 2)
            settings, events = read_route(storage.ROUTE)
            for call, (first, last, pin) in zip(run.call_args_list, storage.WINDOWS, strict=True):
                exe, folder, route, digest = call.args
                self.assertEqual((exe, folder.name, sha256(route), digest), ('app', str(first), pin, pin))
                self.assertEqual(call.kwargs, dict(first=first, campaign=True, damage_storage=True))
                actual, inputs = read_route(route, campaign_start=first)
                self.assertEqual(actual, dict(settings, ticks=last))
                self.assertEqual(inputs, {i: event for i, event in events.items() if i < last})

    def test_join_uses_all_phases_and_one_presentation(self):
        phases = ('input', 'present', 'after_nonplayers', 'post_update')

        def replay(folder, *, first, **kwargs):
            for phase in phases:
                second = first == storage.JOIN
                row = dict(tick=storage.JOIN, phase=phase, frame='frame_013875.ppm', value=1)
                if second and fault == phase:
                    row['value'] = True
                raw = b'x' if second and fault == 'physical' else b'r'
                orders = [2, 1] if second and fault == 'order' else [1, 2]
                yield row, raw, orders

        with mock.patch.object(storage, 'campaign_rows', replay), \
                mock.patch.object(storage.entry, 'check_reels'), \
                mock.patch.object(storage, 'safe_file'), mock.patch.object(storage, 'read_ppm') as read:
            fault = None
            read.return_value = b'rgb'
            rows = list(storage.joined_rows(Path('test')))
            self.assertEqual([r[0]['phase'] for r in rows], list(phases))
            self.assertEqual(read.call_count, 2)
            for fault in (*phases, 'physical', 'order', 'pixels'):
                read.side_effect = [b'rgb', b'bad' if fault == 'pixels' else b'rgb']
                with self.subTest(fault=fault), self.assertRaisesRegex(EvidenceError, 'join differs'):
                    list(storage.joined_rows(Path('test')))

    def test_portal_marker_bounds_and_cadence(self):
        for tick, phase, timer, frame, counter in (
                (15309, 'post_update', 8, 74, 2), (15310, 'present', 8, 74, 2),
                (15310, 'post_update', 7, 75, 0), (15315, 'present', 5, 76, 1),
                (15323, 'post_update', 1, 79, 1), (15324, 'present', 1, 79, 1)):
            marker = dict(state=[344, 72, 0, 0, 0, 0, timer, frame, 11, 5],
                          animation=[frame, 74, 79, counter, 2, 1, 1])
            self.assertEqual(storage.portal_frame(tick, phase, [marker]), frame)
            for key, fields in marker.items():
                for index in range(len(fields)):
                    bad = copy.deepcopy(marker)
                    bad[key][index] += 1
                    with self.subTest(tick=tick, phase=phase, key=key, index=index), self.assertRaises(EvidenceError):
                        storage.portal_frame(tick, phase, [bad])
            noninteger = copy.deepcopy(marker)
            noninteger['animation'][-1] = True
            for bad in ([], [marker, marker], [noninteger]):
                with self.assertRaises(EvidenceError):
                    storage.portal_frame(tick, phase, bad)
        for tick, phase in ((15309, 'present'), (15324, 'post_update')):
            self.assertIsNone(storage.portal_frame(tick, phase, []))
            with self.assertRaises(EvidenceError):
                storage.portal_frame(tick, phase, [marker])

    def test_player_projection_keeps_the_qualified_hud_and_both_inventories(self):
        player = dict(x=312.0, y=264.0, health=[16], score=57640, inventory=[200, 5, 0, 0, 0],
                      vx8=0, vy8=0, frac_x=0, frac_y=0)
        state = dict(logic_tick=9848, random_seed=4007977264, progress=[0, 0],
                     players=[player, dict(inventory=[0, 0, 0, 0, 0])])
        expected = storage.player_bytes(state, [0, 0])
        for bad in (None, [False, False], [0], [1, 2], [1, 0, 0]):
            with self.assertRaises(EvidenceError):
                storage.player_bytes(state, bad)
        self.assertNotEqual(storage.player_bytes(state, [1, 0]), expected)
        for p in state['players']:
            p['inventory'][1] += 1
            self.assertNotEqual(storage.player_bytes(state, [0, 0]), expected)
            p['inventory'][1] -= 1
        player['x'] += 0.25
        with self.assertRaises(EvidenceError):
            storage.player_bytes(state, [0, 0])

    def test_audit_rejects_replaced_manifest_and_archive(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root)
            (folder / 'capture.json').write_bytes(b'{}')
            with self.assertRaisesRegex(EvidenceError, 'manifest differs'):
                audit.capture(folder)
            name = 'private-dos-12271.zip'
            (folder / name).write_bytes(b'unrelated recording')
            with self.assertRaisesRegex(EvidenceError, 'archive differs'):
                next(audit.records(folder, {'segments': {name: '0' * 64}}))


if __name__ == '__main__':
    unittest.main()
