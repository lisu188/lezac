"""Negative controls for campaign effects and retained storage on Levels 6 and 7."""
from copy import deepcopy
import hashlib
from pathlib import Path
import struct
import unittest

import campaign_effect_playback as effects
import natural_explosion_playback as blast
import level6_flyer_motion as flyers
import natural_campaign_clear as campaign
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

    def test_live_boss_counters(self):
        # The third damaging update borrows from the reserve: (3, 1) -> (254, 0).
        tick = 22266
        raw = bytearray(1612)
        head = dict(order=1, identity=[30, 6, 0, 0], health=[254, 1, 0, 0, 0, 0, 47])
        raw[76], raw[76 + 21], raw[76 + 36] = 30, 6, 254
        timer = 250 - ((campaign.DOS_CLOCK + tick - campaign.FIRST) & 1)
        segments = []
        for slot in range(3, 9):
            at = slot * 38
            raw[at], raw[at + 21], raw[at + 2] = 31, 5, timer
            segments.append(dict(identity=[31, 5], health=[255, 1, timer]))
        row = dict(tick=tick, phase='post_update', state=dict(monsters=[head, *segments]))
        campaign.check_live_segments(row, raw)
        for hp, reserve in ((10, 0), (254, 1), (10, 1), (254, False), (254.0, 0)):
            with self.subTest(hp=hp, reserve=reserve), self.assertRaisesRegex(EvidenceError, 'boss counters'):
                head['health'][0], head['health'][2] = hp, reserve
                campaign.check_live_segments(row, raw)

    def test_instruction_handoff_layout(self):
        raw = bytes(range(256)) * 6 + bytes(range(76))
        state = dict(logic_tick=18237, random_seed=0x1234abcd, dimensions=[140, 52],
                     tiles_hex='47' * 7280, words_hex='0102' * 7280)
        expected = (bytes.fromhex('6856') + raw + bytes.fromhex('cdab3412') +
                    bytes([0x47]) * 7280 + bytes([1, 2]) * 7280)
        self.assertEqual(campaign.actor_pass_sample(22120, raw, state), expected)
        for override in (dict(random_seed=True), dict(random_seed=-1), dict(random_seed=1 << 32),
                         dict(dimensions=[52, 140]), dict(logic_tick=18236),
                         dict(tiles_hex='47', words_hex='00' * 21839)):
            with self.subTest(field=next(iter(override))), self.assertRaisesRegex(EvidenceError, 'handoff'):
                campaign.actor_pass_sample(22120, raw, dict(state, **override))
        for tick, record in ((22119, raw), (22120, raw[:-1]), (23813, raw)):
            with self.subTest(tick=tick), self.assertRaisesRegex(EvidenceError, 'handoff'):
                campaign.actor_pass_sample(tick, record, state)


    def test_instruction_handoff_scratch(self):
        def sample(tick, before, now, ink=0):
            state = dict(logic_tick=campaign.DOS_CLOCK + tick - campaign.FIRST,
                         random_seed=0, dimensions=[140, 52], tiles_hex='00' * 7280,
                         words_hex='00' * 14560, debris=[], collapse=[])
            observed = campaign.ActorPass()
            observed.observe(tick, bytes(1612), state, [before, 0], [now, ink])
            return observed.cursor.digest(), observed.ink.digest()

        # 18240 is a clock poll. Only a genuine unchanged sample is local.
        for value in (445, 122):
            self.assertEqual(sample(22123, value, value)[0], hashlib.sha256().digest())
        for tick, before, now in ((22123, 445, 1), (22123, 0x9db4, 0x9db4), (22122, 445, 445)):
            with self.subTest(tick=tick, before=before):
                cursor, ink = sample(tick, before, now, 7)
                self.assertEqual(cursor, hashlib.sha256(struct.pack('<HH', tick, now)).digest())
                self.assertEqual(ink, hashlib.sha256(struct.pack('<HB', tick, 7)).digest())
        self.assertNotEqual(sample(22123, 445, 445, 0)[1], sample(22123, 445, 445, 1)[1])

    def test_head_sample_order(self):
        # Cell 0 is a valid match; odd columns are not sampled. The owner
        # of the last cell, not a sum of the masses, doubles all samples.
        raw = bytearray(1612)
        raw[77], raw[90], raw[91], raw[96] = 6, 5, 4, 252
        struct.pack_into('<HH', raw, 32 * 38 + 6 * 8, 0, 0)
        tiles = bytearray(140 * 52)
        tiles[0] = tiles[1] = 117
        pos = [0, 4, -4]
        flames = [[0] * 8 + [1]]
        state = dict(monsters=[dict(position=pos)], dimensions=[140, 52],
                     tiles_hex=tiles.hex(), flames=flames)
        self.assertEqual(campaign.head_contact(state, raw), (0, 1, 1, 1))
        tiles[424] = 117
        state['tiles_hex'] = tiles.hex()
        with self.assertRaisesRegex(EvidenceError, 'no flame'):
            campaign.head_contact(state, raw)
        flames.extend([[424] + [0] * 7 + [mass] for mass in (1, 9)])
        flames.append([0] * 8 + [1])
        self.assertEqual(campaign.head_contact(state, raw), (424, 3, 9, 4))
        flames[1], flames[2] = flames[2], flames[1]
        self.assertEqual(campaign.head_contact(state, raw), (424, 3, 1, 2))
        for bad in ([0, 0, -4], [0, 4, 4], [False, 4, -4]):
            with self.subTest(pos=bad), self.assertRaises(EvidenceError):
                campaign.head_contact(dict(state, monsters=[dict(position=bad)]), raw)

    def test_head_handoff(self):
        raw = bytearray(1612)
        raw[76], raw[112], raw[78] = 30, 8, 1
        raw[-2:] = struct.pack('<H', 5788)
        impact = (5788, 12, 1, 2)

        def debit(scratch):
            return campaign.head_debit(22264, impact, (10, 1), raw, scratch)

        self.assertEqual(debit([12, 2]), struct.pack('<HH7B', 22264, 5788, 12, 1, 2, 10, 1, 8, 1))
        for bad in ([1, 2], [11, 2], [12, 1], [61, 2]):
            with self.subTest(scratch=bad), self.assertRaisesRegex(EvidenceError, 'debit|winning slot'):
                debit(bad)
        for offset in (-2, -1, 76, 78, 112):
            raw[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(EvidenceError):
                debit([12, 2])
            raw[offset] ^= 1

    def test_head_borrow_and_conversion(self):
        raw = bytearray(1612)
        raw[76] = 30
        contact = (0, 1, 1, 2)
        campaign.head_debit(22266, contact, (2, 0), raw, [1, 2])
        raw[112] = 255
        campaign.head_debit(22266, contact, (1, 1), raw, [1, 2])
        raw[76], raw[78] = 14, 60
        campaign.head_debit(campaign.DEFEAT, contact, (1, 0), raw, [61, 2])
        with self.assertRaisesRegex(EvidenceError, 'winning slot'):
            campaign.head_debit(campaign.DEFEAT, contact, (1, 0), raw, [1, 2])
        raw[78] = 255
        with self.assertRaisesRegex(EvidenceError, 'conversion'):
            campaign.head_debit(campaign.DEFEAT, contact, (1, 0), raw, [61, 2])

    def test_scratch_boundaries(self):
        row = dict(tick=campaign.FIRST, phase='present')
        for bad in (None, [], [0], [1, 2, 3], [0.0, 0], [False, 1], [1, True], [0, -1], [65536, 0], [0, 256]):
            with self.subTest(bad=bad), self.assertRaisesRegex(EvidenceError, 'boss scratch'):
                campaign.boss_scratch(dict(row, boss_scratch=bad))
        shared, elapsed = hashlib.sha256(), hashlib.sha256()
        campaign.observe_scratch(shared, elapsed, 22120, [1, 31], [2, 0])
        campaign.observe_scratch(shared, elapsed, 22123, [9225, 0], [3, 0])
        campaign.observe_scratch(shared, elapsed, 22513, [0x9db4, 1], [4, 1])
        direct = (struct.pack('<HHHBHB', 22120, 1, 22120, 31, 2, 0)
                  + struct.pack('<HBHB', 22123, 0, 3, 0)
                  + struct.pack('<HHHBHB', 22513, 0x9db4, 22513, 1, 4, 1))
        self.assertEqual(shared.digest(), hashlib.sha256(direct).digest())
        self.assertEqual(elapsed.digest(), hashlib.sha256(struct.pack('<HH', 22123, 9225)).digest())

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

class Level6FlyerTests(unittest.TestCase):
    def test_two_sides_suppress_push(self):
        # 21063: a unique random pair is still identifiable from Y alone.
        old = (416, 268, 0, -83, 102, 4)
        after = (416, 269, 0, 315, 102, 63)
        plane = bytearray(180 * 64)
        plane[33*180 + 51] = plane[33*180 + 54] = 0x47
        edges = flyers.contacts(plane, *old[:2])
        self.assertEqual(edges, (False, False, True, True))
        pair = [45585, 27419]
        self.assertEqual(flyers.random_pair(pair, 0, 352, old, edges, after), (0, (177, 315)))
        for words, first in ((pair + pair, 0), (pair, 1), ([], 0), (pair[::-1], 0)):
            with self.assertRaises(EvidenceError):
                flyers.random_pair(words, first, 352, old, edges, after)

    def test_steer_then_reflect(self):
        # 21094: ceiling clamp and side reflection affect the same new velocity.
        old = (484, 339, 51, 228, 125, 202)
        edges = (True, False, True, False)
        after = (485, 339, 66, 1, 191, 203)
        self.assertEqual(flyers.random_pair([37310, 50984], 0, 386, old, edges, after), (0, (-132, -354)))
        # 21009: -159/2 truncates toward zero, followed by a left push.
        self.assertEqual(flyers.resolve((405, 274, 44, -302, 52, 166), (159, -120),
                                        (False, False, False, True)), (403, 274, -79, -120, 229, 46))

    def test_paired_near_targets(self):
        # 20181: same target, different profiles and signs.
        self.assertEqual(flyers.homing(4, 77, 352), (18, 351))
        self.assertEqual(flyers.homing(-38, -54, 385), (-221, -314))


class Level6EffectTests(unittest.TestCase):
    def test_motion_context(self):
        state = dict(random_seed=0x1234abcd, players=[dict(x=201.0, y=232.0)], dimensions=[180, 64],
                     tiles_hex='47' * 11520, words_hex='0102' * 11520)
        expected = bytes.fromhex('cdab3412c900e800') + bytes([71])*11520 + bytes([1, 2])*11520
        self.assertEqual(flash.motion_context(state), expected)
        for override in (dict(random_seed=True), dict(players=[dict(x=201.25, y=232)]),
                         dict(dimensions=[64, 180]), dict(tiles_hex='47', words_hex='00'*34559)):
            with self.assertRaises(EvidenceError):
                flash.motion_context(dict(state, **override))

    def test_slot_before_first_use(self):
        for legacy in (False, True):
            ds = bytearray(65536)
            struct.pack_into('<H', ds, 0x207e, 820)
            if legacy:
                ds[0x4428:0x442e] = bytes.fromhex('0d0192010272')
            self.assertTrue(flash.check_reuse(ds, 21005, 'present', legacy=legacy))
            for address in range(0x4427, 0x4432):
                bad = ds.copy()
                bad[address] ^= 1
                with self.subTest(address=address, legacy=legacy), self.assertRaisesRegex(EvidenceError, 'inactive'):
                    flash.check_reuse(bad, 21005, 'present', legacy=legacy)
            with self.assertRaisesRegex(EvidenceError, 'inactive'):
                flash.check_reuse(ds, 21005, 'present', legacy=not legacy)
            with self.assertRaisesRegex(EvidenceError, 'first'):
                flash.check_reuse(ds, 21005, 'post_update', legacy=legacy)
            struct.pack_into('<H', ds, 0x207e, 828)
            with self.assertRaisesRegex(EvidenceError, 'early'):
                flash.check_reuse(ds, 21004, 'post_update', legacy=legacy)

    def test_first_write_replaces_entire_slot(self):
        ds = bytearray(65536)
        struct.pack_into('<H', ds, 0x207e, 835)
        ds[0x4427:0x4432] = bytes.fromhex('2d1d55c103e503e5014700')
        for legacy in (False, True):
            self.assertFalse(flash.check_reuse(ds, 21005, 'post_update', legacy=legacy))
            for address in range(0x4427, 0x4432):
                bad = ds.copy()
                bad[address] ^= 1
                with self.subTest(address=address), self.assertRaisesRegex(EvidenceError, 'first'):
                    flash.check_reuse(bad, 21005, 'post_update', legacy=legacy)

    def test_retired_slot_remains_in_storage(self):
        ds = bytearray(65536)
        ds[0x4427:0x4432] = bytes.fromhex('51137dc100010000004900')
        for tick, phase, bound in ((21006, 'present', 835), (21241, 'present', 836),
                                   (21241, 'post_update', 824), (21389, 'post_update', 351)):
            struct.pack_into('<H', ds, 0x207e, bound)
            self.assertFalse(flash.check_reuse(ds, tick, phase, legacy=False))
            struct.pack_into('<H', ds, 0x207e, 827 if phase == 'present' else 828)
            with self.assertRaises(EvidenceError):
                flash.check_reuse(ds, tick, phase, legacy=False)
        struct.pack_into('<H', ds, 0x207e, 351)
        for address in range(0x4427, 0x4432):
            bad = ds.copy()
            bad[address] ^= 1
            with self.subTest(address=address), self.assertRaisesRegex(EvidenceError, 'tail'):
                flash.check_reuse(bad, 21389, 'post_update', legacy=True)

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
