"""Verify the shipped exports and the title screen's paired-run boundaries."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import export_resources_to_json as exporter


def zbg(payload: bytes) -> bytes:
    return bytes(768) + len(payload).to_bytes(2, "little") + payload


def text_sha256(path: Path) -> str:
    # Keep failures small even for large arrays of almost identical rows.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


class ResourceExportTests(unittest.TestCase):
    def test_shipped_resources_round_trip(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(exporter, "OUT", Path(temp)):
            exporter.main()
            files = sorted(Path(temp).glob("*.json"))
            self.assertEqual(len(files), 10)
            for path in files:
                with self.subTest(asset=path.name):
                    actual = json.loads(path.read_bytes())
                    if path.name == "SFONLEF.ZBG.json":
                        self.assertEqual((actual["width"], actual["height"]), (320, 200))
                        pixels = bytes.fromhex(" ".join(actual["pixel_rows_hex"]))
                        self.assertEqual(hashlib.sha256(pixels).hexdigest(),
                                         "8c8d1653b3cb4ca418d49d351a1fb197519d1d168ac3f7e79a4a2d6467e04a17")
                    committed = exporter.ROOT / "src" / path.name
                    self.assertEqual(text_sha256(path), text_sha256(committed))

    def test_high_palette_indices_and_last_pair_crossing_screen_end(self):
        payload = b"\x21\xc0\xfe" + b"\xff\x01\x02" * 1999 + b"\xff\x03\x04"
        with patch.object(exporter, "read", return_value=zbg(payload)), patch.object(exporter, "write_json") as write:
            exporter.export_background()
        write.assert_called_once()
        filename, image = write.call_args.args
        self.assertEqual(filename, "SFONLEF.ZBG.json")
        rows = [bytes.fromhex(row) for row in image["pixel_rows_hex"]]
        self.assertEqual([len(row) for row in rows], [320] * 200)
        self.assertEqual(rows[0][:5], b"\xc0" * 3 + b"\xfe" * 2)
        self.assertEqual(rows[-1][-27:], b"\x03" * 16 + b"\x04" * 11)

    def test_invalid_title_never_emitted(self):
        full = b"\xff\x01\x02" * 2000
        for name, data in {
            "short header": bytes(769),
            "understated length": zbg(full[:-3]) + full[-3:],
            "overstated length": zbg(full + b"\0\0\0")[:-3],
            "truncated payload": zbg(full)[:-1],
            "trailing byte": zbg(full) + b"\0",
            "partial group": zbg(full + b"\0"),
            "short image": zbg(full[:-3]),
            "unused group": zbg(full + b"\0\0\0"),
        }.items():
            with self.subTest(case=name), patch.object(exporter, "read", return_value=data), \
                    patch.object(exporter, "write_json") as write:
                with self.assertRaises(ValueError):
                    exporter.export_background()
                write.assert_not_called()


if __name__ == "__main__":
    unittest.main()
