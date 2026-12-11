"""Controls for the original-backed fifth clear and natural sixth-level entry."""
import copy
import unittest

import natural_level5_turnback as prior
import natural_level6_entry as new


class NaturalLevel6Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = new.original()

    def test_pinned_input_is_an_extension(self):
        gate = new.FIXTURE / 'gate.route'
        route = new.FIXTURE / 'entry.route'
        self.assertEqual(new.fidelity.sha256(gate), self.ref['gate_route'])
        self.assertEqual(new.fidelity.sha256(route), new.ROUTE_SHA)
        g, e = new.fidelity.read_route(gate), new.fidelity.read_route(route)
        self.assertEqual(g[0], dict(e[0], ticks=new.GATE_LAST))
        self.assertEqual(g[1], {t:v for t,v in e[1].items() if t < new.GATE_LAST})
        self.assertEqual([(t, v[0]['action'], v[0]['key']) for t,v in e[1].items() if t >= new.GATE_LAST],
                         [(16370, 'down', 'return'), (16371, 'up', 'return'),
                          (16500, 'down', 'return'), (16501, 'up', 'return')])
        parent = prior.entry.FIXTURE / 'eastern-eighth.route'
        prefix = lambda ev: {t:v for t,v in ev.items() if t < new.GATE_FIRST}
        self.assertEqual(prefix(g[1]), prefix(new.fidelity.read_route(parent)[1]))

    def test_original_overlap_and_reels(self):
        old = next(r for r in prior.read_tail(prior.EASTERN_EIGHTH) if r['index']+12270 == new.GATE_FIRST)
        now = self.ref['gate'][0]
        self.assertEqual(old['rgb'], now['rgb'])
        for phase in ('present', 'post_update'):
            a, b = old[phase], now[phase]
            for k in ('frame','rng','xy','velocity','fraction','health','inventory','score','collected','destroyed','tiles','words'):
                self.assertEqual(a[k], b[k], k)
            self.assertEqual([a['idle_ticks'],a['drop_ticks']], b['motion'])
            self.assertEqual(prior.hud_completion_oracle(prior.EASTERN_EIGHTH)(new.GATE_FIRST), b['flags'])
        seq = self.ref['fifth_reel']
        self.assertEqual([q['index'] for q in seq], list(range(58)))
        self.assertEqual(seq[-1]['phase'], 2)
        for a,b in zip(seq,seq[1:]):
            self.assertEqual((a['rng']*0x08088405 + 1) & 0xffffffff, b['rng'])

    def test_counters_latches_and_last_collapse_are_separate(self):
        rows = self.ref['gate']
        new.validate_rows(rows, new.GATE_FIRST, new.GATE_LAST)
        for t,ph,k,value in ((15572,'post_update','destroyed',640), (15572,'post_update','health',0),
                              (15572,'present','flags',[1,1]), (15593,'present','flags',[1,0]),
                              (15593,'post_update','collapse',0), (15770,'post_update','collapse',1)):
            with self.subTest(t=t,phase=ph,field=k):
                bad = list(rows)
                i = t-new.GATE_FIRST
                bad[i] = copy.deepcopy(bad[i])
                bad[i][ph][k] = value
                with self.assertRaises(new.fidelity.EvidenceError):
                    new.validate_rows(bad,new.GATE_FIRST,new.GATE_LAST)

    def test_menu_pause_intro_and_premature_results_are_not_playable(self):
        state = dict(flow=[0]*8, intro=[0]*4, outro=[0]*10)
        new.check_flow(state, new.ENTRY_FIRST, 'present')
        for key, index in (('flow', 0), ('flow', 2), ('flow', 3), ('flow', 4), ('intro', 0), ('outro', 0)):
            with self.subTest(key=key,index=index):
                bad = copy.deepcopy(state)
                bad[key][index] = 1
                with self.assertRaises(new.fidelity.EvidenceError):
                    new.check_flow(bad,new.ENTRY_FIRST,'present')
        state['flow'][4] = 1
        state['outro'][0] = 645359
        new.check_flow(state,new.GATE_LAST,'post_update')
        with self.assertRaises(new.fidelity.EvidenceError):
            new.check_flow(state,new.GATE_LAST,'present')

    def test_contiguous_playable_level6_states(self):
        rows = self.ref['entry']
        new.validate_rows(rows,new.ENTRY_FIRST,new.ENTRY_LAST)
        for bad in (rows[1:], rows[:-1], [rows[1],rows[0],*rows[2:]]):
            with self.assertRaises(new.fidelity.EvidenceError):
                new.validate_rows(bad,new.ENTRY_FIRST,new.ENTRY_LAST)

        for k,v in (('level',5),('width',110),('height',62)):
            bad = copy.deepcopy(rows)
            bad[0]['post_update'][k] = v
            with self.assertRaises(new.fidelity.EvidenceError):
                new.validate_rows(bad,new.ENTRY_FIRST,new.ENTRY_LAST)

    def test_first_pickup_route_overlap_and_awards(self):
        source = new.FIXTURE / 'first-objective.route'
        self.assertEqual(new.fidelity.sha256(source), new.PICKUP_ROUTE_SHA)
        settings, events = new.fidelity.read_route(source)
        base, earlier = new.fidelity.read_route(new.FIXTURE / 'entry.route')
        self.assertEqual(settings, dict(base, ticks=new.PICKUP_LAST))
        self.assertEqual({t:v for t,v in events.items() if t < new.ENTRY_LAST}, earlier)
        rows = new.pickup_rows(self.ref['entry'][-1])
        self.assertEqual(rows[0], self.ref['entry'][-1])
        self.assertEqual((len(rows), rows[-1]['post_update']['collected'], rows[-1]['post_update']['health']),
                         (122, 1, 6))
        with self.assertRaises(new.fidelity.EvidenceError):
            new.window_input(self.ref, True, True)

    def test_ladder_changes_only_on_trigger_consumption(self):
        for tick in (16588, 16589):
            for phase in ('present', 'post_update'):
                buf = bytearray(180 * 64)
                expected = (97, 96) if (tick, phase) == (16589, 'post_update') else (37, 38)
                buf[180*53+142], buf[180*54+142] = expected
                new.check_trigger_cells(buf, tick, phase)
                other = (37, 38) if expected == (97, 96) else (97, 96)
                for i, correct, wrong in zip((180*53+142, 180*54+142), expected, other):
                    with self.subTest(tick=tick, phase=phase, index=i):
                        buf[i] = wrong
                        with self.assertRaises(new.fidelity.EvidenceError):
                            new.check_trigger_cells(buf, tick, phase)
                        buf[i] = correct
                buf[180*53+142], buf[180*54+142] = other
                with self.assertRaises(new.fidelity.EvidenceError):
                    new.check_trigger_cells(buf, tick, phase)

    def test_score_only_and_objective_tile_are_not_interchangeable(self):
        for t,(x,y,tile) in new.PICKUP_CELLS.items():
            buf = bytearray(180*64)
            at = y*180+x
            buf[at] = tile
            new.check_pickup_cell(buf,t,'present')
            with self.assertRaises(new.fidelity.EvidenceError):
                new.check_pickup_cell(buf,t,'post_update')
            buf[at] = 111 if tile == 114 else 114
            with self.assertRaises(new.fidelity.EvidenceError):
                new.check_pickup_cell(buf,t,'present')
            buf[at], buf[at-1] = 0, tile
            with self.assertRaises(new.fidelity.EvidenceError):
                new.check_pickup_cell(buf,t,'present')
            new.check_pickup_cell(buf,t,'post_update')


if __name__ == '__main__':
    unittest.main()
