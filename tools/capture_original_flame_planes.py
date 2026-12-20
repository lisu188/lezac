"""Reproduce the controlled flame-pass fixture using Unicorn 2.1.4."""
import argparse
import struct
from pathlib import Path

from capture_original_debris_wrap import OriginalUpdater

TILES = 0x40000
WORDS = TILES + 2000  # Pascal heap layout for a 60 x 33 map.
DATA = 0x1aa20

# name, start cell, horizontal/vertical step, target byte/word, lifetime, glyph, old byte
CASES = (
    ('inside', 61, 1, 0, 0, 0, 3),
    ('occupied', 62, -1, 0, 1, 0, 3),
    ('past_end', 1979, 1, 0, 0, 0, 3),
    ('return', 1980, -1, 0, 0, 0, 3),
    ('bottom', 1940, 0, 1, 0, 0, 3),
    ('up', 10, 0, -1, 0, 0, 2),
    ('underflow', 0, -1, 0, 0, 0, 3),
    ('overflow', 65535, 1, 0, 0, 0, 3),
    ('diagonal', 65500, 1, 1, 0, 0, 3),
    ('negative_diagonal', 60, -1, -1, 0, 0, 3),
    ('stamp_low', 1999, 1, 0, 0, 0, 2),
    ('stamp_high', 2000, 1, 0, 0, 0, 2),
    ('replace_flame', 2002, -1, 0, 0x75, 0, 3),
    ('retain_source', 2001, 1, 0, 0, 0, 2, 0x75, 0x67),
    ('expire_on_move', 0, -1, 0, 0, 0, 1),
    ('expire_blocked', 2000, 1, 0, 0x67, 0, 1),
    ('expire_other_glyph', 2000, 1, 0, 0, 0, 1, 0x74),
    ('fragment', 61, 1, 0, 0x67, 0x4001, 3),
    ('fragment_tail', 1979, 1, 0, 0x68, 0x4000, 3),
    ('fragment_upper', 32769, 1, 0, 0x69, 0x4001, 3),
    ('fragment_last', 65534, 1, 0, 0x70, 0x7fbd, 3),
    ('collapse', 32769, 1, 0, 0x67, 2, 3),
    ('collapse_tail', 1980, 1, 0, 0x67, 3, 3),
    ('chain', 61, 1, 0, 0x66, 0x4001, 3),
    ('chain_upper', 32769, 1, 0, 0x66, 0x4001, 3),
    ('chain_tail', 1979, 1, 0, 0x66, 0x4001, 3),
    ('chain_expire', 65535, 1, 0, 0x66, 0x4001, 1),
    ('chain_zero', 0, -1, 0, 0x66, 0, 3),
    ('chain_shared_byte', 63535, 1, 0, 0x66, 0x4066, 3),
    ('shared_glyph', 63535, 1, 0, 0, 0x4000, 3),
    ('shared_fragment', 63535, 1, 0, 0x67, 0x4067, 3),
    ('word_end', 32768, -1, 0, 0x67, 0x7fff, 3),
)


def flagged_chains():
    # Three live slots: an older duplicate or a wrong tag must not win.
    # Step, lifetime, selected index, flame mass, incoming X/Y and collapse weight.
    directions = (
        ('left', -1, 0, 3, 0, 1, -127, 13, 2),
        ('right', 1, 0, 3, 1, 3, -40, 13, 11),
        ('diagonal', 1, 1, 2, 2, 221, 127, 100, 254),
        ('expire', 0, -1, 1, 1, 9, 0, -27, 8),
    )
    for word in (0x8000, 0x8001, 0xbfff, 0xc000, 0xc001, 0xffff,
                 0x8066, 0xbf66, 0xc066, 0xff66):
        shared = (word & 0xff) == 0x66
        target = 63536 if shared else 62
        for direction, dx, dy, timer, selected, mass, vx, vy, weight in directions:
            # At 63536 the chain stamp also changes the low byte of the word.
            records = bytearray()
            for index in range(3):
                if shared:
                    tag = (word | 0xff) if index == selected else word
                else:
                    tag = word if index <= selected else word ^ 3
                x, y, w = (vx, vy, weight) if index == selected else (31 - index, 19 + index, 2 + index)
                if word >= 0xc000:
                    records += struct.pack('<HH4b3B', target, tag, x, y, -31, 47, 3, 102, 7)
                else:
                    offset = 2 * target & 65535
                    records += struct.pack('<3H4bH3B', offset, offset, tag, x, y, -31, 47, 731, 7, 9, w)
            cell = target - dx - 60 * dy
            yield (f'chain_{word:04x}_{direction}', cell, dx, dy, 0x66, word, timer), mass, bytes(records)


def digest(raw):
    result = 0xcbf29ce484222325
    for value in raw:
        result = ((result ^ value) * 0x100000001b3) & 0xffffffffffffffff
    return f'{result:016x}'


def prepare_flame_pass(raw, case, mass, bank=b'', *, velocity=None):
    original = OriginalUpdater(raw)
    _, cell, dx, dy, tile, word, timer, *extra = case
    glyph, origin = (extra + [0x75, 0x75])[:2]
    cpu, x86 = original.cpu, original.x86
    cpu.mem_write(DATA, original.initial)
    cpu.mem_write(DATA + 0x1afa, bytes(2))
    cpu.mem_write(DATA + 0x2076, struct.pack('<6H', 1, 0, 0, 0x209e, 199, 0))
    cpu.mem_write(DATA + 0x2093, bytes(0x6611 - 0x2093))
    cpu.mem_write(DATA + 0x6620, bytes(250 * 15))
    cpu.mem_write(DATA + 0x6612, struct.pack('<HH', 0, WORDS >> 4))
    cpu.mem_write(DATA + 0xc1e0, struct.pack('<HH', 0, TILES >> 4))
    cpu.mem_write(DATA + 0xc1fe, struct.pack('<H', TILES >> 4))
    cpu.mem_write(DATA + 0xc204, struct.pack('<H', 60))
    cpu.mem_write(DATA + 0x78d6, bytes([mass]))
    counts = None
    if bank:
        fragment = word >= 0xc000
        if tile != 0x66 or word < 0x8000 or len(bank) != 3 * (11 if fragment else 15):
            raise ValueError('Invalid flagged chain setup')
        counts = (202, 0) if fragment else (199, 3)
        cpu.mem_write(DATA + 0x207e, struct.pack('<HH', *counts))
        cpu.mem_write(DATA + (0x2093 + 11 * 200 if fragment else 0x6620), bank)
    cpu.mem_write(TILES, bytes(WORDS - TILES + 65536))
    target = (cell + dx + 60 * dy) & 65535
    cpu.mem_write(TILES + cell, bytes([origin]))
    cpu.mem_write(TILES + target, bytes([tile]))
    cpu.mem_write(WORDS + (2 * target & 65535), struct.pack('<H', word))
    vx, vy = velocity if velocity is not None else (79 * dx, 79 * dy)
    ray = struct.pack('<HH4b3B', cell, 0x1234, vx, vy,
                      100 * dx, 100 * dy, timer, glyph, 5)
    cpu.mem_write(DATA + 0x209e, ray)
    for reg, value in ((x86.UC_X86_REG_CS, 0x1000), (x86.UC_X86_REG_DS, 0x1aa2),
                       (x86.UC_X86_REG_SS, 0x8000), (x86.UC_X86_REG_SP, 0xff00),
                       (x86.UC_X86_REG_EFLAGS, 0x202)):
        cpu.reg_write(reg, value)
    return original, counts


def execute_flame_pass(original):
    cpu, x86 = original.cpu, original.x86
    original.steps = 0
    cpu.emu_start(0x145fa, 0x1492f, count=100000)
    if cpu.reg_read(x86.UC_X86_REG_IP) != 0x492f or cpu.reg_read(x86.UC_X86_REG_CS) != 0x1000:
        raise ValueError('Original did not reach the end of the flame pass')
    if bytes(cpu.mem_read(0x10000, len(original.code))) != original.code:
        raise ValueError('Original code changed')


def run(raw, case, mass=1, bank=b''):
    original, counts = prepare_flame_pass(raw, case, mass, bank)
    execute_flame_pass(original)
    cpu = original.cpu
    name, cell, dx, dy, tile, word, timer, *extra = case
    glyph, origin = (extra + [0x75, 0x75])[:2]
    flames, = struct.unpack('<H', cpu.mem_read(DATA + 0x2076, 2))
    debris, collapses = struct.unpack('<HH', cpu.mem_read(DATA + 0x207e, 4))
    if bank:
        if (debris, collapses) != counts or flames != (8 if timer == 1 else 9):
            raise ValueError('Unexpected flagged chain slot count')
    elif flames > 9 or not 199 <= debris <= 200 or collapses > 1:
        raise ValueError('Unexpected physical slot count')
    planes = cpu.mem_read(TILES, 65536) + cpu.mem_read(WORDS, 65536)
    slots = bytearray(struct.pack('<3H', flames, debris - 199, collapses))
    # On single-slot expiry the slot is still observable in retained storage.
    for index in range(max(flames, 1)):
        slots += cpu.mem_read(DATA + 0x209e + 11 * index, 11)
        slots += cpu.mem_read(DATA + 0x78d6 + index, 1)
    slots += cpu.mem_read(DATA + 0x2093 + 11 * 200, 11 * (debris - 199))
    slots += cpu.mem_read(DATA + 0x6620, 15 * collapses)
    row = (f'{name} {cell} {dx} {dy} {tile} {word} {timer} {glyph} {origin} '
           f'{digest(planes)} {digest(slots)}')
    if bank:
        cursor, = struct.unpack('<H', cpu.mem_read(DATA + 0x2074, 2))
        row += f' {mass} {cursor} ' + bank.hex(' ')
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    raw = (root / 'LEZAC.EXE').read_bytes()
    rows = [run(raw, case) for case in CASES]
    rows.extend(run(raw, case, mass, bank) for case, mass, bank in flagged_chains())
    if args.verify:
        fixture = root / 'tests/gameplay/flame_planes_original.txt'
        if fixture.read_text(encoding='ascii').splitlines() != rows:
            raise ValueError('Flame plane fixture differs from original execution')
        print(f'flame_planes_verified={len(rows)}')
    else:
        print(*rows, sep='\n')


if __name__ == '__main__':
    main()
