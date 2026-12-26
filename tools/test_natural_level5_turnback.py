import gzip
import hashlib
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

import natural_level5_turnback as turnback
from natural_route_window import check_hud_completion

entry = turnback.entry


class TurnbackTest(unittest.TestCase):
    def test_demolition_replay_checks_exactly_the_eastern_flight_window(self):
        flight = turnback.flight
        observed = []

        def replay(case, rows, route_sha, *, compare_state, first, hud_completion):
            self.assertEqual(first, flight.EAST.first)
            self.assertEqual(first + len(rows) - 1, turnback.demolition.LAST)
            for tick in range(first, first + len(rows)):
                for phase in ('present', 'post_update'):
                    compare_state(dict(tiles_hex='', words_hex=''), dict(tick=tick, phase=phase))
            return {}

        with mock.patch.object(entry, 'compare_rows', replay), \
                mock.patch.object(turnback, 'check_descent_state'), \
                mock.patch.object(turnback, 'check_east_tiles'), \
                mock.patch.object(turnback.demolition, 'check_planes') as planes, \
                mock.patch.object(flight, 'Flight') as observer:
            instance = observer.return_value
            instance.route = flight.EAST
            instance.observe.side_effect = lambda state, want: observed.append((want['tick'], want['phase']))
            instance.report.return_value = {'east_actor_sha256': flight.EAST.actor_sha}
            result = turnback.compare_case(None, turnback.DEMOLITION)
        observer.assert_called_once_with(flight.EAST)
        self.assertEqual(observed, [(t, ph) for t in range(12784, 13073) for ph in ('present', 'post_update')])
        self.assertEqual(result['east_actor_sha256'], flight.EAST.actor_sha)
        planes.assert_called_once()

    def test_live_hud_flags_have_independent_delayed_edges(self):
        for segment, edge, enabled in ((turnback.FALLEN, 14347, [1,0]), (turnback.EASTERN_EIGHTH, 14935, [1,0]),
                                       (turnback.WEST_THRESHOLD, 15263, [0,1])):
            oracle = turnback.hud_completion_oracle(segment)
            for tick, flags in ((edge-1,[0,0]), (edge,enabled), (edge+1,enabled)):
                self.assertEqual(oracle(tick), flags)
                for phase in ('present','post_update'):
                    check_hud_completion(flags, oracle(tick), tick, phase)
                    for wrong in (None, [], [2,0], [1,1], list(map(bool,flags)),
                                  [1-flags[0],flags[1]], [flags[0],1-flags[1]]):
                        with self.subTest(segment=segment.stem,tick=tick,phase=phase,wrong=wrong), \
                                self.assertRaisesRegex(entry.fidelity.EvidenceError, f'{tick} {phase}'):
                            check_hud_completion(wrong, oracle(tick), tick, phase)
        self.assertIsNone(turnback.hud_completion_oracle(turnback.WEST))

    def test_eastern_eighth_collects_a_new_tile_without_a_clear(self):
        segment = turnback.EASTERN_EIGHTH
        route = entry.FIXTURE / 'eastern-eighth.route'
        self.assertEqual(entry.fidelity.sha256(route), segment.route_sha)
        settings, inputs = entry.fidelity.read_route(route)
        old, prior = entry.fidelity.read_route(entry.FIXTURE / 'falling-floor.route')
        self.assertEqual(settings, dict(old,ticks=14948))
        self.assertEqual({t:v for t,v in inputs.items() if t<14455}, prior)
        rows = turnback.reference(segment)
        self.assertEqual(rows[:2185], turnback.reference(turnback.FALLING_FLOOR))
        self.assertEqual(entry.FIRST + turnback.replay_offset(segment), 14455)
        tail = rows[2185:]
        self.assertEqual([(r['index']+12270,r['present']['collected'],r['post_update']['collected'])
                          for r in tail if r['present']['collected'] != r['post_update']['collected']], [(14934,7,8)])
        pair = rows[14934-entry.FIRST]
        self.assertEqual([(pair[ph]['health'],pair[ph]['score'],pair[ph]['destroyed'])
                          for ph in ('present','post_update')], [(6,72940,489),(6,73440,489)])
        self.assertEqual([tail[-1]['post_update'][k] for k in ('collected','destroyed','health')], [8,489,6])
        before = bytearray(110*62)
        before[54*110+37] = before[57*110+99] = 107
        after = before.copy()
        after[57*110+99] = 0
        turnback.check_lower_tiles(before,after,cell=(99,57))
        for wrong in ((37,54),(100,57)):
            with self.assertRaises(entry.fidelity.EvidenceError):
                turnback.check_lower_tiles(before,after,cell=wrong)

    def test_eastern_record_sample_binds_phase_queue_and_live_flames(self):
        q = turnback.queues
        tick, phase = 14896, 'post_update'
        ds = bytearray(65536)
        struct.pack_into('<H', ds, 0x2076, 1)
        struct.pack_into('<HH', ds, 0x207e, 200, 0)
        debris = [6369,65469,-42,42,-98,98,3,107,0]
        q.DEBRIS.pack_into(ds, 0x292b, *debris)
        struct.pack_into('<H2xbbbbBBB', ds, 0x2093+11, 6369,-3,4,-5,6,7,117,1)
        ds[0x78d6] = 9
        orig = q.eastern_sample(q.original_digest(tick,phase,ds), turnback.flames.native_flames(ds))
        state = dict(debris=[debris], collapse=[], flames=[[6369,-3,4,-5,6,7,117,1,9]])
        def pack(t, ph, s):
            return q.eastern_sample(q.cpp_digest(t, ph, s), turnback.flames.cpp_flames(s))
        self.assertEqual(pack(tick,phase,state), orig)
        for field in range(9):
            row = state['flames'][0].copy()
            row[field] ^= 1
            with self.subTest(field=field):
                self.assertNotEqual(pack(tick,phase,dict(state,flames=[row])), orig)
        self.assertNotEqual(pack(tick+1,phase,state), orig)
        self.assertNotEqual(pack(tick,'present',state), orig)
        self.assertNotEqual(pack(tick,phase,dict(state,debris=[])), orig)
        self.assertNotEqual(pack(tick,phase,dict(state,flames=[])), orig)

    def test_demolition_continuation_keeps_input_and_dos_overlaps(self):
        for parent, child, shared in ((turnback.FALLEN, turnback.FALLING_FLOOR, 14294),
                                      (turnback.FALLING_FLOOR, turnback.EASTERN_DROP, 14455),
                                      (turnback.EASTERN_DROP, turnback.WEST_THRESHOLD, 15000)):
            with self.subTest(segment=child.stem):
                old_route = entry.FIXTURE / (parent.stem + '.route')
                new_route = entry.FIXTURE / (child.stem + '.route')
                self.assertEqual(entry.fidelity.sha256(new_route), child.route_sha)
                settings, new = entry.fidelity.read_route(new_route)
                old_settings, old = entry.fidelity.read_route(old_route)
                self.assertEqual(settings, dict(old_settings, ticks=12270+child.tail_last))
                self.assertEqual({t:v for t,v in old.items() if t<shared}, {t:v for t,v in new.items() if t<shared})
                self.assertEqual(turnback.reference(child)[:shared-12270], turnback.reference(parent)[:shared-12270])
                self.assertEqual(entry.FIRST+turnback.replay_offset(child), 14294)

    def test_threshold_credits_do_not_immediately_complete_level(self):
        rows = turnback.reference(turnback.WEST_THRESHOLD)
        at = lambda tick, phase: rows[tick-entry.FIRST][phase]
        self.assertEqual([(t,at(t,'present')['destroyed'],at(t,'post_update')['destroyed'])
                          for t in range(15000,15265) if at(t,'present')['destroyed']<643<=at(t,'post_update')['destroyed']],
                         [(15242,635,645)])
        self.assertEqual(at(15250,'post_update')['destroyed'],662)
        for tick in range(15001,15265):
            for phase in ('present','post_update'):
                s=at(tick,phase)
                self.assertEqual((s['collected'],s['health']), (7,8))
                self.assertEqual(s['threshold_gate']['original_flags'],[0,int(tick>=15263)])
        self.assertEqual(at(15242,'post_update')['threshold_gate']['hud'],[7,64,64])
        self.assertEqual(at(15263,'present')['threshold_gate']['hud'],[7,67,67])

    def test_threshold_hud_and_flow_reject_false_clear(self):
        gate = dict(hud=[7,67,67],collapse=1,original_flags=[0,1])
        state = dict(hud=[7,67,67],collapse=[[]],progress=[7,662,8,65],flow=[0]*8)
        turnback.check_threshold_state(state,gate,15264,'present')
        for change in (dict(hud=[7,64,67]),dict(hud=[7,67,64]),dict(collapse=[]),
                       dict(progress=[7,662,7,65]),dict(progress=[7,662,8,67]),
                       dict(flow=[0,0,0,1,0]),dict(flow=[0,0,0,0,1])):
            with self.subTest(change=change), self.assertRaisesRegex(entry.fidelity.EvidenceError,'threshold HUD'):
                turnback.check_threshold_state(dict(state,**change),gate,15264,'present')

    def test_dos_threshold_gate_uses_independent_cache_and_flag_bytes(self):
        ds=bytearray(65536)
        struct.pack_into('<H',ds,0x2086,8)
        struct.pack_into('<H',ds,0x208a,7)
        struct.pack_into('<H',ds,0x2080,25)
        ds[0x79b3],ds[0x79b5],ds[0x79b6]=65,67,64
        ds[0x79c6]=1
        self.assertEqual(turnback.threshold_gate(ds),
                         dict(hud=[7,64,67],collapse=25,original_flags=[0,1]))
        for at in (0x2086,0x79b3):
            bad=ds.copy()
            bad[at]^=1
            with self.assertRaisesRegex(entry.fidelity.EvidenceError,'gate settings'):
                turnback.threshold_gate(bad)

    def test_fallen_queue_window_matches_registered_replay(self):
        q = turnback.queues
        self.assertEqual((q.FIRST, q.LAST), (entry.FIRST + turnback.replay_offset(turnback.FALLEN),
                                            entry.FIRST + turnback.FALLEN.tail_last - 1))
        raw = q.read_reference(entry.FIXTURE)
        self.assertEqual(len(raw), 970 * 32)
        for bad in (raw[:-1], raw + b'!', raw[32:64] + raw[:32] + raw[64:]):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root/'fallen-queues.bin.gz').write_bytes(gzip.compress(bad))
                with self.assertRaisesRegex(entry.fidelity.EvidenceError, 'queue fixture'):
                    q.read_reference(root)

    def test_fallen_live_queue_packing_and_negative_controls(self):
        q = turnback.queues
        ds = bytearray(65536)
        struct.pack_into('<HH', ds, 0x207e, 201, 2)
        ds[0x292b:0x292b+22] = bytes.fromhex('3412dcfe8102fd04050607' + '00'*11)
        ds[0x6620:0x6620+30] = bytes.fromhex('34127856bc9a80fffe033412040506' + '00'*15)
        state = dict(debris=[[0x1234,0xfedc,-127,2,-3,4,5,6,7], [0]*9],
                     collapse=[[0,0,0x1234,0x5678,0,0x9abc,128,255,-2,3,4,5,0x1234,6,0], [0]*15])
        tick, phase = q.FIRST, 'present'
        reference = q.original_digest(tick, phase, ds)
        q.check(state, tick, phase, reference)
        for key in state:
            for rows in (state[key][::-1], state[key][:1], state[key]+[state[key][0]]):
                with self.subTest(key=key), self.assertRaisesRegex(entry.fidelity.EvidenceError, 'records differ'):
                    q.check(dict(state, **{key:rows}), tick, phase, reference)
        for base, length in ((0x292b,22), (0x6620,30)):
            for offset in range(base, base+length):
                changed = ds.copy()
                changed[offset] ^= 0x80
                with self.subTest(offset=offset), self.assertRaisesRegex(entry.fidelity.EvidenceError, 'records differ'):
                    q.check(state, tick, phase, q.original_digest(tick, phase, changed))
            ds[base+length] ^= 0xff  # First inactive slot must not be included.
        self.assertEqual(reference, q.original_digest(tick, phase, ds))
        for t, ph in ((tick+1, phase), (tick, 'post_update')):
            self.assertNotEqual(reference, q.original_digest(t, ph, ds))
        for bound, count in ((198,0), (1601,0), (199,251)):
            struct.pack_into('<HH', ds, 0x207e, bound, count)
            with self.assertRaisesRegex(entry.fidelity.EvidenceError, 'live record count'):
                q.original_digest(tick, phase, ds)

    def test_fallen_reuses_west_only_through_first_differing_input(self):
        fallen = turnback.FALLEN
        self.assertEqual(entry.fidelity.sha256(entry.FIXTURE/'fallen.route'), fallen.route_sha)
        settings, inputs = entry.fidelity.read_route(entry.FIXTURE/'fallen.route')
        old_settings, old = entry.fidelity.read_route(entry.FIXTURE/'west.route')
        self.assertEqual(settings, dict(old_settings, ticks=14360))
        self.assertEqual(min(t for t in inputs.keys() | old.keys() if inputs.get(t) != old.get(t)),13876)
        rows = turnback.reference(fallen)
        self.assertEqual(rows[:1606], turnback.reference(turnback.WEST)[:1606])
        self.assertEqual((len(rows), turnback.replay_offset(fallen)), (2090,1605))
        awards = [(r['index']+12270,r['present']['collected'],r['post_update']['collected'])
                  for r in rows[1606:] if r['present']['collected'] != r['post_update']['collected']]
        self.assertEqual(awards, [(14346,7,8)])
        pickup = rows[14346-entry.FIRST]
        self.assertEqual([(pickup[phase]['health'], pickup[phase]['score']) for phase in ('present','post_update')],
                         [(3,75390),(3,75890)])
        self.assertEqual([rows[-1]['post_update'][k] for k in ('collected','destroyed','health','score')],
                         [8,234,3,79090])

    def test_fallen_requires_moving_object_and_collapse(self):
        before = bytearray(110*62)
        top, middle, bottom = (slice(y*110+34, y*110+42) for y in (44,45,46))
        before[top] = bytes((0,2,3,3,3,3,3,3))
        before[middle] = bytes((80,3,3,4,4,4,4,5))
        before[54*110+37:54*110+39] = bytes((118,107))
        after = before.copy()
        after[top], after[middle], after[bottom] = bytes(8), before[top], before[middle]
        after[54*110+37:54*110+39] = bytes((119,0))
        turnback.check_fallen_pickup(before,after)
        for i in (0,44*110+35,45*110+37,46*110+34,54*110+37,54*110+38):
            bad = after.copy()
            bad[i] ^= 1
            with self.assertRaises(entry.fidelity.EvidenceError):
                turnback.check_fallen_pickup(before,bad)
        with self.assertRaises(entry.fidelity.EvidenceError):
            turnback.check_object_cell(before,(38,48))

    def test_west_reuses_only_verified_lower_prefix(self):
        source = entry.FIXTURE / 'west.route'
        self.assertEqual(entry.fidelity.sha256(source), turnback.WEST.route_sha)
        settings, inputs = entry.fidelity.read_route(source)
        old_settings, old = entry.fidelity.read_route(entry.FIXTURE / 'lower.route')
        self.assertEqual(settings, dict(old_settings, ticks=13896))
        self.assertEqual({t:v for t,v in inputs.items() if t<=13681}, {t:v for t,v in old.items() if t<=13681})
        self.assertNotEqual(inputs.get(13682), old.get(13682))
        rows = turnback.reference(turnback.WEST)
        self.assertEqual(rows[:1411], turnback.reference(turnback.LOWER)[:1411])
        offset = turnback.replay_offset(turnback.WEST)
        self.assertEqual((len(rows), offset), (1626, 690))
        self.assertEqual((entry.FIRST + offset, entry.FIRST + len(rows) - 1),
                         (turnback.flight.WEST.first, turnback.flight.WEST.last))
        self.assertEqual([entry.FIRST+i for i,r in enumerate(rows) if i >= offset and
                          r['present']['collected'] != r['post_update']['collected']], [13677, 13875])
        awards = [(entry.FIRST+i,r['present']['collected'],r['post_update']['collected'])
                  for i,r in enumerate(rows) if i>=1411 and r['present']['collected']!=r['post_update']['collected']]
        self.assertEqual(awards, [(13875,6,7)])
        pickup = rows[13875-entry.FIRST]
        self.assertEqual([pickup[ph]['score'] for ph in ('present','post_update')], [69340,69840])
        self.assertEqual([rows[-1]['post_update'][k] for k in ('collected','destroyed','health','score')], [7,154,8,70640])

    def test_west_requires_the_western_cell(self):
        before = bytearray(110*62)
        before[48*110+29] = 107
        after = bytearray(len(before))
        turnback.check_lower_tiles(before,after,cell=(29,48))
        with self.assertRaises(entry.fidelity.EvidenceError):
            turnback.check_lower_tiles(before,after,cell=(56,45))
        after[48*110+38] = 107
        with self.assertRaises(entry.fidelity.EvidenceError):
            turnback.check_lower_tiles(before,after,cell=(29,48))

    def test_lower_pickup_forks_before_demolition(self):
        source = entry.FIXTURE / 'lower.route'
        self.assertEqual(entry.fidelity.sha256(source), turnback.LOWER.route_sha)
        settings, inputs = entry.fidelity.read_route(source)
        old_settings, old = entry.fidelity.read_route(entry.FIXTURE / 'east.route')
        self.assertEqual(settings, dict(old_settings, ticks=13704))
        self.assertEqual({t:v for t,v in inputs.items() if t<=12961},
                         {t:v for t,v in old.items() if t<=12961})
        self.assertNotEqual(inputs.get(12962), old.get(12962))
        rows = turnback.reference(turnback.LOWER)
        self.assertEqual((len(rows), turnback.replay_offset(turnback.LOWER)), (1434, 690))
        self.assertEqual(rows[:691], turnback.reference(turnback.EAST)[:691])
        awards = [(entry.FIRST+i,r['present']['collected'],r['post_update']['collected'])
                  for i,r in enumerate(rows) if i>=691 and r['present']['collected']!=r['post_update']['collected']]
        self.assertEqual(awards, [(13677,5,6)])
        award = rows[13677-entry.FIRST]
        self.assertEqual([award[ph]['score'] for ph in ('present','post_update')], [67840,68340])
        final = rows[-1]['post_update']
        self.assertEqual([final[k] for k in ('collected','destroyed','health','score')], [6,154,8,68540])
        self.assertEqual(final['inventory'][:2], [199,2])

    def test_lower_pickup_rejects_moved_or_unrelated_cells(self):
        before = bytearray(110*62)
        pos = 45*110+56
        before[pos] = 107
        after = bytearray(len(before))
        turnback.check_lower_tiles(before,after)
        for a,b in [(after,after),(before,before),(before,before[:-1]),(after,before)]:
            with self.assertRaises(entry.fidelity.EvidenceError):
                turnback.check_lower_tiles(a,b)
        after[pos+1] = 107
        with self.assertRaisesRegex(entry.fidelity.EvidenceError,'lower pickup tile changes'):
            turnback.check_lower_tiles(before,after)

    def test_demolition_route_and_boundaries(self):
        source = entry.FIXTURE / 'demolition.route'
        self.assertEqual(entry.fidelity.sha256(source), turnback.DEMOLITION.route_sha)
        settings, inputs = entry.fidelity.read_route(source)
        old_settings, old = entry.fidelity.read_route(entry.FIXTURE / 'east.route')
        self.assertEqual(settings, dict(old_settings, ticks=13488))
        self.assertEqual({t:v for t,v in inputs.items() if t<=13072}, old)
        rows = turnback.reference(turnback.DEMOLITION)
        self.assertEqual((len(rows), turnback.replay_offset(turnback.DEMOLITION)), (1218, 513))
        self.assertEqual(rows[:802], turnback.reference(turnback.EAST))
        self.assertEqual([(entry.FIRST+i,r['present']['destroyed'],r['post_update']['destroyed'])
                          for i,r in enumerate(rows) if i>=802 and r['present']['destroyed']!=r['post_update']['destroyed']],
                         turnback.demolition.CHANGES)
        self.assertEqual([rows[-1]['post_update'][k] for k in ('collected','destroyed','health','score')], [5,146,8,67840])

    def test_demolition_distinguishes_flagged_and_removed_cells(self):
        mod = turnback.demolition
        tiles = bytearray(mod.WIDTH*mod.HEIGHT)
        for x,y in ((56,45),(29,48),(38,48)):
            tiles[y*mod.WIDTH+x] = 107
        words = bytearray(len(tiles)*2)
        keys = [28]*9+[36]*7+[42]*14+[43]*18+[45]*2+[55]*9+[56]*10
        for i,k in enumerate(keys):
            struct.pack_into('<H',words,i*2,k)
        after = bytearray(len(words))
        struct.pack_into('<H',words,200,5)
        struct.pack_into('<H',after,200,0x8005)
        start = dict(tiles=tiles,words=words)
        mod.check_planes(start,dict(tiles=tiles,words=after))
        for changed, msg in [(35*mod.WIDTH+42,'floor cross-section'),(45*mod.WIDTH+56,'remaining objectives')]:
            altered = tiles.copy()
            altered[changed] ^= 1
            with self.assertRaisesRegex(entry.fidelity.EvidenceError,msg):
                mod.check_planes(start,dict(tiles=altered,words=after))
        struct.pack_into('<H',after,0,0x801c)
        with self.assertRaisesRegex(entry.fidelity.EvidenceError,'physical group loss'):
            mod.check_planes(start,dict(tiles=tiles,words=after))

    def test_demolition_plane_archive_is_bounded_and_exact(self):
        raw = bytes(6820)
        packed = zlib.compress(raw)
        digest = hashlib.sha256(raw).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'plane.z'
            path.write_bytes(packed)
            self.assertEqual(turnback.demolition.original_plane(path,len(raw),digest),raw)
            for bad in (b'not zlib', packed[:-1], packed+b'x', packed+packed, zlib.compress(raw+b'x'),
                        zlib.compress(b'1'+raw[1:]), bytes(len(raw)+129)):
                path.write_bytes(bad)
                with self.assertRaises(entry.fidelity.EvidenceError):
                    turnback.demolition.original_plane(path,len(raw),digest)

    def test_eastern_fork(self):
        source = entry.FIXTURE / 'east.route'
        self.assertEqual(entry.fidelity.sha256(source), turnback.EAST.route_sha)
        settings, inputs = entry.fidelity.read_route(source)
        old_settings, old = entry.fidelity.read_route(entry.FIXTURE / 'descent.route')
        self.assertEqual(settings, dict(old_settings, ticks=13072))
        self.assertEqual({t:v for t,v in inputs.items() if t<=12784},
                         {t:v for t,v in old.items() if t<=12784})
        self.assertNotEqual(inputs.get(12785), old.get(12785))
        rows = turnback.reference(turnback.EAST)
        self.assertEqual(len(rows), 802)
        self.assertEqual(rows[:514], turnback.reference(turnback.DESCENT)[:514])
        self.assertEqual(turnback.replay_offset(turnback.EAST), 513)
        pickup = rows[12960-entry.FIRST]
        self.assertEqual([(pickup[p]['collected'], pickup[p]['score']) for p in ('present','post_update')],
                         [(4,65740), (5,66240)])
        self.assertEqual([rows[-1]['post_update'][k] for k in ('collected','destroyed','health')], [5,77,8])
        raw = gzip.decompress((entry.FIXTURE / 'east.json.gz').read_bytes())
        with self.assertRaisesRegex(entry.fidelity.EvidenceError, 'tail fingerprint'):
            turnback.validate(raw[:-1], turnback.EAST)

    def test_eastern_pickup_and_remote_tile_move_are_both_required(self):
        before = bytearray(110*62)
        a, b, pickup = (28*110+x for x in (24,25,63))
        before[a], before[pickup] = 71, 107
        after = bytearray(before)
        after[a], after[b], after[pickup] = 0, 71, 0
        turnback.check_east_tiles(before, after)
        for index in (a, b, pickup, pickup+1):
            changed = after.copy()
            changed[index] ^= 1
            with self.subTest(index=index), self.assertRaisesRegex(entry.fidelity.EvidenceError, 'tile changes'):
                turnback.check_east_tiles(before, changed)

    def test_descent_route_preserves_turnback(self):
        source = entry.FIXTURE / 'descent.route'
        self.assertEqual(entry.fidelity.sha256(source), turnback.DESCENT.route_sha)
        settings, inputs = entry.fidelity.read_route(source)
        old_settings, old = entry.fidelity.read_route(entry.FIXTURE / 'turnback.route')
        self.assertEqual(settings, dict(old_settings, ticks=12936))
        self.assertEqual({t: v for t, v in inputs.items() if t <= entry.PICKUP_LAST}, old)

    def test_descent_drop_countdown_and_pickups(self):
        rows = turnback.reference(turnback.DESCENT)
        self.assertEqual(len(rows), 666)
        self.assertEqual(rows[:238], turnback.reference())
        at = lambda tick, phase: rows[tick-entry.FIRST][phase]
        for tick in (12711, 12726):
            self.assertEqual(at(tick, 'present')['drop_ticks'], 0)
            self.assertEqual([at(tick+i, 'post_update')['drop_ticks'] for i in range(4)], [3, 2, 1, 0])
        self.assertEqual([at(12721, phase)['idle_ticks'] for phase in ('present', 'post_update')], [255, 0])
        awards = [(entry.FIRST+i, r['present']['score'], r['post_update']['score'])
                  for i, r in enumerate(rows) if r['present']['collected'] != r['post_update']['collected']]
        self.assertEqual(awards, [(12326, 57740, 58240), (12416, 58840, 59340),
                                  (12726, 59540, 60040), (12783, 60140, 60640)])
        self.assertEqual([at(12936, 'post_update')[k] for k in ('collected', 'destroyed', 'health')], [4, 77, 16])

    def test_motion_fields_must_exist_and_match(self):
        state = {'players': [{'sprite': [0, 0, 248, 3, 0]}]}
        for fields in ({'idle_ticks': 247, 'drop_ticks': 3}, {'idle_ticks': 248, 'drop_ticks': 2},
                       {'drop_ticks': 3}, {'idle_ticks': 248}):
            with self.subTest(fields=fields), self.assertRaisesRegex(entry.fidelity.EvidenceError, 'idle/drop counters'):
                turnback.check_descent_state(state, dict(tick=12726, phase='post_update', projection=fields))

    def test_descent_rejects_altered_reference_and_snapshot_archive(self):
        segment = turnback.DESCENT
        raw = gzip.decompress((entry.FIXTURE / 'descent.json.gz').read_bytes())
        for altered in (raw[:-1], raw + b' ', bytes([raw[0] ^ 1]) + raw[1:]):
            with self.assertRaisesRegex(entry.fidelity.EvidenceError, 'tail fingerprint'):
                turnback.validate(altered, segment)
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp)
            (source / 'private-level5-entry.zip').write_bytes(b'wrong archive')
            with self.assertRaisesRegex(entry.fidelity.EvidenceError, 'snapshot archive differs'):
                turnback.add_motion_bytes(source, [], segment.ds_sha)

    def test_input_fork(self):
        source = entry.FIXTURE / 'turnback.route'
        self.assertEqual(entry.fidelity.sha256(source), turnback.ROUTE_SHA)
        settings, inputs = entry.fidelity.read_route(source)
        old_settings, old = entry.fidelity.read_route(entry.FIXTURE / 'first-objective.route')
        self.assertEqual(settings, old_settings)
        self.assertEqual({t:v for t,v in inputs.items() if t<12292}, {t:v for t,v in old.items() if t<12292})
        self.assertEqual(inputs[12292], [dict(action='down', key=k) for k in ('z','m')])
        self.assertEqual(inputs[12328], [dict(action='down', key='x')])

    def test_original_objective_awards(self):
        rows = turnback.reference()
        self.assertEqual(len(rows), 238)
        changes = [(entry.FIRST+i,r['present']['score'],r['post_update']['score'],r['post_update']['collected'])
                   for i,r in enumerate(rows) if r['present']['collected'] != r['post_update']['collected']]
        self.assertEqual(changes, [(12326,57740,58240,1),(12416,58840,59340,2)])
        self.assertEqual([rows[-1]['post_update'][k] for k in ('health','destroyed','score')], [16,18,59540])
        self.assertNotEqual(rows[turnback.COMMON], entry.pickup_tail()[turnback.COMMON-8])

    def test_rejects_altered_expected_and_unrelated_capture(self):
        raw = gzip.decompress((entry.FIXTURE / 'turnback.json.gz').read_bytes())
        for altered in (raw[:-1],raw+b' ',bytes([raw[0]^1])+raw[1:]):
            with self.assertRaisesRegex(entry.fidelity.EvidenceError, 'tail fingerprint'):
                turnback.validate(altered)
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            (p/'capture.json').write_bytes(b'{}')
            with self.assertRaisesRegex(entry.fidelity.EvidenceError, 'closed turnback DOS artifact'):
                turnback.export(p,p/'invalid.gz')
            self.assertFalse((p/'invalid.gz').exists())


if __name__ == '__main__':
    unittest.main()
