import copy
import struct
import unittest

import level6_monster_projection as monsters
from level1_fidelity import EvidenceError


class Level6MonsterTests(unittest.TestCase):
    def setUp(self):
        self.ds = bytearray(65536)
        self.ds[0x208d] = 2
        self.ds[0x1bd4] = 11  # The pad marker has its own projection.
        a = 0x1bd4+38
        self.ds[a:a+2] = bytes([4,12])
        self.ds[a+20:a+22] = bytes([6,4])
        self.ds[a+36:a+38] = bytes([3,2])
        struct.pack_into('<hh',self.ds,0xc21e+8*12,1133,326)
        for offset in (0xc222+8*12,0xc322+4*44):
            struct.pack_into('<I',self.ds,offset,0x21002000)
        struct.pack_into('<hh5H',self.ds,a+6,-263,230,102,211,4,375,7)
        struct.pack_into('<6Bb',self.ds,a+22,45,43,47,2,3,1,-1)
        self.actor = dict(identity=[4,4,1,1],position=[1133,320,6],motion=[-263,230,102,211],
                          ai=[4,375,7,0],health=[4,1,0,0,0,0,47],animation=[44,43,42,46,3,1,-1,2])

    def test_original_and_cpp_use_the_same_wire_fields(self):
        original = monsters.original_rows(self.ds)
        self.assertEqual(original, monsters.cpp_rows({'monsters':[self.actor]}))
        self.assertEqual(original[0],(4,4,2,6,1133,326,-263,230,102,211,4,375,7,3,45,43,47,2,3,1,-1,44))
        expected = monsters.digest(original)
        for field, indexes in dict(identity=[0,1,2],position=range(3),motion=range(4),
                                   ai=range(3),health=[0],animation=range(8)).items():
            for i in indexes:
                m = copy.deepcopy(self.actor)
                m[field][i] = (1,3,2)[i] if field=='identity' else m[field][i]+1
                with self.subTest(field=field,index=i):
                    self.assertNotEqual(monsters.digest(monsters.cpp_rows({'monsters':[m]})), expected)
        moved = list(original[0])
        moved[4] += 1
        self.assertNotEqual(monsters.digest([*original,moved]),monsters.digest([moved,*original]))
        self.assertNotEqual(monsters.digest([]),expected)

    def test_invalid_layout_and_non_live_records_are_rejected(self):
        for key,index,value in [('identity',3,0),('health',1,0),('identity',2,4),('motion',0,False)]:
            m = copy.deepcopy(self.actor)
            m[key][index] = value
            with self.subTest(key=key,index=index), self.assertRaises(EvidenceError):
                monsters.cpp_rows({'monsters':[m]})
        with self.assertRaises(EvidenceError):
            monsters.original_rows(self.ds[:-1])
        duplicate = self.ds.copy()
        duplicate[0xc322+4*46:0xc326+4*46] = duplicate[0xc322+4*44:0xc326+4*44]
        with self.assertRaises(EvidenceError):
            monsters.original_rows(duplicate)
        for pos,bad in [(0x208d,31),(0x1bd4+39,33),(0x1bd4+38+37,0)]:
            ds = self.ds.copy()
            ds[pos] = bad
            with self.assertRaises(EvidenceError):
                monsters.original_rows(ds)


if __name__ == '__main__':
    unittest.main()
