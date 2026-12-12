"""Replay seeded credit-word boundaries, not naturally reached campaign states."""
import argparse
import gzip
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile

import check_collapse_magnitude_wrap as magnitude

# Complete original 1000:5102 outputs, changing only initial DS:78C8 in the
# magnitude-64 two-cell case. See docs/recovery/natural_level6_entry.md.
CASES = (
    (65533, 65535, '5a9b2934eaab7901ea96cd8601cc6d2caacab5dedbeaa638d2df69b92c1da0aa'),
    (65534, 0, '3bd70a0ce0acbc225dbc2e35caba94c773379747f0cf1d540f0414cdd719a9fe'),
    (65535, 1, '89e0507767e2beb9082a3495580a2de3bb15bddfc54f55547a30baca57b6a8ab'),
)


def replay(exe):
    raw = magnitude.FIXTURE.read_bytes()
    magnitude.require(magnitude.sha(raw) == magnitude.FIXTURE_SHA, 'magnitude fixture differs')
    original = json.loads(gzip.decompress(raw))
    magnitude.validate(original)
    case, = (r for r in original['cases'] if r['previous'] == 64)
    request = bytes.fromhex(case['input_hex'])
    result = bytes.fromhex(case['output_hex'])
    inputs = bytearray(b'LZCU0001' + struct.pack('<I', len(CASES)))
    expected = bytearray()
    for seed, credit, digest in CASES:
        inputs.extend(request[:14] + struct.pack('<H', seed) + request[16:])
        output = result[:8] + struct.pack('<H', credit) + result[10:]
        magnitude.require(magnitude.sha(output) == digest, 'original credit reference differs')
        expected.extend(output)
    with tempfile.TemporaryDirectory(prefix='lezac-credit-') as tmp:
        source, target = Path(tmp)/'input.bin', Path(tmp)/'output.bin'
        source.write_bytes(inputs)
        child = subprocess.run([str(exe.resolve(strict=True)), '--debug-original-collapse-update',
                                str(source), str(target)], cwd=magnitude.ROOT, check=True,
                               capture_output=True, timeout=90,
                               env=dict(os.environ, SDL_AUDIODRIVER='dummy', SDL_VIDEODRIVER='dummy'))
        magnitude.require(not child.stderr and child.stdout.strip() == b'original_collapse_update=ok cases=3',
                          'credit replay diagnostic differs')
        magnitude.compare(target.read_bytes(), expected)
    print(f'fracture_credit_wrap=ok cases={len(CASES)} bytes={len(expected)} seeded=1')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    replay(parser.parse_args().exe)
