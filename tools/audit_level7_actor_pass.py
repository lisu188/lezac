"""Reproduce the Level 5-7 actor handoff from private DOS recordings with pinned Linux Unicorn."""
import argparse
from collections import Counter
import hashlib
import io
import json
import os
from pathlib import Path
import struct
from typing import NamedTuple
import zipfile

import unicorn
from unicorn.unicorn_py3.unicorn import uclib
from unicorn.x86_const import (UC_X86_INS_IN, UC_X86_INS_OUT, UC_X86_REG_BP, UC_X86_REG_CS,
                               UC_X86_REG_DS, UC_X86_REG_IP, UC_X86_REG_SS)

from audit_boss_effects import ARCHIVE_SHA, clock
import audit_level5_storage
import audit_level6_storage
from campaign_actor_backing import PHASES, original_backing
from campaign_actor_pass import ReplayWindow
from frame_camera_oracle import EXE_SHA, LIB_SHA, REGS, sha
from level1_fidelity import EvidenceError, require
import natural_campaign_clear as boss
from natural_level2 import native_damage
import natural_level5_storage as level5
import natural_level6_storage as level6


class Recording(NamedTuple):
    window: ReplayWindow
    cs: int
    ds: int
    tiles: int
    words: int
    post: str
    delta: str
    palette_indices: int
    carried: int
    sites: dict[int, int]


RECORDINGS = {
    5: Recording(
        level5.REPLAY, cs=0x07ad, ds=0x124f, tiles=0x44b40, words=0x465f0,
        post='ed79f7077042cc3ce9677599d61c17a5c689643770028d2f5276a0ea4be90682',
        delta='15bd7fda59058c8347dbabc2c16bc1e3db25819e913709b19ee6ddff09378e3b',
        palette_indices=5354, carried=8, sites={0x70ca: 318, 0x7446: 444},
    ),
    6: Recording(
        level6.REPLAY, cs=0x07ad, ds=0x124f, tiles=0x44b40, words=0x47850,
        post='dbad62ae76ef2d8e0357b7a18ac773f14ff3d711ed23a406c3886285f7cdb93e',
        delta='3132df0c8be8f1f8e7733c0b542b1c1b1ae09e85cd69ab265b30272a0a2503a1',
        palette_indices=7282, carried=10,
        sites={0x5b42: 1, 0x70ca: 422, 0x733e: 704, 0x7348: 704, 0x7376: 704, 0x7386: 1, 0x7446: 1219},
    ),
    7: Recording(
        boss.REPLAY, cs=0x02ad, ds=0x0d4f, tiles=0x3fb40, words=0x417c0,
        post='7340a96630ede64fb6cf2f684a0412b5be7911313c1cf56443f3fe7a428a9761',
        delta='27fc4570b6ab449dcb24e094be273b15fcdbb1accd233d7b243025193713f91c',
        palette_indices=2312, carried=44, sites={0x3163: 8, 0x3a73: 3, 0x5e81: 2},
    ),
}


def verify_library():
    require(unicorn.__version__ == '2.1.4' and
            not any(k in os.environ for k in ('LD_PRELOAD', 'LIBUNICORN_PATH')),
            'unexpected actor replay interpreter')
    path = Path(uclib._name).resolve(strict=True)
    require(sha(path.read_bytes()) == LIB_SHA and
            any(line.endswith(str(path)) for line in Path('/proc/self/maps').read_text().splitlines()),
            'actual actor replay library differs')


def code_image(recording):
    exe = (Path(__file__).resolve().parents[1] / 'LEZAC.EXE').read_bytes()
    require(len(exe) == 52384 and sha(exe) == EXE_SHA, 'unexpected LEZAC.EXE')
    header = struct.unpack_from('<14H', exe)
    count, start, size = header[3], header[12], header[4] * 16
    require((count, start, size) == (468, 28, 0x770), 'unexpected MZ header')
    image = bytearray(exe[size:])
    for offset, segment in struct.iter_unpack('<HH', exe[start:start + 4 * count]):
        pos = segment * 16 + offset
        value, = struct.unpack_from('<H', image, pos)
        struct.pack_into('<H', image, pos, (value + recording.cs) & 0xffff)
    return bytes(image[:(recording.ds - recording.cs) * 16])


def watch_fragments(cpu, recording, tick, streams):
    """Project the same eight phases as the production fragment observer."""
    cs, ds = recording.cs * 16, recording.ds * 16
    width = recording.window.width
    targets = [digest for (first, last), digest in streams.items() if first <= tick <= last]
    require(targets, f'{tick}: uncovered fragment tick')
    wrote_tile = False

    def read(address, size=2):
        return int.from_bytes(cpu.mem_read(address, size), 'little')

    def observe(machine, address, size, phase):
        nonlocal wrote_tile
        # 49CF can jump straight to 4A1B without executing the stamp.
        if address == cs + 0x4a18:
            wrote_tile = True
            return
        if phase == 3:
            if not wrote_tile:
                return
            wrote_tile = False
        bp = machine.reg_read(UC_X86_REG_SS) * 16 + machine.reg_read(UC_X86_REG_BP)
        glyph, word, cell, slot = struct.unpack('<B7xH2xH4xH', machine.mem_read(bp - 20, 20))
        if phase == 4:
            slot += 1  # 458D has already decremented BP-2 for the shifted survivor.
        frame = read(ds + 0x78c2)
        bound = read(ds + 0x207e)
        require(199 <= bound <= 1600 and 200 <= slot <= bound + (phase == 4) and
                frame == recording.window.clock + tick - recording.window.first,
                f'{tick}: fragment slot or clock differs')
        event = [tick, frame, phase, slot, bound, cell, word, glyph,
                 read(recording.tiles + cell, 1),
                 read(recording.tiles + ((cell + width) & 0xffff), 1),
                 read(recording.words + ((2 * cell) & 0xffff)),
                 *struct.unpack('4b', machine.mem_read(ds + 0x78d2, 4)), read(ds + 0x1afe, 4)]
        line = (json.dumps(event, separators=(',', ':')) + '\n').encode('ascii')
        for digest in targets:
            digest.update(line)

    # After load, before advance, selected, stamped, removed, landing, restarted, move.
    phases = (0x49a4, 0x49d1, 0x4a0c, 0x4a1b, 0x4a4c, 0x4afa, 0x4b27, 0x4b35)
    for phase, ip in enumerate((*phases, 0x4a18)):
        cpu.hook_add(unicorn.UC_HOOK_CODE, observe, phase, cs + ip, cs + ip)


# Original PSP + 16 paragraphs. Keep the stack and all registers other
# than CS and DS synthetic: the capture did not retain the register file.
def replay(recording, tick, code, initial, planes, palette, fragments):
    w = recording.window
    cells = w.width * w.height
    require(len(initial) == 65536 and len(planes) == 3 * cells, f'{tick}: truncated DOS sample')

    def word(addr):
        return struct.unpack_from('<H', initial, addr)[0]

    require(word(0x1af8) + 16 == recording.cs and initial[0x79b7] == w.level and
            word(0x78c2) == w.clock + tick - w.first and word(0xc204) == w.width and
            word(0x2096) == (w.height - 21) * 8 and
            word(0xc1e0) == word(0x6612) == 0 and
            word(0xc1fe) * 16 == word(0xc1e2) * 16 == recording.tiles and
            word(0x206e) * 16 == word(0x6614) * 16 == recording.words, f'{tick}: DOS frame layout differs')
    cpu = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_16)
    cpu.mem_map(0, 1 << 20)
    cpu.mem_write(recording.cs * 16, code)
    cpu.mem_write(recording.ds * 16, initial)
    cpu.mem_write(recording.tiles, planes[:cells])
    cpu.mem_write(recording.words, planes[cells:])
    registers = (0, 0, 0, 0, 0, 0, 0xe040, recording.cs, recording.ds, recording.ds,
                 0x7000, 0xe000, 0x7a57, 0x202)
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
        watch = cpu.hook_add(unicorn.UC_HOOK_MEM_WRITE, record, None,
                             recording.ds * 16 + 0x2074, recording.ds * 16 + 0x2075)

    watch_fragments(cpu, recording, tick, fragments)

    # Split the original instruction stream without injecting data at the split.
    samples = []
    for first, last in ((0x7a57, 0x7eea), (0x7eea, 0x8283)):
        cpu.emu_start(recording.cs * 16 + first, recording.cs * 16 + last, count=2_000_000)
        require(cpu.reg_read(UC_X86_REG_CS) == recording.cs and
                cpu.reg_read(UC_X86_REG_DS) == recording.ds and
                cpu.reg_read(UC_X86_REG_IP) == last, f'{tick}: replay missed {last:04x}')
        samples.append((bytes(cpu.mem_read(recording.ds * 16, 65536)),
                        bytes(cpu.mem_read(recording.tiles, cells) +
                              cpu.mem_read(recording.words, 2 * cells))))
        if last == 0x7eea and watch is not None:
            cpu.hook_del(watch)
    require(cpu.mem_read(recording.cs * 16, len(code)) == code, f'{tick}: program changed')
    return samples, writes


def phases(capture, window):
    if window.level == 5:
        yield from audit_level5_storage.records(capture, audit_level5_storage.capture(capture))
    elif window.level == 6:
        yield from audit_level6_storage.phases(capture, audit_level6_storage.capture(capture))
    else:
        data = capture.read_bytes()
        require(sha(data) == ARCHIVE_SHA, 'unexpected Level 7 observation')
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for tick in range(window.first, window.last + 1):
                for phase in PHASES:
                    ds = archive.read(f'ds-7-{tick}-{phase}.bin')
                    planes = archive.read(f'planes-{tick}-{phase}.bin')
                    yield tick, phase, ds, planes, None


def audit(capture, level=7):
    verify_library()
    recording = RECORDINGS[level]
    w = recording.window
    code = code_image(recording)
    source = phases(capture, w)
    fragments = {(first, last): hashlib.sha256()
                 for number, first, last in boss.FRAGMENT_SHA if number == level}

    def boundary(tick, phase):
        record = next(source, None)
        require(record is not None and record[:2] == (tick, phase), f'{tick}: expected DOS {phase}')
        return record[2:4]

    handoff, replayed, deltas = hashlib.sha256(), hashlib.sha256(), hashlib.sha256()
    live, cursors, ink = hashlib.sha256(), hashlib.sha256(), hashlib.sha256()
    shared, elapsed = hashlib.sha256(), hashlib.sha256()
    previous = None
    palette, changes, sites = Counter(), Counter(), Counter()
    different = carried = 0
    for tick in range(w.first, w.last + 1):
        initial, planes = boundary(tick, 'present')
        ((mid, terrain), (post, final)), writes = replay(recording, tick, code, initial, planes, palette, fragments)
        tag = struct.pack('<H', tick)
        handoff.update(tag + original_backing(mid) + mid[0x1afe:0x1b02] + terrain)
        live.update(json.dumps(native_damage(mid), sort_keys=True, separators=(',', ':')).encode('ascii'))
        sites.update(writes)
        before, now = (int.from_bytes(ds[0x2074:0x2076], 'little') for ds in (initial, mid))
        # Use the DOS clock itself, independently of the C++ HUD digit addresses.
        timed = (previous is not None and (w.clock + tick - w.first) % 30 == 0 and
                 before == (clock(initial) - clock(previous)) & 0xffff)
        (elapsed if timed else shared).update(tag + initial[0x2074:0x2076])
        if timed and not writes:
            require(now == before, f'{tick}: carried clock sample changed')
            carried += 1
        else:
            cursors.update(struct.pack('<HH', tick, now))
        ink.update(struct.pack('<HB', tick, mid[0x661e]))
        # Later samples are comparison targets, never emulator inputs.
        observed, expected = boundary(tick, 'post_update')
        shared.update(tag + initial[0x661e:0x661f] + observed[0x2074:0x2076] + observed[0x661e:0x661f])
        previous = observed
        require(final == expected and original_backing(post) == original_backing(observed) and
                post[0x1afe:0x1b02] == observed[0x1afe:0x1b02], f'{tick}: DOS endpoint differs')
        replayed.update(post + final)
        delta = bytes(x ^ y for x, y in zip(post, observed, strict=True))
        deltas.update(tag + delta)
        if post != observed:
            different += 1
            changes.update(i for i, v in enumerate(delta) if v)
    require(next(source, None) is None, 'unexpected extra DOS frames')
    verify_library()
    require(replayed.hexdigest() == recording.post and deltas.hexdigest() == recording.delta,
            'full post-update stream or exact DOS differences changed')
    require(palette == {0x3c8: recording.palette_indices, 0x3c9: 3 * recording.palette_indices},
            'palette port counts differ')
    require(carried == recording.carried and sites == recording.sites, 'clock word writes differ')
    require(shared.hexdigest() == w.shared and elapsed.hexdigest() == w.dos_elapsed,
            f'Level {level} observed scratch or clock differs')
    require(cursors.hexdigest() == w.cursor and ink.hexdigest() == w.ink,
            f'Level {level} replay scratch differs')
    require(live.hexdigest() == w.damage, f'Level {level} replay damage differs')
    require(handoff.hexdigest() == w.actors, f'Level {level} instruction handoff differs')
    for (first, last), digest in fragments.items():
        require(digest.hexdigest() == boss.FRAGMENT_SHA[level, first, last],
                f'Level {level} fragment stream {first}..{last} differs')
    return dict(frames=w.last - w.first + 1, handoff=handoff.hexdigest(), carried_clock_samples=carried,
                different_frames=different,
                offsets={hex(i): n for i, n in sorted(changes.items())}, whole_game_claim=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    parser.add_argument('--level', type=int, choices=sorted(RECORDINGS), default=7)
    args = parser.parse_args()
    print(audit(args.capture, args.level))
