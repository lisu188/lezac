"""Check capture runner isolation without starting a game or capture."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class CaptureDirectoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        self.repo = root / "source tree"
        self.runner = self.repo / "tools" / "run_isolated_capture_test.py"
        self.runner.parent.mkdir(parents=True)
        shutil.copyfile(Path(__file__).with_name(self.runner.name), self.runner)
        internal = self.repo / "build"
        internal.mkdir()
        self.external = root / "outside folder"
        self.external.mkdir()
        self.env = dict(os.environ, TMPDIR=str(internal), TEMP=str(self.external), TMP=str(self.external))

    def invoke(self, label, status):
        return subprocess.run(
            [sys.executable, "-B", self.runner, sys.executable, Path(__file__).resolve(), label,
             "--child", str(status)], cwd=self.repo, env=self.env, text=True, capture_output=True, timeout=15)

    def test_external_output_and_exit_status(self):
        sentinel = self.external / "unrelated.txt"
        sentinel.write_bytes(b"keep")
        paths = set()
        for code in (0, 65):
            result = self.invoke("lezac-same-test", code)
            self.assertEqual(result.returncode, code, result.stderr)
            directory = Path(result.stdout.strip())
            self.assertEqual(directory.parent, self.external)
            self.assertTrue(directory.name.startswith("lezac-same-test-"))
            self.assertFalse(directory.exists())
            paths.add(directory)
        self.assertEqual(len(paths), 2)
        self.assertEqual(sentinel.read_bytes(), b"keep")
        self.assertEqual(list((self.repo / "build").iterdir()), [])

    def test_reject_paths(self):
        for label in ("../escape", "lezac-../escape", "lezac-dir\\file", "lezac-"):
            with self.subTest(label=label):
                result = self.invoke(label, 0)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("invalid capture test label", result.stderr)
                self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[2] == "--child":
        output = Path(sys.argv[1])
        (output / "marker").write_bytes(b"temporary")
        print(output)
        raise SystemExit(int(sys.argv[3]))
    unittest.main()
