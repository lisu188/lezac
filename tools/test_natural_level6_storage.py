"""Exercise both overlaps in the Level 6 campaign comparison."""
from contextlib import ExitStack
from pathlib import Path
import unittest
from unittest.mock import patch

from level1_fidelity import EvidenceError
import natural_level6_storage as storage


class Joins(unittest.TestCase):
    def replay(self, change=None):
        def samples(part, *, first, last, level, clear, route_sha):
            self.assertEqual((part.name, level, clear), (str(first), 6, last))
            self.assertIn(storage.Span(first, last, route_sha), storage.SPANS)
            for tick in (first, last):
                for phase in ('input', 'present', 'after_nonplayers', 'post_update'):
                    row = dict(tick=tick, phase=phase, events=[], frame=f'{tick}.ppm')
                    raw, orders = b'actor', [(4, 1), (7, 4)]
                    if change and (tick, phase) == change[:2]:
                        target = change[2]
                        if target == 'absent' or (target == 'missing' and tick == first):
                            continue
                        if tick == first:
                            if target == 'orders':
                                orders.reverse()
                            elif target == 'actor':
                                raw += b'x'
                            elif target == 'event':
                                row['events'].append(dict(key='x', action='down'))
                            elif target == 'pixels':
                                row['frame'] = 'other.ppm'
                    yield row, raw, orders

        with ExitStack() as context:
            for module, name, value in (
                    (storage.entry, 'entry_reference', lambda: {'score_reels': []}),
                    (storage.flash.entry, 'original', lambda: {'fifth_reel': []}),
                    (storage.entry, 'check_reels', lambda *args, **kwargs: None),
                    (storage, 'campaign_rows', samples),
                    (storage, 'safe_file', lambda _folder, name: name),
                    (storage, 'read_ppm', lambda name: name.encode('ascii'))):
                context.enter_context(patch.object(module, name, value))
            return list(storage.joined_rows(Path('test')))

    def test_overlap_counted_once(self):
        rows = self.replay()
        ticks = [row['tick'] for row, *_ in rows]
        self.assertEqual(ticks, [16501]*4 + [18100]*4 + [19952]*4 + [21389]*4)

    def test_reject_different_boundaries(self):
        for tick in (18100, 19952):
            for phase in ('input', 'present', 'after_nonplayers', 'post_update'):
                targets = ['actor', 'orders', 'event', 'absent', 'missing']
                if phase == 'present':
                    targets.append('pixels')
                for target in targets:
                    with self.subTest(tick=tick, phase=phase, target=target), self.assertRaises(EvidenceError):
                        self.replay((tick, phase, target))


if __name__ == '__main__':
    unittest.main()
