"""Verify the reserved fragment slots and the live flame caller against DOS."""
import argparse
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SEED_CASES = 203
FLAME_CASES = 199
STATE_BYTES = 8 + 1601 * 11 + 199 + 3 * 256
SEED_SHA = '130415d8322d78504bd7591a03218dfcc9d64d63e7fffa8150779b37792e71f2'
FLAME_SHA = 'a7903578291a33343be613341dea960ae7ced45c5e6900f4a8f290e791920ca8'


def original():
    from capture_original_debris_wrap import OriginalUpdater

    machine = OriginalUpdater((ROOT / 'LEZAC.EXE').read_bytes())
    cpu, x86, ds = machine.cpu, machine.x86, 0x1aa20
    tiles, words = bytearray(256), [0] * 256
    tiles[72:75] = bytes((0x75, 0x68, 0x69))
    words[73:75] = (0x4001, 0x4002)
    room = struct.pack('<HHHIHH', 16, 16, 1, 0x12345678, 0, 0) + tiles + struct.pack('<256H', *words)

    def call(ip, *args):
        cpu.mem_write(0x8ff00, struct.pack('<H' + 'H' * len(args), 0xff00, *args))
        for reg, value in ((x86.UC_X86_REG_CS, 0x1000), (x86.UC_X86_REG_DS, 0x1aa2),
                           (x86.UC_X86_REG_SS, 0x8000), (x86.UC_X86_REG_SP, 0xff00),
                           (x86.UC_X86_REG_EFLAGS, 0x202)):
            cpu.reg_write(reg, value)
        cpu.emu_start(0x10000 + ip, 0x1ff00, count=10000)
        end = tuple(cpu.reg_read(reg) for reg in (x86.UC_X86_REG_CS, x86.UC_X86_REG_IP, x86.UC_X86_REG_SP))
        if end != (0x1000, 0xff00, 0xff02 + 2 * len(args)) or cpu.mem_read(0x10000, len(machine.code)) != machine.code:
            raise ValueError('original return or code differs')

    def sample():
        return (cpu.mem_read(0x8e000, 1) + cpu.mem_read(ds + 0x79c8, 1) +
                cpu.mem_read(ds + 0x2074, 4) + cpu.mem_read(ds + 0x207e, 2) +
                cpu.mem_read(ds + 0x209e, 1601 * 11) + cpu.mem_read(ds + 0x78d6, 199) +
                cpu.mem_read(0x40000, 256) + cpu.mem_read(0x50000, 512))

    bank = bytes((31 * i + 17) & 255 for i in range(1601 * 11))
    mass = bytes((5 * i + 3) & 255 for i in range(199))
    for flame in (False, True):
        for limit in (range(199) if flame else (*range(201), 1599, 1600)):
            machine.execute(room)
            cpu.mem_write(ds + 0x2074, struct.pack('<HH', 0x1234, 1))
            cpu.mem_write(ds + 0x207e, struct.pack('<H', limit))
            cpu.mem_write(ds + 0x209e, bank)
            cpu.mem_write(ds + 0x78d6, mass)
            cpu.mem_write(ds + 0x79c8, b'\xa5')
            cpu.mem_write(0x8e000, b'\x59')
            if flame:
                cpu.mem_write(ds + 0x209e, struct.pack('<HHbbbbBBB', 72, 0x1234, 79, -31, 100, 0, 9, 0x75, 5))
                call(0x45fa)
                yield sample()
            else:
                # The second call sees the flagged word; the third uses the next physical slot.
                for cell, x, y in ((73, 0x81, 0x7f), (73, 1, 2), (74, 0x80, 0xff)):
                    cpu.mem_write(0x8e000, b'\x59')
                    call(0x370e, 0xe000, 0x8000, y, x, cell)
                    yield sample()


def replay(exe):
    with tempfile.TemporaryDirectory(prefix='lezac-fragment-bank-') as folder:
        output = Path(folder) / 'observed.bin'
        subprocess.run([exe.resolve(), '--fragment-bank', output], cwd=ROOT, timeout=90, check=True,
                       env=dict(os.environ, SDL_AUDIODRIVER='dummy', SDL_VIDEODRIVER='dummy'))
        return output.read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--exe', type=Path, help='built lezac_gameplay_api_test')
    mode.add_argument('--original', action='store_true', help='recapture with Unicorn 2.1.4')
    args = parser.parse_args()
    states = b''.join(original()) if args.original else replay(args.exe)
    split = 3 * SEED_CASES * STATE_BYTES
    if len(states) != split + FLAME_CASES * STATE_BYTES:
        raise ValueError('fragment bank state extent differs')
    if hashlib.sha256(states[:split]).hexdigest() != SEED_SHA:
        raise ValueError('direct fragment seed states differ')
    if hashlib.sha256(states[split:]).hexdigest() != FLAME_SHA:
        raise ValueError('flame-triggered fragment seed states differ')
    print(f'fragment_bank=ok direct={SEED_CASES} flame={FLAME_CASES} bytes={len(states)} '
          f'original_cpu={int(args.original)} natural_gameplay=0')


if __name__ == '__main__':
    main()
