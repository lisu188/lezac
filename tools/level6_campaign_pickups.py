"""Check the two kind-4 pickup probes on the continuous Level 6 route."""
import struct

from level1_fidelity import require
from level5_timed_motion import record, visual


WIDTH, HEIGHT = 180, 64
CELLS = WIDTH * HEIGHT


def red_positions(raw, sources, born):
    # Existing actors run first, then the spawns already due at presentation.
    for slot in range(raw[-4]):
        row = record(raw, slot)
        if row[0] == 4:
            require(row[20] == 0 and row[21] in (3, 4), 'unexpected Level 6 pickup actor')
            yield row[21], struct.unpack_from('<hh', visual(raw, slot))
    for index in born:
        source = sources[index]
        if source[11] == 4:
            yield source[26], struct.unpack_from('<hh', source)


def word_at(planes, cell):
    return struct.unpack_from('<H', planes, CELLS + 2 * cell)[0]


def check_pickups(tick, positions, before, after, handoff, counts):
    require(len(before) == len(after) == 3 * CELLS, 'wrong Level 6 pickup plane extent')
    expected = bytearray(before)
    seen, changes = set(), []
    for mode, (x, y) in positions:
        col, row = (x + 4) // 8, y // 8
        require(mode in (3, 4) and 1 <= col < WIDTH - 2 and 1 <= row < HEIGHT - 2,
                'unexpected Level 6 pickup position or mode')
        # 732C..737F: from the pre-motion upper-left scan origin advance
        # by a row, then a further row plus one. Only the first seeds above.
        center = row * WIDTH + col
        for first, cell in ((True, center - 1), (False, center + WIDTH)):
            counts['probes'] += 1
            counts['repeated'] += int(cell in seen)
            seen.add(cell)
            if not 0x67 <= expected[cell] <= 0x72:
                continue
            above = word_at(expected, cell - WIDTH)
            if 0 < above < 0x8000:
                require(not first, f'{tick}: unmodelled pickup seed above cell {cell}')
                counts['second_above'] += 1
            counts['first' if first else 'second'] += 1
            counts['flyer' if mode == 4 else 'walker'] += 1
            # 5B68..5B7F preserves flagged words but replaces their glyph.
            if word_at(expected, cell) < 0x8000:
                struct.pack_into('<H', expected, CELLS + 2 * cell, 0)
                expected[cell] = 0
            else:
                expected[cell] = 0xff
                counts['flagged'] += 1
            changes.append(cell)
    if handoff is not None:
        require(handoff == expected, f'{tick}: Level 6 actor-pass map differs')
    # Later passes change other cells. Compare only the consumed cells
    # here; the end-of-tick digest independently covers the full planes.
    for cell in changes:
        require(after[cell] == expected[cell] and word_at(after, cell) == word_at(expected, cell),
                f'{tick}: Level 6 pickup result differs at cell {cell}')
