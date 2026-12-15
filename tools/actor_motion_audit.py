"""Run small actor audits from the same verified, relocated original image."""

from contextlib import contextmanager
import os
from pathlib import Path
import struct

import nonplayer_motion_oracle as prefix
from nonplayer_motion_oracle import require, unicorn

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def original_motion_image():
    library = Path(prefix.uclib._name).resolve(strict=True)
    require(unicorn.__version__ == "2.1.4" and not any(k in os.environ for k in ("LD_PRELOAD", "LIBUNICORN_PATH")),
            "unexpected Unicorn runtime")
    require(prefix.sha(library.read_bytes()) == prefix.LIB_SHA and
            any(line.endswith(str(library)) for line in Path("/proc/self/maps").read_text().splitlines()),
            "unexpected Unicorn library")
    exe = (ROOT / "LEZAC.EXE").read_bytes()
    require(prefix.sha(exe) == prefix.EXE_SHA, "original executable differs")
    mz = struct.unpack_from("<14H", exe)
    image = bytearray(exe[mz[4] * 16:])
    for index in range(mz[3]):
        offset, segment = struct.unpack_from("<HH", exe, mz[12] + index * 4)
        at = segment * 16 + offset
        struct.pack_into("<H", image, at, (struct.unpack_from("<H", image, at)[0] + 0x1000) & 65535)
    try:
        yield image
    finally:
        require(exe == (ROOT / "LEZAC.EXE").read_bytes() and prefix.sha(library.read_bytes()) == prefix.LIB_SHA,
                "original or library changed during observation")
