"""Run small actor audits from the same verified, relocated original image."""

from contextlib import contextmanager
import os
from pathlib import Path
import struct

import nonplayer_motion_oracle as prefix
from nonplayer_motion_oracle import REGS, UC_X86_INS_IN, UC_X86_INS_OUT, require, unicorn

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


def actor_prefix(image, initial, entry, stop, visits):
    """Observe the original actor prologue twice; replay every observed write."""
    require(initial[0x10000:0x1aa20] == image[:0xaa20] and entry[7] == 0x1000 and entry[12] == 0x6053,
            "original code or entry changed")

    def unexpected(*unused):
        raise ValueError("unexpected interrupt or port access")

    writes = []
    steps = []

    def store(uc, access, address, size, value, user):
        require(size in (1, 2) and 0x1aa20 <= address <= 1048576 - size, "unexpected actor prefix write")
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
            for address in visits:
                engine.hook_add(unicorn.UC_HOOK_CODE, visit, None, address, address)
        engine.emu_start(0x16053, 0x10000 + stop, count=10000)
        regs = engine.reg_read_batch(REGS)
        require(regs[7:9] == entry[7:9] and regs[10] == entry[10] and regs[6] == ((entry[11] - 2) & 0xffff) and
                regs[12] == stop, "unexpected actor prefix exit")
        endpoints.append((regs, bytes(engine.mem_read(0, 1048576))))
        del engine
    require(steps == list(visits) and endpoints[0] == endpoints[1],
            "actor prefix boundary or observation differs")
    for address, data in writes:
        initial[address:address + len(data)] = data
    require(initial == endpoints[0][1], "ordered writes did not reconstruct actor prefix state")
    return initial
