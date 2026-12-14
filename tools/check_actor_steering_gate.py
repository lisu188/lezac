"""Replay the clock and distance gates for the authenticated steering vectors."""
import argparse
import hashlib
from pathlib import Path
import struct

from export_actor_steering_vectors import VECTORS_SHA

ROOT = Path(__file__).resolve().parents[1]


def verify(vectors):
    raw = vectors.read_bytes()
    if hashlib.sha256(raw).hexdigest() != VECTORS_SHA:
        raise ValueError('Canonical steering vectors differ')

    import unicorn
    from unicorn.unicorn_py3.unicorn import uclib
    import actor_steering_oracle as original
    from capture_original_debris_wrap import OriginalUpdater

    library = Path(uclib._name).resolve(strict=True)
    if original.sha(library.read_bytes()) != original.LIB_SHA or not any(
            line.endswith(str(library)) for line in Path('/proc/self/maps').read_text().splitlines()):
        raise ValueError('Unexpected steering CPU library')

    machine = OriginalUpdater((ROOT / 'LEZAC.EXE').read_bytes())
    cpu, ds, stack, bp = machine.cpu, 0x1aa20, 0x70000, 0x3fdc
    visits = []

    def observe_gate(_cpu, address, _size, _context):
        visits.append(address)

    for ip in (0x1710d, 0x1712b):
        cpu.hook_add(unicorn.UC_HOOK_CODE, observe_gate, begin=ip, end=ip)

    count = excluded = 0
    for case, dx, dy, speed, vx, vy, _, legacy in struct.iter_unpack('<IhhHhhBB', raw[44:]):
        values, patches = original.make_case(case, dict(
            bp=bp, mode=1, flags=0x202, floor=0x200, dx=dx, dy=dy, speed=speed))
        for tick in (96, 97):
            cpu.mem_write(ds, machine.initial)
            cpu.mem_write(stack, bytes(65536))
            for address, data in patches:
                cpu.mem_write(address, data)
            for address, value in ((0xc1e8, 24), (0x2072, 65535), (0x78c2, tick)):
                cpu.mem_write(ds + address, struct.pack('<H', value))
            cpu.mem_write(ds + 0x1afe, struct.pack('<I', 0x12345678))
            cpu.mem_write(stack + bp - 14, struct.pack('<hh', -222, 321))
            for register, value in zip(original.REGS, values):
                cpu.reg_write(register, value)

            # Begin before the period test, not at the homing call in the corpus.
            visits.clear()
            cpu.emu_start(0x170d7, 0x1714f, count=65536)
            regs = tuple(cpu.reg_read(register) for register in original.REGS)
            if (regs[7], regs[12], regs[11], regs[6]) != (0x1000, 0x714f, values[11], bp):
                raise ValueError(f'Case {case}: original endpoint or stack differs')
            if cpu.mem_read(0x10000, len(machine.code)) != machine.code:
                raise ValueError(f'Case {case}: executable changed')
            actual = struct.unpack('<hh', cpu.mem_read(stack + bp - 14, 4))
            if visits != ([0x1710d] if tick == 96 else []) or actual != ((vy, vx) if tick == 96 else (-222, 321)):
                raise ValueError(f'Case {case}, tick {tick}: gate or velocity differs')
            if cpu.mem_read(ds + 0x1afe, 4) != struct.pack('<I', 0x12345678):
                raise ValueError(f'Case {case}: unexpected random draw')
        count += 1
        excluded += not legacy
    if (count, excluded) != (2136, 39):
        raise ValueError('Steering gate coverage differs')
    print(f'actor_steering_gate=ok homing={count} off_gate={count} legacy_exclusions_checked={excluded} '
          f'instructions={machine.steps} natural_route=0')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--vectors', required=True, type=Path)
    verify(parser.parse_args().vectors)
