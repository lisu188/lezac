"""Negative controls for transient animation and retained damage storage."""
import copy
import hashlib
from pathlib import Path
import struct
import unittest

import audit_explosion_capture as audit
import audit_level2_blast_capture as pair
import level2_flyer_contacts as contacts
import level2_flyer_defeat as defeat
from level2_pair_replay import contact_bytes
import level2_reentry as reentry
import level2_restart_return as resume
import level2_shared_restart as shared
import level2_weapon_phases as weapons
import natural_explosion_playback as blast
from level1_fidelity import EvidenceError


class PlaybackTests(unittest.TestCase):
    def test_two_player_recordings(self):
        recordings = (weapons.RECORDINGS | defeat.ROUTES.keys() | reentry.ROUTES.keys()
                      | shared.ROUTES.keys() | resume.ROUTES.keys() | contacts.ROUTES.keys())
        self.assertEqual(len(pair.CAPTURES), 21)
        self.assertEqual(set(pair.CAPTURES.values()), recordings)
        expected = (weapons.EXPECTED | defeat.EXPECTED | reentry.EXPECTED | shared.EXPECTED
                    | resume.EXPECTED | contacts.EXPECTED)
        for key in ('contacts', 'boundary_contacts'):
            self.assertEqual({name for name, hashes in expected.items() if key in hashes}, contacts.ROUTES.keys())
        for key in ('boundary_actors', 'damage'):
            self.assertEqual({name for name, hashes in expected.items() if key in hashes}, recordings)
        for sha, name in pair.CAPTURES.items():
            for digest in (sha, expected[name]['damage'], expected[name]['boundary_actors']):
                self.assertRegex(digest, r'^[0-9a-f]{64}$')
        # Reject unrecognized data before treating it as an archive.
        with self.assertRaisesRegex(EvidenceError, 'unknown original archive'):
            pair.audit(Path(__file__))

    def test_contact_bytes(self):
        players = [dict(health=[100, 2, 1, 0, count]) for count in (1, 0)]
        row = dict(state=dict(players=players), pickup_latches=[4, 2])
        self.assertEqual(contact_bytes(row, 'test'), bytes([1, 0, 4, 2]))
        for wrong in (None, {}, [4], [4, 4, 4], [4, True], [4.0, 4], [-1, 4], [4, 256]):
            with self.subTest(wrong=wrong), self.assertRaises(EvidenceError):
                contact_bytes(dict(row, pickup_latches=wrong), 'test')
        players[0]['health'][4] = True
        with self.assertRaises(EvidenceError):
            contact_bytes(row, 'test')

    def test_flyer_contact_windows(self):
        for name, tick, hit in (('flyer-threshold', 1136, (1, 0)), ('flyer-threshold', 1137, (1, 1)),
                                ('flyer-first', 1166, (1, 0)), ('flyer-second', 1157, (0, 1)),
                                ('flyer-pair', 1187, (1, 1)), ('flyer-pair', 1188, (0, 0))):
            players = [dict(health=[100, 2, 1, 0, count]) for count in hit]
            contacts.check_hits(name, tick, players, 'test')
            for slot in (0, 1):
                wrong = copy.deepcopy(players)
                wrong[slot]['health'][4] ^= 1
                with self.subTest(name=name, tick=tick, slot=slot), self.assertRaises(EvidenceError):
                    contacts.check_hits(name, tick, wrong, 'test')

    def test_last_chance(self):
        state = dict(players=[], reentry=[1, 229, 381], flow=[0, 0, 0, 0, 0, 0, 3, 0])
        raw = bytearray(1612)
        for i, timer in enumerate((65308, 65304)):
            struct.pack_into('<H', raw, 38 * i + 16, timer)
            raw[38 * i + 21] = 2
            raw[38 * i + 36] = 100
            state['players'].append(dict(health=[100, 1, 1], waiting=[timer, 0, 0, 1]))
        shared.observe('last-both', 1553, 'present', state, raw)
        for route in ('last-first', 'last-second', 'last-wait'):
            with self.subTest(route=route), self.assertRaises(EvidenceError):
                shared.observe(route, 1553, 'present', state, raw)
        for i, player in enumerate(state['players']):
            player['waiting'][0] -= 1
            player['waiting'][3] = 0
            raw[38 * i + 16] -= 1
        state['players'][0]['health'][2] = raw[21] = 0
        shared.observe('last-both', 1553, 'after_nonplayers', state, raw)
        with self.assertRaisesRegex(EvidenceError, 'shared wait'):
            shared.observe('last-both', 1553, 'post_update', state, raw)
        state['reentry'][1] = 0
        shared.observe('last-both', 1553, 'post_update', state, raw)
        state['players'][1]['health'][2] = 0
        raw[38 + 21] = 1
        with self.assertRaisesRegex(EvidenceError, 'P2'):
            shared.observe('last-both', 1553, 'post_update', state, raw)

    def test_after_restart_caption(self):
        players = [dict(x=x, y=368, score=score, health=[100, 1, 0], waiting=[timer, 0, 0, 0])
                   for x, score, timer in ((64, 6790, 65307), (96, 6440, 65303))]
        state = dict(players=players, reentry=[1, 230, 1204], flow=[0, 0, 0, 0, 0, 0, 4, 0],
                     logic_tick=1205, random_seed=624534770)
        resume.check_restart(1631, 'present', state)
        with self.assertRaisesRegex(EvidenceError, 'restart counter'):
            resume.check_restart(1631, 'post_update', state)
        state['reentry'][1] = 0
        resume.check_restart(1631, 'post_update', state)
        for field in ('flow', 'reentry', 'logic_tick', 'random_seed'):
            bad = copy.deepcopy(state)
            if isinstance(bad[field], list):
                bad[field][-1] += 1
            else:
                bad[field] += 1
            with self.subTest(field=field), self.assertRaises(EvidenceError):
                resume.check_restart(1631, 'post_update', bad)
        for index in range(2):
            for key, offset in (('x', None), ('y', None), ('score', None), ('health', 1),
                                ('health', 2), ('waiting', 0), ('waiting', 3)):
                bad = copy.deepcopy(state)
                player = bad['players'][index]
                if offset is None:
                    player[key] += 200 if key == 'score' else 1
                else:
                    player[key][offset] ^= 1
                with self.subTest(player=index, field=key, offset=offset), self.assertRaises(EvidenceError):
                    resume.check_restart(1631, 'post_update', bad)

    def test_paired_reentry_order(self):
        raw = bytearray(1612)
        players = []
        for i, timer in enumerate((65534, 65530)):
            struct.pack_into('<H', raw, 38 * i + 16, timer)
            raw[38 * i + 21] = i * 2
            raw[38 * i + 36] = 100
            players.append(dict(health=[100, 1, i], waiting=[timer, 0, 0, 0]))
        state = dict(players=players, reentry=[1, 2])

        def replay(data, physical, phase='after_nonplayers', route='twin-tap'):
            reentry.observe(route, 1326, phase, data, physical)

        replay(state, raw)
        for phase in ('present', 'post_update'):
            with self.subTest(phase=phase), self.assertRaises(EvidenceError):
                replay(state, raw, phase)
        for route in ('twin-stagger', 'twin-hold', 'pillar-fall'):
            with self.subTest(route=route), self.assertRaises(EvidenceError):
                replay(state, raw, route=route)
        for i, player in enumerate(players):
            for key, values in player.items():
                for j in range(len(values)):
                    bad = copy.deepcopy(state)
                    bad['players'][i][key][j] ^= 1
                    with self.subTest(player=i, field=key, index=j), self.assertRaises(EvidenceError):
                        replay(bad, raw)
            for offset in (16, 17, 21, 36):
                bad = raw.copy()
                bad[38 * i + offset] ^= 1
                with self.subTest(player=i, offset=offset), self.assertRaises(EvidenceError):
                    replay(state, bad)

    def test_defeated_flyer_timing(self):
        actor = bytearray(38)
        actor[2], actor[21] = 25, 2
        actor[36:] = bytes([1, 1])
        monster = dict(order=14, identity=[12, 2, 0, 0], position=[50, 60, 0],
                       health=[0, 1, 50, 7, 1, 1, 42], motion=[0] * 4, ai=[0] * 4,
                       animation=[40, 42, 39, 41, 2, 0, 1, 254])
        for remaining in range(50, 0, -1):
            monster['health'][2] = remaining
            actor[2] = (remaining + 1) // 2
            defeat.check_corpse(monster, actor, (50, 60), remaining, 'test')
            # The other phase has the same raw counter but a different duration.
            wrong = remaining + (1 if remaining % 2 else -1)
            with self.subTest(remaining=remaining), self.assertRaises(EvidenceError):
                defeat.check_corpse(monster, actor, (50, 60), wrong, 'test')

    def test_reward_conversion(self):
        raw = bytearray(1612)
        raw[76:79] = bytes([19, 2, 100])
        raw[76 + 21] = 2
        reward = dict(order=14, x=0.0, y=0.0, state=[0] * 6 + [100, 0], animation=[0] * 7)
        state = dict(monsters=[], rewards=[reward], transients=[], spawners=[[0, 1, 104]])

        def replay(data, phase='after_nonplayers'):
            defeat.observe('flyer-reward', 1198, phase, data, raw)

        replay(state)
        with self.assertRaises(EvidenceError):
            replay(state, 'present')
        for key in ('state', 'animation'):
            for i in range(len(reward[key])):
                changed = copy.deepcopy(state)
                changed['rewards'][0][key][i] += 1
                with self.subTest(key=key, field=i), self.assertRaises(EvidenceError):
                    replay(changed)
        for key in ('x', 'y', 'order'):
            with self.subTest(key=key), self.assertRaises(EvidenceError):
                replay(dict(state, rewards=[dict(reward, **{key: reward[key] + 1})]))
        for key in ('x', 'y'):
            with self.subTest(integer_coordinate=key), self.assertRaises(EvidenceError):
                replay(dict(state, rewards=[dict(reward, **{key: 0})]))
        with self.assertRaises(EvidenceError):
            replay(dict(state, spawners=[[0, 0, 104]]))

    def test_capture_pairing(self):
        self.assertEqual(len(audit.CAPTURES), 5)
        for stream, (peers, placement) in audit.CAPTURES.items():
            self.assertEqual(audit.identify(stream, peers), placement)
            for other, (different, _) in audit.CAPTURES.items():
                if stream != other:
                    with self.subTest(stream=stream, other=other), self.assertRaises(EvidenceError):
                        audit.identify(stream, different)
        with self.assertRaises(EvidenceError):
            audit.identify('0' * 64, '0' * 64)
        self.assertEqual(audit.RELOCATED.damage_sha, blast.DAMAGE_SHA)
        self.assertNotEqual(audit.LEGACY.damage_sha, blast.DAMAGE_SHA)

    def test_animation(self):
        bank = (blast.route.ROOT / 'BOMOMIMK.SPR').read_bytes()
        indices = blast.sprite_indices(bank)
        self.assertEqual(indices[bytes.fromhex('10107d3e')], 68)
        self.assertEqual(indices[bytes.fromhex('10107d48')], 78)
        ds = bytearray(65536)
        ds[0x208d], ds[0xc496] = 1, 3
        ds[0x1bd5], ds[0x1bd6], ds[0x1bd4 + 12] = 2, 18, 1
        ds[0x1bd4 + 21:0x1bd4 + 29] = bytes([5, 69, 69, 79, 2, 2, 1, 1])
        ds[0xc22e:0xc236] = bytes.fromhex('d000700110107d3e')
        state = dict(transients=[dict(order=2, state=[208, 368, 0, 0, 0, 1, 0, 18, 0, 68],
                                      animation=[69, 69, 79, 2, 2, 1, 1])])
        state['bombs'] = []
        raw = ds[0x1b88:0x2048] + ds[0xc21e:0xc326] + bytes(128) + bytes([1, 3, 0, 0])

        def replay(data, kind=0):
            blast.check_actor_playback(state, bytearray(65536), data, [(2, kind)], indices, 'test')

        replay(raw)
        for offset in (76 + 2, 1216 + 2 * 8 + 4, len(raw) - 4, len(raw) - 3):
            changed = raw.copy()
            changed[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(EvidenceError):
                replay(changed)
        with self.assertRaises(EvidenceError):
            replay(raw, kind=11)
        with self.assertRaises(EvidenceError):
            replay(raw[:-1])
        for key in ('state', 'animation'):
            for i in range(len(state['transients'][0][key])):
                candidate = copy.deepcopy(state)
                candidate['transients'][0][key][i] += 1
                with self.subTest(key=key, field=i), self.assertRaises(EvidenceError):
                    blast.check_transients(candidate, ds, indices)
        for offset in (0x1bd5, 0x1bd4 + 21, 0xc234):
            changed = ds.copy()
            changed[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(EvidenceError):
                blast.check_transients(state, changed, indices)

    def test_reverse_direction(self):
        ds = bytearray(65536)
        ds[0x208d], ds[0xc496] = 1, 3
        ds[0x1bd4], ds[0x1bd5], ds[0x1bd4+21], ds[0x1bd4+28] = 11, 2, 5, 255
        row = dict(order=1, state=[0]*6 + [11, 0, 0, 78], animation=[0]*6 + [-1])
        blast.check_transients(dict(transients=[row]), ds, {bytes(4): 78})
        row['animation'][-1] = 255
        with self.assertRaises(EvidenceError):
            blast.check_transients(dict(transients=[row]), ds, {bytes(4): 78})

    def test_retired_records_and_guard_slots(self):
        state = dict(debris=[], collapse=[], flames=[])

        def digest(data):
            h = hashlib.sha256()
            blast.damage_projection(state, data.hex(), h)
            return h.digest()

        baseline = bytearray(blast.DAMAGE_SIZE)
        clean = digest(baseline)
        # The hash must include even the six required zero bytes, in place.
        self.assertEqual(len(baseline), 21560)
        bounds = struct.pack('<HHH', 0, 199, 0)
        self.assertEqual(clean, hashlib.sha256(bounds + baseline).digest())
        for offset in (2, 198*11, 199*11, 0x4427-0x209e, 0x442e-0x209e, 0x6568-0x209e,
                       0x6569-0x209e, len(baseline)-200, len(baseline)-1):
            changed = baseline.copy()
            changed[offset] = 1
            with self.subTest(offset=offset):
                self.assertNotEqual(clean, digest(changed))
                self.assertEqual(digest(changed), hashlib.sha256(bounds + changed).digest())
        for address in range(0x4428, 0x442e):
            changed = baseline.copy()
            changed[address-0x209e] = 1
            with self.subTest(address=address), self.assertRaises(EvidenceError):
                digest(changed)
        with self.assertRaises(EvidenceError):
            digest(baseline[:-1])
        state['debris'] = [None] * (828 - 199)
        with self.assertRaises(EvidenceError):
            digest(baseline)


if __name__ == '__main__':
    unittest.main()
