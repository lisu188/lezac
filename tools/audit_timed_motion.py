"""Audit timed actors through 1000:741E using the pinned full-motion parent cases."""

import argparse
from collections import Counter
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import tempfile

import check_nonplayer_motion_fixture as fixture
import nonplayer_motion_oracle as prefix
from actor_motion_audit import ROOT, original_motion_image
from nonplayer_motion_oracle import REGS, UC_X86_INS_IN, UC_X86_INS_OUT, require, unicorn


def timed_inputs():
    raw = fixture.read_fixture()
    at = 44
    for _ in range(6569):
        index, domain = struct.unpack_from("<IB", raw, at)
        at += 5
        inputs = prefix.INPUT.unpack_from(raw, at)
        at += prefix.INPUT.size
        expected = prefix.RESULT.unpack_from(raw, at)
        at += prefix.RESULT.size
        if inputs[0][21] == 2:
            yield index, (domain, inputs, expected)
    require(at == len(raw), "partial input traversal")


def endpoint(memory, regs):
    bp = 16 * regs[10] + regs[6]
    y, x = struct.unpack_from("<hh", memory, bp - 46)
    vy, vx = struct.unpack_from("<hh", memory, bp - 14)
    return struct.pack("<hhhhBB", x, y, vx, vy, memory[bp - 16], memory[bp - 17])


def execute(initial, entry, start, stop, inputs, expected, offsets):
    initial = bytearray(initial)
    if offsets is not None:
        require(entry == start and entry[12] == 0x7018 and inputs[3] == 80, "not a direct control")
        bp = 16 * entry[10] + entry[6]
        struct.pack_into("<h", initial, bp - 46, 87)
        initial[bp - 16], initial[bp - 17] = offsets
        inputs = (*inputs[:3], 87, *inputs[4:])
    endpoints = []
    writes = []
    stops = []
    observed_lanes = []

    def boundary(uc, address, size, user):
        regs = tuple(uc.reg_read_batch(REGS))
        mem = uc.mem_read(0, 1048576)
        stops.append(address)
        packet = prefix.packet(mem, regs)
        if address == 0x17018:
            require(regs == start and packet == inputs, "wrong timed entry")
            require(endpoint(mem, regs)[8:] == bytes(offsets or (0, 0)), "wrong entry fractions")
        elif address == 0x1732c:
            observed_prefix = (packet[0], *packet[2:4], *packet[6:8], *packet[16:19], packet[20], packet[21])
            if offsets is not None:
                # The supplemental control changes the initial Y and may or may not snap to 80.
                require(packet[3] in (80, 87), "unexpected Y control")
                require(observed_prefix[:2] == expected[:2] and observed_prefix[3:] == expected[3:-3],
                        "wrong control prefix")
            else:
                require(observed_prefix == expected[:-3], "wrong timed prefix")
            require(regs == stop, "wrong timed prefix registers")
        else:
            require(address == 0x1738f, "unexpected tile boundary")
        if address != 0x17018:
            observed_lanes.append((endpoint(mem, regs), packet[8:12]))

    def write(uc, access, address, size, value, user):
        require(size in (1, 2) and prefix.DATA <= address and address + size <= 0xb0001,
                "unexpected timed write")
        writes.append((address, value.to_bytes(size, "little")))

    def unexpected(*unused):
        raise ValueError("unexpected timed interrupt or port access")

    for observed in (True, False):
        engine = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_16)
        engine.mem_map(0, 1048576)
        engine.mem_write(0, bytes(initial))
        engine.reg_write_batch(tuple(zip(REGS, entry, strict=True)))
        engine.hook_add(unicorn.UC_HOOK_INTR, unexpected)
        for opcode in (UC_X86_INS_IN, UC_X86_INS_OUT):
            engine.hook_add(unicorn.UC_HOOK_INSN, unexpected, None, 1, 0, opcode)
        if observed:
            for address in (0x17018, 0x1732c, 0x1738f):
                engine.hook_add(unicorn.UC_HOOK_CODE, boundary, None, address, address)
            engine.hook_add(unicorn.UC_HOOK_MEM_WRITE, write)
        engine.emu_start(entry[7] * 16 + entry[12], 0x1741e, count=3000000)
        regs = engine.reg_read_batch(REGS)
        require(regs[6:9] == start[6:9] and regs[10:12] == start[10:12] and regs[12] == 0x741e,
                "unexpected timed endpoint")
        memory = bytes(engine.mem_read(0, 1048576))
        endpoints.append((regs, memory))
        del engine
    require(endpoints[0] == endpoints[1] and stops == [0x17018, 0x1732c, 0x1738f], "observer changed run")
    require(observed_lanes[0] == observed_lanes[1], "tile work changed movement locals")
    for address, raw in writes:
        initial[address:address + len(raw)] = raw
    require(initial == memory, "ordered writes did not reconstruct endpoint")
    return endpoint(memory, regs)


def observe():
    timed = dict(timed_inputs())
    raw = prefix.parent.read_fixture(ROOT, ROOT / "tests/fixtures/actor_motion")
    counts = Counter()
    data = bytearray()
    extra = bytearray()
    with original_motion_image() as image:
        for index, domain, entry, initial, start, stop in prefix.cases(raw, image):
            if index not in timed:
                continue
            original_domain, inputs, expected = timed.pop(index)
            require(original_domain == domain and initial[0x10000:prefix.DATA] == image[:0xaa20],
                    "unexpected case domain or original code")
            data.extend(execute(initial, entry, start, stop, inputs, expected, None))
            if domain == 0:
                offsets = (1 + index % 255, 1 + (index * 73 + 19) % 255)
                extra.extend(execute(initial, entry, start, stop, inputs, expected, offsets))
            counts[domain] += 1
    require(not timed and counts == {0: 2049, 4: 18, 5: 18}, "timed coverage differs")
    return bytes(data), bytes(extra)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", type=Path, required=True)
    args = parser.parse_args()
    base, controls = observe()
    require(len(base) == 20850 and hashlib.sha256(base).hexdigest() ==
            "e8ad0a50ef57797452a4978e4570b4bf4a4edd71577535932d47d16a942d3ad5",
            "timed projection changed")
    require(len(controls) == 20490 and hashlib.sha256(controls).hexdigest() ==
            "0dd50c67bed3813b37db0c1b5b687f74f31c8c912fbc0d683064ab96c6a29d55",
            "offset control projection changed")
    with tempfile.TemporaryDirectory(dir="/dev/shm") as directory:
        path = Path(directory) / "motion.bin"
        path.write_bytes(fixture.read_fixture())
        output = subprocess.check_output(
            [args.app.resolve(), "--debug-timed-motion-original", path, "--hex"],
            cwd=ROOT, timeout=180, env=dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy"))
    require(output.splitlines() == [base.hex().encode(), controls.hex().encode(),
            b"timed_motion_app=ok cases=2085 direct=2049 continuous=18 callers=18"
            b" offset_controls=2049 dying_players=2 physical_records=1 natural_route=0"],
            "compiled timed movement differs")
    print("timed_motion_original=ok cases=2085 controls=2049 endpoint_bytes=41340 observed_twice=1")
