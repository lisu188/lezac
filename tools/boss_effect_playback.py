"""Boss fight: bind typed playback to the DOS actor, flame and damage records."""
from collections import Counter
import hashlib
import struct

import bomb_state_projection as bombs
import natural_explosion_playback as blast
from level1_fidelity import require
from natural_level2 import cpp_damage, native_damage

# Three count words followed by the four complete banks, including retained
# records. No bytes are omitted here, including the Level 2 observer residue.
DOS_DAMAGE_SHA = 'b6b5817838d11db9bebd0c657fb7a4a4c84e291f7848dca10a09dec5469992fa'
DOS_CLOCK = 18237


def launch_marker(marker, descriptors):
    x, y, fx, fy, vx, vy, timer, frame, kind, mode = marker['state']
    require((kind, mode, frame) == (11, 5, 91), 'Level 7 launch marker differs')
    # Constructor IDs are one-based; the projected transient sprite is zero-based.
    sprite = frame - 1
    hotspot = 16 - descriptors[sprite][1]
    return dict(order=marker['order'], animation=marker['animation'],
                state=[x, y, vx, vy, fx, fy, kind, timer, hotspot, sprite])


def converted_segment(monster, ds, slot):
    kind, behavior = monster['identity'][:2]
    require((kind, behavior) == (14, 2) and 1 <= monster['order'] <= 7,
            'unexpected converted boss actor')
    x, y, hotspot = monster['position']
    require(hotspot == struct.unpack_from('<b', ds, 0x1bd4 + slot * 38 + 20)[0],
            'converted boss hotspot differs')
    vx, vy, fx, fy = monster['motion']
    return dict(kind=kind, behavior=behavior, counter=monster['health'][2], pixel_x=x,
                pixel_y=y + hotspot, vx8=vx, vy8=vy, fraction_x_word=fx, fraction_y_word=fy)


def check_bomb(bomb, ds, slot, indices, clock, phase, new):
    at = 0x1bd4 + slot * 38
    visual = 0xc21e + 8 * ds[at + 1]
    descriptor = bytes(ds[visual + 4:visual + 8])
    require(indices.get(descriptor) == 57 + bomb['type'] and ds[at + 20] == 16 - descriptor[1],
            'Level 7 bomb sprite or hotspot differs')
    # Both 39 and 40 encode byte 20. Recover the exact tick from the next
    # actor pass: this frame at presentation, next frame after the update.
    ticks = 2 * ds[at + 2] - ((clock + int(phase == 'post_update')) & 1)
    require(bomb['fuse'][0] == ticks, 'Level 7 bomb fuse phase differs')
    tx, ty, x, y, hotspot = bomb['position']
    require(bomb['owner'] == 1 and hotspot == -1 and
            (tx, ty) == ((x + (4 if new else 0)) >> 3, y >> 3), 'Level 7 bomb placement differs')


class BossPlayback:
    def __init__(self, bank, first, defeat):
        self.indices = blast.sprite_indices(bank)
        self.descriptors = list(self.indices)
        self.first = first
        self.defeat = defeat
        self.damage = hashlib.sha256()
        self.placed = {}
        self.samples = Counter()

    def observe(self, row, physical, orders):
        tick, phase, state = row['tick'], row['phase'], row['state']
        where = f'{tick} {phase}'
        clock = DOS_CLOCK + tick - self.first
        require(state['logic_tick'] == clock, f'{where}: boss clock differs')
        ds = blast.damage_segment(state, row['damage_storage_hex'])
        self.damage.update(ds[0x2076:0x2078] + ds[0x207e:0x2082])
        for start, end in blast.BANKS:
            self.damage.update(ds[start:end])
        require(cpp_damage(state) == native_damage(ds), f'{where}: damage records differ')
        blast.observe_actors(ds, physical, orders, where)
        slots = {order: i for i, (order, _) in enumerate(orders)}

        # The head and links become kind 14, behavior 2 without becoming
        # inventory bombs. Compare both owners in original physical order.
        ordinary = sorted(state['bombs'], key=lambda b: b['order'])
        mixed = []
        for bomb, fields in zip(ordinary, bombs.cpp_bombs(state), strict=True):
            order = bomb['order']
            if order not in self.placed:
                require(phase == 'post_update', f'{where}: missing bomb creation')
                self.placed[order] = tick
            age = tick - self.placed[order] - int(phase == 'present')
            placed_clock = DOS_CLOCK + self.placed[order] - self.first
            require(bomb['fuse'][0] + age == bomb['fuse'][1] - ((placed_clock + 1) & 1),
                    f'{where}: bomb lifetime differs')
            check_bomb(bomb, ds, slots[order], self.indices, clock, phase, age == 0)
            mixed.append((order, fields))
        if tick > self.defeat or (tick == self.defeat and phase == 'post_update'):
            for actor in state['monsters']:
                mixed.append((actor['order'], converted_segment(actor, ds, slots[actor['order']])))
                self.samples['converted'] += 1
        require([fields for _, fields in sorted(mixed)] == bombs.native_bombs(ds),
                f'{where}: bomb or boss debris state differs')

        # Kind 11 includes launch-pad markers as well as expiry particles.
        effects = list(state['transients'])
        effects.extend(launch_marker(m, self.descriptors) for m in state['markers'])
        blast.check_transients(dict(transients=effects), ds, self.indices)
        for key in ('bombs', 'markers', 'transients', 'flames', 'debris', 'collapse'):
            self.samples[key] += len(state[key])
        self.samples['boundaries'] += 1

    def finish(self):
        require(self.damage.hexdigest() == DOS_DAMAGE_SHA, 'Level 7 full damage storage differs from DOS')
        require(len(self.placed) == 56 and self.samples == dict(boundaries=3386, bombs=5064, markers=58,
                transients=14029, flames=8896, converted=1298, debris=79479, collapse=9226),
                'Level 7 effect population differs')
        return dict(self.samples, placements=len(self.placed))
