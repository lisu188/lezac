"""Compare the C++ state before either player moves with original 7EEA instruction replay."""
import hashlib
import json
import re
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
    shared: str
    dos_elapsed: str
    cpp_elapsed: str
    cursor: str
    ink: str
    requests: str

    def planes(self, state):
        tiles, words = bytes.fromhex(state['tiles_hex']), bytes.fromhex(state['words_hex'])
        cells = self.width * self.height
        require(state['dimensions'] == [self.width, self.height] and
                len(tiles) == cells and len(words) == cells * 2,
                f'Level {self.level} handoff planes differ')
        return tiles + words


class ActorScratch:
    """Compare DS:2074 and DS:661E at presentation, player handoff and update end."""

    def __init__(self, window):
        self.window = window
        self.shared = hashlib.sha256()
        self.elapsed = hashlib.sha256()
        self.cursor = hashlib.sha256()
        self.ink = hashlib.sha256()
        self.requests = hashlib.sha256()
        self.clock_word = None

    def observe(self, row):
        w = self.window
        tick, phase = row['tick'], row['phase']
        field, other = (('boss_scratch', 'actor_scratch') if w.level == 7
                        else ('actor_scratch', 'boss_scratch'))
        require(other not in row, f'{tick} {phase}: unexpected {other}')
        if w.first <= tick <= w.last and phase in ('after_nonplayers', 'post_update'):
            encoded = row.get('sound_requests_hex')
            require(isinstance(encoded, str) and re.fullmatch(r'(?:[0-9a-f]{6}){0,255}', encoded),
                    f'{tick} {phase}: invalid sound requests')
            self.requests.update(struct.pack('<IB', tick, len(encoded) // 6) + bytes.fromhex(encoded))
        else:
            require('sound_requests_hex' not in row, f'{tick} {phase}: unexpected sound requests')
        if phase == 'input':
            require(field not in row, f'{tick}: unexpected input scratch')
            return None
        pair = row.get(field)
        require(isinstance(pair, list) and len(pair) == 2 and
                integer(pair[0], 0, 65535) and integer(pair[1], 0, 255),
                f"{tick} {phase}: invalid {field.replace('_', ' ')}")
        if tick > w.last:  # Level 7 results no longer update actors.
            return pair

        cursor, ink = pair
        if phase == 'present':
            # 7963 samples the clock. 3163 may already have replaced the word
            # with a digit source before this checkpoint. Keep those in DOS.
            poll = (w.clock + tick - w.first) % 30 == 0
            elapsed = poll and cursor not in range(0x9db4, 0x9db4 + 10 * 64, 64)
            self.clock_word = cursor if elapsed else None
            (self.elapsed if elapsed else self.shared).update(struct.pack('<HH', tick, cursor))
            self.shared.update(struct.pack('<HB', tick, ink))
        elif phase == 'after_nonplayers':
            # An unchanged sample is bound by the fixed-step digest. The CPU
            # reference excludes it only when no instruction rewrote DS:2074.
            if cursor != self.clock_word:
                self.cursor.update(struct.pack('<HH', tick, cursor))
            self.ink.update(struct.pack('<HB', tick, ink))
        elif phase == 'post_update':
            self.shared.update(struct.pack('<HB', cursor, ink))
        return pair

    def finish(self):
        w = self.window
        require(self.shared.hexdigest() == w.shared, f'Level {w.level} shared scratch differs from DOS')
        require(self.elapsed.hexdigest() == w.cpp_elapsed, f'Level {w.level} fixed-step elapsed words changed')
        require(self.cursor.hexdigest() == w.cursor and self.ink.hexdigest() == w.ink,
                f'Level {w.level} handoff scratch differs')
        require(self.requests.hexdigest() == w.requests, f'Level {w.level} ordered sound requests differ')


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
