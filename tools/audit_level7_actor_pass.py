"""Reproduce the Level 7 handoff from the private DOS capture with pinned Linux Unicorn."""
import argparse
from collections import Counter
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import zipfile

import unicorn
from unicorn.unicorn_py3.unicorn import uclib
from unicorn.x86_const import (UC_X86_INS_IN, UC_X86_INS_OUT, UC_X86_REG_CS, UC_X86_REG_DS,
                               UC_X86_REG_IP)

from audit_boss_effects import ARCHIVE_SHA
from campaign_actor_backing import original_backing
from frame_camera_oracle import EXE_SHA, LIB_SHA, REGS, sha
from level1_fidelity import EvidenceError, require
from natural_campaign_clear import (CLEAR, CPU_CURSOR_SHA, CPU_HANDOFF_SHA, CPU_INK_SHA,
                                    CPU_LIVE_SHA, DOS_CLOCK, FIRST)
from natural_level2 import native_damage

# Original PSP + 16 paragraphs. Keep the stack and all registers other
# than CS and DS synthetic: the capture did not retain the register file.
CS, DS = 0x02ad, 0x0d4f
TILES, WORDS = 0x3fb40, 0x417c0
POST_SHA = '7340a96630ede64fb6cf2f684a0412b5be7911313c1cf56443f3fe7a428a9761'
DELTA_SHA = '27fc4570b6ab449dcb24e094be273b15fcdbb1accd233d7b243025193713f91c'


def verify_library():
    require(unicorn.__version__ == '2.1.4' and
            not any(k in os.environ for k in ('LD_PRELOAD', 'LIBUNICORN_PATH')),
            'unexpected Level 7 replay interpreter')
    path = Path(uclib._name).resolve(strict=True)
    require(sha(path.read_bytes()) == LIB_SHA and
            any(line.endswith(str(path)) for line in Path('/proc/self/maps').read_text().splitlines()),
            'actual Level 7 replay library differs')


def code_image():
    exe = (Path(__file__).resolve().parents[1] / 'LEZAC.EXE').read_bytes()
    require(len(exe) == 52384 and sha(exe) == EXE_SHA, 'unexpected LEZAC.EXE')
    header = struct.unpack_from('<14H', exe)
    count, start, size = header[3], header[12], header[4] * 16
    require((count, start, size) == (468, 28, 0x770), 'unexpected MZ header')
    image = bytearray(exe[size:])
    for offset, segment in struct.iter_unpack('<HH', exe[start:start + 4 * count]):
        pos = segment * 16 + offset
        value, = struct.unpack_from('<H', image, pos)
        struct.pack_into('<H', image, pos, (value + CS) & 0xffff)
    return bytes(image[:(DS - CS) * 16])


def replay(tick, code, initial, planes, palette):
    require(len(initial) == 65536 and len(planes) == 21840, f'{tick}: truncated DOS sample')

    def word(addr):
        return struct.unpack_from('<H', initial, addr)[0]

    require(word(0x1af8) + 16 == CS and initial[0x79b7] == 7 and
            word(0x78c2) == DOS_CLOCK + tick - FIRST and word(0xc204) == 140 and
            word(0xc1e0) == word(0x6612) == 0 and
            word(0xc1fe) * 16 == word(0xc1e2) * 16 == TILES and
            word(0x206e) * 16 == word(0x6614) * 16 == WORDS, f'{tick}: DOS frame layout differs')
    cpu = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_16)
    cpu.mem_map(0, 1 << 20)
    cpu.mem_write(CS * 16, code)
    cpu.mem_write(DS * 16, initial)
    cpu.mem_write(TILES, planes[:7280])
    cpu.mem_write(WORDS, planes[7280:])
    registers = (0, 0, 0, 0, 0, 0, 0xe040, CS, DS, DS, 0x7000, 0xe000, 0x7a57, 0x202)
    for register, value in zip(REGS, registers, strict=True):
        cpu.reg_write(register, value)

    def unexpected(*_):
        raise EvidenceError(f'{tick}: unexpected interrupt or input port')

    def output(_, port, width, value, user):
        require(width == 1 and port in (0x3c8, 0x3c9), f'{tick}: non-palette output')
        palette[port] += 1

    cpu.hook_add(unicorn.UC_HOOK_INTR, unexpected)
    cpu.hook_add(unicorn.UC_HOOK_INSN, unexpected, None, 1, 0, UC_X86_INS_IN)
    cpu.hook_add(unicorn.UC_HOOK_INSN, output, None, 1, 0, UC_X86_INS_OUT)
    # Distinguish a carried clock sample from a write of the same value.
    writes = []

    def record(machine, access, address, width, value, user):
        writes.append(machine.reg_read(UC_X86_REG_IP))

    watch = None
    if word(0x78c2) % 30 == 0:
        watch = cpu.hook_add(unicorn.UC_HOOK_MEM_WRITE, record, None, DS * 16 + 0x2074, DS * 16 + 0x2075)

    # Split the original instruction stream without injecting data at the split.
    samples = []
    for first, last in ((0x7a57, 0x7eea), (0x7eea, 0x8283)):
        cpu.emu_start(CS * 16 + first, CS * 16 + last, count=2_000_000)
        require(cpu.reg_read(UC_X86_REG_CS) == CS and cpu.reg_read(UC_X86_REG_DS) == DS and
                cpu.reg_read(UC_X86_REG_IP) == last, f'{tick}: replay missed {last:04x}')
        samples.append((bytes(cpu.mem_read(DS * 16, 65536)),
                        bytes(cpu.mem_read(TILES, 7280) + cpu.mem_read(WORDS, 14560))))
        if last == 0x7eea and watch is not None:
            cpu.hook_del(watch)
    require(cpu.mem_read(CS * 16, len(code)) == code, f'{tick}: program changed')
    return samples, writes


def audit(capture):
    verify_library()
    code = code_image()
    data = capture.read_bytes()
    require(sha(data) == ARCHIVE_SHA, 'unexpected Level 7 observation')
    handoff, replayed, deltas = hashlib.sha256(), hashlib.sha256(), hashlib.sha256()
    live, cursors, ink = hashlib.sha256(), hashlib.sha256(), hashlib.sha256()
    palette, changes, sites = Counter(), Counter(), Counter()
    different = carried = 0
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for tick in range(FIRST, CLEAR + 1):
            initial = archive.read(f'ds-7-{tick}-present.bin')
            planes = archive.read(f'planes-{tick}-present.bin')
            ((mid, terrain), (post, final)), writes = replay(tick, code, initial, planes, palette)
            tag = struct.pack('<H', tick)
            handoff.update(tag + original_backing(mid) + mid[0x1afe:0x1b02] + terrain)
            live.update(json.dumps(native_damage(mid), sort_keys=True, separators=(',', ':')).encode('ascii'))
            sites.update(writes)
            before, now = (int.from_bytes(ds[0x2074:0x2076], 'little') for ds in (initial, mid))
            if (DOS_CLOCK + tick - FIRST) % 30 == 0 and before != 0x9db4 and not writes:
                require(now == before, f'{tick}: carried clock sample changed')
                carried += 1
            else:
                cursors.update(struct.pack('<HH', tick, now))
            ink.update(struct.pack('<HB', tick, mid[0x661e]))
            # Later samples are comparison targets, never emulator inputs.
            observed = archive.read(f'ds-7-{tick}-post_update.bin')
            require(final == archive.read(f'planes-{tick}-post_update.bin') and
                    original_backing(post) == original_backing(observed) and
                    post[0x1afe:0x1b02] == observed[0x1afe:0x1b02], f'{tick}: DOS endpoint differs')
            replayed.update(post + final)
            delta = bytes(x ^ y for x, y in zip(post, observed, strict=True))
            deltas.update(tag + delta)
            if post != observed:
                different += 1
                changes.update(i for i, v in enumerate(delta) if v)
    verify_library()
    require(replayed.hexdigest() == POST_SHA and deltas.hexdigest() == DELTA_SHA,
            'full post-update stream or exact DOS differences changed')
    require(palette == {0x3c8: 2312, 0x3c9: 6936}, 'palette port counts differ')
    require(carried == 44 and sites == {0x3163: 8, 0x3a73: 3, 0x5e81: 2}, 'clock word writes differ')
    require(cursors.hexdigest() == CPU_CURSOR_SHA and ink.hexdigest() == CPU_INK_SHA,
            'Level 7 replay scratch differs')
    require(live.hexdigest() == CPU_LIVE_SHA, 'Level 7 replay damage differs')
    require(handoff.hexdigest() == CPU_HANDOFF_SHA, 'Level 7 instruction handoff differs')
    return dict(frames=CLEAR - FIRST + 1, handoff=handoff.hexdigest(), carried_clock_samples=carried,
                different_frames=different,
                offsets={hex(i): n for i, n in sorted(changes.items())}, whole_game_claim=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    print(audit(parser.parse_args().capture))
