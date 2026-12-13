"""Negative controls for physical actor roles that share a kind on Level 7."""
from copy import deepcopy
import hashlib
from pathlib import Path
import struct
import unittest

import boss_effect_playback as effects
import natural_explosion_playback as blast
from level1_fidelity import EvidenceError


class BossEffectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bank = (Path(__file__).resolve().parents[1] / 'PROVA.SPR').read_bytes()
        cls.indices = blast.sprite_indices(bank)
        cls.descriptors = list(cls.indices)

    def test_exact_fuse_and_placement(self):
        ds = bytearray(65536)
        ds[0x1bd5], ds[0x1bd6], ds[0x1be8] = 2, 20, 8
        ds[0xc232:0xc236] = self.descriptors[57]
        bomb = dict(type=0, owner=1, fuse=[40, 40], position=[2, 10, 12, 80, -1])

        def check(phase, clock, new=True):
            effects.check_bomb(bomb, ds, 0, self.indices, clock, phase, new)

        check('post_update', 1)
        check('present', 2)
        with self.assertRaisesRegex(EvidenceError, 'placement'):
            check('present', 2, False)
        # Both values encode the same raw counter. Its phase must disambiguate.
        bomb['fuse'][0] = 39
        with self.assertRaisesRegex(EvidenceError, 'phase'):
            check('present', 2)
        check('post_update', 2)
        check('present', 3)
        ds[0xc232:0xc236] = self.descriptors[58]
        with self.assertRaisesRegex(EvidenceError, 'sprite'):
            check('present', 3)

    def test_converted_segment(self):
        ds = bytearray(65536)
        ds[0x1bd4 + 20] = 252
        head = dict(order=1, identity=[14, 2, 0, 0], position=[792, 305, -4],
                    motion=[774, -460, 199, 255], health=[10, 1, 60])
        result = effects.converted_segment(head, ds, 0)
        self.assertEqual((result['pixel_y'], result['counter'], result['vy8']), (301, 60, -460))
        for key, value in (('position', [792, 301, 0]), ('order', 8), ('identity', [13, 2])):
            with self.subTest(key=key), self.assertRaises(EvidenceError):
                effects.converted_segment({**head, key: value}, ds, 0)

    def test_launch_pad_marker(self):
        marker = dict(order=56, state=[455, 341, 0, 0, 0, -200, 5, 91, 11, 5],
                      animation=[0, 0, 0, 0, 0, 0, 1])
        actual = effects.launch_marker(marker, self.descriptors)
        self.assertEqual(actual['state'], [455, 341, 0, -200, 0, 0, 11, 5, 6, 90])
        for i in (7, 8, 9):
            changed = deepcopy(marker)
            changed['state'][i] -= 1
            with self.subTest(i=i), self.assertRaises(EvidenceError):
                effects.launch_marker(changed, self.descriptors)

    def test_all_retained_bytes_bound(self):
        # Exercise the actual campaign consumer with no live damage. Unlike
        # Level 2 the six DOS startup offsets are part of the full digest.
        def observe(data):
            view = effects.BossPlayback((Path(__file__).resolve().parents[1] / 'PROVA.SPR').read_bytes(), 1, 3)
            state = dict(logic_tick=effects.DOS_CLOCK, flames=[], debris=[], collapse=[],
                         monsters=[], transients=[], markers=[], bombs=[])
            row = dict(tick=1, phase='present', state=state, damage_storage_hex=data.hex())
            view.observe(row, bytes(1612), [])
            return view.damage.digest()

        empty = bytearray(blast.DAMAGE_SIZE)
        clean = observe(empty)
        self.assertEqual(clean, hashlib.sha256(struct.pack('<HHH', 0, 199, 0) + empty).digest())
        for offset in (*range(0x4428-0x209e, 0x442e-0x209e), 0, 2189, 17611, len(empty)-1):
            changed = empty.copy()
            changed[offset] = 1
            with self.subTest(offset=offset):
                self.assertNotEqual(clean, observe(changed))


if __name__ == '__main__':
    unittest.main()
