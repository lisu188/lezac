"""Audit GRAN loading, direct actor-entry locals and one independent link update."""

import argparse
import hashlib
import itertools
import os
from pathlib import Path
import struct
import subprocess
import tempfile

import boss_links_oracle as links
import gran_loader_oracle as loader
from ammo_hud_oracle import sprites
from actor_motion_audit import ROOT, actor_prefix, original_motion_image
from nonplayer_motion_oracle import require

DATA = loader.DATA
ACTORS = DATA + 0x1bae
VISUALS = DATA + 0xc21e
LINKS = DATA + 0x79ea
BP = 0x73fdc
ENTRY = (0xa55a, 0x1234, 0x5678, 0xabcd, 0x1357, 0x2468, 0x3ffe, 0x1000, 0x1aa2, 0x40, 0x7000, 0x3fde)


def control(gran, mode):
    if mode == 0:
        return gran
    bank = bytearray(gran)
    for i in range(7):
        row = 1 + 38 * i
        if mode == 1:
            struct.pack_into("<hhHH", bank, row + 6, -221 - i, 564 + 17 * i, 0xe242 + i, 0xe934 + i)
            bank[row + 20] = (-6, 7, 0, 1, -1, 127, -128)[i] & 255
        else:
            struct.pack_into("<hhHH", bank, row + 6, -32768 + i, 32767 - i, 0x80ff - i, 0xff00 + i)
            bank[row + 20] = 128
            struct.pack_into("<hh", bank, 274 + i * 4, 32767 - i, 32667 - i)
    return bytes(bank)


def locals_for(image, loaded, slot):
    ram = bytearray(loaded)
    offset = 0x1bae + 38 * slot
    struct.pack_into("<3H", ram, BP + 2, 0x7ec5, offset, 0x1aa2)
    final = actor_prefix(image, ram, (*ENTRY, 0x6053, 0x202), 0x62da, (0x1625c, 0x16278, 0x162a0))
    return (final[BP - 44:BP - 42] + final[BP - 46:BP - 44] +
            final[BP - 12:BP - 10] + final[BP - 14:BP - 12] +
            bytes((final[BP - 16], final[BP - 17], loaded[DATA + offset + 20], loaded[DATA + offset + 1])))


def advance_links(loaded):
    ram = bytearray(loaded)
    struct.pack_into("<H", ram, BP + 2, 0x7ec5)
    registers = (*ENTRY, 0x432a, 0x202)
    observed = links.execute(ram, registers, 0x1432a, 0x17ec5)
    plain = links.execute(ram, registers, 0x1432a, 0x17ec5, observed=False)
    require(observed[:2] == plain[:2], "observer changed link update")
    return observed[1]


def observe():
    gran = (ROOT / "GRAN.MST").read_bytes()
    atlas = (ROOT / "PROVA.SPR").read_bytes()
    require(hashlib.sha256(gran).hexdigest() == "3f0cf17706d557ca863d6e39bfa6641fba777a88815ba3f0a22e5ac89e0e39e2"
            and hashlib.sha256(atlas).hexdigest() == "d6d6b634f8613251f6e82e9a15c5c68e2be437892bfa25c53eb4bcd9094188b7",
            "boss assets changed")
    descriptors, pixels = [], bytearray()
    for width, height, data in sprites(atlas):
        descriptors.append(struct.pack("<BBH", width, height, len(pixels)))
        pixels.extend(data)

    result = bytearray()
    with original_motion_image() as image:
        sines, _ = links.sine_table(image)
        cases = itertools.product(range(3), (0, 1, 23), (0, 1))
        for index, (mode, actors, prior) in enumerate(cases):
            profile = (actors, prior, 100, 100)
            initial, entry = loader.initial_memory(index, profile, image, descriptors, pixels)
            initial[DATA + 0x7bda:DATA + 0x7bda + 768] = sines
            initial[VISUALS:VISUALS + 16] = bytes(16)
            if prior:
                initial[LINKS + 16:LINKS + 32] = bytes((0, 1, 1, 255, 1, 1, 22)) + bytes(9)
            bank = control(gran, mode)
            observed = loader.execute(initial, entry, bank, True)
            plain = loader.execute(initial, entry, bank, False)
            require(observed[:3] == plain[:3], "observer changed loading or DOS calls")
            loaded = observed[1]
            require(loaded[DATA + 0x208d] == actors + 7 and loaded[DATA + 0xc496] == actors + 9
                    and loaded[LINKS + 15] == prior + 6, "loader count differs")
            result.extend(loaded[ACTORS + (actors + 1) * 38:ACTORS + (actors + 8) * 38])
            result.extend(loaded[VISUALS + (actors + 2) * 8:VISUALS + (actors + 9) * 8])
            # Independent entries from the same post-load state, not a frame trace.
            for slot in range(actors + 1, actors + 8):
                result.extend(locals_for(image, loaded, slot))
            for state in (loaded, advance_links(loaded)):
                result.extend(state[LINKS + 16:LINKS + 16 * (prior + 7)])
    require(gran == (ROOT / "GRAN.MST").read_bytes() and atlas == (ROOT / "PROVA.SPR").read_bytes(),
            "assets changed during audit")
    return bytes(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", type=Path, required=True)
    args = parser.parse_args()
    data = observe()
    require(len(data) == 11052 and hashlib.sha256(data).hexdigest() ==
            "9a0fd0a0b42a082ea53e36cbde49b7560123626e2c234006b7a3ae5f9604ef14",
            "original GRAN projection changed")
    with tempfile.TemporaryDirectory(dir="/dev/shm") as directory:
        path = Path(directory) / "gran.bin"
        subprocess.run([args.api.resolve(), "--gran-actors", path], cwd=ROOT, timeout=90,
                       env=dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy"), check=True)
        require(path.read_bytes() == data, "native GRAN projection differs")
    print(f"gran_actors_original=ok loads=18 actors=126 link_updates=18 bytes={len(data)} observed_twice=1")
