"""Compare every vertical velocity at the original timed, walker and player gravity boundaries."""

import argparse
import hashlib
import os
from pathlib import Path
import struct
import subprocess

from actor_motion_audit import ROOT, original_motion_image
from nonplayer_motion_oracle import REGS, UC_X86_INS_IN, UC_X86_INS_OUT, require, unicorn

BP = 0x73fdc
PATHS = ((0x701c, 0x704e), (0x716e, 0x71a4), (0x6737, 0x6813))


def engine(image):
    def unexpected(*unused):
        raise ValueError("unexpected gravity interrupt or port access")

    uc = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_16)
    uc.mem_map(0, 1048576)
    uc.mem_write(0x10000, bytes(image))
    # Player already has the landing pose. This covers the rebound, not
    # installation of a new animation or the rendering of that pose.
    uc.mem_write(BP + 4, struct.pack("<HH", 0x1bd4, 0x5000))
    uc.mem_write(0x51bd4 + 23, bytes([18]))
    uc.mem_protect(0, 1048576, unicorn.UC_PROT_READ | unicorn.UC_PROT_EXEC)
    uc.mem_protect(0x73000, 4096, unicorn.UC_PROT_READ | unicorn.UC_PROT_WRITE)
    uc.hook_add(unicorn.UC_HOOK_INTR, unexpected)
    for opcode in (UC_X86_INS_IN, UC_X86_INS_OUT):
        uc.hook_add(unicorn.UC_HOOK_INSN, unexpected, None, 1, 0, opcode)
    return uc


def sweep(image, start, stop):
    observed, plain = engine(image), engine(image)
    visits = []
    writes = []
    allowed = {(BP - 46, 2), (BP - 14, 2)}
    if start == 0x716e:
        allowed.add((BP - 32, 1))

    def store(uc, access, address, size, value, user):
        require((address, size) in allowed, "unexpected gravity write")
        writes.append((address - (BP - 58), value.to_bytes(size, "little")))

    observed.hook_add(unicorn.UC_HOOK_CODE, lambda uc, addr, size, user: visits.append(addr))
    observed.hook_add(unicorn.UC_HOOK_MEM_WRITE, store)
    entry = (0xa55a, 0x1234, 0x5678, 0xabcd, 0x1357, 0x2468, 0x3fdc, 0x1000,
             0x1aa2, 0x5000, 0x7000, 0x3fa2, start, 0x202)
    registers = tuple(zip(REGS, entry, strict=True))
    data = bytearray()
    for bottom in (0, 1):
        for word in range(65536):
            visits.clear()
            writes.clear()
            initial = bytearray(58)
            struct.pack_into("<H", initial, 58 - 14, word)
            struct.pack_into("<H", initial, 58 - 46, (word * 73 + 83) & 65535)
            initial[58 - 33] = bottom
            initial[58 - 32] = (0, 1, 0xa5, 0xff)[word % 4]
            initial[58 - 21] = 18
            endpoints = []
            for uc in (observed, plain):
                uc.mem_write(BP - 58, bytes(initial))
                uc.reg_write_batch(registers)
                uc.emu_start(0x10000 + start, 0x10000 + stop, count=40)
                regs = tuple(uc.reg_read_batch(REGS))
                require(regs[6:12] == entry[6:12] and regs[12] == stop,
                        f"gravity caller or stop differs at {start:04x} {word} {bottom}: {regs}")
                endpoints.append((regs, uc.mem_read(BP - 58, 58)))
            require(endpoints[0] == endpoints[1], "observer changed gravity endpoint")
            for offset, raw in writes:
                initial[offset:offset + len(raw)] = raw
            require(initial == endpoints[0][1] and visits[0] == 0x10000 + start,
                    "gravity writes or entry differ")
            data.extend(initial[58 - 46:58 - 44])
            data.extend(initial[58 - 14:58 - 12])
            if start == 0x6737:
                data.append(int(0x16772 in visits))
            else:
                data.extend((initial[58 - 32], len(visits)))
    require(observed.mem_read(0, 1048576) == plain.mem_read(0, 1048576), "final memory differs")
    return data


def observe():
    with original_motion_image() as image:
        return b"".join(sweep(image, start, stop) for start, stop in PATHS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", type=Path, required=True)
    args = parser.parse_args()
    data = observe()
    require(len(data) == 2228224 and hashlib.sha256(data).hexdigest() ==
            "a2e99514b8edebe83e6c4553f26862ddbcb20743c8e8c31458a5b41237d7e9c7", "original gravity endpoints changed")
    native = subprocess.check_output([args.api.resolve(), "--gravity"], cwd=ROOT, timeout=90,
                                     env=dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy"))
    require(native.splitlines() == [data.hex().encode("ascii")], "native gravity endpoints differ")
    print(f"actor_gravity=ok cases=393216 bytes={len(data)} observed_twice=1 native=1")
