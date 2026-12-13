"""Regression controls for pre/post-invisible forward stores on the natural Level 2 route."""
import copy
from pathlib import Path
import tempfile
import unittest

import natural_level2 as level2


class ForwardWriteTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.path = self.root / 'forward-debris.jsonl'
        self.rows = level2.forward_writes(level2.FIXTURE / self.path.name)

    def compare(self, rows):
        self.path.write_bytes(b''.join(level2.original.json_bytes(row) for row in rows))
        return level2.compare_forward_writes(self.root)

    def test_invisible_chain(self):
        self.assertEqual(self.compare(self.rows), 49)
        first = self.rows[:3]
        self.assertEqual([(r[0], r[8] - 0x4e20, r[10], r[15]) for r in first],
                         [(911, 201, 57, 61), (911, 201, 61, 63), (911, 201, 63, 57)])
        for rows in (self.rows[3:], self.rows[1:3] + self.rows[:1] + self.rows[3:],
                     self.rows + self.rows[-1:], self.rows[:-1]):
            with self.assertRaises(level2.fidelity.EvidenceError):
                self.compare(rows)

    def test_each_field_and_caller(self):
        for index in (0, next(i for i, row in enumerate(self.rows) if row[1] == 1),
                      next(i for i, row in enumerate(self.rows) if row[6] < 0x8000)):
            for column in range(16):
                rows = copy.deepcopy(self.rows)
                rows[index][column] += 1
                with self.subTest(index=index, column=column), self.assertRaises(level2.fidelity.EvidenceError):
                    self.compare(rows)

    def test_exact_input_and_scope(self):
        for value in (False, 0.0, '0', None):
            rows = copy.deepcopy(self.rows)
            rows[0][1] = value
            with self.assertRaises(level2.fidelity.EvidenceError):
                self.compare(rows)
        for tick in (0, level2.FIRST_TICK + level2.FRAMES):
            with self.assertRaises(level2.fidelity.EvidenceError):
                self.compare(self.rows + [[tick] + self.rows[-1][1:]])
        self.compare(self.rows)
        self.path.write_bytes(self.path.read_bytes() + b' ')
        with self.assertRaisesRegex(level2.fidelity.EvidenceError, 'original forward writes changed'):
            level2.compare_forward_writes(self.root, self.root)


if __name__ == '__main__':
    unittest.main()
