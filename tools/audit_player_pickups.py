"""Regenerate the 655B..6E42 and 655B..732C player pickup projections from the original in WSL."""
import argparse
import hashlib
import struct
from pathlib import Path

from audit_gran_orbit import original_image, verify_engine
from boss_links_oracle import DATA, execute
from check_boss_links_fixture import ROOT, require
from player_motion_oracle import initial_case, profiles

BP, START = 0x73fdc, 0x1655b
# X, Y, player, glyphs and words clockwise from top left, words above, triggers.
MIXED = (
    (468, 0, 1, (103, 104, 111, 113), (0, 32770, 32769, 3), (0, 0), False),
    (116, 8736, 2, (108, 109, 110, 114), (32780, 0, 3, 32772), (0, 0), False),
    (4, -8, 2, (103, 104, 105, 106), (0, 0, 0, 0), (16385, 0), False),
    (-12, 0, 1, (105, 106, 108, 109), (0, 0, 0, 0), (0, 16391), False),
    (468, 0, 1, (0, 0, 0, 103), (16385, 0, 0, 0), (0, 0), False),
    (468, 0, 2, (114, 37, 96, 0), (32775, 32776, 0, 0), (0, 0), True),
    (0, 0, 1, (114, 37, 96, 0), (32775, 32776, 0, 0), (0, 0), True),
    (0, 264, 2, (114, 37, 96, 0), (32775, 32776, 0, 0), (0, 0), True),
    (468, 0, 2, (103, 114, 37, 108), (0, 32775, 32776, 0), (0, 0), True),
    (-4, 0, 1, (0, 0, 107, 0), (0, 32770, 0, 0), (0, 0), False),
    (4, -8, 1, (103, 0, 0, 107), (0, 0, 0, 0), (16385, 0), False),
)


def word(cell):
    return 0x60000 + (2 * cell & 65535)


def initial(image, profile, x, y, marker, glyphs, words, above, triggers):
    registers, ram, _ = initial_case(0, dict(profile, marker=marker, objective=103, score=0xfffffff0), image)
    # Restore the shipped points, sprite IDs and animation tables.
    base = DATA - 0x10000
    for start, stop in ((2, 0x32), (0x58, 0x258)):
        ram[DATA + start:DATA + stop] = image[base + start:base + stop]
    ram[BP - 49] = 0  # 61FC: both live players dispatch as behavior zero.
    ram[DATA + 0x79a3] = ram[DATA + 0x79ab] = 99
    for at, value in ((BP - 44, x), (BP - 46, y), (BP - 48, x), (DATA + 0xc204, 60),
                      (DATA + 0x2066, 120), (DATA + 0x207e, 199), (DATA + 0x2074, 3077),
                      (DATA + 0x78ba, 1980)):
        struct.pack_into('<H', ram, at, value & 65535)
    first = ((((x + 4) & 65535) >> 3) + ((y & 65535) >> 3) * 60) & 65535
    cells = [(first + i) & 65535 for i in (0, 1, 61, 60)]
    for cell, glyph, value in zip(cells, glyphs, words, strict=True):
        ram[0x40000 + cell] = glyph
        struct.pack_into('<H', ram, word(cell), value)
    for cell, value in zip(cells[:2], above, strict=True):
        struct.pack_into('<H', ram, word(cell - 60), value)
    if triggers:
        ram[DATA + 0x79a7] = 2
        struct.pack_into('<3H8B', ram, DATA + 0x77ce, 7, 8, 7, 114, 37, 0, 0, 110, 105, 0, 0)
        struct.pack_into('<3H8B', ram, DATA + 0x77dc, 7, 8, 7, 114, 108, 37, 0, 108, 111, 103, 0)
    return ram, (*registers[:12], START - 0x10000, registers[13]), cells


def project(end, cells, marker):
    def data(offset, length):
        return end[DATA + offset:DATA + offset + length]

    out = bytearray(data(0x785a if marker == 1 else 0x7888, 4))
    out += data(0x2088, 2) + data(0x1afe, 4) + data(0x2072, 4) + data(0xc1e8, 2)
    out += bytes(end[DATA + i] for i in (0x78d2, 0x78d4, 0x79a3, 0x79ab, 0x661e))
    out += data(0x207e, 2)
    out += bytes(end[0x40000 + cell] for cell in cells)
    for cell in cells + [c - 60 for c in cells[:2]]:
        out += end[word(cell):word(cell) + 2]
    count = end[DATA + 0x208d]
    require(count <= 4 and count == end[DATA + 0x208e], 'Unexpected pickup allocation')
    out.append(count)
    for index in range(count):
        actor = data(0x1bd4 + index * 38, 38)
        visual = data(0xc21e + actor[1] * 8, 8)
        # initial_case seeds a distinct descriptor pointer for each sprite.
        sprite, rem = divmod(int.from_bytes(visual[6:], 'little') - 0x100, 3)
        require(not rem and 80 <= sprite <= 90, 'Unexpected pickup descriptor')
        out += visual[:4] + actor[8:10] + bytes((actor[0], actor[2], sprite))
    return out


def groups():
    for marker, x, y in ((1, 468, 0), (2, 116, 8736)):
        for slot in range(4):
            rows = []
            for glyph in range(256):
                tiles, words = [0] * 4, [0] * 4
                tiles[slot] = glyph
                words[slot] = 0x8002 if glyph & 1 else 7
                rows.append((x, y, marker, tiles, words, (0, 0), False))
            yield rows
    for row in MIXED:
        yield [row]


def capture(image):
    profile = profiles()[0]
    for group in groups():
        records = bytearray()
        for case in group:
            ram, regs, cells = initial(image, profile, *case)
            stop = 0x16e42 if len(group) > 1 else 0x1732c
            _, end, *_ = execute(ram, regs, START, stop, observed=False)
            require(int.from_bytes(end[BP - 42:BP - 40], 'little') == (cells[0] - 61) & 65535,
                    'Unexpected terrain origin')
            records += project(end, cells, case[2])
        yield records


def digest(records):
    value = 14695981039346656037
    for byte in records:
        value = ((value ^ byte) * 1099511628211) & 0xffffffffffffffff
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--actual', type=Path, help='optional --debug-player-pickup-window output')
    args = parser.parse_args()
    verify_engine()
    image = original_image()
    groups_out = list(capture(image))
    verify_engine()
    require(image == original_image(), 'Original executable changed')
    expected = b''.join(groups_out)
    sha = hashlib.sha256(expected).hexdigest()
    require(len(groups_out) == 19 and len(expected) == 83485 and
            sha == '6aeb725d81da6bf8c64c3eb3c9bcdbecc497d4d483d7afa404205523130d3e74',
            'Original pickup output changed')
    fixture = (ROOT / 'src/diagnostics/player_pickup_fixture.hpp').read_text(encoding='ascii')
    hashes = [f'0x{digest(group):016x}ull' for group in groups_out]
    for index in range(0, len(hashes), 4):
        require(', '.join(hashes[index:index+4]) + ',' in fixture, 'App pickup digests differ')
    if args.actual is not None:
        actual = args.actual.read_bytes()
        require(len(expected) == len(actual), 'Pickup projection size differs')
        if actual != expected:
            at = next(i for i, pair in enumerate(zip(expected, actual)) if pair[0] != pair[1])
            raise ValueError(f'Pickup byte {at}: expected {expected[at]}, got {actual[at]}')
    print(f'player_pickups=ok sweep=2048 live=11 bytes={len(expected)} sha256={sha} '
          f'app_compared={int(args.actual is not None)}')


if __name__ == '__main__':
    main()
