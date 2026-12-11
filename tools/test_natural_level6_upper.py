import unittest

import natural_level6_upper as upper
from level1_fidelity import EvidenceError


class UpperLevel6Tests(unittest.TestCase):
    def test_route_and_original_continue_the_western_window(self):
        west, entry = upper.west, upper.entry
        ref = entry.original()
        rows, markers, actors = upper.original(ref)
        self.assertEqual(len(rows), 1105)
        self.assertEqual(rows[0], west.original(ref)[0][-1])
        self.assertEqual(entry.fidelity.sha256(upper.ROUTE), upper.ROUTE_SHA)
        old, prefix = entry.fidelity.read_route(west.ROUTE)
        settings, events = entry.fidelity.read_route(upper.ROUTE)
        self.assertEqual(settings, dict(old,ticks=upper.LAST))
        self.assertEqual({t:v for t,v in events.items() if t<upper.FIRST}, prefix)
        self.assertEqual(set(markers), {f'{t}:present' for t in range(17778,17787)} |
                         {f'{t}:post_update' for t in range(17777,17786)})
        self.assertTrue(all(0 <= n <= 30 and len(h) == 64 for pair in actors for n,h in pair))
        self.assertGreater(sum(n for pair in actors for n,h in pair), 0)
        hit, next_frame = rows[18102-upper.FIRST:18104-upper.FIRST]
        self.assertEqual((hit['post_update']['flags'],next_frame['present']['flags']), ([0,0],[1,0]))
        self.assertEqual((hit['post_update']['collected'],hit['post_update']['score']), (8,101310))

    def test_monster_clears_the_remote_cell_during_update(self):
        tile, word = bytearray(180*64), bytearray(2*180*64)
        i = 50*180+67
        empty = [0,upper.monsters.digest([])]
        for ph,g,w in [('present',109,16505),('post_update',0,0)]:
            tile[i] = g
            word[2*i:2*i+2] = w.to_bytes(2,'little')
            s = dict(tiles_hex=tile.hex(),words_hex=word.hex(),markers=[],monsters=[])
            upper.check_upper(s,17265,ph,{},empty)
            for key,buf,pos in [('tiles_hex',tile,i),('words_hex',word,2*i)]:
                altered = buf.copy()
                altered[pos] ^= 1
                with self.assertRaises(EvidenceError):
                    upper.check_upper(dict(s,**{key:altered.hex()}),17265,ph,{},empty)

    def test_pickup_cell_phase_and_monster_count_digest(self):
        empty = upper.monsters.digest([])
        for t,(x,y) in upper.PICKUPS.items():
            buf = bytearray(180*64)
            for ph,tile in [('present',111),('post_update',0)]:
                buf[180*y+x] = tile
                s = dict(tiles_hex=buf.hex(),markers=[],monsters=[])
                upper.check_upper(s,t,ph,{},[0,empty])
                with self.assertRaises(EvidenceError):
                    upper.check_upper(s,t,ph,{},[1,empty])
                with self.assertRaises(EvidenceError):
                    upper.check_upper(s,t,ph,{},[0,'0'*64])
                buf[180*y+x] = 0 if tile else 111
                s['tiles_hex'] = buf.hex()
                with self.assertRaises(EvidenceError):
                    upper.check_upper(s,t,ph,{},[0,empty])


if __name__ == '__main__':
    unittest.main()
