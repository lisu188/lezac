"""Compare both owned player updates with the original contact and integration step."""

import argparse
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import tempfile

import actor_motion_oracle as motion
from actor_motion_audit import ROOT, original_motion_image
from nonplayer_motion_oracle import REGS, UC_X86_INS_IN, UC_X86_INS_OUT, require, unicorn

VALUES = (-32768, -32767, -257, -1, 0, 1, 255, 256, 32767)


def vectors():
    for vx in range(-32768, 32768):
        yield (100, 100, vx, 0, 0, 0, 4 if vx < 0 else 8)
    for mask in range(16):
        for i, vx in enumerate(VALUES):
            for j, vy in enumerate(VALUES):
                fx = (73 * i + 151 * j + 17 * mask) % 256
                yield (32767 if i % 2 else -32768, 32767 if j % 2 else -32768,
                       vx, vy, fx, 255 - fx, mask)


def execute(image, observed):
    row = dict(motion.profiles()[0], mode=0, kind=0, behavior=0)
    entry, patches = motion.make_case(0, row)
    entry = (*entry[:12], 0x738f, entry[13])
    initial, _ = motion.compact_initial(image, patches)
    bp = 0x70000 + entry[6]
    stack = bp - 48
    engine = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_16)
    engine.mem_map(0, 1048576)
    engine.mem_write(0, bytes(initial))
    writes = []

    def write(uc, access, address, size, value, user):
        require((address - bp, size) in ((-44, 2), (-46, 2), (-12, 2), (-14, 2), (-16, 1), (-17, 1)),
                "unexpected common response write")
        writes.append((address - stack, value.to_bytes(size, "little")))

    def unexpected(*unused):
        raise ValueError("unexpected interrupt or port access")

    engine.hook_add(unicorn.UC_HOOK_INTR, unexpected)
    for opcode in (UC_X86_INS_IN, UC_X86_INS_OUT):
        engine.hook_add(unicorn.UC_HOOK_INSN, unexpected, None, 1, 0, opcode)
    if observed:
        engine.hook_add(unicorn.UC_HOOK_MEM_WRITE, write)
    engine.reg_write_batch(tuple(zip(REGS, entry, strict=True)))
    # Each input starts at the same BP with pristine registers and 48 local bytes.
    context = engine.context_save()
    results = bytearray()
    state = hashlib.sha256()
    for x, y, vx, vy, fx, fy, mask in vectors():
        locals_ = initial[stack:bp]
        struct.pack_into("<hh", locals_, 2, y, x)
        struct.pack_into("<hh", locals_, 34, vy, vx)
        locals_[31:33] = bytes((fy, fx))
        locals_[12:16] = bytes(bool(mask & side) for side in (8, 4, 1, 2))
        engine.mem_write(stack, bytes(locals_))
        engine.context_restore(context)
        writes.clear()
        engine.emu_start(0x1738f, 0x1741e, count=80)
        regs = engine.reg_read_batch(REGS)
        require(regs[6:12] == entry[6:12] and regs[12] == 0x741e, "unexpected return or frame")
        final = engine.mem_read(stack, 48)
        if observed:
            for offset, raw in writes:
                locals_[offset:offset + len(raw)] = raw
            require(locals_ == final, "ordered writes did not reconstruct endpoint")
        state.update(struct.pack("<13HI", *regs))
        state.update(final)
        # Y precedes X in the frame. Emit X, Y, VX, VY, fracX, fracY.
        results.extend(final[4:6] + final[2:4] + final[36:38] + final[34:36] + final[31:33][::-1])
    memory = engine.mem_read(0, 1048576)
    require(memory[:stack] == initial[:stack] and memory[bp:] == initial[bp:], "nonlocal memory changed")
    return bytes(results), state.digest()


def observe():
    with original_motion_image() as image:
        data, state = execute(image, True)
        require((data, state) == execute(image, False), "observation affected original")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", type=Path, required=True)
    args = parser.parse_args()
    data = observe()
    require(len(data) == 668320 and hashlib.sha256(data).hexdigest() ==
            "327e2334a03e34bdc70b7ff4b963b482fb5d7c608b019b5a739fc63b447b0461",
            "original contact endpoint stream changed")
    with tempfile.TemporaryDirectory(dir="/dev/shm") as directory:
        path = Path(directory) / "contact.bin"
        subprocess.run([args.api.resolve(), "--actor-contact-step", path], cwd=ROOT, timeout=90,
                       env=dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy"), check=True)
        require(path.read_bytes() == data, "native contact endpoints differ")
    print(f"actor_contact_step_original=ok cases={len(data) // 10} bytes={len(data)} observed_twice=1")
