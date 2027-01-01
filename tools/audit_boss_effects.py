"""Audit the private Level 7 DOS capture without loading any C++ traces."""
import argparse
from collections import Counter
import hashlib
import io
from pathlib import Path
import struct
import zipfile

from campaign_actor_backing import original_backing
from level1_fidelity import EvidenceError, require
from level7_boss_links import BossLinks
from level7_boss_motion import BossMotion
from level7_campaign_timers import TimedActors
from natural_campaign_clear import (CLEAR, DEFEAT, DOS_BACKING_SHA, DOS_CLOCK, DOS_DAMAGE_SHA,
                                    DOS_ELAPSED_SHA, DOS_HEAD_DEBITS_SHA, DOS_HIT_CELLS_SHA,
                                    DOS_RGB_SHA, DOS_SCRATCH_SHA, FIRST)
from natural_explosion_playback import sprite_indices

ARCHIVE_SHA = '674e3c632ce30c3bbcc4d27eb1414374a5231bf7cd6ef7caf3a66784aa6810d7'


def sampled_cells(ds, plane):
    """Derive 5F27's flame samples directly from the original 5x4 box."""
    head = ds[0x1bd4:0x1bfa]
    require(head[0] == 30 and head[1] == 6 and tuple(head[14:16]) == (5, 4)
            and len(plane) == 21840, 'unexpected Level 7 boss or object plane')
    stride, = struct.unpack_from('<H', ds, 0xc204)
    x, y = struct.unpack_from('<HH', ds, 0xc21e + head[1] * 8)
    hotspot, = struct.unpack_from('<b', head, 20)
    base = (((y - hotspot) & 0xffff) >> 3) * stride + (x >> 3)
    cells = []
    for row in range(head[15]):
        for column in range(0, head[14], 2):
            cell = (base + row * stride + column) & 0xffff
            require(cell < len(plane), 'original boss box outside captured object plane')
            if plane[cell] == 117:
                cells.append(cell)
    return cells


def original_contact(ds, cells):
    if not cells:
        return 0, 0, 0, 0
    count, = struct.unpack_from('<H', ds, 0x2076)
    # 3A56 visits physical slots backwards, including the last live slot.
    for slot in range(count, 0, -1):
        cell, = struct.unpack_from('<H', ds, 0x2093 + 11 * slot)
        if cell == cells[-1]:
            mass = ds[0x78d5 + slot]
            return cell, slot, mass, len(cells) << int(mass > 1)
    raise EvidenceError('no original flame owns the final sample')


def clock(ds):
    return ds[0x79a4] * 6000 + ds[0x79a8] * 100 + ds[0x79a9]


def audit(path):
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == ARCHIVE_SHA, 'unexpected Level 7 observation')
    pixels, actors, damage = hashlib.sha256(), hashlib.sha256(), hashlib.sha256()
    counts = Counter()
    hit_cells = hashlib.sha256()
    debits, shared, elapsed = hashlib.sha256(), hashlib.sha256(), hashlib.sha256()
    previous = None
    sprites = Path(__file__).resolve().parents[1] / 'PROVA.SPR'
    descriptors = list(sprite_indices(sprites.read_bytes()))
    links = BossLinks(descriptors)
    motion = BossMotion(descriptors)
    timers = TimedActors(descriptors, defeat=DEFEAT)
    with zipfile.ZipFile(io.BytesIO(data)) as capture:
        for tick in range(FIRST, CLEAR + 1):
            frame = capture.read(f'rgb-{tick}.bin')
            require(len(frame) == 192000, 'invalid DOS frame extent')
            pixels.update(frame)
            pre = capture.read(f'ds-7-{tick}-present.bin')
            post = capture.read(f'ds-7-{tick}-post_update.bin')
            for phase, ds in (('present', pre), ('post_update', post)):
                require(len(ds) == 65536 and struct.unpack_from('<H', ds, 0x78c2)[0] == DOS_CLOCK + tick - FIRST,
                        f'{tick} {phase}: original frame counter differs')
                require(ds[0x7bda:0x7eda] == links.table, f'{tick} {phase}: original sine table differs')
                # Keep the native address ranges independent of the C++ encoder.
                damage.update(ds[0x2076:0x2078] + ds[0x207e:0x2082])
                damage.update(ds[0x209e:0x6569] + ds[0x6620:0x74c6] + ds[0x78d6:0x799d])
                flames = struct.unpack_from('<H', ds, 0x2076)[0]
                last, collapse = struct.unpack_from('<HH', ds, 0x207e)
                require(flames <= 198 and 199 <= last <= 1600 and collapse <= 250, 'invalid damage bound')
                counts.update(boundaries=1, flames=flames, debris=last-199, collapse=collapse)
            before, after = original_backing(pre), original_backing(post)
            actors.update(before)
            actors.update(after)
            links.step(tick, DOS_CLOCK + tick - FIRST, before, after, live=tick < DEFEAT)
            # Keep the clock sample separate only when it survived the HUD pass.
            cursor, = struct.unpack_from('<H', pre, 0x2074)
            pair = struct.pack('<HH', tick, cursor)
            if (previous is not None and (DOS_CLOCK + tick - FIRST) % 30 == 0 and
                    cursor == (clock(pre) - clock(previous)) & 0xffff):
                elapsed.update(pair)
                counts['elapsed'] += 1
            else:
                shared.update(pair)
            shared.update(struct.pack('<HB', tick, pre[0x661e]) + post[0x2074:0x2076] + post[0x661e:0x661f])
            previous = post
            plane = capture.read(f'planes-{tick}-present.bin')
            debit = 0
            if tick <= DEFEAT:
                cells = sampled_cells(pre, plane)
                contact = original_contact(pre, cells)
                debit = contact[3]
                debits.update(struct.pack('<HH7B', tick, *contact,
                                          pre[0x1bf8], pre[0x1bd6], post[0x1bf8], post[0x1bd6]))
                if cells:
                    hit_cells.update(struct.pack('<HH', tick, cells[-1]))
                    counts.update(head_hits=1, samples=len(cells), doubled=int(contact[2] > 1), debit=contact[3])
            seed, end = (struct.unpack_from('<I', ds, 0x1afe)[0] for ds in (pre, post))
            tiles = plane[:140 * 52]
            timers.step(tick, DOS_CLOCK + tick - FIRST, before, after, tiles, seed, end)
            motion.step(tick, before, after, tiles, seed, end, debit, actor_pass=False)
    require(pixels.hexdigest() == DOS_RGB_SHA and actors.hexdigest() == DOS_BACKING_SHA,
            'original Level 7 RGB or actor backing differs')
    require(damage.hexdigest() == DOS_DAMAGE_SHA, 'original Level 7 damage banks differ')
    require(counts['head_hits'] == 123 and hit_cells.hexdigest() == DOS_HIT_CELLS_SHA,
            'original Level 7 boss hit cells differ')
    require(debits.hexdigest() == DOS_HEAD_DEBITS_SHA, 'original head debit stream differs')
    require(shared.hexdigest() == DOS_SCRATCH_SHA and elapsed.hexdigest() == DOS_ELAPSED_SHA,
            'original shared scratch or clock differs')
    return dict(counts, boss_links=links.finish(), boss_motion=motion.finish(), timed=timers.finish(),
                damage_sha256=damage.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    print(audit(parser.parse_args().capture))
