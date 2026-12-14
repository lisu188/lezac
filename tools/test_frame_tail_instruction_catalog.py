"""Reject drift in the tail's mechanically checked instruction catalogs."""
import unittest
import frame_tail_instruction_catalog as catalog


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.sources={name:(catalog.ROOT/name).read_text(encoding='utf-8') for name in catalog.INPUTS}

    def changed(self,name,before,after):
        self.assertIn(before,self.sources[name])
        self.sources[name]=self.sources[name].replace(before,after,1)
        with self.assertRaises(ValueError):
            catalog.check_sources(self.sources)

    def test_current(self):
        self.assertTrue(catalog.check_sources(self.sources))
        counts=catalog.irq_progress(self.sources[catalog.INPUTS[3]])
        self.assertEqual(len(counts),110)
        self.assertEqual(min(counts[('bios',0xfeb6)]),35)

    def test_startup_is_not_a_gameplay_delivery(self):
        blocks=catalog.irq_blocks(self.sources[catalog.INPUTS[3]])
        startup=catalog.irq_paths(blocks,('bios',0x1260))
        gameplay=catalog.irq_progress(self.sources[catalog.INPUTS[3]])
        self.assertEqual(startup[('bios',0x1260)],{5})
        self.assertEqual(startup[('bios',0x1264)],{6})
        self.assertEqual(startup[('bios',0xfeb6)],{13})
        self.assertEqual(set(startup)-set(gameplay),{('bios',0x1260),('bios',0x1264)})
        self.assertEqual({n+1 for n in gameplay[('bios',0xfeb6)]},
                         {36,44,49,52,58,61,65,67,71,73,82,86})

    def test_timer_callback_drift(self):
        for before,after in (
                ('case 0xfea5:', 'case 0xfea4:'),
                ('case 0x1090: iret(bus);', 'case 0x1090: ++r.ip;'),
                ('case 0xfeb6: iret(bus);', 'case 0xfeb6: ++r.ip;'),
                ('case 0x1260:', 'case 0x125f:'),
                ('r.ip = 0x1264;', '++r.ax; r.ip = 0x1264;'),
                ('r.ip = 0x1264;', 'r.ip = 0xfeae;'),
                ('case 0x1264: iret(bus);', 'case 0x1264: ++r.ip;'),
                ('case 0x1264: iret(bus);', 'case 0x1264: iret(bus); state_.returned = true;'),
                ('case 0x1260:', 'case 0x125f: ++r.ip; return; case 0x1260:'),
                ('push(bus, 0xfeae);', 'push(bus, 0xfeaf);'),
                ('r.ip = bus.readWord(0, 0x70);', 'r.ip = bus.readWord(0, 0x72);'),
                ('r.cs = bus.readWord(0, 0x72);', 'r.cs = bus.readWord(0, 0x70);')):
            with self.subTest(before=before,after=after):
                sources=self.sources.copy()
                timer=catalog.INPUTS[3]
                self.assertIn(before,sources[timer])
                sources[timer]=sources[timer].replace(before,after,1)
                with self.assertRaises(ValueError):
                    catalog.check_sources(sources)

    def test_foreground_catalog(self):
        self.changed(catalog.INPUTS[0],'0x806a,0x806f','0x806b,0x806f')

    def test_timer_catalog(self):
        self.changed(catalog.INPUTS[0],'{0xfea5,0x1ull,0x0ull}','{0xfea5,0x3ull,0x0ull}')

    def test_completion_catalog(self):
        self.changed(catalog.INPUTS[0],'return count!=0xffffu && count<=deliveries;',
            'return count<=deliveries;')

    def test_completion_model(self):
        lengths={36,44,49,52,58,61,65,67,71,73,82,86}
        minimum,period,cutoff,coins=catalog.completion_model(lengths)
        self.assertEqual((minimum,period,cutoff),(36,50,227))
        sums={0}
        for deliveries in range(9):
            for work in range(deliveries*86+2):
                if work<deliveries*minimum:
                    accepted=False
                else:
                    extra=work-deliveries*minimum
                    cycles=0 if extra<cutoff else (extra-cutoff)//period
                    index=extra if extra<cutoff else cutoff+(extra-cutoff)%period
                    accepted=coins[index]!=65535 and cycles+coins[index]<=deliveries
                self.assertEqual(accepted,work in sums,(deliveries,work))
            sums={value+length for value in sums for length in lengths}

    def test_owner_drift(self):
        self.changed(catalog.INPUTS[0],'case 0x806a:','case 0x806b:')

    def test_unknown_timer_edge(self):
        self.changed(catalog.INPUTS[3],'r.ip = 0xfea9;','r.ip = 0xfea8;')

    def test_unknown_dispatch_label(self):
        self.changed(catalog.INPUTS[0],'case 0x806a:','case kOtherInstruction:')

    def test_duplicate_markers(self):
        self.sources[catalog.INPUTS[0]]+=catalog.BEGIN
        with self.assertRaises(ValueError):
            catalog.check_sources(self.sources)


if __name__=='__main__':
    unittest.main()
