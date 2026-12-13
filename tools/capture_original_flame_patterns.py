"""Reproduce the flame-pattern fixture with Unicorn 2.1.4 and the shipped MZ."""
import argparse
import struct
from pathlib import Path

from capture_original_debris_wrap import OriginalUpdater

DATA = 0x1aa20
CAPACITY = 198


def initialize(raw, width, count):
    original = OriginalUpdater(raw)
    cpu = original.cpu
    cpu.mem_write(DATA + 0x1afa, bytes(2))
    cpu.mem_write(DATA + 0x2076, struct.pack('<6H', count, 0, 0, 0x209e, 199, 0))
    cpu.mem_write(DATA + 0x2093, bytes(0x6611 - 0x2093))
    cpu.mem_write(DATA + 0x6612, struct.pack('<HH', 0, 0x5000))
    cpu.mem_write(DATA + 0xc1e0, struct.pack('<HH', 0, 0x4000))
    cpu.mem_write(DATA + 0xc1fe, struct.pack('<H', 0x4000))
    cpu.mem_write(DATA + 0xc204, struct.pack('<H', width))
    for i in range(CAPACITY + 1):
        record = struct.pack('<HH4b3B', 900 + i, 0x2100 + i, 0, 0, 0, 0,
                             1 + i % 4, 0x75, 4)
        cpu.mem_write(DATA + 0x209e + 11 * i, record)
        cpu.mem_write(DATA + 0x78d6 + i, bytes([1 + i]))
    return original


def execute(original, start, end, stack, expected_sp):
    cpu, x86 = original.cpu, original.x86
    for reg, value in ((x86.UC_X86_REG_CS, 0x1000), (x86.UC_X86_REG_DS, 0x1aa2),
                       (x86.UC_X86_REG_SS, 0x8000), (x86.UC_X86_REG_BP, 0xfff0),
                       (x86.UC_X86_REG_SP, 0xff00), (x86.UC_X86_REG_EFLAGS, 0x202)):
        cpu.reg_write(reg, value)
    cpu.mem_write(0x8ff00, stack)
    original.steps = 0
    cpu.emu_start(0x10000 + start, 0x10000 + end, count=2000000)
    if cpu.reg_read(x86.UC_X86_REG_IP) != end or cpu.reg_read(x86.UC_X86_REG_CS) != 0x1000:
        raise ValueError('Original did not reach its end boundary')
    if cpu.reg_read(x86.UC_X86_REG_SP) != expected_sp:
        raise ValueError('Unexpected original stack depth at the observation boundary')
    if bytes(cpu.mem_read(0x10000, len(original.code))) != original.code:
        raise ValueError('Original code changed')


def spawn(original, selector, cell):
    execute(original, 0x414a, 0xff00, struct.pack('<3H', 0xff00, selector, cell), 0xff06)


def live(original):
    return struct.unpack('<H', original.cpu.mem_read(DATA + 0x2076, 2))[0]


class Digest:
    def __init__(self):
        self.value = 0xcbf29ce484222325

    def add(self, data):
        for byte in data:
            self.value = ((self.value ^ byte) * 0x100000001b3) & 0xffffffffffffffff

    def observe(self, original):
        if live(original) > CAPACITY:
            raise ValueError('Original exceeded its flame pool')
        # Count, all 198 records and the unused boundary slot, mass bytes,
        # request and priority latch, shake duration and palette request count.
        for offset, size in ((0x2076, 2), (0x209e, 199 * 11), (0x78d6, 199),
                             (0x2074, 2), (0x799f, 1), (0x78c0, 2), (0x799e, 1),
                             (0x79c4, 1), (0x209a, 2), (0x79cb, 1)):
            self.add(original.cpu.mem_read(DATA + offset, size))


def capacities(raw, selector):
    digest = Digest()
    for count in range(CAPACITY + 1):
        original = initialize(raw, 100, count)
        spawn(original, selector, 7550 if count % 2 else 65535)
        digest.observe(original)
    return digest.value


def overlap(raw, count):
    original = initialize(raw, 100, count)
    cpu = original.cpu
    for cell in (7548, 7552):
        cpu.mem_write(0x40000 + cell, bytes([0x66]))
        cpu.mem_write(0x50000 + 2 * cell, struct.pack('<H', 0x4001))
    digest = Digest()
    for tick in range(70):
        if tick < 12:
            spawn(original, (4, 1, 3, 2)[tick % 4], 7550 + tick % 3)
            digest.observe(original)
        execute(original, 0x45fa, 0x492f, bytes(2), 0xfee4)
        digest.observe(original)
        digest.add(cpu.mem_read(0x40000, 15000))
        digest.add(cpu.mem_read(0x50000, 30000))
    if live(original):
        raise ValueError('Original flames still active after 70 updates')
    return digest.value


def rows(raw):
    for selector in (1, 2, 3, 4):
        yield f'capacity {selector} {capacities(raw, selector):016x}'
    for count in (0, 175, 197, 198):
        yield f'overlap {count} {overlap(raw, count):016x}'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    result = list(rows((root / 'LEZAC.EXE').read_bytes()))
    if args.verify:
        fixture = root / 'tests/gameplay/flame_patterns_original.txt'
        if fixture.read_text(encoding='ascii').splitlines() != result:
            raise ValueError('Original flame patterns differ')
        print('flame_patterns_verified=ok capacities=796 overlapping_passes=280')
    else:
        print(*result, sep='\n')


if __name__ == '__main__':
    main()
