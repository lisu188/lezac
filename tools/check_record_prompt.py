"""Compare ordered record prompt RGB sequences and both saved files to DOS."""

import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
# 1611 with nonzero delay followed by each 1998 input wait, for both players.
EXPECTED = {
    "it": (192, "daef49b936f6e8d11c82ec7b9cdab3cb5c02692e4462d7640094539579b61cb3"),
    "en": (181, "756a5d83e734c609187b8368070921eb3a2f127fd84c157d7d1ea610eab41856"),
}
SAVES = {
    "first.dat": "df3393e3734fd12b98e77b14a2cf05e5a6ba9e3648f586af201051023625d5fa",
    "records.dat": "ff5e3b1d8b49fca4eded39c155507a4d3d094a7c4bb7809bc485c6a8fe5f261c",
}


def check(directory):
    for case, (count, expected) in EXPECTED.items():
        data = (directory / case / "frames.rgb").read_bytes()
        if len(data) != count * 320 * 200 * 3 or hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"{case}: original RGB sequence differs")
        for name, digest in SAVES.items():
            saved = (directory / case / name).read_bytes()
            if len(saved) != 92 or hashlib.sha256(saved).hexdigest() != digest:
                raise ValueError(f"{case}: {name} differs from DOS")


def main():
    with tempfile.TemporaryDirectory(prefix="lezac-record-prompt-") as temp:
        target = Path(temp) / "output"
        subprocess.run([Path(sys.argv[1]).resolve(), "--record-prompt", target],
                       cwd=ROOT, check=True, timeout=45,
                       env=dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy"))
        check(target)
    print("record_prompt=ok italian=192 english_skip=181 rgb_pixels=23872000 saves=4")


if __name__ == "__main__":
    main()
