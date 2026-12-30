"""Compare the C++ state before either player moves with original 7EEA instruction replay."""
import hashlib
import json
import struct
from typing import NamedTuple

from level1_fidelity import integer, require
from natural_level2 import cpp_damage


class ReplayWindow(NamedTuple):
    level: int
    first: int
    last: int
    clock: int
    width: int
    height: int
    actors: str
    damage: str

    def planes(self, state):
        tiles, words = bytes.fromhex(state['tiles_hex']), bytes.fromhex(state['words_hex'])
        cells = self.width * self.height
        require(state['dimensions'] == [self.width, self.height] and
                len(tiles) == cells and len(words) == cells * 2,
                f'Level {self.level} handoff planes differ')
        return tiles + words


class ActorHandoff:
    def __init__(self, window):
        self.window = window
        self.actors = hashlib.sha256()
        self.damage = hashlib.sha256()

    def observe(self, tick, raw, state):
        w = self.window
        require(integer(tick, w.first, w.last) and len(raw) == 1612 and state['level'] == w.level and
                state['logic_tick'] == w.clock + tick - w.first and
                integer(state['random_seed'], 0, 0xffffffff), f'{tick}: invalid Level {w.level} handoff header')
        planes = w.planes(state)
        # Only the live native fields exist in this phase, not the unused table tails.
        for key, size in (('debris', 9), ('collapse', 15)):
            require(all(isinstance(row, list) and len(row) == size and all(type(v) is int for v in row)
                        for row in state[key]), f'{tick}: invalid Level {w.level} handoff {key}')
        self.actors.update(struct.pack('<H', tick) + raw + struct.pack('<I', state['random_seed']) + planes)
        self.damage.update(json.dumps(cpp_damage(state), sort_keys=True, separators=(',', ':')).encode('ascii'))
        return planes

    def finish(self):
        w = self.window
        require(self.actors.hexdigest() == w.actors, f'Level {w.level} handoff differs from original instruction replay')
        require(self.damage.hexdigest() == w.damage, f'Level {w.level} handoff damage differs')
