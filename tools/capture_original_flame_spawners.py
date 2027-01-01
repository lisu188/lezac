"""Capture a controlled original flame lookup miss followed by the spawner pass."""
import argparse
import hashlib
import struct
from pathlib import Path

from capture_original_flame_planes import DATA, digest, execute_flame_pass, prepare_flame_pass

FIRST_ROW = 0x74c6
STRIDE = 30
CAPACITY = 8


def address(tag):
    return ((0x2097 + 11 * tag) if tag >= 0xc000 else (0x6617 + 15 * tag)) & 0xffff


def cases():
    # Cover every flagged two-byte impact intersecting a loaded source row.
    for tag in range(0x8000, 0x10000):
        at = address(tag)
        if FIRST_ROW - 1 <= at < FIRST_ROW + CAPACITY * STRIDE:
            # Keep changed monster kinds within the shipped selector table.
            column = (at - FIRST_ROW) % STRIDE
            vx, vy = (2, 79) if column == 11 else (79, 4) if column == 10 else (79, 0)
            yield tag, CAPACITY, 0x67, vx, vy, 1, 0

    # Short banks, a split write, live vs. absent weight bytes and chain stamps.
    for tag, count in ((0xc001, 1), (0xf062, 1), (0xd91e, 2), (0xf064, 1),
                       (0x9a96, 1), (0x9a96, 2), (0xd91f, 1)):
        yield tag, count, 0x67, 79, 0, 1, 0
    for tag, count in ((0xf062, 2), (0xd91e, 1), (0xf064, 2), (0x9a96, 2), (0x8984, 1)):
        yield tag, count, 0x66, -79, 0, 3, 0xf3

    # 74C9 aliases the high byte of source Y. A leftward impact sets its sign bit.
    yield 0xc1d6, 1, 0x67, -79, 0, 1, 0
    yield 0xc1d6, 1, 0x66, -79, 0, 3, 0xf3


def inputs(root):
    levels = (root / 'LIVELS.SCH').read_bytes()
    profiles = (root / 'tests/fixtures/shipped_monster_profiles_original.bin').read_bytes()
    if hashlib.sha256(levels).hexdigest() != 'd8b553871014108515d6af05b0853de8ccc22e4d3e44d63533ba1167fdc8c7b2':
        raise ValueError('Original level bank differs')
    if hashlib.sha256(profiles).hexdigest() != 'b1c71fb54958a9cac974c30813ba55c157ff50cdb5bfa33688a97ab0cbfe79ea':
        raise ValueError('Shipped monster descriptor fixture differs')
    row = bytearray(levels[0x4ac:0x4ac + STRIDE])
    row[27] = 1  # Level 1 source, made eligible on this pass.
    return (root / 'LEZAC.EXE').read_bytes(), bytes(row), profiles[64:432]


def capture(binary, row, descriptors, case, observe):
    import unicorn

    tag, count, tile, vx, vy, mass, phase = case
    dx = (vx == 79) - (vx == -79)
    dy = int(vy == 79)
    flame = ('spawner', 61, dx, dy, tile, tag, 3)
    original, _ = prepare_flame_pass(binary, flame, mass, velocity=(vx, vy))
    cpu, x86 = original.cpu, original.x86
    cpu.mem_write(DATA + 0x661e, bytes([phase]))
    cpu.mem_write(DATA + FIRST_ROW, row * count + bytes(STRIDE * (CAPACITY - count) + 8))
    cpu.mem_write(DATA + 0x79a6, bytes([count]))
    cpu.mem_write(DATA + 0x208d, bytes([0]))
    cpu.mem_write(DATA + 0xc496, bytes([2]))
    cpu.mem_write(DATA + 0xc322, descriptors)
    cpu.mem_write(DATA + 0x1afe, struct.pack('<I', 0x12345678))
    writes = []

    def record(engine, access, addr, size, value, user):
        ip = engine.reg_read(x86.UC_X86_REG_IP)
        if ip in (0x4871, 0x487b, 0x4896, 0x48a0):
            writes.append((ip, addr - DATA, size, value & 255))

    if observe:
        cpu.hook_add(unicorn.UC_HOOK_MEM_WRITE, record)
    execute_flame_pass(original)
    cursor, = struct.unpack('<H', cpu.mem_read(DATA + 0x2074, 2))
    if cursor != tag:
        raise ValueError('Expected a miss with the original damage tag retained')
    if observe:
        at = address(tag)
        ips = (0x4896, 0x48a0) if tag >= 0xc000 else (0x4871, 0x487b)
        pair = cpu.mem_read(DATA + at, 2)
        if writes != [(ip, at + i, 1, pair[i]) for i, ip in enumerate(ips)]:
            raise ValueError('Unexpected original impact store sequence')
    impact = cpu.mem_read(DATA + FIRST_ROW, count * STRIDE)

    # A separate call boundary, not a claim about intervening gameplay frames.
    for register, value in ((x86.UC_X86_REG_BP, 0x3ffe), (x86.UC_X86_REG_SS, 0x7000),
                            (x86.UC_X86_REG_SP, 0x3fe4), (x86.UC_X86_REG_EFLAGS, 0x202)):
        cpu.reg_write(register, value)
    cpu.emu_start(0x17a57, 0x17c3d, count=100000)
    if cpu.reg_read(x86.UC_X86_REG_IP) != 0x7c3d or cpu.reg_read(x86.UC_X86_REG_CS) != 0x1000:
        raise ValueError('Original did not finish its spawner pass')
    if cpu.mem_read(0x10000, len(original.code)) != original.code:
        raise ValueError('Original code changed')
    final = cpu.mem_read(DATA + FIRST_ROW, count * STRIDE)
    seed, = struct.unpack('<I', cpu.mem_read(DATA + 0x1afe, 4))
    actors = cpu.mem_read(DATA + 0x208d, 1)[0]
    if actors > count or cpu.mem_read(DATA + 0xc496, 1)[0] != actors + 2:
        raise ValueError('Unexpected original actor or visual count')
    records = cpu.mem_read(DATA + 0x1bd4, actors * 38)
    visuals = cpu.mem_read(DATA + 0xc22e, actors * 8)
    line = (f'{tag:04x} {count} {tile} {vx} {vy} {mass} {phase} {actors} {seed:08x} '
            f'{digest(impact)} {digest(final)} {digest(records)} {digest(visuals)}')
    names = 'AX BX CX DX SI DI BP SP CS DS ES SS IP EFLAGS'.split()
    registers = tuple(cpu.reg_read(getattr(x86, 'UC_X86_REG_' + name)) for name in names)
    return line, registers, cpu.mem_read(0, 1024**2)


def generate(root):
    sources = inputs(root)
    for case in cases():
        result = capture(*sources, case, True)
        if result != capture(*sources, case, False):
            raise ValueError(f'Write observation changed the original outcome: {case}')
        yield result[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    rows = list(generate(root))
    if args.verify:
        fixture = root / 'tests/gameplay/flame_spawners_original.txt'
        if fixture.read_text(encoding='ascii').splitlines() != rows:
            raise ValueError('Flame-to-spawner fixture differs from original execution')
        print(f'flame_spawners_verified={len(rows)}')
    else:
        print(*rows, sep='\n')


if __name__ == '__main__':
    main()
