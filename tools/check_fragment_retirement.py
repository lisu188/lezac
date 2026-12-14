"""Replay original impacts that alias a retiring fragment or collapse record."""
import argparse
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
INPUT_SHA = 'e0a63b89d94caae3677cbf42a9e33744dd8e62d46554b3f6eedb3850a169f2fc'
OUTPUT_SHA = '651812328bbe6fb1ea52e516bc8da9c748d836ba9e85e4c03a43c9712d0e5113'
COLLAPSE_INPUT_SHA = 'e5845df0b676109cfd978ed9da7d1c8bcd8b85dd46327c5d561e2266185938ba'
COLLAPSE_OUTPUT_SHA = 'de910505ec69492d82c01f834db040002ec56fd78751cb6b898ce967237f37ef'
BOUND_INPUT_SHA = '79602633f642cfcc657af743b42a636ad3c2cd1e06a3c6a9c3e4d0eb66cafb72'
BOUND_OUTPUT_SHA = '215181d04a3318b6588393014392317c8618da8d84f23ceee7c3d4739731d1f7'
RECORD = struct.Struct('<HHbbbbBBB')
CELLS = 16 * 32


def cases():
    # 3BB2/3D46 retain the flagged word on a failed collapse lookup. The
    # resulting wrapped destination hits the low (Y) or high (X) cell byte.
    for slot in (200, 201, 255, 1600):
        for lane, tag, released in (('low', 0x94b9, 448), ('high', 0xabff, 136),
                                    ('wrapped', 0xabff, 392), ('control', 0x8001, 392)):
            for rest in (98, 99):
                left = lane == 'wrapped'
                cell = 136 if left else 392
                target = cell - 1 if left else cell + 1
                tiles = bytearray(CELLS)
                words = [0xc055] * CELLS
                tiles[20], tiles[36], words[20] = 0x60, 1, 0xc002
                tiles[cell], tiles[cell + 16], words[cell] = 0x60, 1, 0xc001
                tiles[target], words[target] = 1, tag + slot - 200
                filler = RECORD.pack(20, 0xc002, 0, 0, 0, 0, 5, 0x60, 0)
                vx, sx = (-128, -1) if left else (1, 127)
                active = RECORD.pack(cell, 0xc001, vx, -64, sx, 0, rest, 0x60, 0)
                # A successor exercises compaction and the rewound loop counter.
                records = [filler] * (slot - 200) + [active]
                if slot < 1600:
                    records.append(filler)
                header = struct.pack('<HHHIHH', 16, 32, 1, 0x12345678, len(records), 0)
                payload = header + tiles + struct.pack('<512H', *words) + b''.join(records)
                yield (slot, lane, rest), payload, len(records), released


def bound_cases():
    # A missing collapse tag maps X/Y to the low/high bytes of DS:207E.
    # Friction adds one to vx. Keep the final bound within the live-only
    # diagnostic range; the queue unit covers raw limits below 199.
    tiles = bytearray(256)
    words = [0xc055] * 256
    tiles[20], tiles[36], words[20] = 0x60, 1, 0xc002
    tiles[136], tiles[152], words[136] = 0x60, 1, 0xc001
    tiles[135], words[135] = 1, 0xab35
    room = tiles + struct.pack('<256H', *words)
    filler = RECORD.pack(20, 0xc002, 0, 0, 0, 0, 5, 0x60, 0)
    for slot in (200, 201, 202, 205):
        for limit in range(199, 208):
            for rest in (98, 99):
                if limit == 199 and rest == 99:
                    continue
                active = RECORD.pack(136, 0xc001, limit - 257, 0, -115, 0, rest, 0x60, 0)
                records = [filler] * (slot - 200) + [active] + [filler] * 9
                header = struct.pack('<HHHIHH', 16, 16, 1, 0x12345678, len(records), 0)
                yield header + room + b''.join(records)


def collapse_cases():
    # The two axes write to different byte offsets. A timer of 94 exercises
    # the decision to remove the record when its incremented value equals 95.
    for target, vx, vy, sx, sy in ((137, 30, 0, 100, 0), (120, 0, -9, 0, -120), (152, 0, 9, 0, 120)):
        for tag in (0x82ff, 0x9a45, 0x9a44, 0xb18a, 0xd403, 0x8001):
            for rest in (6, 94):
                tiles = bytearray(256)
                words = [0] * 256
                tiles[136], words[136] = 0x50, 0x8001
                tiles[152] = tiles[target] = 1
                words[target] = tag
                record = struct.pack('<HHHbbbbHBBB', 272, 272, 0x8001, vx, vy, sx, sy,
                                     abs(vx) + abs(vy), 0, rest, 4)
                header = struct.pack('<HHHIHHHH', 16, 16, 1, 0x12345678, 0, 1, 0, 0x4000)
                yield header + tiles + struct.pack('<256H', *words) + record


def capture_collapse(machine, request):
    cpu, x86 = machine.cpu, machine.x86
    data = 0x1aa20
    cpu.mem_write(data, machine.initial)
    cpu.mem_write(data + 0x1afa, bytes(2))
    cpu.mem_write(data + 0x1afe, request[6:10])
    cpu.mem_write(data + 0x2076, struct.pack('<6H', 0, 0, 0x6620, 0x209e, 199, 1))
    cpu.mem_write(data + 0x206e, struct.pack('<H', 0x5000))
    cpu.mem_write(data + 0x6612, struct.pack('<HH', 0, 0x5000))
    cpu.mem_write(data + 0xc1e0, struct.pack('<HH', 0, 0x4000))
    cpu.mem_write(data + 0xc1fe, struct.pack('<H', 0x4000))
    cpu.mem_write(data + 0xc204, request[:2])
    cpu.mem_write(data + 0x78c2, request[4:6] + request[16:18] + bytes(4))
    cpu.mem_write(0x40000, request[18:274])
    cpu.mem_write(0x50000, request[274:786])
    cpu.mem_write(data + 0x6620, request[786:])
    for reg, value in ((x86.UC_X86_REG_CS, 0x1000), (x86.UC_X86_REG_DS, 0x1aa2),
                       (x86.UC_X86_REG_SS, 0x8000), (x86.UC_X86_REG_SP, 0xff00),
                       (x86.UC_X86_REG_EFLAGS, 0x202)):
        cpu.reg_write(reg, value)
    cpu.mem_write(0x8ff00, struct.pack('<H', 0xff00))
    cpu.emu_start(0x15102, 0x1ff00, count=100000)
    end = tuple(cpu.reg_read(reg) for reg in (x86.UC_X86_REG_CS, x86.UC_X86_REG_IP, x86.UC_X86_REG_SP))
    if end != (0x1000, 0xff00, 0xff02) or bytes(cpu.mem_read(0x10000, len(machine.code))) != machine.code:
        raise ValueError('original collapse return or code differs')
    state = cpu.mem_read(data, 65536)
    bound, count = struct.unpack_from('<HH', state, 0x207e)
    if bound != 199 or count > 1:
        raise ValueError('unexpected original queue size')
    return (state[0x1afe:0x1b02] + struct.pack('<HH', 0, count) + state[0x78c8:0x78ca] +
            state[0x78c4:0x78c6] + cpu.mem_read(0x40000, 256) + cpu.mem_read(0x50000, 512) +
            state[0x6620:0x6620 + count * 15])


def replay(exe, requests, magic, command):
    with tempfile.TemporaryDirectory() as tmp:
        source, result = Path(tmp) / 'in.bin', Path(tmp) / 'out.bin'
        source.write_bytes(magic + struct.pack('<I', len(requests)) + b''.join(requests))
        subprocess.run([exe, command, source, result], cwd=ROOT, timeout=60,
                       env=dict(os.environ, SDL_AUDIODRIVER='dummy', SDL_VIDEODRIVER='dummy'),
                       check=True, stdout=subprocess.PIPE)
        return result.read_bytes()


def verify(output):
    start = 0
    for (slot, lane, rest), _, count, released in cases():
        live = count - int(rest == 99)
        if struct.unpack_from('<HH', output, start + 4) != (live, 0):
            raise ValueError(f'queue size differs at slot {slot}, {lane}, rest {rest}')
        words = struct.unpack_from('<512H', output, start + 8 + CELLS)
        cleared = [i for i, word in enumerate(words) if word < 0x8000]
        if cleared != ([released] if rest == 99 else []):
            raise ValueError(f'wrong retirement cell at slot {slot}, {lane}, rest {rest}: {cleared}')
        start += 8 + 3 * CELLS + live * RECORD.size
    if len(output) != start or hashlib.sha256(output).hexdigest() != OUTPUT_SHA:
        raise ValueError('full map, live record or random state differs from original')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--exe', type=Path)
    source.add_argument('--original', action='store_true', help='recapture with Unicorn 2.1.4')
    args = parser.parse_args()
    requests = [payload for _, payload, _, _ in cases()]
    if hashlib.sha256(b''.join(requests)).hexdigest() != INPUT_SHA:
        raise ValueError('fragment retirement inputs changed')
    collapses = list(collapse_cases())
    if hashlib.sha256(b''.join(collapses)).hexdigest() != COLLAPSE_INPUT_SHA:
        raise ValueError('collapse retirement inputs changed')
    bounds = list(bound_cases())
    if hashlib.sha256(b''.join(bounds)).hexdigest() != BOUND_INPUT_SHA:
        raise ValueError('fragment limit inputs changed')
    if args.original:
        from capture_original_debris_wrap import OriginalUpdater
        raw = (ROOT / 'LEZAC.EXE').read_bytes()
        machine = OriginalUpdater(raw)
        output = b''.join(machine.execute(payload)[0] for payload in requests)
        bound_output = b''.join(machine.execute(payload)[0] for payload in bounds)
        collapse_output = b''.join(capture_collapse(OriginalUpdater(raw), payload) for payload in collapses)
    else:
        exe = args.exe.resolve()
        output = replay(exe, requests, b'LZDU0001', '--debug-original-debris-update')
        bound_output = replay(exe, bounds, b'LZDU0001', '--debug-original-debris-update')
        collapse_output = replay(exe, collapses, b'LZCU0001', '--debug-original-collapse-update')
    verify(output)
    if hashlib.sha256(collapse_output).hexdigest() != COLLAPSE_OUTPUT_SHA:
        raise ValueError('collapse map, live record, counters or random state differs from original')
    if hashlib.sha256(bound_output).hexdigest() != BOUND_OUTPUT_SHA:
        raise ValueError('fragment limit, survivor records, map or random state differs from original')
    print(f'fragment_retirement=ok fragments={len(requests)} collapses={len(collapses)} '
          f'bytes={len(output) + len(collapse_output)} original_cpu={int(args.original)} natural_gameplay=0'
          f' bounds={len(bounds)} bound_bytes={len(bound_output)}')


if __name__ == '__main__':
    main()
