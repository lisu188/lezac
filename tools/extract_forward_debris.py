"""Extract the pinned Level 2 forward stores from a private DOSBox observer stream."""

import argparse
from collections import namedtuple
from pathlib import Path
import struct

import level1_fidelity as fidelity
import natural_level2 as level2


require = fidelity.require
Header = namedtuple("Header", """sequence cs ip frame ax dx di bp sp ss tos arg_offset arg_seg arg_weight
                    outer_bp caller lane_offset lane_seg weight local2 local4 local8 ordinal count
                    stack_vx lane_vx""")
HEADER = struct.Struct("<26I")


def word(data, offset):
    return struct.unpack_from("<H", data, offset)[0]


def signed(value):
    return value - 256 if value >= 128 else value


def relocated_code(segment):
    image = (level2.ROOT / "LEZAC.EXE").read_bytes()
    code = bytearray(image[0x770:0x770 + 43552])
    for n in range(word(image, 6)):
        offset, base = struct.unpack_from("<HH", image, word(image, 24) + 4 * n)
        address = 16 * base + offset
        if address < len(code):
            struct.pack_into("<H", code, address, (word(code, address) + segment) & 0xffff)
    return code


def project(stream):
    native = level2.fixture()
    expected_frame = 318
    active = False
    entry = division = pending = None
    output = []
    code = None
    for sequence in range(1, 23001):
        raw = stream.read(HEADER.size)
        if not raw:
            break
        h = Header(*HEADER.unpack(raw))
        ds = stream.read(65536)
        require(len(ds) == 65536 and h.sequence == sequence and h.frame == expected_frame
                and h.frame == word(ds, 0x78c2) and ds[0x79b7] == 2, "invalid observation boundary")
        if code is None:
            segment = h.cs
            code = relocated_code(segment)
        require(h.cs == segment, "relocated segment changed")
        tick = level2.FIRST_TICK + h.frame - 318
        if h.ip in (0x7a57, 0x8283):
            start = h.ip == 0x7a57
            require(active != start and entry is None and pending is None, "unfinished call or frame")
            active = start
            boundary = native[1 + 2 * (h.frame - 318) + int(not start)]
            require(boundary["tick"] == tick and level2.native_tables(ds) == boundary["tables"],
                    "original live tables differ")
            if start:
                current = stream.read(43552)
                require(len(current) == 43552 and current[0x3a56:0x5298] == code[0x3a56:0x5298],
                        "original collision code changed")
            else:
                expected_frame += 1
            continue
        require(active, "instruction outside active frame")
        if h.ip == 0x3bb2:
            require(entry is None and h.tos in (0x4c99, 0x5295), "unexpected forward call")
            entry = h
            collapse = h.tos == 0x5295
            expected = (h.bp - 11, h.ss) if collapse else (0x78d2, segment + 0xaa2)
            require((h.arg_offset, h.arg_seg) == expected, "caller lane pointer differs")
            incoming = signed(h.stack_vx if collapse else h.lane_vx)
            division = None
        elif h.ip == 0x3cd4:
            require(entry is not None and h.caller == entry.tos and division is None, "invalid division")
            division = h
        elif h.ip == 0x3d2d:
            require(division is not None and pending is None and h.caller == entry.tos and
                    h.outer_bp == entry.bp and h.weight == entry.arg_weight, "invalid caller frame")
            require(h.count == h.ordinal == word(ds, 0x2078) == 1, "unexpected contact extent")
            tag = word(ds, 0x65d6)
            slot = tag - 0x4e20
            bound = word(ds, 0x207e)
            require(h.local8 == tag and h.ax == slot and 200 <= slot <= bound and
                    h.di == 11 * slot, "bad forward tag or live bound")
            address = 0x2097 + h.di
            cell, contact = word(ds, 0x659a) // 2, word(ds, 0x655e)
            require(word(ds, address - 4) == cell and word(ds, address - 2) == (contact | 0x8000),
                    "wrong contact record")
            numerator = struct.unpack("<i", struct.pack("<HH", h.local4, h.local2))[0]
            before, after = signed(ds[address]), signed(h.dx & 255)
            divisor = division.local8
            require(numerator == incoming * h.weight + (before if contact & 0x8000 else 0)
                    and divisor == h.weight + 1 and after == int(numerator / divisor), "blend differs")
            pending = [tick, int(collapse), entry.local2, h.count, h.ordinal, cell, contact,
                       bound, tag, address, before, incoming, h.weight, numerator, divisor, after]
        elif h.ip == 0x3d31 and pending is not None:
            require(signed(ds[pending[9]]) == pending[-1], "target not written")
            output.append(pending)
        elif h.ip in (0x4c99, 0x5295) and entry is not None:
            require(h.ip == entry.tos and h.bp == entry.bp, "forward return differs")
            if pending is not None:
                require(output and output[-1] is pending and
                        signed(h.stack_vx if collapse else h.lane_vx) == pending[-1], "caller not written")
            entry = division = pending = None
    require(not active and expected_frame == 818 and not stream.read(1), "incomplete frame sequence")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stream", type=Path)
    args = parser.parse_args()
    require(fidelity.sha256(args.stream) == "67f4a70f12d5c8a099b87834e54a07c005d2dc56da59ad631b6e69d3c8524f2d", "unexpected observation stream")
    with args.stream.open("rb") as stream:
        for event in project(stream):
            print(level2.original.json_bytes(event).decode(), end="")


if __name__ == "__main__":
    main()
