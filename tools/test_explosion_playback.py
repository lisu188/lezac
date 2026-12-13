"""Negative controls for transient animation and retained damage storage."""
import copy
import hashlib
import struct
import unittest

import audit_explosion_capture as audit
import natural_explosion_playback as blast
from level1_fidelity import EvidenceError


class PlaybackTests(unittest.TestCase):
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
        blast.check_transients(state, ds, indices)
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
