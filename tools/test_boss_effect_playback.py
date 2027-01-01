"""Negative controls for campaign effects and retained storage on Levels 5-7."""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct
import unittest

from campaign_actor_pass import ActorHandoff, ActorScratch
import campaign_effect_playback as effects
import level7_boss_links as boss_links
import natural_explosion_playback as blast
import level6_flyer_motion as flyers
import level5_timed_motion as timed
import level7_campaign_timers as level7
import natural_campaign_clear as campaign
import natural_level5_storage as five
import natural_level6_storage as six
import natural_level6_flash as flash
from level1_fidelity import EvidenceError
from level4_flyer_motion import RandomWords
from level7_boss_motion import BossDebris, BossMotion


class ActorHandoffTests(unittest.TestCase):
    @staticmethod
    def check(profile, tick, raw, state):
        stream = ActorHandoff(profile)
        stream.observe(tick, raw, state)
        stream.finish()

    def test_pre_player_changes(self):
        # Reproduce the seven accepted mutations in isolation. Keep only the
        # first affected live record; the other backing and planes are synthetic.
        for window, tick, key, record, native in (
                (five.REPLAY, 12275, 'links', [], []),
                (five.REPLAY, 12278, 'words', [], []),
                (five.REPLAY, 12327, 'debris', [3216, 49198, 0, 4, 0, 0, 1, 104, 0], None),
                (five.REPLAY, 12332, 'collapse',
                 [38, 35, 7776, 7798, 3, 32771, 0, 3, 0, 3, 0, 1, 3, 24, 12],
                 [7776, 7798, 32771, 0, 3, 0, 3, 3, 0, 1, 24]),
                (six.REPLAY, 16505, 'links', [], []),
                (six.REPLAY, 18294, 'collapse',
                 [103, 31, 11366, 11374, 121, 32889, 0, 11, 0, 7, 0, 1, 11, 10, 5],
                 [11366, 11374, 32889, 0, 11, 0, 7, 11, 0, 1, 10]),
                (six.REPLAY, 18297, 'debris', [5504, 49223, -39, 0, -39, 0, 1, 105, 0], None)):
            cells = window.width * window.height
            state = dict(level=window.level, logic_tick=window.clock + tick - window.first,
                         random_seed=42, dimensions=[window.width, window.height], tiles_hex='00' * cells,
                         words_hex='00' * (2 * cells), debris=[], collapse=[])
            raw = bytearray(1612)
            damage = dict(last_live_debris=199, debris=[], collapse=[])
            if record:
                state[key] = [record]
                damage[key] = [record if native is None else native]
                damage['last_live_debris'] += int(key == 'debris')
            reference = struct.pack('<H1612xI', tick, 42) + bytes(3 * cells)
            live = json.dumps(damage, sort_keys=True, separators=(',', ':')).encode('ascii')
            profile = window._replace(actors=hashlib.sha256(reference).hexdigest(),
                                      damage=hashlib.sha256(live).hexdigest())
            with self.subTest(level=window.level, tick=tick, field=key):
                self.check(profile, tick, raw, state)
                if key == 'links':
                    raw[1607] ^= 1
                elif key == 'words':
                    state['words_hex'] = '00000001' + state['words_hex'][8:]
                else:
                    record[0 if key == 'debris' else 2] ^= 1
                with self.assertRaisesRegex(EvidenceError, 'handoff damage' if record else 'handoff differs'):
                    self.check(profile, tick, raw, state)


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

    def test_instruction_handoff_layout(self):
        raw = bytes(range(256)) * 6 + bytes(range(76))
        state = dict(level=7, debris=[], collapse=[], logic_tick=18237, random_seed=0x1234abcd, dimensions=[140, 52],
                     tiles_hex='47' * 7280, words_hex='0102' * 7280)
        expected = (bytes.fromhex('6856') + raw + bytes.fromhex('cdab3412') +
                    bytes([0x47]) * 7280 + bytes([1, 2]) * 7280)
        handoff = ActorHandoff(campaign.REPLAY)
        handoff.observe(22120, raw, state)
        self.assertEqual(handoff.actors.digest(), hashlib.sha256(expected).digest())
        for override in (dict(level=5), dict(random_seed=True), dict(random_seed=-1), dict(random_seed=1 << 32),
                         dict(dimensions=[52, 140]), dict(logic_tick=18236),
                         dict(tiles_hex='47', words_hex='00' * 21839), dict(debris=[[0] * 8]),
                         dict(collapse=[[0] * 14]), dict(collapse=[[0] * 14 + [True]])):
            with self.subTest(field=next(iter(override))), self.assertRaisesRegex(EvidenceError, 'handoff'):
                handoff.observe(22120, raw, dict(state, **override))
        for tick, record in ((22119, raw), (22120, raw[:-1]), (23813, raw)):
            with self.subTest(tick=tick), self.assertRaisesRegex(EvidenceError, 'handoff'):
                handoff.observe(tick, record, state)


    def test_mountain_scratch(self):
        for profile in (five.REPLAY, six.REPLAY):
            tick = profile.first
            post = 16 if profile.level == 5 else 6
            present = 40756 if profile.level == 5 else 40628
            rows = [dict(tick=tick, phase='input'),
                    dict(tick=tick, phase='present', actor_scratch=[present, 31]),
                    dict(tick=tick, phase='after_nonplayers', sound_requests_hex='', actor_scratch=[40948, 31]),
                    dict(tick=tick, phase='post_update', sound_requests_hex='', actor_scratch=[post, 0])]
            shared = struct.pack('<HHHBHB', tick, present, tick, 31, post, 0)
            window = profile._replace(shared=hashlib.sha256(shared).hexdigest(),
                                      cpp_elapsed=hashlib.sha256().hexdigest(),
                                      cursor=hashlib.sha256(struct.pack('<HH', tick, 40948)).hexdigest(),
                                      ink=hashlib.sha256(struct.pack('<HB', tick, 31)).hexdigest(),
                                      requests=hashlib.sha256(struct.pack('<IB', tick, 0) * 2).hexdigest())

            def check(samples):
                trace = ActorScratch(window)
                for row in samples:
                    trace.observe(row)
                trace.finish()

            check(rows)
            for i in (1, 2, 3):
                for field in (0, 1):
                    altered = deepcopy(rows)
                    altered[i]['actor_scratch'][field] ^= 1
                    with self.subTest(level=window.level, phase=i, field=field), self.assertRaises(EvidenceError):
                        check(altered)
            with self.assertRaisesRegex(EvidenceError, 'input scratch'):
                check([dict(rows[0], actor_scratch=[0, 0]), *rows[1:]])
            with self.assertRaisesRegex(EvidenceError, 'actor scratch'):
                check([rows[0], dict(tick=tick, phase='present'), *rows[2:]])
            with self.assertRaisesRegex(EvidenceError, 'boss_scratch'):
                check([dict(rows[0], boss_scratch=[0, 0]), *rows[1:]])

    def test_sound_request_order(self):
        # Both Level 7 defeat calls happen before player movement at 23547.
        tick = 23547
        early = '2700063d000c'
        expected = struct.pack('<IBHBHBIB', tick, 2, 39, 6, 61, 12, tick, 0)
        rows = [dict(tick=tick, phase='after_nonplayers', boss_scratch=[61, 2], sound_requests_hex=early),
                dict(tick=tick, phase='post_update', boss_scratch=[1, 0], sound_requests_hex='')]
        window = campaign.REPLAY._replace(
            shared=hashlib.sha256(struct.pack('<HB', 1, 0)).hexdigest(),
            cpp_elapsed=hashlib.sha256().hexdigest(),
            cursor=hashlib.sha256(struct.pack('<HH', tick, 61)).hexdigest(),
            ink=hashlib.sha256(struct.pack('<HB', tick, 2)).hexdigest(),
            requests=hashlib.sha256(expected).hexdigest())

        def check(samples):
            trace = ActorScratch(window)
            for row in samples:
                trace.observe(row)
            trace.finish()

        check(rows)
        for before, after in (('3d000c270006', ''), ('270006', '3d000c'), ('', early),
                              ('3d000c', ''), (early, '270006'), ('2700063d000d', ''), ('2700063d010c', '')):
            with self.subTest(before=before, after=after), self.assertRaisesRegex(EvidenceError, 'sound requests'):
                check([dict(rows[0], sound_requests_hex=before), dict(rows[1], sound_requests_hex=after)])
        for bad in (None, 0, [], '0', '00', '0000', '00000 ', '270006 3d000c', early.upper(), '000000' * 256):
            with self.subTest(bad=bad), self.assertRaisesRegex(EvidenceError, 'sound requests'):
                ActorScratch(window).observe(dict(rows[0], sound_requests_hex=bad))
        for row in rows:
            missing = row.copy()
            del missing['sound_requests_hex']
            with self.assertRaisesRegex(EvidenceError, 'sound requests'):
                ActorScratch(window).observe(missing)
        for row in (dict(rows[0], phase='input'), dict(rows[0], phase='present'),
                    dict(rows[1], tick=campaign.CLEAR + 1)):
            with self.assertRaisesRegex(EvidenceError, 'sound requests'):
                ActorScratch(window).observe(row)

    def test_hud_replaces_clock(self):
        for window, tick, word in ((five.REPLAY, 12533, 0x9f34), (six.REPLAY, 21003, 0x9db4)):
            self.assertEqual((window.clock + tick - window.first) % 30, 0)
            for cursor in (word, *range(0x9db4, 0x9db4 + 640, 64), word + 1):
                trace = ActorScratch(window)
                trace.observe(dict(tick=tick, phase='present', actor_scratch=[cursor, 1]))
                trace.observe(dict(tick=tick, phase='after_nonplayers', sound_requests_hex='', actor_scratch=[cursor, 0]))
                data = struct.pack('<HH', tick, cursor)
                elapsed = cursor == word + 1
                self.assertEqual(trace.elapsed.digest(), hashlib.sha256(data if elapsed else b'').digest())
                self.assertEqual(trace.cursor.digest(), hashlib.sha256(b'' if elapsed else data).digest())

    def test_instruction_handoff_scratch(self):
        def sample(tick, before, now, ink=0):
            observed = ActorScratch(campaign.REPLAY)
            observed.observe(dict(tick=tick, phase='present', boss_scratch=[before, 0]))
            observed.observe(dict(tick=tick, phase='after_nonplayers', sound_requests_hex='', boss_scratch=[now, ink]))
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
                ActorScratch(campaign.REPLAY).observe(dict(row, boss_scratch=bad))
        trace = ActorScratch(campaign.REPLAY)
        for tick, before, after in ((22120, [1, 31], [2, 0]), (22123, [9225, 0], [3, 0]),
                                    (22513, [0x9db4, 1], [4, 1])):
            trace.observe(dict(tick=tick, phase='present', boss_scratch=before))
            trace.observe(dict(tick=tick, phase='post_update', sound_requests_hex='', boss_scratch=after))
        direct = (struct.pack('<HHHBHB', 22120, 1, 22120, 31, 2, 0)
                  + struct.pack('<HBHB', 22123, 0, 3, 0)
                  + struct.pack('<HHHBHB', 22513, 0x9db4, 22513, 1, 4, 1))
        self.assertEqual(trace.shared.digest(), hashlib.sha256(direct).digest())
        self.assertEqual(trace.elapsed.digest(), hashlib.sha256(struct.pack('<HH', 22123, 9225)).digest())

    def head_snapshot(self, player_x, point, speed, delay, hp, sprite, hotspot):
        raw = bytearray(1612)
        raw[-4:-2] = bytes((7, 9))
        struct.pack_into('<h', raw, 1216, player_x)
        raw[76:79] = bytes((30, 6, 1))
        struct.pack_into('<hhHH', raw, 82, *speed)
        raw[90:92] = bytes((5, 4))
        raw[96:104] = bytes((hotspot & 255, 6, 40, 40, 40, delay, 9, 1))
        raw[112] = hp
        raw[1264:1272] = struct.pack('<hh', *point) + self.descriptors[sprite]
        return raw

    def test_head_turn_on_platform(self):
        # Tick 22182 consumes a sound roll, horizontal roll and jump roll.
        before = self.head_snapshot(674, (179, 256), (381, -352, 134, 96), 1, 10, 39, 0)
        after = self.head_snapshot(674, (183, 254), (948, -460, 58, 148), 2, 10, 39, 0)
        tiles = bytearray(140 * 52)
        tiles[5063:5067] = bytes((77, 78, 78, 78))

        def check(seed, end):
            BossMotion(self.descriptors).step(22182, before, after, tiles, seed, end, 0, actor_pass=True)

        check(3338496203, 1288452926)
        for seeds in ((3338496204, 1288452926), (3338496203, 1288452927)):
            with self.subTest(seeds=seeds), self.assertRaises(EvidenceError):
                check(*seeds)
        tiles[5063:5067] = bytes(4)
        with self.assertRaisesRegex(EvidenceError, 'live head motion'):
            check(3338496203, 1288452926)

    def test_head_sprite_and_reflection(self):
        tiles = bytearray(140 * 52)
        # First hit, normal animation refresh with the -4 hotspot, and
        # a simultaneous refresh and hit. The final case reflects both axes.
        for tick, debit, old, new in (
                (22264, 2, ((358, 310), (559, 7, 61, 251), 3, 10, 39, 0),
                           ((360, 307), (559, 71, 108, 66), 4, 8, 46, -4)),
                (22270, 0, ((370, 307), (326, -35, 110, 167), 9, 240, 46, -4),
                           ((371, 307), (326, 29, 180, 196), 0, 240, 39, -4)),
                (22510, 4, ((698, 296), (-376, -177, 186, 21), 9, 184, 46, -4),
                           ((697, 295), (-376, -113, 66, 164), 0, 180, 46, -4)),
                (22566, 0, ((655, 308), (-169, 46, 186, 42), 5, 170, 39, -4),
                           ((656, 308), (84, -23, 14, 19), 6, 170, 39, -4))):
            if tick == 22566:
                tiles[6102], tiles[5540] = 59, 73
            before, after = (self.head_snapshot(600, *sample) for sample in (old, new))
            model = BossMotion(self.descriptors)
            model.step(tick, before, after, tiles, 1, 1, debit, actor_pass=True)
            for index in (82, 86, 96, 101, 112, 1264, 1266, 1271):
                wrong = after.copy()
                wrong[index] ^= 1
                with self.subTest(tick=tick, index=index), self.assertRaisesRegex(EvidenceError, 'live head'):
                    model.step(tick, before, wrong, tiles, 1, 1, debit, actor_pass=True)

    def test_head_fragment_draw_order(self):
        # The two velocities at 23110 follow the head's sound and speed rolls.
        before = bytearray(1612)
        before[-4] = 1
        before[76], before[78], before[97] = 13, 1, 2
        after = bytearray(1612)
        after[-4] = 2
        for slot, velocity in enumerate(((240, -171, 240, 85), (-271, 267, 241, 11))):
            start = 76 + 38 * slot
            after[start], after[start + 2], after[start + 21], after[start + 27] = 11, 14, 5, 2
            struct.pack_into('<hhHH', after, start + 6, *velocity)

        for skip in (0, 2):
            draws = RandomWords(4280488895, 2829043705)
            draws.take(skip)
            model = BossMotion(self.descriptors)
            if skip:
                model.fragments(23110, before, after, draws)
                self.assertEqual(draws.seed, 2829043705)
            else:
                with self.assertRaisesRegex(EvidenceError, 'new fragment motion'):
                    model.fragments(23110, before, after, draws)

    def test_defeated_head_lands_and_reflects(self):
        # Tick 23565: visual Y 309, collision Y 313. The floor is under
        # the right half of the head and the right wall is already solid.
        row, picture = bytearray(38), bytearray(8)
        row[0], row[2], row[20], row[21] = 14, 51, 0xfc, 2
        struct.pack_into('<hhHH', row, 6, 774, 628, 45, 179)
        struct.pack_into('<hh', picture, 0, 844, 309)
        tiles = bytearray(140 * 52)
        tiles[5566 + 281], tiles[5566 + 2] = 73, 9
        timed.move(row, picture, tiles, 19682, Counter(), width=140, height=52)
        self.assertEqual(struct.unpack_from('<hh', picture), (841, 308))
        self.assertEqual(struct.unpack_from('<hhHH', row, 6), (-366, 0, 191, 179))
        self.assertEqual(row[2], 51)

    def test_defeat_constructor(self):
        # Keep motion neutral to isolate the six consecutive original draws.
        before, after = bytearray(1612), bytearray(1612)
        before[-4:-2] = after[-4:-2] = bytes((7, 9))
        for slot, timer in enumerate((60, 48, 42, 48, 43, 45, 42)):
            at = 76 + 38 * slot
            before[at], before[at + 21] = (31, 5) if slot else (30, 6)
            after[at], after[at + 2], after[at + 21] = 14, timer, 2
            struct.pack_into('<hhHH', after, at + 6, 0, 64, 0, 64)
            for raw in (before, after):
                raw[at + 1], raw[at + 37] = slot + 2, int(slot != 0)
                struct.pack_into('<hh', raw, 1232 + 8 * slot, 64, 64)
        before[94] = after[94] = 1
        before[101:104] = bytes((6, 9, 1))
        after[101:104] = bytes((7, 9, 0))
        before[112], after[112] = 1, 255
        tiles = bytes(140 * 52)
        seeds = (1984990490, 2829378348, 2)
        model = BossDebris(self.descriptors)
        model.step(campaign.DEFEAT, before, after, tiles, fatal=seeds)
        self.assertEqual(model.stats['steps'], 7)
        for faulty in ((seeds[0], seeds[1] + 1, 2), (seeds[0], seeds[1], 3), None):
            with self.subTest(fatal=faulty), self.assertRaises(EvidenceError):
                model.step(campaign.DEFEAT, before, after, tiles, fatal=faulty)
        after[78 + 38 * 5] ^= 1
        with self.assertRaisesRegex(EvidenceError, 'boss debris slot 5'):
            model.step(campaign.DEFEAT, before, after, tiles, fatal=seeds)

    def test_defeated_head_expires_and_rebases(self):
        # Tick 23666: the two expired effects used visuals 8 and 2.
        before = bytearray(1612)
        before[-4:-2] = bytes((13, 15))
        pairs = zip((6, 7, 8, 5, 4, 3, 2), (1, 7, 1, 7, 2, 4, 1), strict=True)
        for slot, (visual, timer) in enumerate(pairs):
            start = 76 + 38 * slot
            before[start + 1:start + 3] = bytes((visual, timer))
            before[start + 21] = 5
        before[76], before[96], before[97] = 14, 0xfc, 2
        struct.pack_into('<HH', before, 86, 125, 51)
        struct.pack_into('<hh', before, 1216 + 6 * 8, 820, 324)
        tiles = bytearray(140 * 52)
        tiles[5843 + 280] = 51

        after = bytearray(1612)
        after[-4:-2] = bytes((14, 16))
        after[76:79] = bytes((0, 5, 18))
        struct.pack_into('<HH', after, 86, 125, 51)
        after[97:105] = bytes((5, 69, 69, 79, 2, 2, 1, 1))
        visual = 1216 + 5 * 8
        after[visual:visual + 8] = struct.pack('<hh', 820, 324) + self.descriptors[68]
        model = BossDebris(self.descriptors)
        model.step(campaign.CLEANUP, before, after, tiles)
        self.assertEqual((model.stats['explosions'], model.stats['rebased']), (1, 1))
        with self.assertRaisesRegex(EvidenceError, 'coverage'):
            model.finish()
        for at in (76, 77, 78, 86, 97, 104, visual, visual + 7, -4):
            wrong = after.copy()
            wrong[at] = 0 if at == -4 else wrong[at] ^ 1
            with self.subTest(offset=at), self.assertRaisesRegex(EvidenceError, 'boss debris slot'):
                BossDebris(self.descriptors).step(campaign.CLEANUP, before, wrong, tiles)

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


class BossLinkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.bank = (root / 'GRAN.MST').read_bytes()
        cls.descriptors = list(blast.sprite_indices((root / 'PROVA.SPR').read_bytes()))

    def test_orbit_pairs(self):
        table = boss_links.BossLinks(self.descriptors).table
        digest = hashlib.sha256()
        for radius in range(256):
            for phase in range(128):
                digest.update(struct.pack('<hh', boss_links.sine(table, phase + 32, radius),
                                          boss_links.sine(table, phase, radius)))
        # The independent original-instruction sweep in audit_gran_orbit.py.
        self.assertEqual(digest.hexdigest(),
                         '85e1a2992e28cf1bff1958c6c8f79f67657c324a80ac4ba8e0d06ea087320420')

    def test_spring_signed_word_boundaries(self):
        for speed, impulse, expected in ((60, 22, 82), (60, 23, 1), (-60, -22, -82), (-60, -23, -1),
                                         (32767, 1, -32768), (32767, 2, -32685), (-32768, -1, 32685)):
            with self.subTest(speed=speed, impulse=impulse):
                self.assertEqual(boss_links.spring(speed, impulse, 82), expected)

    def test_first_six_segments(self):
        # Reconstruct the consumed fields of the first presentation from GRAN.
        before = bytearray(1612)
        before[-4:-2] = bytes((7, 9))
        before[1495:1592] = self.bank[302:]
        for slot in range(7):
            dx, dy = struct.unpack_from('<hh', self.bank, 274 + 4 * slot)
            visual = 1232 + 8 * slot
            struct.pack_into('<hh', before, visual, 100 + dx, 100 + dy)
            before[visual+4:visual+8] = self.descriptors[self.bank[267 + slot] - 1]
        for serial in range(1, 7):
            actor, link = 76 + 38 * serial, 1480 + 16 * serial
            start = 1 + 38 * serial
            before[actor:actor+38] = self.bank[start:start+38]
            before[actor + 1] += 2
            before[actor + 2] = 6
            before[link] += 2
            before[link + 1] += 2
        for serial, first, delay in ((1, 41, 2), (2, 43, 3)):
            anim = 76 + 38 * serial + 22
            before[anim:anim+6] = bytes((first, first, first + 1, delay, delay, 1))

        after = bytearray(before)
        # Expected outputs at tick 22120: two springs and four absolute orbits.
        outputs = ((9, 60, -50), (9, 0, -24), (35, 88, 116), (69, 93, 109),
                   (100, 142, 104), (5, 138, 111))
        for serial, (phase, x, y) in enumerate(outputs, 1):
            actor, link = 76 + 38 * serial, 1480 + 16 * serial
            after[link + 6] = phase
            struct.pack_into('<hh', after, link + 11, x, y)
            after[actor + 2] = 249
            image = 1216 + 8 * after[actor + 1]
            if serial <= 2:
                struct.pack_into('<hhHH', after, actor + 6, x, y, x, y + 256)
                after[actor + 25] = 0
                after[actor + 22] += 1
                after[image+4:image+8] = self.descriptors[after[actor + 22] - 1]
                x, y = (92, 117) if serial == 1 else (139, 116)
            struct.pack_into('<hh', after, image, x, y)

        links = boss_links.BossLinks(self.descriptors)
        links.step(22120, 18237, before, after, live=True)
        # Link count, output, phase, parameter, velocity, animation, position and descriptor.
        for offset in (1495, 1507, 1534, 1548, 120, 136, 177, 1232, 1276):
            with self.subTest(offset=offset), self.assertRaises(EvidenceError):
                bad = bytearray(after)
                bad[offset] ^= 1
                links.step(22120, 18237, before, bad, live=True)
        with self.assertRaisesRegex(EvidenceError, 'coverage'):
            links.finish()

    def test_removed_slots_and_inactive_tail(self):
        # At 23678 link two reads self 5 before effects in slots 4 and 2
        # retire. At 23750 all six links still read physical slot 2.
        for tick, target, slots, phases, positions, outputs in (
                (23678, 3, (4, 5, 2, 2, 2, 2), (9, 9, 98, 4, 35, 68),
                 ((820, 324), (813, 328), (825, 315)),
                 ((45, 160), (612, 444), (808, 328), (813, 336), (862, 340), (858, 332))),
                (23750, 2, (2,) * 6, (9, 9, 58, 92, 123, 28), ((1022, 243),),
                 ((-60, 220), (702, 282), (1010, 254), (1015, 247), (1064, 253), (1060, 259)))):
            before = bytearray(1612)
            before[1495:1592] = self.bank[302:]
            before[-4:-2] = bytes((6, 8) if tick == 23678 else (0, 2))
            if tick == 23678:
                for serial, slot in enumerate((4, 2), 1):
                    pos = 76 + 38 * serial
                    before[pos+1:pos+3] = bytes((slot, 1))
                    before[pos + 21] = 5
            for index, xy in enumerate(positions, target):
                struct.pack_into('<hh', before, 1216 + index * 8, *xy)
            after = bytearray(before)
            for i, (own, phase) in enumerate(zip(slots, phases)):
                link = 1496 + 16 * i
                before[link:link+2] = bytes((target, own))
                before[link + 6] = phase
                after[link:link+2] = bytes((2, 3 if own > 2 else 2))
                after[link + 6] = phase if i < 2 else (phase + 3) & 127
                struct.pack_into('<hh', after, link + 11, *outputs[i])
            links = boss_links.BossLinks(self.descriptors)
            frame = campaign.DOS_CLOCK + tick - campaign.FIRST
            links.step(tick, frame, before, after, live=False)
            self.assertEqual(links.counts['tail'], 0 if tick == 23678 else 6)
            for offset in (1496, 1513, 1529, 1534, 1539):
                with self.subTest(tick=tick, offset=offset), self.assertRaisesRegex(EvidenceError, 'link'):
                    bad = bytearray(after)
                    bad[offset] ^= 1
                    links.step(tick, frame, before, bad, live=False)


if __name__ == '__main__':
    unittest.main()
