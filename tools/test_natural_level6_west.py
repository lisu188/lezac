import copy
import unittest

import natural_level6_west as west


class WesternLevel6Tests(unittest.TestCase):
    def test_original_and_input_continue_previous_window(self):
        entry = west.entry
        ref = entry.original()
        rows, markers = west.original(ref)
        self.assertEqual(len(rows), 458)
        self.assertEqual(rows[0], entry.pickup_rows(ref['entry'][-1])[-1])
        self.assertEqual(entry.fidelity.sha256(west.ROUTE), west.ROUTE_SHA)
        base, events = entry.fidelity.read_route(entry.FIXTURE / 'first-objective.route')
        settings, extended = entry.fidelity.read_route(west.ROUTE)
        self.assertEqual(settings, dict(base, ticks=west.LAST))
        self.assertEqual({t:v for t,v in extended.items() if t<west.FIRST}, events)
        launch = rows[16803-west.FIRST]
        self.assertEqual([launch[ph]['velocity'][1] for ph in west.PHASES], [1456, -2000])
        self.assertEqual(set(markers), {f'{t}:present' for t in range(16804,16813)} |
                         {f'{t}:post_update' for t in range(16803,16812)})
        self.assertEqual(rows[-1]['post_update']['collected'], 4)

    def test_marker_birth_motion_and_retirement(self):
        _, markers = west.original(west.entry.original())
        first = markers['16803:post_update']
        self.assertEqual(first[0]['state'], [467,445,0,0,0,-200,5,91,11,5])
        for key in ('state','animation'):
            for i in range(len(first[0][key])):
                altered = copy.deepcopy(first)
                altered[0][key][i] += 1
                with self.subTest(key=key,index=i), self.assertRaises(west.entry.fidelity.EvidenceError):
                    west.check_west({'markers':altered},16803,'post_update',markers)
        for t,ph in ((16803,'present'),(16812,'post_update')):
            with self.assertRaises(west.entry.fidelity.EvidenceError):
                west.check_west({'markers':first},t,ph,markers)
        with self.assertRaises(west.entry.fidelity.EvidenceError):
            west.check_west({'markers':[]},16803,'post_update',markers)

    def test_pickups_must_change_at_the_recorded_cell_and_phase(self):
        for t,(x,y) in west.PICKUPS.items():
            buf = bytearray(180*64)
            for phase,tile in (('present',111),('post_update',0)):
                buf[y*180+x] = tile
                west.check_west(dict(tiles_hex=buf.hex(),markers=[]),t,phase,{})
                for bad in (114, 0 if tile else 111):
                    buf[y*180+x] = bad
                    with self.assertRaises(west.entry.fidelity.EvidenceError):
                        west.check_west(dict(tiles_hex=buf.hex(),markers=[]),t,phase,{})


if __name__ == '__main__':
    unittest.main()
