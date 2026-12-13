"""Regenerate the two-axis GRAN orbit reference from the original executable."""
import hashlib
import os
from pathlib import Path
import struct

import boss_links_oracle as oracle
from check_boss_links_fixture import ROOT, read_fixture, require, sha


def verify_engine():
    require(oracle.unicorn.__version__ == '2.1.4' and
            not any(key in os.environ for key in ('LD_PRELOAD', 'LIBUNICORN_PATH')),
            'Unsupported boss-link CPU profile')
    library = Path(oracle.uclib._name).resolve(strict=True)
    require(sha(library.read_bytes()) == oracle.LIB_SHA and
            any(line.endswith(str(library)) for line in Path('/proc/self/maps').read_text().splitlines()),
            'Unexpected mapped Unicorn library')


def original_image():
    exe = (ROOT / 'LEZAC.EXE').read_bytes()
    require(sha(exe) == oracle.EXE_SHA, 'Unexpected game executable')
    header = struct.unpack_from('<14H', exe)
    image = bytearray(exe[header[4] * 16:])
    for index in range(header[3]):
        offset, segment = struct.unpack_from('<HH', exe, header[12] + index * 4)
        address = segment * 16 + offset
        word, = struct.unpack_from('<H', image, address)
        struct.pack_into('<H', image, address, (word + 0x1000) & 0xffff)
    return image


def sweep():
    verify_engine()
    # Authenticate the existing instruction producer and compare a fresh
    # startup execution with the frozen 128-entry table, not a C++ export.
    frozen = read_fixture()[12:780]
    image = original_image()
    sine, _ = oracle.sine_table(image)
    require(sine == frozen, 'Original sine initializer changed')
    stream = hashlib.sha256()
    fnv = 14695981039346656037
    horizontal = 0
    for radius in range(256):
        # Sixteen consecutive phases per call keep all rows below DS:7BDA.
        for start in range(0, 128, 16):
            profile = (16, 255, 3, (start - 3) & 255, radius, radius, 2, 3,
                       0, 0, 0, 0x200, 0x3fde, 0)
            initial, registers = oracle.memory(radius, profile, image, sine)
            struct.pack_into('<hh', initial, oracle.DATA + 0xc21e + 2 * 8, 0, 0)
            _, end, *_ = oracle.execute(initial, registers, 0x1432a, 0x17ec5, observed=False)
            require(end[oracle.DATA + 0x7bda:oracle.DATA + 0x7eda] == sine, 'Sine table changed')
            for index in range(16):
                at = oracle.DATA + 0x79fa + index * 16
                require(end[at + 6] == start + index, 'Unexpected boss-link phase')
                pair = end[at + 11:at + 15]
                horizontal += pair[:2] != bytes(2)
                stream.update(pair)
                for byte in pair:
                    fnv = ((fnv ^ byte) * 1099511628211) & 0xffffffffffffffff
    verify_engine()
    require(image == original_image() and frozen == read_fixture()[12:780], 'Original inputs changed')
    require(stream.hexdigest() == '85e1a2992e28cf1bff1958c6c8f79f67657c324a80ac4ba8e0d06ea087320420'
            and fnv == 0xd48e8390664ba425 and horizontal == 31822, 'Original orbit sweep differs')
    print(f'gran_orbit=ok pairs=32768 horizontal={horizontal} fnv1a64={fnv:016x} sha256={stream.hexdigest()}')


if __name__ == '__main__':
    sweep()
