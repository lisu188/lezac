"""Negative controls for campaign effects and retained storage on Levels 6 and 7."""
from copy import deepcopy
import hashlib
from pathlib import Path
import struct
import unittest

import campaign_effect_playback as effects
import natural_explosion_playback as blast
import level6_flyer_motion as flyers
import level7_campaign_timers as level7
import natural_campaign_clear as campaign
import natural_level6_flash as flash
from level1_fidelity import EvidenceError


class BossEffectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bank = (Path(__file__).resolve().parents[1] / 'PROVA.SPR').read_bytes()
        cls.indices = blast.sprite_indices(bank)
        cls.descriptors = list(cls.indices)


    def test_timed_visual_permutation(self):
        # The second actor expires. Visual 2 belongs to it, visual 4 to
        # the already processed first actor, and visual 3 to its successor.
        pre = bytearray(1612)
        pre[-4:-2] = bytes((3, 5))
        for i, (visual, timer) in enumerate(((4, 3), (2, 1), (3, 4))):
            start = 76 + 38 * i
            pre[start:start + 3] = bytes((10, visual, timer))
            pre[start + 21] = 5
            pre[1232 + 8 * i] = 10 + i
        pre[152 + 7] = 1  # Third actor moves one pixel right.
        after = pre.copy()
        after[-4:-2] = bytes((2, 4))
        after[77:79] = bytes((3, 2))
        after[114:152] = pre[152:190]
        after[115:117] = bytes((2, 3))
        after[1232:1248] = pre[1240:1256]
        after[1232] += 1

        def check(mid, retired=1):
            timers = level7.TimedActors(self.descriptors, defeat=campaign.DEFEAT)
            timers.step(22120, 18237, pre, after, bytes(140 * 52), 7, 7, handoff=(mid, 7))
            self.assertEqual(timers.effects['expired'], retired)
            self.assertEqual(timers.effects['moved'], 1)

        check(after)
        for offset in (77, 116, 1232, 1240, 152, 1248):
            bad = after.copy()
            bad[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaisesRegex(EvidenceError, 'timed handoff'):
                check(bad)

        # At 23678 the first two expire in order (visual 4, then 2).
        # The third actor shifts twice but takes just one step. The two
        # vacated physical records still contain the original third actor.
        pre[78] = 1
        after = pre.copy()
        after[-4:-2] = bytes((1, 3))
        after[76:152] = pre[152:190] * 2
        after[77:79] = bytes((2, 3))
        after[1232:1240] = pre[1240:1248]
        after[1232] += 1
        check(after, retired=2)
        for offset in (78, 115, 116, 153, 154, 1232, 1240, 1248):
            bad = after.copy()
            bad[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaisesRegex(EvidenceError, 'timed handoff'):
                check(bad, retired=2)

    def test_level7_wall_throw_and_reused_slot(self):
        # Tick 23529: left input precedes the throw. Player reflection follows it.
        pre = bytearray(1612)
        pre[-3] = 2
        pre[76:79] = bytes((11, 2, 0))
        pre[79], pre[90], pre[105] = 5, 6, 7
        struct.pack_into('<hh', pre, 1216, 849, 237)
        struct.pack_into('<hh', pre, 6, 954, -1104)
        tiles = bytearray(140 * 52)
        tiles[29 * 140 + 106 + 2] = 9
        after = pre.copy()
        after[-4:-2] = bytes((1, 3))
        struct.pack_into('<hh', after, 6, -445, -1040)
        after[76:79] = bytes((13, 2, 20))
        after[1232:1240] = pre[1216:1220] + self.descriptors[57]
        after[96:98] = bytes((16 - after[1237], 2))
        after[104] = 1
        struct.pack_into('<hh', after, 82, 1335, -1540)

        def check(mid, final):
            timers = level7.TimedActors(self.descriptors, defeat=campaign.DEFEAT)
            timers.step(23529, 19646, pre, final, tiles, 2093610859, 2093610859,
                        handoff=(mid, 2093610859))
            self.assertEqual(timers.allocations, {(13, 20): 1})

        check(pre, after)
        for offset in (76, 82, 1232, 1239):
            bad = pre.copy()
            bad[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaisesRegex(EvidenceError, 'timed handoff'):
                check(bad, after)
        for offset in (6, 79, 82, 90, 105, 1232, 1239):
            bad = after.copy()
            bad[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaisesRegex(EvidenceError, 'allocation'):
                check(pre, bad)

    def test_level7_four_fragments_move_on_birth(self):
        pre = bytearray(1612)
        pre[-4:-2] = bytes((1, 3))
        pre[76:79] = bytes((15, 2, 1))
        pre[97] = 2
        struct.pack_into('<h', pre, 84, -64)
        pre[1232:1240] = struct.pack('<hh', 100, 100) + self.descriptors[59]
        final = pre.copy()
        final[-4:-2] = bytes((5, 7))
        final[76:79] = bytes((0, 2, 18))
        final[84:86] = bytes(2)
        final[97:105] = bytes((5, 69, 69, 79, 2, 2, 1, 1))
        final[1236:1240] = self.descriptors[68]
        # Eight draws from seed 0x1234. All four fragments run immediately,
        # including the signed carry, countdown and offset-only sprite change.
        fragments = ((-193, -110, 63, 146, 99, 99), (277, 275, 21, 19, 101, 101),
                     (-91, -118, 165, 138, 99, 99), (-226, -189, 30, 67, 99, 99))
        for i, (vx, vy, fx, fy, x, y) in enumerate(fragments, 1):
            start, image = 76 + 38 * i, 1232 + 8 * i
            final[start:start + 3] = bytes((11, i + 2, 14))
            struct.pack_into('<hhHH', final, start + 6, vx, vy, fx, fy)
            final[start + 21:start + 29] = bytes((5, 70, 69, 79, 0, 2, 2, 1))
            final[image:image + 8] = struct.pack('<hh', x, y) + self.descriptors[12][:2] + self.descriptors[69][2:]

        def check(seed):
            timers = level7.TimedActors(self.descriptors, defeat=campaign.DEFEAT)
            timers.step(22120, 18237, pre, final, bytes(140 * 52), 0x1234, 0xd35fb12c,
                        handoff=(final, seed))
            self.assertEqual(timers.events['particles'], 4)
            self.assertEqual(timers.effects['advances'], 4)

        check(0xd35fb12c)
        with self.assertRaisesRegex(EvidenceError, 'RNG'):
            check(0xdd06f316)  # Only three velocity pairs.

    def test_level7_score_popup_on_landing(self):
        pre = bytearray(1612)
        struct.pack_into('<hh', pre, 1216, 919, 234)
        struct.pack_into('<h', pre, 8, 897)
        tiles = bytearray(140 * 52)
        cell = 29 * 140 + 115
        tiles[cell + 141] = 0x71
        tiles[cell + 280] = 1
        draws = level7.RandomWords(2418572096, 2320984129)
        picture, speed = level7.pickup(pre, tiles, draws, self.descriptors)
        self.assertEqual(picture, struct.pack('<hh', 929, 242) + self.descriptors[89])
        self.assertEqual(speed, -55)
        self.assertEqual(draws.seed, 2320984129)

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
