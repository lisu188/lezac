"""Compare gameplay Escape through the final ReadKey with direct DOS captures."""

import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile


# Before each nonzero delay at 1611, then the wait at 1CF8. The third
# run has nine immediate writes, not nine extra presentation intervals.
EXPECTED = {
    "it.rgb": (36, "3e42dcff9275a21c1a2f14b4b685c1c5d62511f3137ae01579a5ae87e7c66c40"),
    "en.rgb": (31, "0a5e4336f4240ce1d695880eb6ebba03f06fd22533cb9634d919a24976c1f49f"),
    "skip.rgb": (27, "1c951096d0f124e02a6a14b1c74f839c3d626e1511c13785666204f0e8591daf"),
}


def check(directory):
    for name, (count, expected) in EXPECTED.items():
        data = (directory / name).read_bytes()
        if len(data) != count * 320 * 200 * 3 or hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"{name}: original RGB sequence differs")


def main():
    with tempfile.TemporaryDirectory(prefix="lezac-end-text-") as temp:
        target = Path(temp) / "frames"
        subprocess.run([Path(sys.argv[1]).resolve(), "--end-text", target],
                       cwd=Path(__file__).resolve().parents[1], check=True, timeout=45,
                       env=dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy"))
        check(target)
    print("end_text=ok italian=36 english=31 skip=27 rgb_pixels=6016000")


if __name__ == "__main__":
    main()
