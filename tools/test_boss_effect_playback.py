"""Negative controls for campaign effects and retained storage on Levels 6 and 7."""
from copy import deepcopy
import hashlib
from pathlib import Path
import struct
import unittest

import campaign_effect_playback as effects
import natural_explosion_playback as blast
import natural_level6_flash as flash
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
            view = effects.CampaignEffects((Path(__file__).resolve().parents[1] / 'PROVA.SPR').read_bytes(), 1, 18237, defeat=3)
            state = dict(logic_tick=18237, flames=[], debris=[], collapse=[],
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

class Level6EffectTests(unittest.TestCase):
    def test_inactive_slot_is_not_app_state(self):
        for original in (False, True):
            ds = bytearray(65536)
            struct.pack_into('<H', ds, 0x207e, 820)
            if original:
                ds[0x4428:0x442e] = bytes.fromhex('0d0192010272')
            self.assertTrue(flash.check_reuse(ds, 21005, 'present', original=original))
            with self.assertRaisesRegex(EvidenceError, 'inactive'):
                flash.check_reuse(ds, 21005, 'present', original=not original)
            with self.assertRaisesRegex(EvidenceError, 'first'):
                flash.check_reuse(ds, 21005, 'post_update', original=original)
            struct.pack_into('<H', ds, 0x207e, 828)
            with self.assertRaisesRegex(EvidenceError, 'early'):
                flash.check_reuse(ds, 21004, 'post_update', original=original)

    def test_first_write_replaces_entire_slot(self):
        ds = bytearray(65536)
        struct.pack_into('<H', ds, 0x207e, 835)
        ds[0x4427:0x4432] = bytes.fromhex('2d1d55c103e503e5014700')
        for original in (False, True):
            self.assertFalse(flash.check_reuse(ds, 21005, 'post_update', original=original))
            for address in range(0x4427, 0x4432):
                bad = ds.copy()
                bad[address] ^= 1
                with self.subTest(address=address), self.assertRaisesRegex(EvidenceError, 'first'):
                    flash.check_reuse(bad, 21005, 'post_update', original=original)

    def test_inventory_layout(self):
        players = [dict(inventory=[200, 6, 5, 2, 3]), dict(inventory=[200, 20, 6, 0, 0])]
        self.assertEqual(flash.inventory_bytes(players), bytes.fromhex('c8060502c81406000401'))
        for invalid in (-1, 4, True):
            players[0]['inventory'][4] = invalid
            with self.assertRaises(EvidenceError):
                flash.inventory_bytes(players)

    def test_super_fuse_and_ordinary_bank(self):
        bank = (flash.entry.previous.ROOT / 'BOMOMIMK.SPR').read_bytes()
        indices = blast.sprite_indices(bank)
        ds = bytearray(65536)
        # Tick 20559, post-update: physical actor 7, visual 9, 16x16, offset 38E5.
        actor, visual = 0x1bd4 + 7 * 38, 0xc21e + 9 * 8
        ds[actor:actor+3] = bytes.fromhex('1009c8')
        ds[visual:visual+8] = bytes.fromhex('7d019a011010e538')
        bomb = dict(type=3, owner=1, fuse=[399, 400], position=[48, 51, 381, 410, -1])
        effects.check_bomb(bomb, ds, 7, indices, 17406, 'post_update', True)
        ds[actor+20] = 8
        with self.assertRaisesRegex(EvidenceError, 'hotspot'):
            effects.check_bomb(bomb, ds, 7, indices, 17406, 'post_update', True)
        ds[actor+20] = 0
        bomb['fuse'][0] = 400
        with self.assertRaisesRegex(EvidenceError, 'phase'):
            effects.check_bomb(bomb, ds, 7, indices, 17406, 'post_update', True)


if __name__ == '__main__':
    unittest.main()
