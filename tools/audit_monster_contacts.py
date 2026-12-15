"""Audit player contact counters at the 6053..654E original actor boundary."""

import argparse
import hashlib
import itertools
import os
from pathlib import Path
import subprocess
import tempfile

from actor_motion_audit import ROOT, actor_prefix, original_motion_image
from actor_precontact_oracle import DATA, direct_case, direct_profiles
from nonplayer_motion_oracle import require

DELTAS = (
    (0, 0, 0, 0), (9, -9, -9, 9), (10, 0, 0, 9), (0, -9, -10, 0),
    (-9, 10, 10, -9), (-32768, 0, 0, -32768), (-32768, -32768, 10, 9),
    (32767, 1, 0, 0), (0, -10, 0, -9), (1, 1, 10, -32768),
)
# Global slot state and the behavior byte in its own player record.
PLAYERS = ((0, 2), (1, 0), (1, 2), (2, 2))


def observe():
    # Retain both reward bytes so the reward controls do not draw from the RNG.
    base = dict(direct_profiles()[0], x=32767, y=-32768, hotspot=6, serials=(0, 0, 0), held=(1, 1))
    data = bytearray()
    with original_motion_image() as image:
        for first, second, kind, delta, counters in itertools.product(
                PLAYERS, PLAYERS, (0, 1, 8, 9, 18, 19, 29, 30, 31, 255), DELTAS, ((0, 0), (255, 254), (254, 255))):
            dx, dy, dx2, dy2 = delta
            behavior = {30: 6, 31: 5}.get(kind, 3)
            row = dict(base, kind=kind, behavior=behavior, states=(first[0], second[0]),
                       dx=dx, dy=dy, dx2=dx2, dy2=dy2)
            entry, patches = direct_case(0, row)
            initial = bytearray(1048576)
            initial[0x10000:0x10000 + len(image)] = image
            for address, raw in patches:
                initial[address:address + len(raw)] = raw
            initial[DATA + 0x1b88 + 21] = first[1]
            initial[DATA + 0x1bae + 21] = 1 if second[1] == 0 else second[1]
            initial[DATA + 0x79e8:DATA + 0x79ea] = bytes(counters)
            visits = () if kind in (0, 9, 18) else (0x162da, 0x163be, 0x1645f, 0x16500)
            final = actor_prefix(image, initial, entry, 0x654e, visits)
            data.extend(final[DATA + 0x79e8:DATA + 0x79ea])
    return bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", type=Path, required=True)
    args = parser.parse_args()
    data = observe()
    require(len(data) == 9600 and hashlib.sha256(data).hexdigest() ==
            "3339b3d872c176d73d805b2000ab9afec4f231d0ffbd15a1c47d7d25600d8eb1",
            "original contact counters changed")
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder) / "contacts.bin"
        subprocess.run([args.api.resolve(), "--monster-contacts", output], check=True, timeout=90,
                       cwd=ROOT, env=dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy"))
        require(output.read_bytes() == data, "native contact counters differ from original")
    print(f"monster_contacts_original=ok cases={len(data) // 2} bytes={len(data)} observed_twice=1")
