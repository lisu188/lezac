"""Audit monster target locals from original actor entry up to the behavior branch."""

import argparse
import hashlib
import itertools
import os
from pathlib import Path
import struct
import subprocess
import tempfile

from actor_motion_audit import ROOT, original_motion_image
from actor_precontact_oracle import direct_case, direct_profiles
from nonplayer_motion_oracle import REGS, UC_X86_INS_IN, UC_X86_INS_OUT, require, unicorn

RETAINED = (-32768, -32767, -6001, -777, 0, 1, 123, 5999, 32767)
DELTAS = (
    (1, 1, 2, 2),
    (2, 3, 1, 1),
    (6300, 1, 3, 4),
    (-5, 7, 7000, -1),
    (-7, 8, 15, 0),
    (-32768, 1, 100, 100),
    (32767, 32767, 1, 0),
    (1, 1, -32768, 0),
    (-32768, -32768, -32768, 0),
    (-6000, 0, 6000, 0),
)


def execute(image, row, retained):
    entry, patches = direct_case(0, row)
    initial = bytearray(1048576)
    initial[0x10000:0x10000 + len(image)] = image
    for address, data in patches:
        initial[address:address + len(data)] = data
    # Controlled stack words before PUSH BP. Do not repair them at the reads.
    bp = entry[10] * 16 + entry[11] - 2
    for at, y in zip((bp - 6, bp - 10), retained, strict=True):
        struct.pack_into("<h", initial, at, y)
    require(initial[0x10000:0x1aa20] == image[:0xaa20] and entry[7] == 0x1000 and entry[12] == 0x6053,
            "original code or entry changed")

    def unexpected(*unused):
        raise ValueError("unexpected interrupt or port access")

    writes = []
    steps = []

    def store(uc, access, address, size, value, user):
        require(size in (1, 2) and 0x1aa20 <= address <= 1048576 - size, "unexpected target write")
        writes.append((address, value.to_bytes(size, "little")))

    def visit(uc, address, size, user):
        steps.append(address)

    endpoints = []
    for observed in (True, False):
        engine = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_16)
        engine.mem_map(0, 1048576)
        engine.mem_write(0, bytes(initial))
        engine.reg_write_batch(tuple(zip(REGS, entry, strict=True)))
        engine.hook_add(unicorn.UC_HOOK_INTR, unexpected)
        for opcode in (UC_X86_INS_IN, UC_X86_INS_OUT):
            engine.hook_add(unicorn.UC_HOOK_INSN, unexpected, None, 1, 0, opcode)
        if observed:
            engine.hook_add(unicorn.UC_HOOK_MEM_WRITE, store)
            for address in (0x162da, 0x16350, 0x16500):
                engine.hook_add(unicorn.UC_HOOK_CODE, visit, None, address, address)
        engine.emu_start(0x16053, 0x1654e, count=10000)
        regs = engine.reg_read_batch(REGS)
        require(regs[7:9] == entry[7:9] and regs[10] == entry[10] and regs[6] == row["bp"] and
                regs[12] == 0x654e, "unexpected target exit")
        endpoints.append((regs, bytes(engine.mem_read(0, 1048576))))
        del engine
    require(steps == [0x162da, 0x16350, 0x16500] and endpoints[0] == endpoints[1],
            "target boundary or observation differs")
    for address, data in writes:
        initial[address:address + len(data)] = data
    require(initial == endpoints[0][1], "ordered writes did not reconstruct target state")
    return initial[bp - 4:bp - 2] + initial[bp - 6:bp - 4]


def observe():
    template = dict(direct_profiles()[0], kind=1, behavior=4, hotspot=6, x=32767, y=-32768)
    data = bytearray()
    with original_motion_image() as image:
        for states in itertools.product(range(3), repeat=2):
            for dx, dy, dx2, dy2 in DELTAS:
                row = dict(template, states=states, dx=dx, dy=dy, dx2=dx2, dy2=dy2)
                for retained in itertools.product(RETAINED, repeat=2):
                    data.extend(execute(image, row, retained))
    return bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", type=Path, required=True)
    args = parser.parse_args()
    data = observe()
    require(len(data) == 29160 and hashlib.sha256(data).hexdigest() ==
            "0676bdd77f1a7d134be75424a08ec4a8c16365d063a878374073366b4d127430",
            "original target projection changed")
    with tempfile.TemporaryDirectory(dir="/dev/shm") as directory:
        path = Path(directory) / "targets.bin"
        subprocess.run([args.api.resolve(), "--actor-targets", path], cwd=ROOT, timeout=90,
                       env=dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy"), check=True)
        require(path.read_bytes() == data, "native targets differ")
    print(f"actor_targets_original=ok cases={len(data) // 4} bytes={len(data)} observed_twice=1")
