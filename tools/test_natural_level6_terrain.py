import copy
import json
from pathlib import Path
import tempfile
import unittest

import campaign_actor_backing as backing
from level1_fidelity import EvidenceError, fnv1a64, read_route, sha256
import natural_level6_terrain as terrain
from natural_route_window import check_raster_work


class TerrainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = terrain.entry.original()
        cls.rows, cls.actors = terrain.original(cls.ref)

    def test_campaign_raster_work(self):
        work = dict(dispatches=252263, words=49312, credits=301263)
        check_raster_work(work, terrain.FIRST)
        invalid = [None, [], {}, dict(work, extra=0)]
        for field in work:
            invalid.append({k: v for k, v in work.items() if k != field})
            invalid.extend({**work, field: bad} for bad in (True, '1', 1.0, -1, 0, 2**32))
        for bad in invalid:
            with self.subTest(work=bad), self.assertRaises(EvidenceError):
                check_raster_work(bad, terrain.FIRST)

    def test_route_continuity_and_phase_coverage(self):
        self.assertEqual(sha256(terrain.ROUTE), terrain.ROUTE_SHA)
        old, prefix = read_route(terrain.upper.ROUTE)
        new, events = read_route(terrain.ROUTE, campaign_start=terrain.FIRST)
        self.assertEqual(new, dict(old, ticks=terrain.LAST))
        self.assertEqual({k:v for k,v in events.items() if k < terrain.FIRST}, prefix)
        self.assertEqual(self.rows[0], terrain.upper.original(self.ref)[0][-1])
        self.assertEqual(len(self.rows), 1036)
        self.assertEqual(len(self.actors), len(self.rows))
        for pair in self.actors:
            self.assertEqual(len(pair), 2)
            for phase in pair:
                self.assertEqual(len(phase), 2)
                for digest in phase:
                    self.assertRegex(digest, r'^[0-9a-f]{64}$')

    def test_wrong_credit_and_refresh_boundaries(self):
        for tick, phase, key, wrong in (
            (18314,'present','destroyed',5), (18314,'post_update','destroyed',0),
            (18392,'post_update','hud',[8,2,2]), (18393,'present','hud',[8,0,0]),
            (19232,'post_update','hud',[8,9,9]), (19232,'present','flags',[1,1]),
            (19232,'post_update','destroyed',262), (19232,'post_update','health',0),
        ):
            with self.subTest(tick=tick, phase=phase, key=key):
                rows = self.rows.copy()
                i = tick - terrain.FIRST
                rows[i] = {**rows[i], phase: {**rows[i][phase], key:wrong}}
                with self.assertRaises(EvidenceError):
                    terrain.validate_progress(rows)
        with self.assertRaises(EvidenceError):
            terrain.validate_progress(self.rows[:-1])

    def test_retreat_continues_the_same_input_and_physical_storage(self):
        window = terrain.RETREAT
        self.assertEqual(sha256(window.route), window.route_sha)
        old, prefix = read_route(terrain.ROUTE)
        settings, events = read_route(window.route, campaign_start=window.first)
        self.assertEqual(settings, dict(old,ticks=window.last))
        self.assertEqual({t:v for t,v in events.items() if t<window.first},prefix)
        rows, actors = terrain.original(self.ref,window)
        self.assertEqual((rows[0],actors[0]),(self.rows[-1],self.actors[-1]))
        self.assertEqual(len(rows),411)
        self.assertEqual(len(actors),411)
        self.assertEqual(actors[19342-window.first][1][0],
                         'aed3a07ac908692ad906300b2345c1d7dadc24bf3c92d356d58ce5234abf43d1')
        self.assertEqual(rows[-1]['post_update']['destroyed'],500)
        for t,ph,key,value in ((19307,'present','destroyed',279),(19307,'post_update','destroyed',263),
                               (19642,'present','hud',[8,18,18]),(19642,'post_update','flags',[1,1])):
            changed = rows.copy()
            i = t-window.first
            changed[i] = {**rows[i],ph:{**rows[i][ph],key:value}}
            with self.assertRaises(EvidenceError):
                terrain.validate_progress(changed,window)

    def test_frontier_extends_retreat_past_the_legacy_route_limit(self):
        window = terrain.FRONTIER
        self.assertEqual(sha256(window.route), window.route_sha)
        with self.assertRaises(EvidenceError):
            read_route(window.route)
        old, prefix = read_route(terrain.RETREAT.route)
        settings, events = read_route(window.route, campaign_start=window.first)
        self.assertEqual(settings, dict(old, ticks=20500))
        self.assertEqual({t:v for t,v in events.items() if t<window.first}, prefix)
        previous, backing = terrain.original(self.ref, terrain.RETREAT)
        rows, actors = terrain.original(self.ref, window)
        self.assertEqual((rows[0], actors[0]), (previous[-1], backing[-1]))
        self.assertEqual((len(rows), len(actors)), (859, 859))
        self.assertEqual(rows[-1]['post_update']['destroyed'], 504)
        for t,ph,key,value in (
            (19652,'post_update','hud',[8,18,18]), (19653,'present','hud',[8,17,17]),
            (19839,'present','destroyed',504), (19839,'post_update','destroyed',500),
            (20001,'present','collected',7), (20500,'post_update','flags',[1,1]),
        ):
            with self.subTest(tick=t, phase=ph, key=key):
                changed = rows.copy()
                i = t-window.first
                changed[i] = {**rows[i],ph:{**rows[i][ph],key:value}}
                with self.assertRaises(EvidenceError):
                    terrain.validate_progress(changed,window)

    def test_western_shaft_branches_at_retreat_and_preserves_damage_timing(self):
        window = terrain.WESTERN_SHAFT
        self.assertEqual(sha256(window.route), window.route_sha)
        old, prefix = read_route(terrain.RETREAT.route)
        settings, events = read_route(window.route, campaign_start=window.first)
        self.assertEqual(settings, dict(old, ticks=21500))
        self.assertEqual({t:v for t,v in events.items() if t<window.first}, prefix)
        _, alternate = read_route(terrain.FRONTIER.route, campaign_start=window.first)
        self.assertNotEqual(events[window.first], alternate[window.first])
        previous, backing = terrain.original(self.ref, terrain.RETREAT)
        rows, actors = terrain.original(self.ref, window)
        self.assertEqual((rows[0], actors[0]), (previous[-1], backing[-1]))
        self.assertEqual((len(rows), len(actors)), (1859, 1859))
        final = rows[-1]['post_update']
        self.assertEqual((final['collected'], final['destroyed'], final['health']), (8, 733, 4))
        for t,ph,key,value in (
            (19792,'present','health',5), (19792,'post_update','health',6),
            (19793,'present','health',4), (19793,'post_update','health',5),
            (19839,'post_update','destroyed',504), (20252,'post_update','hud',[8,20,20]),
            (20253,'present','hud',[8,18,18]), (20596,'present','destroyed',733),
            (20596,'post_update','destroyed',724), (21500,'post_update','health',6),
            (21500,'present','flags',[1,1]), (21500,'post_update','collected',7),
        ):
            with self.subTest(tick=t, phase=ph, key=key):
                changed = rows.copy()
                i = t-window.first
                changed[i] = {**rows[i],ph:{**rows[i][ph],key:value}}
                with self.assertRaises(EvidenceError):
                    terrain.validate_progress(changed,window)

    def test_storage_layout_uses_all_bytes_in_physical_order(self):
        ds = bytes((i*71 + i//251) % 256 for i in range(65536))
        body = (ds[0x1b88:0x1bae]+ds[0x1bae:0x2048]+ds[0xc21e:0xc326]+ds[0x79ea:0x7a6a]
                +ds[0x208d:0x208e]+ds[0xc496:0xc497]+ds[0x2072:0x2074])
        self.assertEqual(len(body),1612)
        self.assertEqual(backing.original_backing(ds),body)
        with self.assertRaises(EvidenceError):
            backing.original_backing(ds[:-1])

    def test_sidecar_detects_edits_to_inactive_slots_and_typed_state(self):
        ds = bytearray(65536)
        ds[0x79a6] = 4
        pair = backing.original_pair(ds)
        expected = [[pair, pair]]
        state = dict(monsters=[], bombs=[], markers=[], rewards=[], transients=[], spawners=[[0,0,0]]*4)
        with tempfile.TemporaryDirectory() as tmp:
            case = Path(tmp)
            (case/'run').mkdir()
            (case/'route.txt').write_bytes(b'test route')
            header = dict(kind='header',schema='lezac.actor-storage.scout.v1',actor_storage_mode='production-owned',
                          legacy_actor_seed_adapter=False,candidate_only=True,original_fidelity_claim=False,
                          capture_from_tick=1,actor_layout=[31,38],visual_layout=[33,8],link_layout=[8,16],
                          separate_player1_layout=[1,38],reserved_player2_slot=0,inactive_tails_included=True,
                          visual_guard_included=True,route_fnv1a64=fnv1a64(b'test route'))
            footer = dict(kind='complete',candidate_only=True,original_fidelity_claim=False,retained_checkpoints=4)
            rows = [dict(kind='checkpoint',seq=i,tick=1,phase=p,state=state) for i,p in
                    enumerate(('input','present','after_nonplayers','post_update'))]
            records = [{**{k:v for k,v in row.items() if k != 'state'},
                        **{k+'_hex':'00'*n for k,n in backing.LAYOUT},
                        'orders':[], 'count':0, 'visual_count':0, 'success':0} for row in rows]

            def verify(raw, typed):
                (case/'run/actor_storage.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in raw), encoding='ascii')
                with backing.open_sidecar(case,1,1,expected) as check:
                    for row in typed:
                        check(row)

            original = [header,*records,footer]
            verify(original,rows)
            for key, wrong in [(k+'_hex','00'*(n-1)+'01') for k,n in backing.LAYOUT] + [
                ('success',256),('visual_count',1),('count',1),('orders',[1]),('seq',True),
                ('count',False),('phase','post_update'),('extra',1),
            ]:
                with self.subTest(key=key):
                    raw = copy.deepcopy(original)
                    raw[2][key] = wrong
                    with self.assertRaises(EvidenceError):
                        verify(raw,rows)
            for raw in (original[:-1], [*original,footer], [dict(header,legacy_actor_seed_adapter=0),*original[1:]],
                        [*original[:-1],dict(footer,retained_checkpoints=3)]):
                with self.assertRaises(EvidenceError):
                    verify(raw,rows)
            typed = copy.deepcopy(rows)
            typed[1]['state']['spawners'][0][0] = 1
            with self.assertRaises(EvidenceError):
                verify(original,typed)


if __name__ == '__main__':
    unittest.main()
