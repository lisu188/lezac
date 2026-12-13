"""Reproduce the wrapped actor terrain controls from the original MZ in WSL."""
import hashlib
import struct

from actor_motion_oracle import make_case
from audit_gran_orbit import original_image, verify_engine
from boss_links_oracle import DATA, execute
from check_boss_links_fixture import ROOT, require

# X, Y, kind, nonempty positions in the 4x4 object plane, pickup words.
CASES = (
    (468, 0, 1, {6: 117, 10: 76}, ()),
    (468, 8, 2, {5: 1, 7: 1}, ()),
    (4, 0, 3, {1: 76, 9: 1}, ()),
    (116, 8736, 4, {5: 117, 6: 117, 9: 76, 10: 77}, ()),
    (116, 8736, 5, {4: 1, 7: 1, 9: 117, 10: 117}, ()),
    (4, -8, 6, {1: 1, 6: 76, 10: 1, 14: 82}, ()),
    (-12, 0, 7, {9: 117, 11: 76, 13: 77}, ()),
    (-4, 0, 8, {5: 117, 8: 1, 14: 83}, ()),
    (468, 0, 3, {3: 117, 9: 77, 13: 82}, ()),
    (116, 8736, 1, {1: 77, 10: 117, 13: 76}, ()),
    (4, -8, 8, {5: 76, 6: 1, 7: 77, 9: 117, 10: 117, 14: 82}, ()),
    (-12, 0, 2, {1: 76, 5: 117, 6: 117, 9: 117, 10: 117, 11: 76, 14: 76}, ()),
    (4, -8, 4, {4: 103, 9: 114}, (19, 0x8234)),
    (4, -8, 4, {4: 103, 9: 114}, (0x8234, 19)),
)
BP, ACTOR = 0x73fdc, 0x51bd4
START = 0x1655b


def initial(image, x, y, kind, behavior):
    profile = dict(mode=0, bp=0x3fdc, flags=0x202, floor=0x200, kind=kind, behavior=behavior,
                   x=x, y=y, dx=40, dy=20, vx=513, vy=513, tick=421, seed=0x12345678, width=60,
                   left_set=6, right_set=7, ai0=14, speed=271, threshold=75, edges=0, flag_byte=1,
                   cell=0, tiles=(0, 0, 0, 0), accumulator=0, queue=199, rectangles=0,
                   sound_active=0, sound_priority=0, above=(0, 0), current=(0, 0),
                   sample_tiles=(0, 0), shape='point', fracture=0)
    registers, patches = make_case(0, profile)
    ram = bytearray(1 << 20)
    ram[0x10000:0x10000 + len(image)] = image
    for at, raw in patches:
        ram[at:at + len(raw)] = raw
    ram[ACTOR + 36:ACTOR + 38] = bytes((10, 0))
    ram[ACTOR + 26] = 3
    # Undo the motion corpus's synthetic animation table.
    base = DATA - 0x10000
    ram[DATA + 0x58:DATA + 0x258] = image[base + 0x58:base + 0x258]
    return ram, (*registers[:12], START - 0x10000, registers[13])


def mask(ram, steps=False):
    offsets = (-34, -33, -35, -36, -37, -38)
    return sum(ram[BP + offset] << i for i, offset in enumerate(offsets if steps else offsets[:4]))


def original_case(image, x, y, kind, patches, words):
    ram, registers = initial(image, x, y, kind, 4)
    footprint = ((((x + 4) & 65535) >> 3) + ((y & 65535) >> 3) * 60) & 65535
    cells = bytes(patches.get(i, 0) for i in range(16))
    for i, value in enumerate(cells):
        ram[0x40000 + ((footprint - 61 + i // 4 * 60 + i % 4) & 65535)] = value
    pickups = (32708, 32769)
    for cell, word in zip(pickups, words):
        struct.pack_into('<H', ram, 0x60000 + (2 * cell & 65535), word)
    _, end, *_ = execute(ram, registers, START, 0x17517, observed=False)
    require(end[DATA + 0x2048:DATA + 0x2058] == cells, 'cached window differs')
    last, cursor = struct.unpack_from('<HH', end, DATA + 0x2072)
    delta, = struct.unpack_from('<b', end, DATA + 0x661e)
    require(cursor == footprint and end[DATA + 0x208c] == 1 and end[ACTOR + 36] == 10 + delta,
            'monster damage projection differs')
    if words:
        for cell, word in zip(pickups, words, strict=True):
            actual, = struct.unpack_from('<H', end, 0x60000 + (2 * cell & 65535))
            require((end[0x40000 + cell], actual) == ((255, word) if word >= 0x8000 else (0, 0)),
                    'pickup writeback differs')
        require(end[DATA + 0x79a3] == 114 and end[DATA + 0xc1e8:DATA + 0xc1ea] == bytes((1, 128)),
                'pickup scratch differs')
    final_y, final_x = struct.unpack_from('<hh', end, BP - 46)
    vy, vx = struct.unpack_from('<hh', end, BP - 14)
    result = (mask(end), last, cursor, delta, final_x, final_y, vx, vy, end[BP - 16], end[BP - 17])
    suffix = ', {' + ', '.join(hex(v) if v >= 0x8000 else str(v) for v in words) + '}' if words else ''
    return (f'        {{{x}, {y}, {kind}, {{' + ', '.join(map(str, cells)) + '},\n            ' +
            ', '.join(map(str, result)) + suffix + '},')


def sweep(image):
    output = bytearray()
    for kind, behavior, stop in ((1, 0, 0x16737), (13, 2, 0x17018)):
        ram, registers = initial(image, 116, 8736, kind, behavior)
        for pos in range(16):
            addr = 0x40000 + ((65535 - 61 + pos // 4 * 60 + pos % 4) & 65535)
            for glyph in range(256):
                ram[addr] = glyph
                _, end, *_ = execute(ram, registers, START, stop, observed=False)
                output.append(mask(end, behavior == 0))
            ram[addr] = 0
    return output


def main():
    verify_engine()
    image = original_image()
    fixture = (ROOT / 'src/diagnostics/actor_terrain_fixture.hpp').read_text(encoding='ascii')
    table = '\n'.join(original_case(image, *row) for row in CASES)
    require(fixture.count(table) == 1, 'regenerated actor controls differ from the App fixture')
    flags = sweep(image)
    digest = hashlib.sha256(flags).hexdigest()
    require(digest == 'f293ac13e2b35968860f899bd57d101f22b82ebdd4b1bea79159e069a88a20ed',
            'original edge masks changed')
    fnv = 14695981039346656037
    for i, value in enumerate(flags, 1):
        fnv = ((fnv ^ value) * 1099511628211) & 0xffffffffffffffff
        if i % 4096 == 0:
            require(f'0x{fnv:016x}ull' in fixture, 'App mask digest differs')
    verify_engine()
    require(image == original_image(), 'original input changed')
    print(f'actor_terrain=ok controls={len(CASES)} masks={len(flags)} sha256={digest}')


if __name__ == '__main__':
    main()
