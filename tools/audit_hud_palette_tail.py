"""Audit the gameplay HUD tail against LEZAC.EXE at 1000:806A..81F6 (exclusive)."""
import argparse
import hashlib
from pathlib import Path
import struct

import unicorn
from unicorn.x86_const import UC_X86_INS_IN, UC_X86_INS_OUT

from audit_gran_orbit import original_image, verify_engine
from boss_links_oracle import DATA, REGS
from check_boss_links_fixture import ROOT, require

ENTRY = (0xa55a, 0x1234, 0x5678, 0xabcd, 0x1357, 0x2468, 0x3ffe,
         0x1000, 0x1aa2, 0x40, 0x7000, 0x3fe4, 0x806a, 0x202)


def initial(image, mode, value):
    ram = bytearray(1 << 20)
    ram[0x10000:0x10000+len(image)] = image

    def word(address, n):
        struct.pack_into('<H', ram, DATA + address, n)

    def put(address, data):
        ram[DATA+address:DATA+address+len(data)] = bytes(data)

    shake = (0, 1, 7)[value % 3]
    word(0x1afa, 0x200)
    put(0x1afe, struct.pack('<I', 0x1234ab00 + value))
    word(0x2076, 0)
    word(0x207e, 1600 if mode == 3 else 199)
    word(0x2080, 250 if mode == 8 else 249 if mode == 7 else 0)
    if mode >= 6:
        # A seed at column zero probes the preceding physical word at 0xfffe.
        struct.pack_into('<H', ram, 0x5fffe, 0x1234)
        put(0x79c8, [0xab])
        put(0x6620 + (249 if mode >= 7 else 0) * 15, [0x3c] * 15)
    word(0x2082, 0xa55a)
    put(0x208c, [2])
    word(0x2098, 8)
    word(0x209a, shake)
    word(0x209c, int(shake != 0))
    word(0x78c2, value)
    word(0x78c4, (0x4001, 0x4001, 0x4000, 0x7fff, 0x8001, 0x3fff, 0, 0, 0)[mode])
    put(0x79a3, [114])
    put(0x79ad, [20])
    put(0x79b2, [0 if mode == 0 else 1 + value % 46])
    put(0x79b4, [107])
    put(0x79b7, [1])
    put(0x79cb, [min((value // 3) % 4, 2)])
    put(0x79ce, [245, 230])
    put(0x79d2, [value, 63, 1, 40, 20, 30])
    put(0x79dc, [1, 1, 41, 40, 20, 30 if (value // 3) % 4 == 2 else value])
    for address, n in ((0xc204, 60), (0xc206, 33), (0xc1e0, 0), (0xc1e2, 0x4000),
                       (0xc1fe, 0x4000), (0x6612, 0), (0x6614, 0x5000),
                       (0x206e, 0x5000), (0x2066, 120)):
        word(address, n)
    ram[0x40000:0x40000+1980] = bytes([77 if mode == 1 else 0]) * 1980
    ram[0x50000:0x50000+3960] = struct.pack('<H', 0x1234) * 1980
    if mode >= 7:
        # Nonzero margins keep the expanding perimeter inside the word plane.
        for row in range(1, 9):
            start = 0x50000 + 2 * (60 * row + 7)
            ram[start:start+32] = bytes(32)
    return bytes(ram)


def execute(ram):
    engine = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_16)
    engine.mem_map(0, len(ram))
    engine.mem_write(0, ram)
    for reg, value in zip(REGS, ENTRY, strict=True):
        engine.reg_write(reg, value)
    ports = []

    def forbidden(*unused):
        raise ValueError('Unexpected interrupt or input')

    def output(uc, port, size, value, user):
        require(port == (0x3c9 if len(ports) % 4 else 0x3c8) and size == 1, 'Unexpected DAC output')
        ports.append(value)

    engine.hook_add(unicorn.UC_HOOK_INTR, forbidden)
    engine.hook_add(unicorn.UC_HOOK_INSN, forbidden, None, 1, 0, UC_X86_INS_IN)
    engine.hook_add(unicorn.UC_HOOK_INSN, output, None, 1, 0, UC_X86_INS_OUT)
    engine.emu_start(0x1806a, 0x181f6, count=500000)
    regs = tuple(engine.reg_read(reg) for reg in REGS)
    require((regs[7], regs[12]) == (0x1000, 0x81f6), 'Wrong endpoint')
    end = bytes(engine.mem_read(0, len(ram)))
    require(end[:DATA] == ram[:DATA], 'Changed code')
    return end, regs, bytes(ports)


def project(end, ports):
    ds = end[DATA:DATA+65536]
    palette = bytearray(768)
    require(len(ports) % 4 == 0, 'Partial DAC write')
    for index, r, g, b in struct.iter_unpack('4B', ports):
        for c, value in enumerate((r, g, b)):
            value &= 63
            palette[3 * index + c] = value << 2 | value >> 4
    return (ds[0x1afe:0x1b02] + ds[0x2098:0x209c] + ds[0x207e:0x2084] +
            bytes(ds[i] for i in (0x208c, 0x79a3, 0x79ad, 0x79b2, 0x79cb)) +
            ds[0x78c4:0x78c6] + ds[0x79ce:0x79d0] + ds[0x79d2:0x79d8] +
            ds[0x79dc:0x79e2] + end[0x40000+60:0x40000+120] +
            end[0x50000+120:0x50000+240] + palette)

def digest(records):
    value = 14695981039346656037
    for byte in records:
        value = ((value ^ byte) * 1099511628211) & 0xffffffffffffffff
    return value



def capture(image):
    # The final three groups seed zero: isolated, against 128 zeros at slot 250, and full.
    for mode in range(9):
        group = bytearray()
        for value in range(256):
            ram = initial(image, mode, value)
            end, _, ports = execute(ram)
            group.extend(project(end, ports))
            if mode >= 6:
                record = DATA + 0x6620 + (249 if mode >= 7 else 0) * 15
                group.append(end[DATA+0x79c8])
                group.extend(end[record:record+15])
                group.extend(end[0x50000:0x50000+3960])
                group.extend(end[0x5fffe:0x60000])
        yield bytes(group)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--actual', type=Path, help='optional lezac_gameplay_api_test --hud-palette-tail output')
    args = parser.parse_args()
    verify_engine()
    image = original_image()
    groups = list(capture(image))
    verify_engine()
    require(image == original_image(), 'Original executable changed')
    expected = b''.join(groups)
    sha = hashlib.sha256(expected).hexdigest()
    require(len(expected) == 5319936 and
            sha == '72864b039191473adf5bebc6b6cfeabad30667e10af46374a6dea042b3de4149',
            'Original HUD tail output changed')
    fixture = (ROOT / 'tests/gameplay_api_test.cpp').read_text(encoding='utf-8')
    for group in groups:
        require(f'0x{digest(group):016x}ull' in fixture, 'HUD tail digest missing')
    if args.actual is not None:
        actual = args.actual.read_bytes()
        require(len(expected) == len(actual), 'HUD tail projection size differs')
        if actual != expected:
            at = next(i for i, pair in enumerate(zip(expected, actual)) if pair[0] != pair[1])
            raise ValueError(f'HUD tail byte {at}: expected {expected[at]}, got {actual[at]}')
    print(f'hud_palette_tail=ok cases=2304 bytes={len(expected)} sha256={sha} '
          f'app_compared={int(args.actual is not None)}')


if __name__ == '__main__':
    main()
