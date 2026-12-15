"""Compare both interactive text banks with a continuous Italian/English DOS session."""

import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile


# Language, title key and page. Each stream ends in a separate blocking ReadKey.
EXPECTED = {
    "0-i-0.rgb": (357, "21883a7c1c884b30fe3eaa387625200739628c009f7ff5823505ce76b807de0a"),
    "0-i-1.rgb": (325, "99721404aa9cef79fda8a7d0123c7199ca891d5ebbf2736904d684ad1c168a49"),
    "0-z-0.rgb": (499, "84027d254f230a528d463cefb5a6f641bf3bba7f16b8a7eddbc512e46f2a97b3"),
    "0-z-1.rgb": (567, "354d665d5260c87a34b591a964cd7b956fef82094454f9aeb32fbf9ae86a3642"),
    "1-i-0.rgb": (349, "7f0e8728e1576d792507da3b92c8b7061b21b3137431fb5aaf6a9a0ae2a3040d"),
    "1-i-1.rgb": (277, "7d10bc501c242f7416580665842a65427be68d9614383708235fc3c5b2b1eab8"),
    "1-z-0.rgb": (486, "656849128fe117b0c56dad45d2d298f38640efe74e57f4e3d93bc58db0bc4617"),
    "1-z-1.rgb": (508, "7b05e86df2b4660b6589190dd95e137538c23f430f1bccccf118619a7e764c68"),
}


def check(directory):
    if {entry.name for entry in directory.iterdir()} != set(EXPECTED):
        raise ValueError("unexpected set of text pages")
    for name, (count, expected) in EXPECTED.items():
        path = directory / name
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        if path.stat().st_size != count * 320 * 200 * 3 or digest.hexdigest() != expected:
            raise ValueError(f"{name}: original RGB sequence differs")


def main():
    with tempfile.TemporaryDirectory(prefix="lezac-information-") as temp:
        target = Path(temp) / "frames"
        subprocess.run([Path(sys.argv[1]).resolve(), "--information", target],
                       cwd=Path(__file__).resolve().parents[1], check=True, timeout=120,
                       env=dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy"))
        check(target)
    print("information_original=ok languages=2 pages=8 steps=3360 waits=8 rgb_pixels=215552000")


if __name__ == "__main__":
    main()
