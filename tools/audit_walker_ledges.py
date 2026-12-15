"""Audit the walker ledge branch with distinct original and adjusted X locals."""

import argparse
import hashlib
from itertools import product
import os
from pathlib import Path
import struct
import subprocess

import actor_motion_oracle as motion
import nonplayer_motion_oracle as prefix
from nonplayer_motion_oracle import require, unicorn

ROOT = Path(__file__).resolve().parents[1]
VELOCITIES = (-32768, -214, -1, 0, 1, 214, 32767)
SPEEDS = (0, 1, 214, 32767, 32768, 65535)
TILES = (0, 1, 0x4d, 0x52, 0x53)


def execute(initial, entry):
    endpoints = []
    writes = []
    instructions = 0

    def watch(uc, address, size, user):
        nonlocal instructions
        instructions += 1

    def write(uc, access, address, size, value, user):
        require(size in (1, 2) and (0x51bd4 <= address and address + size <= 0x51bd4 + 38 or
                                   0x73000 <= address and address + size <= 0x74000),
                "write outside actor or stack")
        writes.append((address, size, value))

    def unexpected(*unused):
        raise ValueError("unexpected interrupt or port access")

    for observed in (True, False):
        engine = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_16)
        engine.mem_map(0, 1048576)
        engine.mem_write(0, bytes(initial))
        for register, value in zip(prefix.REGS, entry):
            engine.reg_write(register, value)
        engine.hook_add(unicorn.UC_HOOK_INTR, unexpected)
        for opcode in (prefix.UC_X86_INS_IN, prefix.UC_X86_INS_OUT):
            engine.hook_add(unicorn.UC_HOOK_INSN, unexpected, None, 1, 0, opcode)
        if observed:
            engine.hook_add(unicorn.UC_HOOK_CODE, watch)
            engine.hook_add(unicorn.UC_HOOK_MEM_WRITE, write)
        engine.emu_start(0x17018, 0x1732c, count=512)
        registers = tuple(engine.reg_read(reg) for reg in prefix.REGS)
        require(registers[7:9] == entry[7:9] and registers[12] == 0x732c and registers[11] == entry[11],
                "unexpected endpoint or caller stack")
        final = bytes(engine.mem_read(0, 1048576))
        require(final[0x10000:prefix.DATA] == initial[0x10000:prefix.DATA], "code changed")
        endpoints.append((registers, final))
        del engine
    require(endpoints[0] == endpoints[1] and writes, "instrumentation affected original")
    for address, size, value in writes:
        initial[address:address + size] = value.to_bytes(size, "little")
    require(initial == final, "ordered writes did not reconstruct endpoint")
    packet = prefix.packet(final, registers)
    return struct.pack("<hh3sBI", packet[2], packet[6], packet[0][22:25], packet[21], instructions)


def observe():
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

    base = motion.profiles()[0]
    output = bytearray()
    for vx, speed, left, right in product(VELOCITIES, SPEEDS, TILES, TILES):
        row = dict(base, mode=0, kind=1, behavior=3, edges=2, x=80, y=80, vx=vx, vy=0,
                   left_set=0, right_set=255, ai0=speed, tiles=(left, 1, 1, right))
        entry, patches = motion.make_case(0, row)
        patches.append((0x70000 + row["bp"] - 44, struct.pack("<h", 87)))
        initial, _ = motion.compact_initial(image, patches)
        output.extend(execute(initial, entry))
    require(exe == (ROOT / "LEZAC.EXE").read_bytes() and prefix.sha(library.read_bytes()) == prefix.LIB_SHA,
            "original or library changed during observation")
    return bytes(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", type=Path, required=True)
    args = parser.parse_args()
    data = observe()
    require(len(data) == 12600 and hashlib.sha256(data).hexdigest() ==
            "9770b000e98114dad1c5f25ce86b8b8c475148c646d43b323910a6f2a39b9339",
            "original walker endpoint stream changed")
    native = subprocess.check_output([args.api.resolve(), "--walker-ledges"], cwd=ROOT, timeout=90,
                                     env=dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy"))
    require(native.splitlines() == [data.hex().encode("ascii")], "native walker endpoints differ")
    print(f"walker_ledges=ok cases={len(data) // 12} bytes={len(data)} observed_twice=1 native=1")
