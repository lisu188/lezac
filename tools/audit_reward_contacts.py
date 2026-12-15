"""Audit original reward contact through the final timed actor writeback."""

import argparse
import hashlib
import itertools
import os
from pathlib import Path
import struct
import subprocess
import tempfile

from actor_contact_oracle import DATA, contact_case, contact_profiles
from actor_motion_audit import ROOT, actor_prefix, original_motion_image
from audit_monster_contacts import DELTAS, PLAYERS
from capture_original_monster_sprite_consumption_procmem import parse_sprite_bank
from nonplayer_motion_oracle import require
from player_motion_oracle import initial_case, profiles

BANKS = (
    ("BOMOMIMK.SPR", "08dfd0e59ba191c52af2529bdfa140fd15a57829f0c6c13bbb78e156769ac0d1"),
    ("PROVA.SPR", "d6d6b634f8613251f6e82e9a15c5c68e2be437892bfa25c53eb4bcd9094188b7"),
)


def descriptors(path, expected):
    def verify():
        require(hashlib.sha256(path.read_bytes()).hexdigest() == expected, "reward sprite bank changed")

    verify()
    bank = parse_sprite_bank(path)
    verify()
    require(bank["count"] == 91, "unexpected reward sprite count")
    return bytes(4) + b"".join(struct.pack("<BBH", *size, offset) for size, offset in
                               zip(bank["dimensions"], bank["pixel_offsets"], strict=True))


def execute(image, bank, base, first, second, kind, delta, held):
    dx, dy, dx2, dy2 = delta
    sprite = 62 + kind - 19
    descriptor = bank[4 * sprite:4 * sprite + 4]
    row = dict(base, kind=kind, behavior=2, states=(first[0], second[0]), held=held,
               hotspot=16 - descriptor[1], dx=dx, dy=dy, dx2=dx2, dy2=dy2)
    entry, patches = contact_case(0, row)
    initial = bytearray(1048576)
    initial[0x10000:0x10000 + len(image)] = image
    for address, raw in patches:
        initial[address:address + len(raw)] = raw
    # Restore the executable score-sprite table and the actual sprite bank;
    # contact_case normally seeds both with synthetic boundary patterns.
    initial[DATA + 0x42:DATA + 0x60] = image[0xaa62:0xaa80]
    initial[DATA + 0xc322:DATA + 0xc322 + len(bank)] = bank
    initial[DATA + 0xc232:DATA + 0xc236] = descriptor
    initial[DATA + 0x1b88 + 21] = first[1]
    initial[DATA + 0x1bae + 21] = 1 if second[1] == 0 else second[1]
    record = (row["segment"] << 4) + row["offset"]
    initial[record + 10:record + 14] = bytes(4)
    return actor_prefix(image, initial, entry, 0x777f,
                        (0x162da, 0x163be, 0x1645f, 0x16500, 0x1654e, 0x17018, 0x1738f, 0x1741e))


def profile():
    return dict(contact_profiles()[0], behavior=2, x=80, y=80, segment=0x1aa2, offset=0x1bd4,
                width=1, height=1, bombs=0, triggers=0, cells=0, group=1, flames=0,
                edges=0, velocity=(0, 0), life=100, tick=49, seed=0x12345678, serials=(0, 0, 0))


def player_grants(image, bank, base):
    # Separate calls with the actual pending bytes and RNG sequence from
    # the paired pickup. This is not a continuous full-frame execution.
    player = profiles()[0]
    results = bytearray()
    for dying, kind in itertools.product((0, 1), range(19, 26)):
        states = ((1, 2), (1, 0)) if dying == 0 else ((1, 0), (1, 2))
        d = execute(image, bank, base, *states, kind, DELTAS[0], (0, 0))
        pending = d[DATA + 0x79ae:DATA + 0x79b0]
        require(pending == bytes([kind - 18] * 2), "missing paired reward")
        seed = int.from_bytes(d[DATA + 0x1afe:DATA + 0x1b02], "little")
        for slot in (0, 1):
            address = 0x1b88 + 38 * slot
            player_case = dict(player, marker=slot + 1, pickup=pending[slot], energy=40,
                               caller=True, idle=53, animation=0, seed=seed)
            entry, initial, _ = initial_case(0, player_case, image)
            initial[DATA + address] = 0
            initial[DATA + address + 1] = slot
            initial[DATA + address + 14:DATA + address + 20] = bytes((2, 2, 0, 0, 0, 0))
            initial[DATA + address + 20] = 0
            initial[DATA + address + 21] = 2 if dying == slot else slot
            struct.pack_into("<HH", initial, DATA + 0xc21e + 8 * slot, 80, 80)
            initial[DATA + 2:DATA + 0x60] = image[0xaa22:0xaa80]
            initial[DATA + 0x79ae:DATA + 0x79b0] = pending
            initial[DATA + 0x79e6:DATA + 0x79e8] = bytes((1, 1))
            ammo = DATA + 0x1b6c + slot * 4
            initial[ammo:ammo + 4] = bytes((200, 20, 6, 0))
            # Restore the 7F59 actor call frame with the physical player slot.
            entry = (*entry[:11], 0x3fde, 0x6053, 0x202)
            struct.pack_into("<HHH", initial, 0x73fde, 0x7f5c, address, 0x1aa2)
            motion = 0x17018 if dying == slot else 0x16737
            end = actor_prefix(image, initial, entry, 0x777f, (0x1615a, 0x1654e, motion, 0x1738f))
            seed = int.from_bytes(end[DATA + 0x1afe:DATA + 0x1b02], "little")
            score = DATA + (0x785a if slot == 0 else 0x7888)
            results.extend(end[score:score + 4])
            results.append(end[DATA + address + 36])
            results.extend(end[ammo:ammo + 4])
    return results


def observe():
    base = profile()
    banks = [descriptors(ROOT / name, digest) for name, digest in BANKS]
    data = bytearray()
    with original_motion_image() as image:
        for bank, first, second, kind, delta, held in itertools.product(
                banks, PLAYERS, PLAYERS, range(19, 26), DELTAS, ((0, 0), (0, 4), (7, 0), (1, 3))):
            final = execute(image, bank, base, first, second, kind, delta, held)
            data.extend(final[DATA + 0x79ae:DATA + 0x79b0])
            data.extend(final[DATA + 0x1afe:DATA + 0x1b02])
            actor = final[DATA + 0x1bd4:DATA + 0x1bd4 + 38]
            data.extend(actor[:3])
            data.extend(actor[6:14])
            data.extend(actor[20:22])
            data.append(actor[27])
            data.extend(final[DATA + 0xc22e:DATA + 0xc236])
        grants = b"".join(player_grants(image, banks[0], dict(base, seed=seed))
                          for seed in (0x12345678, 13899, 7780))
    require(len(data) == 250880 and hashlib.sha256(data).hexdigest() ==
            "e849e39177cfb78b36d588c637787878753894f011f8e326869e6318e2e55a4d",
            "original reward actors changed")
    require(len(grants) == 756 and hashlib.sha256(grants).hexdigest() ==
            "88fca7e3ac11783df8ae77a4318a6685107c0c7a0347b1af8ba5f08a48993e36",
            "original player grants changed")
    return bytes(data + grants)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", type=Path, required=True)
    args = parser.parse_args()
    expected = observe()
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder) / "reward-contacts.bin"
        subprocess.run([args.api.resolve(), "--reward-contacts", output], check=True, timeout=90,
                       cwd=ROOT, env=dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy"))
        require(output.read_bytes() == expected, "native reward projection differs from original")
    print(f"reward_contacts_original=ok cases=8960 grant_pairs=42 bytes={len(expected)} observed_twice=1")
