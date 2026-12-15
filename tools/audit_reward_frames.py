"""Audit reward latches and player health writes in two post-render updates."""

import argparse
import hashlib
import itertools
import os
from pathlib import Path
import struct
import subprocess
import tempfile

import frame_post_render_oracle as frame
from actor_motion_audit import ROOT, original_motion_image
from audit_reward_contacts import BANKS, descriptors
from nonplayer_motion_oracle import REGS, UC_X86_INS_IN, UC_X86_INS_OUT, require, unicorn

DATA = frame.DATA
PENDING = DATA + 0x79ae
SLOT = DATA + 0x2082
HEALTH = (DATA + 0x1bac, DATA + 0x1bd2)


def starting_state(image, sines, bank, count):
    row = next(r for r in frame.profiles() if r["iteration_family"] == "post_render_actor_passes"
               and r["flags"] == 0x202 and r["states"] == (1, 1))
    row.update(count=count, hp=(40, 40))
    entry, initial, _ = frame.initial_case(0, row, image, sines)
    initial[DATA + 2:DATA + 0x60] = image[0xaa22:0xaa80]
    initial[DATA + 0xc322:DATA + 0xc322 + len(bank)] = bank
    struct.pack_into("<I", initial, DATA + 0x1afe, 0x12345678)
    # Tick 49 and a nonzero, unused fragment for a deferred cloud reward.
    struct.pack_into("<HH", initial, DATA + 0x78c2, 49, 0x300)
    initial[DATA + 0x1b6c:DATA + 0x1b74] = bytes((200, 20, 6, 0)) * 2
    initial[PENDING:PENDING + 2] = bytes((7, 6))
    return entry, initial


def arrange(initial, bank, count, deaths, touching, bonus):
    memory = bytearray(initial)
    for slot in (0, 1):
        at = DATA + 0x1b88 + 38 * slot
        dying = deaths & (1 << slot)
        memory[at:at + 2] = bytes((0, slot))
        memory[at + 14:at + 22] = bytes((2, 2, 32 if dying else 0, 0, 0, 0, 0, 2 if dying else slot))
        memory[at + 36] = 40
        x = 80 if touching & (1 << slot) else 128
        struct.pack_into("<HH", memory, DATA + 0xc21e + 8 * slot, x, 80)
    for slot in range(count):
        kind = 19 + (bonus + slot) % 7
        sprite = 62 + kind - 19
        descriptor = bank[4 * sprite:4 * sprite + 4]
        hotspot = 16 - descriptor[1]
        actor = bytearray(38)
        actor[:3] = bytes((kind, slot + 2, 100))
        actor[14:16] = bytes((1, 1))
        actor[20:23] = bytes((hotspot, 2, 6))
        at = DATA + 0x1bd4 + 38 * slot
        memory[at:at + 38] = actor
        visual = DATA + 0xc22e + 8 * slot
        memory[visual:visual + 8] = struct.pack("<HH", 80, 80 + hotspot) + descriptor
    return memory


def original_update(image, entry, initial):
    require(initial[0x10000:DATA] == image[:0xaa20] and entry[7:9] == (0x1000, 0x1aa2)
            and entry[12] == 0x7a57, "changed post-render code or entry")
    snapshots, writes, stores, ends = [], [], [], []
    sites = (0x17a57, 0x17a61, 0x17a66, 0x17a6b, 0x17eea, 0x17f5c, 0x1804e, 0x17903)

    def visit(uc, address, size, user):
        snapshots.append((address, bytes(uc.mem_read(PENDING, 2))))

    def write(uc, access, address, size, value, user):
        require(size in (1, 2) and DATA <= address <= 0xb0001 - size, "unexpected update write")
        writes.append((address, value.to_bytes(size, "little")))
        if address < PENDING + 2 and PENDING < address + size:
            require(size == 1, "unexpected pickup store width")
            stores.append((uc.reg_read(REGS[12]), address - PENDING, value))

    def fail(*unused):
        raise ValueError("unexpected interrupt or port input")

    def palette(uc, port, size, value, user):
        require(size == 1 and port in (0x3c8, 0x3c9), "unexpected port output")
        user.append((port, value))

    for observed in (True, False):
        ports = []
        engine = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_16)
        engine.mem_map(0, 1048576)
        engine.mem_write(0, bytes(initial))
        engine.reg_write_batch(tuple(zip(REGS, entry, strict=True)))
        engine.hook_add(unicorn.UC_HOOK_INTR, fail)
        engine.hook_add(unicorn.UC_HOOK_INSN, fail, None, 1, 0, UC_X86_INS_IN)
        engine.hook_add(unicorn.UC_HOOK_INSN, palette, ports, 1, 0, UC_X86_INS_OUT)
        if observed:
            engine.hook_add(unicorn.UC_HOOK_MEM_WRITE, write)
            for address in sites:
                engine.hook_add(unicorn.UC_HOOK_CODE, visit, None, address, address)
        # 7903 increments the tick. Stop before clock, input and rendering.
        engine.emu_start(0x17a57, 0x17907, count=150000)
        end = engine.reg_read_batch(REGS)
        require(end[7:9] == entry[7:9] and end[10:12] == entry[10:12] and end[12] == 0x7907,
                "unexpected frame exit")
        ends.append((end, ports, bytes(engine.mem_read(0, 1048576))))
        del engine
    require(ends[0] == ends[1], "observer changed frame")
    # Read the active slot at the write, not from the completed frame.
    health = bytearray([0])
    for address, raw in writes:
        for marker, target in enumerate(HEALTH, 1):
            if address <= target < address + len(raw):
                slot = struct.unpack_from("<H", initial, SLOT)[0]
                require(len(raw) == 1 and marker == slot, "unexpected health write or slot")
                health[0] += 1
                health.extend(struct.pack("<BHB", marker, slot, raw[0]))
        initial[address:address + len(raw)] = raw
    require(initial == ends[0][2], "write log differs from frame endpoint")
    require(tuple(at for at, _ in snapshots) == (*sites[:6], *sites[5:]), "frame boundaries differ")
    prior = snapshots[0][1]
    result = snapshots[4][1]
    expected = [(0x7a61, 0, 0), (0x7a66, 1, 0)]
    expected.extend((site, slot, result[slot]) for slot, site in enumerate((0x6405, 0x64a6)) if result[slot])
    require(stores == expected and [p for _, p in snapshots[:4]] == [prior, prior, bytes((0, prior[1])), bytes(2)]
            and all(p == result for _, p in snapshots[5:]) and initial[PENDING:PENDING + 2] == result,
            "pickup byte write order or lifetime differs")
    return end, prior + result, health


def observe():
    bank = descriptors(ROOT / BANKS[0][0], BANKS[0][1])
    projection = bytearray()
    health = bytearray()
    with original_motion_image() as image:
        sines, _ = frame.body.actors.boss.sine_table(image)
        for count in (1, 2):
            entry, initial = starting_state(image, sines, bank, count)
            for deaths, touching, bonus in itertools.product(range(4), range(4), range(7)):
                memory = arrange(initial, bank, count, deaths, touching, bonus)
                regs = entry
                for _ in range(2):
                    end, latches, row = original_update(image, regs, memory)
                    health.extend(row)
                    projection.extend(latches)
                    projection.extend(memory[PENDING:PENDING + 2])
                    projection.extend(memory[DATA + 0x1afe:DATA + 0x1b02])
                    for slot, score in enumerate((0x785a, 0x7888)):
                        projection.extend(memory[DATA + score:DATA + score + 4])
                        projection.append(memory[DATA + 0x1b88 + 38 * slot + 36])
                        ammo = DATA + 0x1b6c + slot * 4
                        projection.extend(memory[ammo:ammo + 4])
                    # Carry the full memory forward, skipping clock, input and rendering.
                    regs = (*end[:12], 0x7a57, end[13])
    require(len(projection) == 12544 and hashlib.sha256(projection).hexdigest() ==
            "d709dd740509ad0a9b52c685d4c45bf77b5783b0ddb31ba177d226a9bc4d9d61",
            "original reward frame projection changed")
    require(len(health) == 4256 and hashlib.sha256(health).hexdigest() ==
            "9fc5a90e74176b57d349318865219dcf800026f0ec47a3112247f427cfe04b98",
            "original player health write order changed")
    return bytes(projection), bytes(health)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", type=Path, required=True)
    args = parser.parse_args()
    expected, health = observe()
    with tempfile.TemporaryDirectory() as folder:
        for mode, reference in (("reward-frames", expected), ("player-write-order", health)):
            output = Path(folder) / f"{mode}.bin"
            subprocess.run([args.api.resolve(), f"--{mode}", output], check=True, timeout=90,
                           cwd=ROOT, env=dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy"))
            require(output.read_bytes() == reference, f"native {mode} differs from original")
    print(f"reward_frames_original=ok cases=224 updates=448 bytes={len(expected)} observed_twice=1 writes=952")
