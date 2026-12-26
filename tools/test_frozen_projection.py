"""Exercise both frozen transports with small, independently generated records."""

import gzip
import hashlib
import lzma
from pathlib import Path
import tempfile
import unittest

from frozen_projection import protected_files, read_projection


def sha(data):
    return hashlib.sha256(data).hexdigest()


class FrozenProjectionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.xz = self.root / 'oracle.bin.xz'
        self.gz = self.root / 'oracle.bin.gz'
        self.raw = bytes(range(256)) * 48
        self.original = gzip.compress(self.raw, mtime=0)
        self.compact = lzma.compress(self.raw, format=lzma.FORMAT_XZ, preset=4)
        self.manifest = dict(projection_bytes=len(self.raw), projection_sha256=sha(self.raw),
                             compressed_bytes=len(self.original), compressed_sha256=sha(self.original))

    def read(self, compact=None, **changes):
        packed = self.compact if compact is None else compact
        return read_projection(self.root, self.manifest | changes, len(packed), sha(packed))

    def test_exactly_one_authenticated_source(self):
        with self.assertRaises(ValueError):
            self.read()
        self.gz.write_bytes(self.original)
        self.assertEqual(self.read(), self.raw)
        self.xz.write_bytes(self.compact)
        with self.assertRaises(ValueError):
            self.read()
        self.gz.unlink()
        self.assertEqual(self.read(), self.raw)
        self.gz.mkdir()
        with self.assertRaises(ValueError):
            self.read()

    def test_both_packed_and_decoded_values_are_pinned(self):
        for path, data in ((self.gz, self.original), (self.xz, self.compact)):
            with self.subTest(path=path):
                for invalid in (data[:-1], data + b'!', b'!' + data[1:]):
                    path.write_bytes(invalid)
                    with self.assertRaisesRegex(ValueError, 'Compressed'):
                        self.read()
                path.write_bytes(data)
                with self.assertRaisesRegex(ValueError, 'Decoded'):
                    self.read(projection_sha256='0' * 64)
                for length in (32, len(self.raw) + 1):
                    with self.assertRaises(ValueError):
                        self.read(projection_bytes=length)
                path.unlink()

    def test_single_complete_xz_stream_even_with_matching_packed_hash(self):
        for packed in (self.compact[:-1], self.compact + b'!', self.compact * 2):
            self.xz.write_bytes(packed)
            with self.assertRaisesRegex(ValueError, 'single complete'):
                self.read(packed)

    def test_both_names_protected_even_when_absent(self):
        for path in (self.gz, self.xz, self.root / 'manifest.json'):
            self.assertIn(path, protected_files(self.root))


if __name__ == '__main__':
    unittest.main()
